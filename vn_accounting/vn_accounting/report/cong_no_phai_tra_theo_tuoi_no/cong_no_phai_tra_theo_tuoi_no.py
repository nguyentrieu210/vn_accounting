# -*- coding: utf-8 -*-
"""Công nợ phải trả theo tuổi nợ (aging) — Script Report trên Purchase Invoice.

Đối xứng với báo cáo công nợ phải thu nhưng cho NHÀ CUNG CẤP.
Nguồn: Purchase Invoice (docstatus = 1, outstanding_amount > 0, posting_date <= to_date).
Phân bổ dư nợ (outstanding_amount) vào các nhóm tuổi nợ dựa trên số ngày quá hạn
(tính từ due_date, hoặc posting_date nếu thiếu due_date) so với to_date:
    - current  : còn trong hạn (chưa quá hạn)
    - b1_30    : quá hạn 1-30 ngày
    - b31_60   : quá hạn 31-60 ngày
    - b61_90   : quá hạn 61-90 ngày
    - b90      : quá hạn trên 90 ngày
Có dòng tổng cộng, sắp theo supplier.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, date_diff, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))


def get_columns():
	return [
		{
			"fieldname": "supplier",
			"label": _("Nhà cung cấp"),
			"fieldtype": "Link",
			"options": "Supplier",
			"width": 160,
		},
		{"fieldname": "supplier_name", "label": _("Tên"), "fieldtype": "Data", "width": 200},
		{
			"fieldname": "total",
			"label": _("Tổng dư nợ"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 130,
		},
		{
			"fieldname": "current",
			"label": _("Trong hạn"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 120,
		},
		{
			"fieldname": "b1_30",
			"label": _("1-30 ngày"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 120,
		},
		{
			"fieldname": "b31_60",
			"label": _("31-60 ngày"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 120,
		},
		{
			"fieldname": "b61_90",
			"label": _("61-90 ngày"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 120,
		},
		{
			"fieldname": "b90",
			"label": _("Trên 90 ngày"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 120,
		},
		{
			"fieldname": "currency",
			"label": _("Tiền tệ"),
			"fieldtype": "Data",
			"hidden": 1,
		},
	]


def get_invoices(filters):
	to_date = filters.get("to_date") or nowdate()
	inv_filters = {
		"company": filters.company,
		"docstatus": 1,
		"outstanding_amount": [">", 0],
		"posting_date": ["<=", to_date],
	}
	if filters.get("supplier"):
		inv_filters["supplier"] = filters.supplier
	return frappe.get_all(
		"Purchase Invoice",
		filters=inv_filters,
		fields=[
			"name",
			"supplier",
			"supplier_name",
			"due_date",
			"posting_date",
			"outstanding_amount",
		],
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	to_date = getdate(filters.get("to_date") or nowdate())
	invoices = get_invoices(filters)

	suppliers = {}
	for inv in invoices:
		amount = flt(inv.outstanding_amount)
		ref_date = inv.due_date or inv.posting_date
		days = date_diff(to_date, getdate(ref_date)) if ref_date else 0

		row = suppliers.get(inv.supplier)
		if not row:
			row = {
				"supplier": inv.supplier,
				"supplier_name": inv.supplier_name,
				"total": 0.0,
				"current": 0.0,
				"b1_30": 0.0,
				"b31_60": 0.0,
				"b61_90": 0.0,
				"b90": 0.0,
				"currency": currency,
			}
			suppliers[inv.supplier] = row

		row["total"] += amount
		if days <= 0:
			row["current"] += amount
		elif days <= 30:
			row["b1_30"] += amount
		elif days <= 60:
			row["b31_60"] += amount
		elif days <= 90:
			row["b61_90"] += amount
		else:
			row["b90"] += amount

	data = [suppliers[s] for s in sorted(suppliers.keys())]

	if data:
		total_row = {
			"supplier_name": _("Tổng cộng"),
			"total": sum(flt(r["total"]) for r in data),
			"current": sum(flt(r["current"]) for r in data),
			"b1_30": sum(flt(r["b1_30"]) for r in data),
			"b31_60": sum(flt(r["b31_60"]) for r in data),
			"b61_90": sum(flt(r["b61_90"]) for r in data),
			"b90": sum(flt(r["b90"]) for r in data),
			"currency": currency,
			"bold": 1,
		}
		data.append(total_row)

	return data
