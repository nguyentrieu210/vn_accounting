# -*- coding: utf-8 -*-
"""API HỢP ĐỒNG khung — nhân bản MISA "Hợp đồng bán hàng" / "Hợp đồng mua".

DÙNG DocType chuẩn ERPNext **Blanket Order** (hợp đồng khung: mặt hàng + số lượng
+ đơn giá + kỳ hiệu lực from_date/to_date), tạo Sales Order / Purchase Order theo
hợp đồng — KHÔNG chế DocType mới. Cùng phong cách api/purchase_extra.py:
frappe.get_all server-side (v16 chặn field-permission qua client get_list) + guard
api/guards.py ở đầu mọi endpoint, lỗi tiếng Việt rõ ràng.

Ghi chú kỹ thuật Blanket Order (đã xác nhận từ source ERPNext v16):
- Field ``blanket_order_type`` là Literal ["", "Selling", "Purchasing"] — GIÁ TRỊ
  MUA LÀ **"Purchasing"** (KHÔNG phải "Buying").
- Child table ``items`` = "Blanket Order Item": item_code (bắt buộc), qty (Float),
  rate (Currency, bắt buộc). Blanket Order KHÔNG có customer_name/supplier_name lưu
  sẵn ổn định → list trả customer/supplier, kèm *_name lấy từ danh mục.
- Mapper tạo đơn: hàm DUY NHẤT
  ``erpnext.manufacturing.doctype.blanket_order.blanket_order.make_order(source_name)``
  — nó đọc ``frappe.flags.args.doctype`` để biết tạo "Sales Order" hay
  "Purchase Order". qty đích = qty - ordered_qty (hợp đồng mới ordered_qty=0 → qty đủ).
  Với Purchase Order mapper đã tự gọi set_missing_values().

Hợp đồng khung KHÔNG sinh bút toán — chỉ ràng buộc giá/số lượng/kỳ hạn; SO/PO tạo
ra là NHÁP để kế toán hoàn thiện rồi ghi sổ ở màn tương ứng.
"""

import json

import frappe
from frappe import _
from frappe.utils import flt, nowdate


# ---------------------------------------------------------------------------
# Helpers nội bộ
# ---------------------------------------------------------------------------

from vn_accounting.api.guards import require_accounting_read


def _parse_json(value, label):
	"""Payload từ FE có thể tới dạng chuỗi JSON — parse về python dict/list."""
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			frappe.throw(_("{0} không phải JSON hợp lệ.").format(label))
	return value


def _clean_items(payload):
	"""Chuẩn hóa items[{item_code, qty, rate}] — bỏ dòng trống, ép số.

	Blanket Order Item bắt buộc rate; qty phải > 0. Trả list dict sạch cho child
	table ``items``. Throw nếu không còn dòng hợp lệ.
	"""
	rows = []
	for it in payload.get("items") or []:
		code = (it.get("item_code") or "").strip()
		qty = flt(it.get("qty"))
		if not code or qty <= 0:
			continue
		rows.append({"item_code": code, "qty": qty, "rate": flt(it.get("rate"))})
	if not rows:
		frappe.throw(_("Hợp đồng chưa có dòng mặt hàng hợp lệ (mã hàng + SL > 0)."))
	return rows


def _require_dates(from_date, to_date):
	if not from_date or not to_date:
		frappe.throw(_("Hợp đồng phải có ngày hiệu lực từ ngày và đến ngày."))


def _get_blanket_order(bo_name, expected_type):
	"""Đọc + kiểm Blanket Order cho nghiệp vụ lập đơn:
	tồn tại, đúng loại (Selling/Purchasing), ĐÃ GHI SỔ (docstatus=1). Guard company.

	Trả về document Blanket Order.
	"""
	if not frappe.db.exists("Blanket Order", bo_name):
		frappe.throw(_("Không tìm thấy hợp đồng {0}.").format(bo_name))
	bo = frappe.get_doc("Blanket Order", bo_name)
	require_accounting_read(bo.company)
	if bo.blanket_order_type != expected_type:
		loai = _("bán hàng") if expected_type == "Selling" else _("mua hàng")
		frappe.throw(_("Hợp đồng {0} không phải hợp đồng {1}.").format(bo_name, loai))
	if bo.docstatus != 1:
		frappe.throw(
			_("Chỉ lập đơn từ hợp đồng đã ghi sổ — hãy ghi sổ hợp đồng {0} trước.").format(bo_name)
		)
	return bo


def _make_order(bo_name, target_doctype):
	"""Gọi mapper chuẩn ERPNext để dựng SO/PO NHÁP từ Blanket Order.

	Mapper ``make_order`` đọc ``frappe.flags.args.doctype`` để quyết định target →
	set flag trước khi gọi. qty đích = qty - ordered_qty (hợp đồng mới → qty đủ).
	Trả về document đích (chưa insert).
	"""
	from erpnext.manufacturing.doctype.blanket_order.blanket_order import make_order

	prev = getattr(frappe.flags, "args", None)
	frappe.flags.args = frappe._dict({"doctype": target_doctype})
	try:
		target = make_order(bo_name)
	finally:
		frappe.flags.args = prev

	# get_mapped_doc COPY naming_series của Blanket Order (MFG-BLR-) sang doc đích →
	# SO/PO nháp bị đánh số MFG-BLR-xxxxx. Trả về series mặc định của doctype đích.
	ns_field = frappe.get_meta(target_doctype).get_field("naming_series")
	if ns_field:
		default_series = (ns_field.options or "").split("\n")[0].strip()
		if default_series:
			target.naming_series = default_series
	return target


# ===========================================================================
# A. HỢP ĐỒNG BÁN HÀNG (Blanket Order — Selling)
# ===========================================================================


@frappe.whitelist()
def list_sales_contracts(company):
	"""Danh sách hợp đồng bán (Blanket Order Selling) của company.

	Blanket Order không lưu customer_name ổn định → trả customer + tên khách lấy
	từ danh mục Customer. Đọc server-side (get_all). Guard role + company.
	"""
	require_accounting_read(company)
	rows = frappe.get_all(
		"Blanket Order",
		filters={"company": company, "blanket_order_type": "Selling"},
		fields=[
			"name",
			"customer",
			"customer_name",
			"from_date",
			"to_date",
			"docstatus",
		],
		order_by="from_date desc, creation desc",
		limit_page_length=0,
	)
	for r in rows:
		if not r.get("customer_name") and r.get("customer"):
			r["customer_name"] = (
				frappe.db.get_value("Customer", r["customer"], "customer_name") or r["customer"]
			)
	return rows


@frappe.whitelist()
def create_sales_contract(payload):
	"""Tạo + GHI SỔ (submit) hợp đồng bán (Blanket Order Selling) từ payload FE.

	payload (dict hoặc chuỗi JSON): company, customer, from_date, to_date (ISO),
	items[{item_code, qty, rate}]. Trả {name, docstatus}. Guard role + company.
	"""
	payload = _parse_json(payload, _("Payload hợp đồng bán"))
	company = payload.get("company")
	require_accounting_read(company)

	customer = payload.get("customer")
	if not customer or not frappe.db.exists("Customer", customer):
		frappe.throw(_("Khách hàng {0} không tồn tại trong danh mục.").format(customer or "?"))
	_require_dates(payload.get("from_date"), payload.get("to_date"))
	items = _clean_items(payload)

	doc = frappe.get_doc(
		{
			"doctype": "Blanket Order",
			"blanket_order_type": "Selling",
			"company": company,
			"customer": customer,
			"from_date": payload.get("from_date"),
			"to_date": payload.get("to_date"),
			"items": items,
		}
	)
	doc.insert(ignore_permissions=True)
	doc.submit()
	return {"name": doc.name, "docstatus": doc.docstatus}


@frappe.whitelist()
def make_so_from_contract(bo_name):
	"""Lập Đơn đặt hàng bán (Sales Order) NHÁP từ hợp đồng bán đã ghi sổ.

	Dùng mapper chuẩn ERPNext (make_order với doctype='Sales Order'). SO nháp
	(KHÔNG submit) để hoàn thiện + ghi sổ ở màn Đơn đặt hàng. Trả {name}.
	"""
	bo = _get_blanket_order(bo_name, "Selling")

	so = _make_order(bo_name, "Sales Order")
	# delivery_date bắt buộc >= transaction_date; đặt = to_date của hợp đồng cho hợp lệ.
	so.delivery_date = bo.to_date
	for it in so.items:
		if not it.get("delivery_date"):
			it.delivery_date = bo.to_date
	so.insert(ignore_permissions=True)  # NHÁP — hoàn thiện + ghi sổ ở màn Đơn đặt hàng
	return {"name": so.name}


# ===========================================================================
# B. HỢP ĐỒNG MUA (Blanket Order — Purchasing)  — ĐỐI XỨNG
# ===========================================================================


@frappe.whitelist()
def list_purchase_contracts(company):
	"""Danh sách hợp đồng mua (Blanket Order Purchasing) của company.

	Trả supplier + tên NCC lấy từ danh mục Supplier. Guard role + company.
	"""
	require_accounting_read(company)
	rows = frappe.get_all(
		"Blanket Order",
		filters={"company": company, "blanket_order_type": "Purchasing"},
		fields=[
			"name",
			"supplier",
			"supplier_name",
			"from_date",
			"to_date",
			"docstatus",
		],
		order_by="from_date desc, creation desc",
		limit_page_length=0,
	)
	for r in rows:
		if not r.get("supplier_name") and r.get("supplier"):
			r["supplier_name"] = (
				frappe.db.get_value("Supplier", r["supplier"], "supplier_name") or r["supplier"]
			)
	return rows


@frappe.whitelist()
def create_purchase_contract(payload):
	"""Tạo + GHI SỔ (submit) hợp đồng mua (Blanket Order Purchasing) từ payload FE.

	payload: company, supplier, from_date, to_date (ISO), items[{item_code, qty,
	rate}]. Trả {name, docstatus}. Guard role + company.
	"""
	payload = _parse_json(payload, _("Payload hợp đồng mua"))
	company = payload.get("company")
	require_accounting_read(company)

	supplier = payload.get("supplier")
	if not supplier or not frappe.db.exists("Supplier", supplier):
		frappe.throw(_("Nhà cung cấp {0} không tồn tại trong danh mục.").format(supplier or "?"))
	_require_dates(payload.get("from_date"), payload.get("to_date"))
	items = _clean_items(payload)

	doc = frappe.get_doc(
		{
			"doctype": "Blanket Order",
			"blanket_order_type": "Purchasing",
			"company": company,
			"supplier": supplier,
			"from_date": payload.get("from_date"),
			"to_date": payload.get("to_date"),
			"items": items,
		}
	)
	doc.insert(ignore_permissions=True)
	doc.submit()
	return {"name": doc.name, "docstatus": doc.docstatus}


@frappe.whitelist()
def make_po_from_contract(bo_name):
	"""Lập Đơn mua hàng (Purchase Order) NHÁP từ hợp đồng mua đã ghi sổ.

	Dùng mapper chuẩn ERPNext (make_order với doctype='Purchase Order'; mapper tự
	gọi set_missing_values). PO Item bắt buộc schedule_date → đặt = to_date hợp
	đồng cho các dòng chưa có. PO nháp (KHÔNG submit). Trả {name}.
	"""
	bo = _get_blanket_order(bo_name, "Purchasing")

	po = _make_order(bo_name, "Purchase Order")
	# PO Item bắt buộc schedule_date; đặt mặc định = to_date hợp đồng.
	if not po.get("schedule_date"):
		po.schedule_date = bo.to_date
	for it in po.items:
		if not it.get("schedule_date"):
			it.schedule_date = bo.to_date
	po.insert(ignore_permissions=True)  # NHÁP — hoàn thiện + ghi sổ ở màn Đơn mua hàng
	return {"name": po.name}
