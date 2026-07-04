# -*- coding: utf-8 -*-
"""Tồn theo chứng từ nhập chưa chuyển kho — MISA mục 7 "tồn theo CT nhập chưa chuyển kho".

GHI CHÚ PHƯƠNG PHÁP: ERPNext KHÔNG có khái niệm "chứng từ nhập chờ chuyển kho"
gắn đích danh từng phiếu (transit chỉ là 1 warehouse thường). Report này ƯỚC TÍNH
THEO FIFO: với mỗi (item, kho), lấy các chứng từ NHẬP (SLE actual_qty > 0, mọi
voucher_type — Stock Entry/Purchase Receipt/...) xếp theo thời gian, trừ dần TỔNG
SL đã xuất (actual_qty < 0) đến hết to_date; phần còn lại của từng chứng từ là
"SL nhập chưa xuất/chuyển". Chỉ hiện chứng từ còn tồn > 0. Giá trị còn lại ước
theo tỉ lệ SL còn / SL nhập × giá trị nhập của chứng từ.
Lọc: company + to_date + tùy chọn warehouse + item_code.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()


def get_columns():
	return [
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 130},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "warehouse", "label": _("Kho"), "fieldtype": "Link", "options": "Warehouse", "width": 160},
		{"fieldname": "posting_date", "label": _("Ngày nhập"), "fieldtype": "Date", "width": 100},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 130},
		{"fieldname": "voucher_no", "label": _("Số chứng từ"), "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 160},
		{"fieldname": "in_qty", "label": _("SL nhập"), "fieldtype": "Float", "width": 100},
		{"fieldname": "remain_qty", "label": _("SL chưa chuyển"), "fieldtype": "Float", "width": 120},
		{"fieldname": "remain_val", "label": _("GT chưa chuyển (ước)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _conditions(filters, params):
	conditions = ""
	if filters.get("warehouse"):
		conditions += " and sle.warehouse = %(warehouse)s"
		params["warehouse"] = filters.warehouse
	if filters.get("item_code"):
		conditions += " and sle.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	return conditions


def get_receipts(filters):
	"""Chứng từ nhập theo (item, kho) — gộp theo voucher, xếp theo thời gian."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = _conditions(filters, params)
	return frappe.db.sql(
		"""
		select sle.item_code, sle.warehouse, sle.voucher_type, sle.voucher_no,
			min(sle.posting_date) as posting_date,
			min(sle.posting_datetime) as posting_datetime,
			sum(sle.actual_qty) as in_qty,
			sum(sle.stock_value_difference) as in_val
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.actual_qty > 0
			and sle.posting_date <= %(to_date)s
			{conditions}
		group by sle.item_code, sle.warehouse, sle.voucher_type, sle.voucher_no
		order by sle.item_code, sle.warehouse, min(sle.posting_datetime), sle.voucher_no
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_issued(filters):
	"""Tổng SL đã xuất theo (item, kho) đến hết to_date."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = _conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select sle.item_code, sle.warehouse, sum(-sle.actual_qty) as out_qty
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.actual_qty < 0
			and sle.posting_date <= %(to_date)s
			{conditions}
		group by sle.item_code, sle.warehouse
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {(r.item_code, r.warehouse): flt(r.out_qty) for r in rows}


def get_item_names(items):
	if not items:
		return {}
	rows = frappe.get_all("Item", filters={"name": ["in", list(items)]}, fields=["name", "item_name"])
	return {r["name"]: r.get("item_name") or r["name"] for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	receipts = get_receipts(filters)
	issued = get_issued(filters)
	names = get_item_names({r.item_code for r in receipts})

	# FIFO: trừ dần tổng xuất vào các chứng từ nhập cũ nhất trước
	remaining_out = dict(issued)
	data = []
	tot_remain_qty = 0.0
	tot_remain_val = 0.0
	for r in receipts:
		key = (r.item_code, r.warehouse)
		out_left = flt(remaining_out.get(key, 0.0))
		in_qty = flt(r.in_qty)
		consumed = min(in_qty, out_left)
		remaining_out[key] = out_left - consumed
		remain_qty = in_qty - consumed
		if remain_qty <= 1e-9:
			continue
		remain_val = flt(r.in_val) * remain_qty / in_qty if in_qty else 0.0
		data.append(
			{
				"item_code": r.item_code,
				"item_name": names.get(r.item_code, r.item_code),
				"warehouse": r.warehouse,
				"posting_date": r.posting_date,
				"voucher_type": r.voucher_type,
				"voucher_no": r.voucher_no,
				"in_qty": in_qty,
				"remain_qty": remain_qty,
				"remain_val": remain_val,
				"currency": currency,
			}
		)
		tot_remain_qty += remain_qty
		tot_remain_val += remain_val

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"remain_qty": tot_remain_qty,
				"remain_val": tot_remain_val,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
