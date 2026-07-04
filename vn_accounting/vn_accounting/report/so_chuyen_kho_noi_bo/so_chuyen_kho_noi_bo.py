# -*- coding: utf-8 -*-
"""Sổ chuyển kho nội bộ — MISA mục 7 "Sổ chuyển kho nội bộ".

Chi tiết từng dòng hàng của Stock Entry purpose = 'Material Transfer'
(tùy chọn gồm cả 'Material Transfer for Manufacture' — chuyển vào kho SX dở dang):
Ngày | Số phiếu | Mã hàng | Tên hàng | ĐVT | SL | Kho xuất | Kho nhận | Giá trị.
SL = transfer_qty (quy về stock_uom để cộng tổng nhất quán); Giá trị = basic_amount.
Lọc company + from_date/to_date + tùy chọn kho (xuất HOẶC nhận) + item.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "voucher_no", "label": _("Số phiếu"), "fieldtype": "Link", "options": "Stock Entry", "width": 160},
		{"fieldname": "purpose", "label": _("Loại chuyển"), "fieldtype": "Data", "width": 130},
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 130},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "stock_uom", "label": _("ĐVT"), "fieldtype": "Data", "width": 70},
		{"fieldname": "qty", "label": _("Số lượng"), "fieldtype": "Float", "width": 100},
		{"fieldname": "s_warehouse", "label": _("Kho xuất"), "fieldtype": "Link", "options": "Warehouse", "width": 160},
		{"fieldname": "t_warehouse", "label": _("Kho nhận"), "fieldtype": "Link", "options": "Warehouse", "width": 160},
		{"fieldname": "amount", "label": _("Giá trị"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	purposes = ["Material Transfer"]
	if filters.get("include_wip_transfer"):
		purposes.append("Material Transfer for Manufacture")

	params = {"company": filters.company, "purposes": tuple(purposes)}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and se.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and se.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("warehouse"):
		conditions += " and (sed.s_warehouse = %(warehouse)s or sed.t_warehouse = %(warehouse)s)"
		params["warehouse"] = filters.warehouse
	if filters.get("item_code"):
		conditions += " and sed.item_code = %(item_code)s"
		params["item_code"] = filters.item_code

	rows = frappe.db.sql(
		"""
		select se.posting_date, se.name as voucher_no, se.purpose,
			sed.item_code, sed.item_name, sed.stock_uom,
			sed.transfer_qty as qty,
			sed.s_warehouse, sed.t_warehouse,
			ifnull(sed.basic_amount, 0) as amount
		from `tabStock Entry Detail` sed
		inner join `tabStock Entry` se on se.name = sed.parent
		where se.docstatus = 1
			and se.company = %(company)s
			and se.purpose in %(purposes)s
			{conditions}
		order by se.posting_date, se.name, sed.idx
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	tot_qty = 0.0
	tot_amount = 0.0
	for r in rows:
		r["currency"] = currency
		data.append(r)
		tot_qty += flt(r.qty)
		tot_amount += flt(r.amount)

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"qty": tot_qty,
				"amount": tot_amount,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
