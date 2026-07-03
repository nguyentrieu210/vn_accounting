# -*- coding: utf-8 -*-
"""API chuỗi bán hàng TRƯỚC hóa đơn của SPA /kt — nhân bản luồng MISA:

	Báo giá (Quotation) → Đơn đặt hàng (Sales Order) → Hóa đơn (Sales Invoice)
	+ Trả lại hàng bán / Giảm giá hàng bán (Sales Invoice is_return=1, credit note).

DÙNG DocType chuẩn ERPNext (Quotation / Sales Order / Sales Invoice) + mapper
chuẩn của ERPNext (make_sales_order / make_sales_invoice / make_return_doc) —
KHÔNG chế DocType mới. Mọi endpoint đọc đều chạy frappe.get_all/SQL SERVER-SIDE
(v16 chặn field-permission qua client get_list) và đi qua guard api/guards.py.

Ghi chú nghiệp vụ (TT99):
- Báo giá / Đơn đặt hàng KHÔNG sinh bút toán — chỉ Hóa đơn (SI) mới ghi sổ
  Nợ 131 / Có 511, 3331 (ERPNext tự hạch toán theo COA của company).
- Trả lại hàng bán: SI is_return=1, return_against=hóa đơn gốc, qty ÂM →
  ERPNext tự đảo GL (Nợ 511/5212, Có 131; đảo cả 3331 nếu hóa đơn có thuế).
  update_outstanding_for_self=0 để công nợ trừ THẲNG vào hóa đơn gốc (như MISA).
"""

import json
import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, nowdate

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
		# delivery_date chỉ có nghĩa với Sales Order Item — dòng nào FE gửi thì giữ
		if it.get("delivery_date"):
			row["delivery_date"] = it.get("delivery_date")
		rows.append(row)
	if not rows:
		frappe.throw(_("Chứng từ chưa có dòng hàng hóa hợp lệ (mã hàng + SL > 0)."))
	return rows


def _require_customer(party_name):
	if not party_name or not frappe.db.exists("Customer", party_name):
		frappe.throw(_("Khách hàng {0} không tồn tại trong danh mục.").format(party_name or "?"))


def _default_selling_price_list():
	"""Price List bán mặc định — Selling Settings, fallback Price List selling bất kỳ."""
	pl = frappe.db.get_single_value("Selling Settings", "selling_price_list")
	if pl:
		return pl
	return frappe.db.get_value("Price List", {"selling": 1, "enabled": 1}, "name")


def _sales_tax_template_for_rate(company, rate):
	"""Tìm Sales Taxes and Charges Template của company theo %VAT — rate suy từ
	title do setup/tax_templates.py đặt ("Thuế GTGT đầu ra 8%"...), cùng cách
	suy với salesUtils.loadTaxTemplates phía FE."""
	for r in frappe.get_all(
		"Sales Taxes and Charges Template",
		filters={"company": company, "disabled": 0},
		fields=["name", "title"],
		limit_page_length=0,
	):
		m = re.search(r"([\d.]+)\s*%", r.title or r.name or "")
		if m and abs(flt(m.group(1)) - flt(rate)) < 0.001:
			return r.name
	return None


def _apply_vat(doc, company, vat_rate):
	"""Gắn mẫu thuế GTGT đầu ra (1 thuế suất) vào chứng từ trước khi insert.

	vat_rate rỗng/0 → không gắn thuế; > 0 mà company không có mẫu → throw để
	người dùng kiểm tra thiết lập thuế (không được im lặng bỏ thuế).
	"""
	vat_rate = flt(vat_rate)
	if vat_rate <= 0:
		return
	template = _sales_tax_template_for_rate(company, vat_rate)
	if not template:
		frappe.throw(
			_("Công ty {0} chưa có mẫu \"Thuế GTGT đầu ra {1}%\" — kiểm tra thiết lập thuế.").format(
				company, vat_rate
			)
		)
	tpl = frappe.get_doc("Sales Taxes and Charges Template", template)
	doc.taxes_and_charges = template
	for t in tpl.taxes:
		doc.append(
			"taxes",
			{
				"charge_type": t.charge_type,
				"account_head": t.account_head,
				"rate": t.rate,
				"description": t.description,
				"included_in_print_rate": t.included_in_print_rate,
			},
		)


# ---------------------------------------------------------------------------
# B1. Báo giá (Quotation)
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_quotations(company, limit=50):
	"""Danh sách Báo giá của company — đọc server-side (get_all) cho tab Báo giá."""
	require_accounting_read(company)
	return frappe.get_all(
		"Quotation",
		filters={"company": company, "quotation_to": "Customer"},
		fields=[
			"name",
			"party_name",
			"customer_name",
			"transaction_date",
			"grand_total",
			"status",
			"docstatus",
		],
		order_by="transaction_date desc, creation desc",
		limit_page_length=cint(limit) or 50,
	)


@frappe.whitelist()
def create_quotation(payload):
	"""Tạo Báo giá (Quotation quotation_to='Customer') từ payload FE.

	payload (dict hoặc chuỗi JSON):
	- company, party_name (mã Customer), transaction_date (ISO, mặc định hôm nay);
	- items[{item_code, qty, rate}];
	- vat_rate (tùy chọn, 1 thuế suất — gắn mẫu Sales Taxes thật của company);
	- submit=1 để ghi sổ (chốt) ngay, mặc định để NHÁP.

	Trả {name, grand_total, docstatus}. Guard role + company như mọi endpoint.
	"""
	payload = _parse_json(payload, _("Payload báo giá"))
	company = payload.get("company")
	require_accounting_read(company)
	_require_customer(payload.get("party_name"))

	items = _clean_items(payload)
	doc = frappe.get_doc(
		{
			"doctype": "Quotation",
			"company": company,
			"quotation_to": "Customer",
			"party_name": payload.get("party_name"),
			"order_type": "Sales",
			"transaction_date": payload.get("transaction_date") or nowdate(),
			"items": items,
		}
	)
	price_list = _default_selling_price_list()
	if price_list:
		doc.selling_price_list = price_list
	_apply_vat(doc, company, payload.get("vat_rate"))
	doc.insert(ignore_permissions=True)
	if cint(payload.get("submit")):
		doc.submit()
	return {"name": doc.name, "grand_total": doc.grand_total, "docstatus": doc.docstatus}


@frappe.whitelist()
def make_sales_order_from_quotation(quotation):
	"""Lập Đơn đặt hàng NHÁP từ Báo giá — mapper chuẩn ERPNext.

	Báo giá còn NHÁP thì tự ghi sổ (chốt báo giá) trước khi map — đúng nghiệp vụ
	MISA: bấm "Lập đơn hàng" nghĩa là khách đã đồng ý báo giá. Báo giá đã hủy
	thì chặn. delivery_date = hôm nay + 7 (SO v16 bắt buộc delivery_date từng
	dòng — set cả parent lẫn item). Trả tên SO nháp để FE hoàn thiện.
	"""
	q = frappe.db.get_value(
		"Quotation", quotation, ["company", "docstatus"], as_dict=True
	)
	if not q:
		frappe.throw(_("Không tìm thấy báo giá {0}.").format(quotation))
	require_accounting_read(q.company)
	if q.docstatus == 2:
		frappe.throw(_("Báo giá {0} đã hủy — không lập được đơn hàng.").format(quotation))

	quotation_submitted = False
	if q.docstatus == 0:
		frappe.get_doc("Quotation", quotation).submit()
		quotation_submitted = True

	from erpnext.selling.doctype.quotation.quotation import make_sales_order

	so = make_sales_order(quotation)
	delivery_date = add_days(nowdate(), 7)
	so.delivery_date = delivery_date
	for item in so.items:
		item.delivery_date = delivery_date
	so.insert(ignore_permissions=True)  # NHÁP — người dùng ghi sổ sau
	return {
		"sales_order": so.name,
		"delivery_date": str(delivery_date),
		"grand_total": so.grand_total,
		"quotation_submitted": quotation_submitted,
	}


# ---------------------------------------------------------------------------
# B2. Đơn đặt hàng (Sales Order)
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_sales_orders(company, limit=50):
	"""Danh sách Đơn đặt hàng của company — kèm % giao / % xuất hóa đơn."""
	require_accounting_read(company)
	return frappe.get_all(
		"Sales Order",
		filters={"company": company},
		fields=[
			"name",
			"customer",
			"customer_name",
			"transaction_date",
			"delivery_date",
			"grand_total",
			"status",
			"docstatus",
			"per_delivered",
			"per_billed",
		],
		order_by="transaction_date desc, creation desc",
		limit_page_length=cint(limit) or 50,
	)


@frappe.whitelist()
def create_sales_order(payload):
	"""Tạo Đơn đặt hàng từ payload FE.

	payload (dict hoặc chuỗi JSON):
	- company, customer, transaction_date (ISO, mặc định hôm nay);
	- delivery_date (ISO) — BẪY v16: SO bắt buộc delivery_date TỪNG DÒNG; dòng
	  nào thiếu sẽ lấy delivery_date chung, thiếu nốt thì hôm nay + 7;
	- items[{item_code, qty, rate, delivery_date?}];
	- vat_rate (tùy chọn); submit=1 để ghi sổ ngay, mặc định NHÁP.
	"""
	payload = _parse_json(payload, _("Payload đơn đặt hàng"))
	company = payload.get("company")
	require_accounting_read(company)
	_require_customer(payload.get("customer"))

	default_dd = payload.get("delivery_date") or add_days(nowdate(), 7)
	items = _clean_items(payload)
	for it in items:
		if not it.get("delivery_date"):
			it["delivery_date"] = default_dd

	doc = frappe.get_doc(
		{
			"doctype": "Sales Order",
			"company": company,
			"customer": payload.get("customer"),
			"order_type": "Sales",
			"transaction_date": payload.get("transaction_date") or nowdate(),
			"delivery_date": default_dd,
			"items": items,
		}
	)
	price_list = _default_selling_price_list()
	if price_list:
		doc.selling_price_list = price_list
	_apply_vat(doc, company, payload.get("vat_rate"))
	doc.insert(ignore_permissions=True)
	if cint(payload.get("submit")):
		doc.submit()
	return {"name": doc.name, "grand_total": doc.grand_total, "docstatus": doc.docstatus}


@frappe.whitelist()
def make_invoice_from_sales_order(sales_order):
	"""Lập Hóa đơn bán NHÁP từ Đơn đặt hàng đã ghi sổ — mapper chuẩn ERPNext.

	Chỉ nhận SO docstatus=1 (mapper ERPNext cũng chặn nhưng báo lỗi tiếng Việt
	trước cho rõ). Trả tên SI NHÁP — FE điều hướng sang màn hóa đơn bán sẵn có
	để người dùng hoàn thiện (thuế/HĐĐT/kho) và ghi sổ.
	"""
	so = frappe.db.get_value(
		"Sales Order", sales_order, ["company", "docstatus"], as_dict=True
	)
	if not so:
		frappe.throw(_("Không tìm thấy đơn đặt hàng {0}.").format(sales_order))
	require_accounting_read(so.company)
	if so.docstatus != 1:
		frappe.throw(
			_("Chỉ lập hóa đơn từ đơn hàng đã ghi sổ — hãy Ghi sổ đơn {0} trước.").format(
				sales_order
			)
		)

	from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice

	si = make_sales_invoice(sales_order)
	si.insert(ignore_permissions=True)  # NHÁP — hoàn thiện + ghi sổ ở màn hóa đơn
	return {"sales_invoice": si.name, "grand_total": si.grand_total}


# ---------------------------------------------------------------------------
# B3. Trả lại hàng bán / Giảm giá hàng bán (credit note)
# ---------------------------------------------------------------------------


def _returned_qty_map(invoice_name):
	"""Tổng SL đã trả (dương) theo item_code của các phiếu trả ĐÃ GHI SỔ
	trỏ về hóa đơn gốc — để chặn trả quá số lượng."""
	rows = frappe.db.sql(
		"""
		SELECT sii.item_code, SUM(-sii.qty) AS returned_qty
		FROM `tabSales Invoice Item` sii
		JOIN `tabSales Invoice` si ON si.name = sii.parent
		WHERE si.return_against = %(invoice)s
			AND si.is_return = 1
			AND si.docstatus = 1
		GROUP BY sii.item_code
		""",
		{"invoice": invoice_name},
		as_dict=True,
	)
	return {r.item_code: flt(r.returned_qty) for r in rows}


def _get_submitted_invoice(invoice_name):
	"""Đọc + kiểm hóa đơn gốc cho nghiệp vụ trả hàng: phải ĐÃ GHI SỔ và không
	phải phiếu trả. Guard company của hóa đơn."""
	if not frappe.db.exists("Sales Invoice", invoice_name):
		frappe.throw(_("Không tìm thấy hóa đơn bán {0}.").format(invoice_name))
	si = frappe.get_doc("Sales Invoice", invoice_name)
	require_accounting_read(si.company)
	if si.docstatus != 1:
		frappe.throw(_("Chỉ trả lại hàng cho hóa đơn ĐÃ GHI SỔ: {0}.").format(invoice_name))
	if cint(si.is_return):
		frappe.throw(_("{0} là phiếu trả hàng — không trả lại trên phiếu trả.").format(invoice_name))
	return si


@frappe.whitelist()
def get_invoice_return_info(invoice_name):
	"""Thông tin cho modal 'Trả lại hàng': dòng hàng gốc (gộp theo mã) + SL đã
	trả trước đó + SL còn được trả. Đọc server-side (v16 chặn client get_list)."""
	si = _get_submitted_invoice(invoice_name)
	returned = _returned_qty_map(invoice_name)

	agg = {}
	for it in si.items:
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
		"invoice": si.name,
		"company": si.company,
		"customer": si.customer,
		"customer_name": si.customer_name,
		"posting_date": str(si.posting_date),
		"update_stock": cint(si.update_stock),
		"outstanding_amount": flt(si.outstanding_amount),
		"grand_total": flt(si.grand_total),
		"items": items,
	}


@frappe.whitelist()
def create_sales_return(invoice_name, rows, posting_date=None):
	"""Trả lại hàng bán: Sales Invoice is_return=1, return_against=hóa đơn gốc.

	- ``rows`` : JSON [{item_code, qty}] — qty DƯƠNG (SL trả), server tự đổi ÂM;
	- chặn trả quá: qty trả + SL đã trả các phiếu trước ≤ SL trên hóa đơn gốc;
	- dựng bằng mapper chuẩn erpnext make_return_doc → giữ nguyên thuế/kho/giá
	  của hóa đơn gốc (update_stock theo hóa đơn gốc, GL đảo Nợ 511 / Có 131,
	  đảo cả 3331 nếu có thuế) — ERPNext tự hạch toán qua return;
	- update_outstanding_for_self=0: giảm THẲNG công nợ hóa đơn gốc (như MISA);
	- insert + SUBMIT trong 1 lần gọi (phiếu trả có hiệu lực ngay).

	Trả {return_invoice, grand_total (âm), original_outstanding}.
	"""
	si = _get_submitted_invoice(invoice_name)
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
	for it in si.items:
		orig[it.item_code] = orig.get(it.item_code, 0) + flt(it.qty)
	returned = _returned_qty_map(invoice_name)
	for code, qty in req.items():
		if code not in orig:
			frappe.throw(_("Mặt hàng {0} không có trên hóa đơn gốc {1}.").format(code, invoice_name))
		remaining = flt(orig[code]) - flt(returned.get(code))
		if qty > remaining + 1e-6:
			frappe.throw(
				_("Mặt hàng {0}: trả {1} vượt SL còn được trả {2} (gốc {3}, đã trả {4}).").format(
					code, qty, remaining, orig[code], returned.get(code, 0)
				)
			)

	# Mapper chuẩn: đảo toàn bộ dòng (qty âm) — giữ dòng được trả, phân bổ SL
	from erpnext.controllers.sales_and_purchase_return import make_return_doc

	rd = make_return_doc("Sales Invoice", invoice_name)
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
			frappe.db.get_value("Sales Invoice", invoice_name, "outstanding_amount")
		),
	}


@frappe.whitelist()
def list_sales_returns(company, limit=50):
	"""Danh sách phiếu Trả lại hàng bán (Sales Invoice is_return=1) của company.

	Đọc server-side (get_all) cho tab "Trả lại hàng bán": tên phiếu trả, khách hàng,
	ngày, tổng (grand_total ÂM vì là credit note), hóa đơn gốc (return_against) và
	trạng thái ghi sổ. Guard require_accounting_read như mọi endpoint.
	"""
	require_accounting_read(company)
	return frappe.get_all(
		"Sales Invoice",
		filters={"company": company, "is_return": 1},
		fields=[
			"name",
			"customer",
			"customer_name",
			"posting_date",
			"grand_total",
			"return_against",
			"docstatus",
		],
		order_by="posting_date desc, creation desc",
		limit_page_length=cint(limit) or 50,
	)


# ---------------------------------------------------------------------------
# B4. Giảm giá hàng bán (Journal Entry — TK 5213 "Giảm giá hàng bán")
# ---------------------------------------------------------------------------


def _leaf_account(company, *prefixes):
	"""TK chi tiết (is_group=0) đầu tiên của company có account_number bắt đầu bằng
	một trong các tiền tố — cùng phong cách api/advance._leaf_account. Duyệt tiền tố
	theo THỨ TỰ ưu tiên (số hiệu cụ thể trước, số hiệu cha sau) để né TK group.
	None nếu không company không có TK nào khớp."""
	for p in prefixes:
		if not p:
			continue
		row = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": ("like", f"{p}%"),
			},
			pluck="name",
			order_by="account_number, name",
			limit=1,
		)
		if row:
			return row[0]
	return None


@frappe.whitelist()
def create_sales_discount(company, customer, amount, vat_amount=0, posting_date=None):
	"""Giảm giá hàng bán (chiết khấu SAU bán, không trả hàng) — tạo + ghi sổ Journal Entry.

	Định khoản (TT200/TT99), giảm trừ doanh thu + giảm thuế đầu ra + giảm phải thu:
	  - Nợ 5213 "Giảm giá hàng bán" (fallback 521 / 511 leaf) = ``amount``;
	  - Nợ 3331 "Thuế GTGT đầu ra" (33311 → 3331 leaf) = ``vat_amount`` nếu > 0;
	  - Có 131 "Phải thu KH" (party=Customer) = amount + vat_amount.
	Bút toán CÂN (tổng Nợ = tổng Có). TK 131 lấy từ debit_to của Customer/Company
	(Party Account) nếu có, fallback TK 131 leaf — để gắn party Customer hợp lệ.

	Chặn: amount > 0, Customer tồn tại, company có đủ TK 5213/521/511 và 131. Trả
	{journal_entry, amount, vat_amount, total}. Guard require_accounting_read + JE
	insert/submit (ignore_permissions), ``ignore_vn_books_closing`` như api/debt_offset.
	KHÔNG commit — request thật do Frappe tự commit; verify tự rollback.
	"""
	require_accounting_read(company)
	_require_customer(customer)

	amount = flt(amount)
	vat_amount = flt(vat_amount)
	if amount <= 0:
		frappe.throw(_("Số tiền giảm giá (chưa thuế) phải lớn hơn 0."))
	if vat_amount < 0:
		frappe.throw(_("Thuế GTGT giảm không được âm."))

	# TK 5213 "Giảm giá hàng bán" — ưu tiên số hiệu cụ thể, fallback 521 rồi 511.
	discount_account = _leaf_account(company, "5213", "521", "511")
	if not discount_account:
		frappe.throw(
			_("Công ty {0} chưa có TK 5213/521/511 (giảm trừ doanh thu) — kiểm tra COA.").format(
				company
			)
		)

	# TK 131 phải thu (dòng Có, gắn party Customer). Ưu tiên Party Account của KH/company
	# (Customer.accounts — TK phải thu riêng của KH nếu có), fallback TK 131 leaf theo số hiệu.
	receivable_account = frappe.db.get_value(
		"Party Account",
		{"parenttype": "Customer", "parent": customer, "company": company},
		"account",
	)
	if not receivable_account:
		receivable_account = _leaf_account(company, "131")
	if not receivable_account:
		frappe.throw(_("Công ty {0} chưa có TK 131 (phải thu khách hàng).").format(company))

	total = flt(amount + vat_amount)
	default_cc = frappe.get_cached_value("Company", company, "cost_center")

	accounts = []
	# Nợ 5213 — giảm trừ doanh thu.
	discount_row = {"account": discount_account, "debit_in_account_currency": amount}
	if default_cc:
		discount_row["cost_center"] = default_cc
	accounts.append(discount_row)

	# Nợ 3331 — giảm thuế GTGT đầu ra (nếu có thuế).
	if vat_amount > 0:
		vat_account = _leaf_account(company, "33311", "3331")
		if not vat_account:
			frappe.throw(
				_("Công ty {0} chưa có TK 3331 (thuế GTGT đầu ra) để giảm thuế.").format(company)
			)
		vat_row = {"account": vat_account, "debit_in_account_currency": vat_amount}
		if default_cc:
			vat_row["cost_center"] = default_cc
		accounts.append(vat_row)

	# Có 131 — giảm công nợ phải thu, gắn party Customer.
	credit_row = {
		"account": receivable_account,
		"credit_in_account_currency": total,
		"party_type": "Customer",
		"party": customer,
	}
	if default_cc:
		credit_row["cost_center"] = default_cc
	accounts.append(credit_row)

	cust_name = frappe.db.get_value("Customer", customer, "customer_name") or customer
	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": posting_date or nowdate(),
			"user_remark": _("Giảm giá hàng bán cho khách hàng {0} ({1})").format(
				cust_name, customer
			),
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
		"total": total,
	}
