# -*- coding: utf-8 -*-
"""Thông báo công nợ với nhà cung cấp — bảng kê hóa đơn còn nợ của 1 NCC.

MISA_Report_Catalog.md mục 5 — "Thông báo công nợ với NCC": chốt đến ngày
to_date, liệt kê từng hóa đơn mua chưa trả hết (docstatus = 1,
outstanding_amount > 0, posting_date <= to_date) của MỘT nhà cung cấp:
Số hóa đơn | Ngày | Số HĐ NCC (bill_no) | Hạn thanh toán | Số ngày quá hạn
| Tổng tiền | Đã trả | Còn nợ. Dòng TỔNG CỘNG = tổng số tiền đề nghị đối chiếu/
thanh toán. GHI CHÚ đơn tệ: outstanding_amount coi như VND (app vận hành đơn tệ).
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
	if not filters.get("supplier"):
		frappe.throw(_("Vui lòng chọn Nhà cung cấp"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()


def get_columns():
	return [
		{"fieldname": "invoice", "label": _("Hóa đơn mua"), "fieldtype": "Link", "options": "Purchase Invoice", "width": 180},
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
		{"fieldname": "bill_no", "label": _("Số HĐ NCC"), "fieldtype": "Data", "width": 120},
		{"fieldname": "due_date", "label": _("Hạn thanh toán"), "fieldtype": "Date", "width": 105},
		{"fieldname": "overdue_days", "label": _("Số ngày quá hạn"), "fieldtype": "Int", "width": 105},
		{"fieldname": "tong_tien", "label": _("Tổng tiền"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "da_tra", "label": _("Đã trả"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "con_no", "label": _("Còn nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	to_date = getdate(filters.to_date)

	invoices = frappe.get_all(
		"Purchase Invoice",
		filters={
			"company": filters.company,
			"supplier": filters.supplier,
			"docstatus": 1,
			"outstanding_amount": [">", 0],
			"posting_date": ["<=", filters.to_date],
		},
		fields=[
			"name",
			"posting_date",
			"bill_no",
			"due_date",
			"base_grand_total",
			"outstanding_amount",
		],
		order_by="posting_date asc, name asc",
	)

	data = []
	t_tong = t_tra = t_no = 0.0
	for inv in invoices:
		con_no = flt(inv.outstanding_amount)
		tong = flt(inv.base_grand_total)
		ref_date = inv.due_date or inv.posting_date
		days = date_diff(to_date, getdate(ref_date)) if ref_date else 0
		data.append(
			{
				"invoice": inv.name,
				"posting_date": inv.posting_date,
				"bill_no": inv.bill_no,
				"due_date": inv.due_date,
				"overdue_days": max(days, 0),
				"tong_tien": tong,
				"da_tra": tong - con_no,
				"con_no": con_no,
				"currency": currency,
			}
		)
		t_tong += tong
		t_tra += tong - con_no
		t_no += con_no

	if data:
		data.append(
			{
				"invoice": _("TỔNG CỘNG"),
				"tong_tien": t_tong,
				"da_tra": t_tra,
				"con_no": t_no,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
