# -*- coding: utf-8 -*-
"""Sổ chi tiết chuyển tiền nội bộ — Script Report trên Payment Entry.

Liệt kê các chứng từ chuyển tiền nội bộ giữa các tài khoản ngân hàng/tiền mặt của
doanh nghiệp (Payment Entry có payment_type = 'Internal Transfer', đã phát sinh ở
batch 14). MISA có sổ này để theo dõi việc điều chuyển tiền giữa các quỹ/tài khoản.

Cột: Ngày | Số chứng từ | Từ tài khoản | Đến tài khoản | Số tiền | Diễn giải | Số tham chiếu.
Sắp theo posting_date. Dòng tổng cộng cuối kỳ (bold).
Nguồn: Payment Entry (docstatus = 1, payment_type = 'Internal Transfer') filter company + kỳ.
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
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 105},
		{
			"fieldname": "name",
			"label": _("Số chứng từ"),
			"fieldtype": "Link",
			"options": "Payment Entry",
			"width": 170,
		},
		{"fieldname": "paid_from", "label": _("Từ tài khoản"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "paid_to", "label": _("Đến tài khoản"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "paid_amount", "label": _("Số tiền"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 260},
		{"fieldname": "reference_no", "label": _("Số tham chiếu"), "fieldtype": "Data", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_entries(filters):
	conditions = ""
	params = {"company": filters.company}
	if filters.get("from_date"):
		conditions += " and posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	return frappe.db.sql(
		"""
		select posting_date, name, paid_from, paid_to,
			ifnull(paid_amount, 0) as paid_amount, remarks, reference_no
		from `tabPayment Entry`
		where company = %(company)s
			and docstatus = 1
			and payment_type = 'Internal Transfer'
			{conditions}
		order by posting_date asc, name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	entries = get_entries(filters)

	data = []
	total_amount = 0.0
	for pe in entries:
		amount = flt(pe.paid_amount)
		total_amount += amount
		data.append(
			{
				"posting_date": pe.posting_date,
				"name": pe.name,
				"paid_from": pe.paid_from,
				"paid_to": pe.paid_to,
				"paid_amount": amount,
				"remarks": pe.remarks,
				"reference_no": pe.reference_no,
				"currency": currency,
			}
		)

	data.append(
		{
			"paid_from": _("Cộng"),
			"paid_amount": total_amount,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
