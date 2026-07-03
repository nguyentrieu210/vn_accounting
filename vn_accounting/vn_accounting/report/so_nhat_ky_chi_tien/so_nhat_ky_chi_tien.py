# -*- coding: utf-8 -*-
"""Sổ nhật ký chi tiền (S03a2-DN, Thông tư 200) — Script Report trên GL Entry.

Đối xứng với S03a1 (Sổ nhật ký thu tiền) nhưng cho phần CHI: các bút toán GL Entry
ghi Có (credit > 0) trên tài khoản tiền mặt 111 (account_number LIKE '111%').
Mỗi dòng là một khoản chi tiền, kèm tài khoản đối ứng và đối tượng.
Nguồn: GL Entry (is_cancelled = 0) join Account, filter company (bắt buộc) + from_date/to_date.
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
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 130, "hidden": 1},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 260},
		{"fieldname": "credit", "label": _("Số tiền chi"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "against", "label": _("TK đối ứng"), "fieldtype": "Data", "width": 130},
		{"fieldname": "party", "label": _("Đối tượng"), "fieldtype": "Data", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "width": 70, "hidden": 1},
	]


def get_entries(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gl.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	return frappe.db.sql(
		"""
		select gl.posting_date, gl.voucher_type, gl.voucher_no, gl.remarks,
			ifnull(gl.credit, 0) as credit, gl.against, gl.party
		from `tabGL Entry` gl
		inner join `tabAccount` acc on acc.name = gl.account
		where gl.company = %(company)s
			and acc.account_number like '111%%'
			and gl.credit > 0
			and gl.is_cancelled = 0
			and gl.posting_date <= %(to_date)s
			{conditions}
		order by gl.posting_date asc, gl.voucher_no asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	entries = get_entries(filters)

	data = []
	total_credit = 0.0
	for gl in entries:
		credit = flt(gl.credit)
		total_credit += credit
		data.append(
			{
				"posting_date": gl.posting_date,
				"voucher_type": gl.voucher_type,
				"voucher_no": gl.voucher_no,
				"remarks": gl.remarks,
				"credit": credit,
				"against": gl.against,
				"party": gl.party,
				"currency": currency,
			}
		)

	data.append(
		{
			"remarks": _("Cộng"),
			"credit": total_credit,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
