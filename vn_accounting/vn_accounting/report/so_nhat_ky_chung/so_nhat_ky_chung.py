# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Sổ nhật ký chung (hình thức Nhật ký chung, Thông tư 200): liệt kê tuần tự
toàn bộ GL Entry theo thời gian, mỗi chứng từ đủ các dòng Nợ/Có, cuối kỳ có
dòng Tổng cộng (Tổng Nợ = Tổng Có)."""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))

	columns = get_columns()
	data = get_data(filters)
	return columns, data


def get_columns():
	return [
		{
			"fieldname": "posting_date",
			"label": _("Ngày hạch toán"),
			"fieldtype": "Date",
			"width": 110,
		},
		{
			"fieldname": "voucher_type",
			"label": _("Loại chứng từ"),
			"fieldtype": "Data",
			"width": 140,
		},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 180,
		},
		{
			"fieldname": "remarks",
			"label": _("Diễn giải"),
			"fieldtype": "Data",
			"width": 280,
		},
		{
			"fieldname": "account",
			"label": _("Tài khoản"),
			"fieldtype": "Data",
			"width": 220,
		},
		{
			"fieldname": "debit",
			"label": _("Số tiền Nợ"),
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"fieldname": "credit",
			"label": _("Số tiền Có"),
			"fieldtype": "Currency",
			"width": 140,
		},
	]


def get_data(filters):
	conditions = ["gle.company = %(company)s", "gle.is_cancelled = 0"]
	params = {"company": filters.company}
	if filters.get("from_date"):
		conditions.append("gle.posting_date >= %(from_date)s")
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions.append("gle.posting_date <= %(to_date)s")
		params["to_date"] = filters.to_date

	rows = frappe.db.sql(
		"""
		SELECT
			gle.posting_date,
			gle.voucher_type,
			gle.voucher_no,
			gle.remarks,
			acc.account_number,
			acc.account_name,
			gle.debit,
			gle.credit
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE {conditions}
		ORDER BY gle.posting_date, gle.voucher_no, gle.creation
		""".format(conditions=" AND ".join(conditions)),
		params,
		as_dict=True,
	)

	data = []
	total_debit = total_credit = 0.0
	for row in rows:
		account_label = row.account_name or ""
		if row.account_number:
			account_label = "{0} - {1}".format(row.account_number, row.account_name or "")
		data.append(
			{
				"posting_date": row.posting_date,
				"voucher_type": row.voucher_type,
				"voucher_no": row.voucher_no,
				"remarks": row.remarks,
				"account": account_label,
				"debit": flt(row.debit),
				"credit": flt(row.credit),
			}
		)
		total_debit += flt(row.debit)
		total_credit += flt(row.credit)

	if data:
		data.append(
			{
				"posting_date": None,
				"voucher_type": "",
				"voucher_no": "",
				"remarks": _("Tổng cộng"),
				"account": "",
				"debit": total_debit,
				"credit": total_credit,
				"bold": 1,
			}
		)
	return data
