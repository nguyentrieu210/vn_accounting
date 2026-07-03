# -*- coding: utf-8 -*-
"""Công nợ phải thu theo tuổi nợ (aging) — Script Report trên Sales Invoice.

Gộp các hóa đơn bán hàng còn nợ (outstanding_amount > 0) theo từng khách hàng,
phân bổ số dư nợ vào các nhóm tuổi nợ theo số ngày quá hạn = (to_date - due_date):
Trong hạn (due_date >= to_date) | 1-30 | 31-60 | 61-90 | trên 90 ngày.

Nguồn: Sales Invoice (docstatus = 1, outstanding_amount > 0, posting_date <= to_date).
"""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))


def get_columns():
	return [
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 180},
		{"fieldname": "customer_name", "label": _("Tên"), "fieldtype": "Data", "width": 200},
		{"fieldname": "total", "label": _("Tổng nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "current", "label": _("Trong hạn"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "b1_30", "label": _("Quá hạn 1-30"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "b31_60", "label": _("31-60"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "b61_90", "label": _("61-90"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "b90", "label": _("Trên 90"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "hidden": 1},
	]


def get_invoices(filters, to_date):
	inv_filters = {
		"company": filters.company,
		"docstatus": 1,
		"outstanding_amount": [">", 0],
		"posting_date": ["<=", to_date],
	}
	if filters.get("customer"):
		inv_filters["customer"] = filters.customer
	return frappe.get_all(
		"Sales Invoice",
		filters=inv_filters,
		fields=["name", "customer", "customer_name", "due_date", "posting_date", "outstanding_amount"],
	)


def _new_row(customer, customer_name, currency):
	return {
		"customer": customer,
		"customer_name": customer_name,
		"total": 0.0,
		"current": 0.0,
		"b1_30": 0.0,
		"b31_60": 0.0,
		"b61_90": 0.0,
		"b90": 0.0,
		"currency": currency,
	}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	to_date = getdate(filters.get("to_date") or nowdate())
	invoices = get_invoices(filters, to_date)

	rows = {}
	for inv in invoices:
		row = rows.get(inv.customer)
		if row is None:
			row = _new_row(inv.customer, inv.customer_name, currency)
			rows[inv.customer] = row

		amount = flt(inv.outstanding_amount)
		row["total"] += amount

		due_date = getdate(inv.due_date) if inv.due_date else None
		if not due_date or due_date >= to_date:
			# Trong hạn (chưa tới hạn hoặc không có hạn thanh toán)
			row["current"] += amount
		else:
			overdue_days = date_diff(to_date, due_date)
			if overdue_days <= 30:
				row["b1_30"] += amount
			elif overdue_days <= 60:
				row["b31_60"] += amount
			elif overdue_days <= 90:
				row["b61_90"] += amount
			else:
				row["b90"] += amount

	data = [rows[c] for c in sorted(rows.keys())]

	if data:
		total_row = {
			"customer_name": _("Tổng cộng"),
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
