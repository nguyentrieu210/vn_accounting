# -*- coding: utf-8 -*-
"""Tổng hợp xuất kho bán hàng — MISA_Report_Catalog.md mục 6 (Theo KH-mặt hàng):
"TH xuất kho bán hàng".

Nguồn: `tabStock Ledger Entry` (is_cancelled = 0) với voucher_type thuộc
('Sales Invoice', 'Delivery Note') — 2 chứng từ duy nhất ghi xuất kho DO BÁN HÀNG:
	- Delivery Note (Phiếu xuất kho bán hàng) — luồng SO → DN → SI;
	- Sales Invoice update_stock = 1 — hóa đơn kiêm phiếu xuất.
Kho chỉ chuyển động MỘT lần trên một trong hai chứng từ (SI lập từ DN không sinh
SLE) nên cộng cả 2 voucher_type KHÔNG đếm trùng.

Số liệu group theo mặt hàng (item):
	SL xuất  = sum(-actual_qty)               — SLE xuất có actual_qty ÂM
	Giá vốn  = sum(-stock_value_difference)   — giá trị tồn giảm = giá vốn xuất
	Đơn giá vốn BQ = Giá vốn / SL xuất (tính ở Python, né chia 0)
Hàng bán TRẢ LẠI qua SI is_return update_stock / DN is_return tạo SLE DƯƠNG cùng
voucher_type → tự làm GIẢM SL xuất + giá vốn (đúng bản chất "xuất kho thuần").

v16 chặn aggregate trong fields của frappe.get_all → dùng frappe.db.sql tham số
hóa; KHÔNG nội suy input người dùng vào SQL (voucher_type là hằng trong query).
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "item_code", "label": _("Mặt hàng"), "fieldtype": "Link", "options": "Item", "width": 160},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 220},
		{"fieldname": "stock_uom", "label": _("ĐVT"), "fieldtype": "Link", "options": "UOM", "width": 80},
		{"fieldname": "qty_out", "label": _("SL xuất"), "fieldtype": "Float", "width": 110},
		{"fieldname": "don_gia_von", "label": _("Đơn giá vốn BQ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "gia_von", "label": _("Giá vốn"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and sle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("warehouse"):
		conditions += " and sle.warehouse = %(warehouse)s"
		params["warehouse"] = filters.warehouse

	return frappe.db.sql(
		"""
		select sle.item_code,
			max(it.item_name) as item_name,
			max(sle.stock_uom) as stock_uom,
			sum(-sle.actual_qty) as qty_out,
			sum(-ifnull(sle.stock_value_difference, 0)) as gia_von
		from `tabStock Ledger Entry` sle
		left join `tabItem` it on it.name = sle.item_code
		where sle.is_cancelled = 0
			and sle.company = %(company)s
			and sle.voucher_type in ('Sales Invoice', 'Delivery Note')
			and sle.posting_date <= %(to_date)s
			{conditions}
		group by sle.item_code
		order by sle.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	rows = get_rows(filters)

	data = []
	tot_qty = tot_cost = 0.0
	for r in rows:
		qty = flt(r.qty_out)
		cost = flt(r.gia_von)
		data.append(
			{
				"item_code": r.item_code,
				"item_name": r.item_name,
				"stock_uom": r.stock_uom,
				"qty_out": qty,
				"don_gia_von": (cost / qty) if qty else 0.0,
				"gia_von": cost,
				"currency": currency,
			}
		)
		tot_qty += qty
		tot_cost += cost

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"qty_out": tot_qty,
				"gia_von": tot_cost,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
