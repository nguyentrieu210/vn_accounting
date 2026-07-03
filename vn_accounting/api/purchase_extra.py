# -*- coding: utf-8 -*-
"""API chuỗi MUA HÀNG mở rộng của SPA /kt — nhân bản MISA, ĐỐI XỨNG với sales_chain:

    Đơn mua hàng (Purchase Order) → Hóa đơn mua (Purchase Invoice)
    + Trả lại hàng mua (Purchase Invoice is_return=1, debit note)
    + Giảm giá hàng mua (Journal Entry).

DÙNG DocType chuẩn ERPNext (Purchase Order / Purchase Invoice / Journal Entry) +
mapper chuẩn của ERPNext (make_purchase_invoice / make_return_doc) — KHÔNG chế
DocType mới. Mọi endpoint đọc chạy frappe.get_all SERVER-SIDE (v16 chặn
field-permission qua client get_list) và đi qua guard api/guards.py.

Ghi chú nghiệp vụ (TT99):
- Đơn mua hàng KHÔNG sinh bút toán — chỉ Hóa đơn mua (PI) mới ghi sổ
  Nợ 156/152/632 + Nợ 1331 / Có 331 (ERPNext tự hạch toán theo COA của company).
- Trả lại hàng mua: PI is_return=1, return_against=hóa đơn gốc, qty ÂM →
  ERPNext tự đảo GL (Nợ 331, Có 156/152/632; đảo cả 1331 nếu hóa đơn có thuế).
  update_outstanding_for_self=0 để công nợ trừ THẲNG vào hóa đơn gốc (như MISA).
- Giảm giá hàng mua (NCC giảm giá SAU khi mua): Journal Entry
  Nợ 331 (party Supplier, = số giảm + VAT) / Có 156/152/632 (= số giảm)
  + Có 1331 (= VAT nếu có) — giảm công nợ phải trả và giảm giá trị hàng/chi phí.
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, nowdate

from vn_accounting.api.advance import _leaf_account
from vn_accounting.api.guards import require_accounting_read


# ---------------------------------------------------------------------------
# Helpers nội bộ
# ---------------------------------------------------------------------------


def _parse_json(value, label):
	"""Payload/rows từ FE có thể tới dạng chuỗi JSON — parse về python."""
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			frappe.throw(_("{0} không phải JSON hợp lệ.").format(label))
	return value


def _clean_items(payload):
	"""Chuẩn hóa items[{item_code, qty, rate}] từ payload — bỏ dòng trống, ép số.

	Gắn price_list_rate = rate để ERPNext không ghi đè đơn giá nhập tay bằng
	giá trong Price List khi set_missing_values.
	"""
	rows = []
	for it in payload.get("items") or []:
		code = (it.get("item_code") or "").strip()
		qty = flt(it.get("qty"))
		if not code or qty <= 0:
			continue
		rate = flt(it.get("rate"))
		row = {"item_code": code, "qty": qty, "rate": rate, "price_list_rate": rate}
		# schedule_date chỉ có nghĩa với Purchase Order Item — dòng nào FE gửi thì giữ
		if it.get("schedule_date"):
			row["schedule_date"] = it.get("schedule_date")
		rows.append(row)
	if not rows:
		frappe.throw(_("Chứng từ chưa có dòng hàng hóa hợp lệ (mã hàng + SL > 0)."))
	return rows


def _require_supplier(party_name):
	if not party_name or not frappe.db.exists("Supplier", party_name):
		frappe.throw(_("Nhà cung cấp {0} không tồn tại trong danh mục.").format(party_name or "?"))


def _default_buying_price_list():
	"""Price List mua mặc định — Buying Settings, fallback Price List buying bất kỳ."""
	pl = frappe.db.get_single_value("Buying Settings", "buying_price_list")
	if pl:
		return pl
	return frappe.db.get_value("Price List", {"buying": 1, "enabled": 1}, "name")


def _payable_account(company):
	"""TK 331 (phải trả NCC) leaf để ghi Nợ khi giảm giá + gắn party Supplier.

	JE có party=Supplier đòi hỏi account_type='Payable'. Ưu tiên leaf số hiệu 331
	CÓ type Payable; nếu không, fallback leaf account_type='Payable' bất kỳ; cuối
	cùng fallback leaf số hiệu 331 bất kỳ. None nếu company chưa có TK phải trả.
	"""
	acc = _leaf_account(company, "331")
	if acc and frappe.db.get_value("Account", acc, "account_type") == "Payable":
		return acc
	payables = frappe.get_all(
		"Account",
		filters={"company": company, "account_type": "Payable", "is_group": 0, "disabled": 0},
		pluck="name",
		order_by="account_number, name",
		limit=1,
	)
	if payables:
		return payables[0]
	return acc


# ===========================================================================
# A. ĐƠN MUA HÀNG (Purchase Order)
# ===========================================================================


@frappe.whitelist()
def list_purchase_orders(company, from_date=None, to_date=None):
	"""Danh sách Đơn mua hàng của company — kèm % xuất hóa đơn (per_billed).

	from_date/to_date (ISO) lọc theo transaction_date (đầu/cuối kỳ). Đọc
	server-side (get_all) cho tab Đơn mua hàng. Guard role + company.
	"""
	require_accounting_read(company)
	filters = {"company": company}
	if from_date and to_date:
		filters["transaction_date"] = ("between", [from_date, to_date])
	elif from_date:
		filters["transaction_date"] = (">=", from_date)
	elif to_date:
		filters["transaction_date"] = ("<=", to_date)
	return frappe.get_all(
		"Purchase Order",
		filters=filters,
		fields=[
			"name",
			"supplier",
			"supplier_name",
			"transaction_date",
			"schedule_date",
			"grand_total",
			"status",
			"docstatus",
			"per_billed",
			"per_received",
		],
		order_by="transaction_date desc, creation desc",
		limit_page_length=0,
	)


@frappe.whitelist()
def create_purchase_order(payload):
	"""Tạo + GHI SỔ (submit) Đơn mua hàng từ payload FE.

	payload (dict hoặc chuỗi JSON):
	- company, supplier, transaction_date (ISO, mặc định hôm nay);
	- schedule_date / required_by (ISO) — BẪY v16: PO bắt buộc schedule_date TỪNG
	  DÒNG; dòng nào thiếu sẽ lấy schedule_date chung, thiếu nốt thì hôm nay + 7;
	- items[{item_code, qty, rate, schedule_date?}].

	Đơn mua hàng KHÔNG sinh bút toán — chỉ theo dõi tiến độ. Trả
	{name, grand_total, docstatus}. Guard role + company như mọi endpoint.
	"""
	payload = _parse_json(payload, _("Payload đơn mua hàng"))
	company = payload.get("company")
	require_accounting_read(company)
	_require_supplier(payload.get("supplier"))

	default_sd = (
		payload.get("schedule_date")
		or payload.get("required_by")
		or add_days(nowdate(), 7)
	)
	items = _clean_items(payload)
	for it in items:
		if not it.get("schedule_date"):
			it["schedule_date"] = default_sd

	doc = frappe.get_doc(
		{
			"doctype": "Purchase Order",
			"company": company,
			"supplier": payload.get("supplier"),
			"transaction_date": payload.get("transaction_date") or nowdate(),
			"schedule_date": default_sd,
			"items": items,
		}
	)
	price_list = _default_buying_price_list()
	if price_list:
		doc.buying_price_list = price_list
	doc.insert(ignore_permissions=True)
	doc.submit()
	return {"name": doc.name, "grand_total": doc.grand_total, "docstatus": doc.docstatus}


@frappe.whitelist()
def make_invoice_from_po(po_name):
	"""Lập Hóa đơn mua NHÁP từ Đơn mua hàng đã ghi sổ — mapper chuẩn ERPNext.

	Chỉ nhận PO docstatus=1 (mapper ERPNext cũng chặn nhưng báo lỗi tiếng Việt
	trước cho rõ). Dùng erpnext...purchase_order.make_purchase_invoice → PI NHÁP
	(KHÔNG submit), insert nháp rồi trả {name} để FE điều hướng sang màn hóa đơn
	mua sẵn có để hoàn thiện (HĐĐT đầu vào / kho / thuế) và ghi sổ.
	"""
	po = frappe.db.get_value(
		"Purchase Order", po_name, ["company", "docstatus"], as_dict=True
	)
	if not po:
		frappe.throw(_("Không tìm thấy đơn mua hàng {0}.").format(po_name))
	require_accounting_read(po.company)
	if po.docstatus != 1:
		frappe.throw(
			_("Chỉ lập hóa đơn từ đơn mua hàng đã ghi sổ — hãy Ghi sổ đơn {0} trước.").format(
				po_name
			)
		)

	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_invoice
	from frappe.utils import getdate, nowdate

	pi = make_purchase_invoice(po_name)
	# ERPNext chặn posting_date < ngày Đơn mua hàng. PI nháp mặc định posting_date=hôm nay;
	# nếu PO ghi ngày TƯƠNG LAI (đơn đặt trước) thì đẩy posting_date = ngày PO cho hợp lệ.
	po_date = frappe.db.get_value("Purchase Order", po_name, "transaction_date")
	if po_date and getdate(po_date) > getdate(nowdate()):
		pi.set_posting_time = 1
		pi.posting_date = po_date
		# Xóa lịch thanh toán kế thừa (tính theo hôm nay) để due_date không lệch trước ngày HĐ.
		pi.payment_terms_template = None
		pi.payment_schedule = []
		pi.bill_date = None
		pi.due_date = po_date
	pi.insert(ignore_permissions=True)  # NHÁP — hoàn thiện + ghi sổ ở màn hóa đơn mua
	return {"name": pi.name, "grand_total": pi.grand_total}


# ===========================================================================
# B. TRẢ LẠI HÀNG MUA (debit note — Purchase Invoice is_return=1)
# ===========================================================================


def _returned_qty_map(invoice_name):
	"""Tổng SL đã trả (dương) theo item_code của các phiếu trả ĐÃ GHI SỔ trỏ về
	hóa đơn mua gốc — để chặn trả quá số lượng."""
	rows = frappe.db.sql(
		"""
		SELECT pii.item_code, SUM(-pii.qty) AS returned_qty
		FROM `tabPurchase Invoice Item` pii
		JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
		WHERE pi.return_against = %(invoice)s
			AND pi.is_return = 1
			AND pi.docstatus = 1
		GROUP BY pii.item_code
		""",
		{"invoice": invoice_name},
		as_dict=True,
	)
	return {r.item_code: flt(r.returned_qty) for r in rows}


def _get_submitted_invoice(invoice_name):
	"""Đọc + kiểm hóa đơn mua gốc cho nghiệp vụ trả hàng: phải ĐÃ GHI SỔ và không
	phải phiếu trả. Guard company của hóa đơn."""
	if not frappe.db.exists("Purchase Invoice", invoice_name):
		frappe.throw(_("Không tìm thấy hóa đơn mua {0}.").format(invoice_name))
	pi = frappe.get_doc("Purchase Invoice", invoice_name)
	require_accounting_read(pi.company)
	if pi.docstatus != 1:
		frappe.throw(_("Chỉ trả lại hàng cho hóa đơn ĐÃ GHI SỔ: {0}.").format(invoice_name))
	if cint(pi.is_return):
		frappe.throw(_("{0} là phiếu trả hàng — không trả lại trên phiếu trả.").format(invoice_name))
	return pi


@frappe.whitelist()
def get_purchase_invoice_return_info(invoice_name):
	"""Thông tin cho modal 'Trả lại hàng mua': dòng hàng gốc (gộp theo mã) + SL đã
	trả trước đó + SL còn được trả. Đọc server-side (v16 chặn client get_list)."""
	pi = _get_submitted_invoice(invoice_name)
	returned = _returned_qty_map(invoice_name)

	agg = {}
	for it in pi.items:
		row = agg.setdefault(
			it.item_code,
			{"item_code": it.item_code, "item_name": it.item_name, "qty": 0.0, "rate": flt(it.rate)},
		)
		row["qty"] += flt(it.qty)
	items = []
	for row in agg.values():
		row["returned_qty"] = flt(returned.get(row["item_code"]))
		row["remaining_qty"] = flt(row["qty"]) - row["returned_qty"]
		items.append(row)

	return {
		"invoice": pi.name,
		"company": pi.company,
		"supplier": pi.supplier,
		"supplier_name": pi.supplier_name,
		"posting_date": str(pi.posting_date),
		"update_stock": cint(pi.update_stock),
		"outstanding_amount": flt(pi.outstanding_amount),
		"grand_total": flt(pi.grand_total),
		"items": items,
	}


@frappe.whitelist()
def list_purchase_returns(company):
	"""Danh sách phiếu Trả lại hàng mua (Purchase Invoice is_return=1) của company."""
	require_accounting_read(company)
	return frappe.get_all(
		"Purchase Invoice",
		filters={"company": company, "is_return": 1},
		fields=[
			"name",
			"supplier",
			"supplier_name",
			"posting_date",
			"return_against",
			"grand_total",
			"status",
			"docstatus",
		],
		order_by="posting_date desc, creation desc",
		limit_page_length=0,
	)


@frappe.whitelist()
def create_purchase_return(pi_name, rows, posting_date=None):
	"""Trả lại hàng mua: Purchase Invoice is_return=1, return_against=hóa đơn gốc.

	- ``rows`` : JSON [{item_code, qty}] — qty DƯƠNG (SL trả), server tự đổi ÂM;
	- chặn trả quá: qty trả + SL đã trả các phiếu trước ≤ SL trên hóa đơn gốc;
	- dựng bằng mapper chuẩn erpnext make_return_doc → giữ nguyên thuế/kho/giá của
	  hóa đơn gốc (GL đảo Nợ 331 / Có 156,152,632; đảo cả 1331 nếu có thuế) —
	  ERPNext tự hạch toán qua return;
	- update_outstanding_for_self=0: giảm THẲNG công nợ hóa đơn gốc (như MISA);
	- insert + SUBMIT trong 1 lần gọi (phiếu trả có hiệu lực ngay).

	Trả {return_invoice, grand_total (âm), original_outstanding}.
	"""
	pi = _get_submitted_invoice(pi_name)
	rows = _parse_json(rows, _("Danh sách dòng trả hàng"))
	if not isinstance(rows, list):
		frappe.throw(_("Danh sách dòng trả hàng phải là mảng [{item_code, qty}]."))

	# Gom yêu cầu trả theo item_code, ép qty dương
	req = {}
	for r in rows:
		code = (r.get("item_code") or "").strip()
		qty = flt(r.get("qty"))
		if not code or qty <= 0:
			continue
		req[code] = req.get(code, 0) + qty
	if not req:
		frappe.throw(_("Chưa chọn dòng hàng nào để trả (SL trả phải > 0)."))

	# Chặn trả quá số lượng gốc (đã trừ các phiếu trả trước)
	orig = {}
	for it in pi.items:
		orig[it.item_code] = orig.get(it.item_code, 0) + flt(it.qty)
	returned = _returned_qty_map(pi_name)
	for code, qty in req.items():
		if code not in orig:
			frappe.throw(_("Mặt hàng {0} không có trên hóa đơn gốc {1}.").format(code, pi_name))
		remaining = flt(orig[code]) - flt(returned.get(code))
		if qty > remaining + 1e-6:
			frappe.throw(
				_("Mặt hàng {0}: trả {1} vượt SL còn được trả {2} (gốc {3}, đã trả {4}).").format(
					code, qty, remaining, orig[code], returned.get(code, 0)
				)
			)

	# Mapper chuẩn: đảo toàn bộ dòng (qty âm) — giữ dòng được trả, phân bổ SL
	from erpnext.controllers.sales_and_purchase_return import make_return_doc

	rd = make_return_doc("Purchase Invoice", pi_name)
	pending = dict(req)
	keep = []
	for item in rd.items:
		avail = -flt(item.qty)  # mapper để qty âm = SL gốc của dòng
		want = flt(pending.get(item.item_code))
		if want <= 0 or avail <= 0:
			continue
		take = min(avail, want)
		item.qty = -take
		if item.get("stock_qty"):
			item.stock_qty = -take * flt(item.conversion_factor or 1)
		pending[item.item_code] = want - take
		keep.append(item)
	rd.items = []
	for idx, item in enumerate(keep, start=1):
		item.idx = idx
		rd.append("items", item)

	rd.update_outstanding_for_self = 0  # trừ công nợ THẲNG vào hóa đơn gốc
	rd.set_posting_time = 1
	rd.posting_date = posting_date or nowdate()
	rd.due_date = rd.posting_date
	rd.insert(ignore_permissions=True)
	rd.submit()

	return {
		"return_invoice": rd.name,
		"grand_total": flt(rd.grand_total),
		"original_outstanding": flt(
			frappe.db.get_value("Purchase Invoice", pi_name, "outstanding_amount")
		),
	}


# ===========================================================================
# C. GIẢM GIÁ HÀNG MUA (Journal Entry)
# ===========================================================================


@frappe.whitelist()
def create_purchase_discount(
	company,
	supplier,
	amount,
	vat_amount=0,
	reduce_account=None,
	posting_date=None,
):
	"""Giảm giá hàng mua (NCC giảm giá SAU khi mua) — tạo + ghi sổ Journal Entry.

	Định khoản (đúng chuẩn VN):
	  Nợ 331 (party=Supplier) = amount + vat_amount   (giảm công nợ phải trả)
	  Có <reduce_account | 156/152/632> = amount        (giảm giá trị hàng / chi phí)
	  Có 1331 (GTGT được khấu trừ) = vat_amount         (nếu vat_amount > 0)
	Cân: tổng Nợ = tổng Có = amount + vat_amount.

	Tham số:
	- ``company``        : công ty (bị guard company access);
	- ``supplier``       : Nhà cung cấp (gắn party trên dòng Nợ 331);
	- ``amount``         : số tiền giảm giá (chưa thuế, VND, > 0);
	- ``vat_amount``     : phần GTGT tương ứng bị giảm theo (0 nếu không có thuế);
	- ``reduce_account`` : TK ghi Có phần giảm giá — mặc định _leaf_account 156/152/632
	  (hàng tồn kho / giá vốn). Cho phép FE chỉ định TK chi phí khác;
	- ``posting_date``   : ngày ghi sổ (ISO); mặc định hôm nay.

	je.flags.ignore_vn_books_closing = True. Trả
	{journal_entry, amount, vat_amount, reduce_account, payable_account}.
	"""
	require_accounting_read(company)
	if not supplier or not frappe.db.exists("Supplier", supplier):
		frappe.throw(_("Nhà cung cấp {0} không tồn tại.").format(supplier or "?"))

	amount = flt(amount)
	vat_amount = flt(vat_amount)
	if amount <= 0:
		frappe.throw(_("Số tiền giảm giá phải lớn hơn 0."))
	if vat_amount < 0:
		frappe.throw(_("Số tiền thuế GTGT không hợp lệ."))

	# TK 331 phải trả (Nợ) — JE gắn party=Supplier ĐÒI HỎI account_type='Payable',
	# nên ưu tiên leaf số hiệu 331 có type Payable; fallback leaf Payable bất kỳ.
	payable_account = _payable_account(company)
	if not payable_account:
		frappe.throw(_("Công ty {0} chưa có TK 331 (phải trả người bán).").format(company))

	# TK giảm giá (Có) — mặc định hàng tồn kho / giá vốn 156/152/632.
	if reduce_account:
		racc = frappe.db.get_value(
			"Account", reduce_account, ["company", "is_group"], as_dict=True
		)
		if not racc:
			frappe.throw(_("Tài khoản giảm giá {0} không tồn tại.").format(reduce_account))
		if racc.company != company:
			frappe.throw(
				_("Tài khoản giảm giá {0} không thuộc công ty {1}.").format(reduce_account, company)
			)
		if racc.is_group:
			frappe.throw(
				_("Tài khoản giảm giá {0} là nhóm — chọn tài khoản chi tiết.").format(reduce_account)
			)
	else:
		reduce_account = _leaf_account(company, "156", "152", "632")
		if not reduce_account:
			frappe.throw(
				_("Công ty {0} chưa có TK 156/152/632 để ghi giảm giá — chỉ định TK khác.").format(
					company
				)
			)

	default_cc = frappe.get_cached_value("Company", company, "cost_center")

	accounts = []
	# Nợ 331 (party Supplier) = amount + vat
	debit_row = {
		"account": payable_account,
		"debit_in_account_currency": flt(amount + vat_amount),
		"party_type": "Supplier",
		"party": supplier,
	}
	if default_cc:
		debit_row["cost_center"] = default_cc
	accounts.append(debit_row)

	# Có <reduce_account> = amount
	credit_reduce = {"account": reduce_account, "credit_in_account_currency": amount}
	if default_cc:
		credit_reduce["cost_center"] = default_cc
	accounts.append(credit_reduce)

	# Có 1331 = vat (nếu có)
	vat_account = None
	if vat_amount > 0:
		vat_account = _leaf_account(company, "1331", "133")
		if not vat_account:
			frappe.throw(
				_("Công ty {0} chưa có TK 1331 (GTGT được khấu trừ) để giảm thuế.").format(company)
			)
		credit_vat = {"account": vat_account, "credit_in_account_currency": vat_amount}
		if default_cc:
			credit_vat["cost_center"] = default_cc
		accounts.append(credit_vat)

	sup_name = frappe.db.get_value("Supplier", supplier, "supplier_name") or supplier
	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": posting_date or nowdate(),
			"user_remark": _("Giảm giá hàng mua — NCC {0} ({1})").format(sup_name, supplier),
			"accounts": accounts,
		}
	)
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	return {
		"journal_entry": je.name,
		"amount": amount,
		"vat_amount": vat_amount,
		"reduce_account": reduce_account,
		"vat_account": vat_account,
		"payable_account": payable_account,
	}
