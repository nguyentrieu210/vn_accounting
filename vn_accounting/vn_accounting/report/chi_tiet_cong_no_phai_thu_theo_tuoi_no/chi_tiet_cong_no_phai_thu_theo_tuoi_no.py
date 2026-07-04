# -*- coding: utf-8 -*-
"""Chi tiết công nợ phải thu theo tuổi nợ — MỖI HÓA ĐƠN 1 DÒNG.

Bản chi tiết của "Công nợ phải thu theo tuổi nợ" (aging tổng hợp theo KH):
liệt kê từng Sales Invoice còn nợ (docstatus = 1, outstanding_amount > 0,
posting_date <= to_date) kèm:
	Khách hàng | Số hóa đơn | Ngày hóa đơn | Hạn thanh toán | Còn nợ
	| Số ngày quá hạn = (to_date - due_date, 0 nếu chưa tới hạn)
	| bucket: Trong hạn / Quá hạn 1-30 / 31-60 / 61-90 / Trên 90 ngày.

GHI CHÚ: outstanding_amount là số dư nợ HIỆN TẠI của hóa đơn (ERPNext không
lưu lịch sử outstanding theo ngày) — chọn to_date quá khứ chỉ thu hẹp danh sách
hóa đơn theo posting_date, số còn nợ vẫn là số hiện tại.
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
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 150},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "invoice", "label": _("Số hóa đơn"), "fieldtype": "Link", "options": "Sales Invoice", "width": 160},
		{"fieldname": "posting_date", "label": _("Ngày hóa đơn"), "fieldtype": "Date", "width": 110},
		{"fieldname": "due_date", "label": _("Hạn thanh toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "so_ngay_qua_han", "label": _("Số ngày quá hạn"), "fieldtype": "Int", "width": 110},
		{"fieldname": "outstanding", "label": _("Còn nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "current", "label": _("Trong hạn"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b1_30", "label": _("Quá hạn 1-30"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b31_60", "label": _("31-60"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b61_90", "label": _("61-90"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b90", "label": _("Trên 90"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	to_date = getdate(filters.get("to_date") or nowdate())

	inv_filters = {
		"company": filters.company,
		"docstatus": 1,
		"outstanding_amount": [">", 0],
		"posting_date": ["<=", to_date],
	}
	if filters.get("customer"):
		inv_filters["customer"] = filters.customer
	invoices = frappe.get_all(
		"Sales Invoice",
		filters=inv_filters,
		fields=["name", "customer", "customer_name", "posting_date", "due_date", "outstanding_amount"],
		order_by="customer asc, posting_date asc, name asc",
	)

	data = []
	tot = {"outstanding": 0.0, "current": 0.0, "b1_30": 0.0, "b31_60": 0.0, "b61_90": 0.0, "b90": 0.0}
	for inv in invoices:
		amount = flt(inv.outstanding_amount)
		due_date = getdate(inv.due_date) if inv.due_date else None
		overdue_days = date_diff(to_date, due_date) if due_date else 0
		if overdue_days < 0:
			overdue_days = 0

		row = {
			"customer": inv.customer,
			"customer_name": inv.customer_name,
			"invoice": inv.name,
			"posting_date": inv.posting_date,
			"due_date": inv.due_date,
			"so_ngay_qua_han": overdue_days,
			"outstanding": amount,
			"current": 0.0,
			"b1_30": 0.0,
			"b31_60": 0.0,
			"b61_90": 0.0,
			"b90": 0.0,
			"currency": currency,
		}
		if overdue_days <= 0:
			row["current"] = amount
		elif overdue_days <= 30:
			row["b1_30"] = amount
		elif overdue_days <= 60:
			row["b31_60"] = amount
		elif overdue_days <= 90:
			row["b61_90"] = amount
		else:
			row["b90"] = amount

		data.append(row)
		for k in tot:
			tot[k] += row[k]

	if data:
		data.append(dict(tot, customer_name=_("TỔNG CỘNG"), currency=currency, bold=1))
	return data
