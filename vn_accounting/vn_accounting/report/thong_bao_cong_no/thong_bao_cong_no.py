# -*- coding: utf-8 -*-
"""Thông báo công nợ / Giấy đề nghị thanh toán công nợ — mẫu in cho 1 KHÁCH HÀNG.

MỘT engine phủ 3 mẫu MISA (khác nhau ở tiêu đề/lời dẫn khi in — filter `mau`):
	mau = thong_bao    → Thông báo công nợ (mẫu 1)
	mau = thong_bao_2  → Thông báo công nợ (mẫu 2)
	mau = de_nghi      → Giấy đề nghị thanh toán công nợ

Filters: company + customer (bắt buộc) + to_date. Dữ liệu: các Sales Invoice
còn nợ của KH (docstatus = 1, outstanding_amount > 0, posting_date <= to_date):
	Số hóa đơn | Ngày | Hạn thanh toán | Giá trị hóa đơn | Đã thanh toán
	| Còn phải thanh toán | Số ngày quá hạn — kèm dòng TỔNG CỘNG.

`message` trả kèm (columns, data, message) chứa tiêu đề mẫu + tên KH + mốc ngày
để phần in/FE dựng đầu trang thông báo.

GHI CHÚ: "Đã thanh toán" = base_grand_total - outstanding_amount (số hiện tại);
"Giá trị hóa đơn" quy về đồng tiền sổ sách (base currency).
"""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, formatdate, getdate, nowdate

MAU_TITLES = {
	"thong_bao": "THÔNG BÁO CÔNG NỢ",
	"thong_bao_2": "THÔNG BÁO CÔNG NỢ (MẪU 2)",
	"de_nghi": "GIẤY ĐỀ NGHỊ THANH TOÁN CÔNG NỢ",
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	columns = get_columns()
	data = get_data(filters)
	return columns, data, get_message(filters, data)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("customer"):
		frappe.throw(_("Vui lòng chọn Khách hàng"))
	if not filters.get("mau"):
		filters.mau = "thong_bao"
	if filters.mau not in MAU_TITLES:
		frappe.throw(_("Mẫu không hợp lệ: {0}").format(frappe.bold(filters.mau)))


def get_columns():
	return [
		{"fieldname": "invoice", "label": _("Số hóa đơn"), "fieldtype": "Link", "options": "Sales Invoice", "width": 170},
		{"fieldname": "posting_date", "label": _("Ngày hóa đơn"), "fieldtype": "Date", "width": 110},
		{"fieldname": "due_date", "label": _("Hạn thanh toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "so_ngay_qua_han", "label": _("Số ngày quá hạn"), "fieldtype": "Int", "width": 110},
		{"fieldname": "gia_tri", "label": _("Giá trị hóa đơn"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "da_thanh_toan", "label": _("Đã thanh toán"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "con_no", "label": _("Còn phải thanh toán"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	to_date = getdate(filters.get("to_date") or nowdate())

	invoices = frappe.get_all(
		"Sales Invoice",
		filters={
			"company": filters.company,
			"customer": filters.customer,
			"docstatus": 1,
			"outstanding_amount": [">", 0],
			"posting_date": ["<=", to_date],
		},
		fields=["name", "posting_date", "due_date", "base_grand_total", "outstanding_amount"],
		order_by="posting_date asc, name asc",
	)

	data = []
	tot_gia_tri = tot_da_tt = tot_con_no = 0.0
	for inv in invoices:
		gia_tri = flt(inv.base_grand_total)
		con_no = flt(inv.outstanding_amount)
		da_tt = gia_tri - con_no
		due_date = getdate(inv.due_date) if inv.due_date else None
		overdue_days = max(date_diff(to_date, due_date), 0) if due_date else 0
		data.append(
			{
				"invoice": inv.name,
				"posting_date": inv.posting_date,
				"due_date": inv.due_date,
				"so_ngay_qua_han": overdue_days,
				"gia_tri": gia_tri,
				"da_thanh_toan": da_tt,
				"con_no": con_no,
				"currency": currency,
			}
		)
		tot_gia_tri += gia_tri
		tot_da_tt += da_tt
		tot_con_no += con_no

	if data:
		data.append(
			{
				"invoice": _("TỔNG CỘNG"),
				"gia_tri": tot_gia_tri,
				"da_thanh_toan": tot_da_tt,
				"con_no": tot_con_no,
				"currency": currency,
				"bold": 1,
			}
		)
	return data


def get_message(filters, data):
	customer_name = (
		frappe.db.get_value("Customer", filters.customer, "customer_name") or filters.customer
	)
	to_date = filters.get("to_date") or nowdate()
	total = 0.0
	if data and data[-1].get("bold"):
		total = flt(data[-1].get("con_no"))
	title = MAU_TITLES.get(filters.mau, MAU_TITLES["thong_bao"])
	if filters.mau == "de_nghi":
		body = _("Kính đề nghị Quý khách hàng {0} thanh toán số công nợ đến ngày {1}: <b>{2}</b>")
	else:
		body = _("Thông báo công nợ của khách hàng {0} tính đến ngày {1}: <b>{2}</b>")
	return "<b>{title}</b><br>{body}".format(
		title=title,
		body=body.format(
			frappe.bold(customer_name),
			formatdate(to_date),
			frappe.utils.fmt_money(total, currency=frappe.get_cached_value("Company", filters.company, "default_currency")),
		),
	)
