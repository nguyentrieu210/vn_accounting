# -*- coding: utf-8 -*-
"""Chi tiết công nợ phải trả theo tuổi nợ — MỖI HÓA ĐƠN MUA 1 DÒNG + bucket.

Bản CHI TIẾT của "Cong No Phai Tra Theo Tuoi No" (bản đó gộp theo NCC): liệt kê
từng Purchase Invoice còn dư nợ (docstatus = 1, outstanding_amount > 0,
posting_date <= to_date), phân bổ dư nợ vào nhóm tuổi nợ theo số ngày quá hạn
(due_date, fallback posting_date) so với to_date:
	current | 1-30 | 31-60 | 61-90 | >90 ngày.

Cột thêm: Tổng tiền (base_grand_total), Đã trả = Tổng tiền − Còn nợ, Còn nợ
(outstanding_amount), Số ngày quá hạn. GHI CHÚ: outstanding_amount của ERPNext
tính theo đồng tiền tài khoản phải trả — app vận hành đơn tệ VND nên trùng base.
Dòng TỔNG CỘNG cuối bảng. Sắp theo supplier + posting_date.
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
	if not filters.get("to_date"):
		filters.to_date = nowdate()


def get_columns():
	return [
		{"fieldname": "supplier", "label": _("Nhà cung cấp"), "fieldtype": "Link", "options": "Supplier", "width": 150},
		{"fieldname": "supplier_name", "label": _("Tên nhà cung cấp"), "fieldtype": "Data", "width": 190},
		{"fieldname": "invoice", "label": _("Hóa đơn mua"), "fieldtype": "Link", "options": "Purchase Invoice", "width": 170},
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
		{"fieldname": "due_date", "label": _("Hạn thanh toán"), "fieldtype": "Date", "width": 105},
		{"fieldname": "overdue_days", "label": _("Số ngày quá hạn"), "fieldtype": "Int", "width": 100},
		{"fieldname": "tong_tien", "label": _("Tổng tiền"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "da_tra", "label": _("Đã trả"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "con_no", "label": _("Còn nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "current", "label": _("Trong hạn"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b1_30", "label": _("1-30 ngày"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b31_60", "label": _("31-60 ngày"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b61_90", "label": _("61-90 ngày"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "b90", "label": _("Trên 90 ngày"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_invoices(filters):
	inv_filters = {
		"company": filters.company,
		"docstatus": 1,
		"outstanding_amount": [">", 0],
		"posting_date": ["<=", filters.to_date],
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
			"posting_date",
			"due_date",
			"base_grand_total",
			"outstanding_amount",
		],
		order_by="supplier asc, posting_date asc, name asc",
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	to_date = getdate(filters.to_date)

	data = []
	tot = {k: 0.0 for k in ("tong_tien", "da_tra", "con_no", "current", "b1_30", "b31_60", "b61_90", "b90")}
	for inv in get_invoices(filters):
		con_no = flt(inv.outstanding_amount)
		tong = flt(inv.base_grand_total)
		ref_date = inv.due_date or inv.posting_date
		days = date_diff(to_date, getdate(ref_date)) if ref_date else 0
		if days <= 0:
			bucket = "current"
		elif days <= 30:
			bucket = "b1_30"
		elif days <= 60:
			bucket = "b31_60"
		elif days <= 90:
			bucket = "b61_90"
		else:
			bucket = "b90"

		row = {
			"supplier": inv.supplier,
			"supplier_name": inv.supplier_name,
			"invoice": inv.name,
			"posting_date": inv.posting_date,
			"due_date": inv.due_date,
			"overdue_days": max(days, 0),
			"tong_tien": tong,
			"da_tra": tong - con_no,
			"con_no": con_no,
			"current": 0.0,
			"b1_30": 0.0,
			"b31_60": 0.0,
			"b61_90": 0.0,
			"b90": 0.0,
			"currency": currency,
		}
		row[bucket] = con_no
		data.append(row)
		for k in tot:
			tot[k] += flt(row[k])

	if data:
		total_row = dict(tot, supplier_name=_("TỔNG CỘNG"), currency=currency, bold=1)
		data.append(total_row)
	return data
