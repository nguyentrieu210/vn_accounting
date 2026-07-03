# -*- coding: utf-8 -*-
"""Sổ chi tiết bán hàng — Script Report chi tiết bán hàng theo mặt hàng.

Nguồn: Sales Invoice (docstatus = 1) trong khoảng from_date..to_date theo Company
(+ Customer tùy chọn). Với mỗi hóa đơn lấy các dòng Sales Invoice Item, mỗi dòng item
tương ứng một dòng report. Cột: Ngày | Số hóa đơn | Khách hàng | Mã hàng | Tên hàng |
Số lượng | Đơn giá | Thành tiền. Kết thúc bằng dòng tổng cộng Số lượng + Thành tiền.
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
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 105},
		{
			"fieldname": "name",
			"label": _("Số hóa đơn"),
			"fieldtype": "Link",
			"options": "Sales Invoice",
			"width": 160,
		},
		{
			"fieldname": "customer",
			"label": _("Khách hàng"),
			"fieldtype": "Link",
			"options": "Customer",
			"width": 180,
		},
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Data", "width": 130},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "qty", "label": _("Số lượng"), "fieldtype": "Float", "width": 100},
		{"fieldname": "rate", "label": _("Đơn giá"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "amount", "label": _("Thành tiền"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "hidden": 1},
	]


def get_invoices(filters):
	inv_filters = {
		"company": filters.company,
		"docstatus": 1,
	}
	if filters.get("from_date") and filters.get("to_date"):
		inv_filters["posting_date"] = ["between", [filters.from_date, filters.to_date]]
	elif filters.get("from_date"):
		inv_filters["posting_date"] = [">=", filters.from_date]
	elif filters.get("to_date"):
		inv_filters["posting_date"] = ["<=", filters.to_date]
	if filters.get("customer"):
		inv_filters["customer"] = filters.customer

	return frappe.get_all(
		"Sales Invoice",
		filters=inv_filters,
		fields=["name", "customer", "customer_name", "posting_date"],
		order_by="posting_date asc, name asc",
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	invoices = get_invoices(filters)

	data = []
	total_qty = 0.0
	total_amount = 0.0

	for inv in invoices:
		items = frappe.get_all(
			"Sales Invoice Item",
			filters={"parent": inv.name},
			fields=["item_code", "item_name", "qty", "rate", "amount"],
			order_by="idx asc",
		)
		for item in items:
			qty = flt(item.qty)
			amount = flt(item.amount)
			total_qty += qty
			total_amount += amount
			data.append(
				{
					"posting_date": inv.posting_date,
					"name": inv.name,
					"customer": inv.customer,
					"item_code": item.item_code,
					"item_name": item.item_name,
					"qty": qty,
					"rate": flt(item.rate),
					"amount": amount,
					"currency": currency,
				}
			)

	data.append(
		{
			"item_name": _("Cộng"),
			"qty": total_qty,
			"amount": total_amount,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
