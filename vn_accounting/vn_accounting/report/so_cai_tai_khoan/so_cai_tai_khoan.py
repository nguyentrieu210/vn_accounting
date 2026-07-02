# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Sổ cái tài khoản (S03b-DN, hình thức Nhật ký chung): dòng số dư đầu kỳ,
từng phát sinh với TK đối ứng và số dư lũy kế, dòng cộng phát sinh + số dư
cuối kỳ. Tài khoản nhóm (is_group) được gộp cả các TK con theo lft/rgt.

Cột "Số dư" là dư thuần Nợ - Có: dương = dư Nợ, âm = dư Có."""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("account"):
		frappe.throw(_("Vui lòng chọn Tài khoản"))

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
			"width": 130,
		},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 170,
		},
		{
			"fieldname": "remarks",
			"label": _("Diễn giải"),
			"fieldtype": "Data",
			"width": 260,
		},
		{
			"fieldname": "against",
			"label": _("TK đối ứng"),
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"fieldname": "debit",
			"label": _("Phát sinh Nợ"),
			"fieldtype": "Currency",
			"width": 130,
		},
		{
			"fieldname": "credit",
			"label": _("Phát sinh Có"),
			"fieldtype": "Currency",
			"width": 130,
		},
		{
			"fieldname": "balance",
			"label": _("Số dư (Nợ +/Có -)"),
			"fieldtype": "Currency",
			"width": 140,
		},
	]


def get_data(filters):
	account = frappe.db.get_value(
		"Account",
		filters.account,
		["name", "company", "lft", "rgt", "account_number", "account_name"],
		as_dict=True,
	)
	if not account:
		frappe.throw(_("Tài khoản {0} không tồn tại").format(filters.account))
	if account.company != filters.company:
		frappe.throw(_("Tài khoản {0} không thuộc công ty {1}").format(filters.account, filters.company))

	# Gộp cả các tài khoản con theo lft/rgt (chọn TK tổng hợp xem được toàn nhánh)
	account_names = frappe.get_all(
		"Account",
		filters={"lft": [">=", account.lft], "rgt": ["<=", account.rgt], "company": filters.company},
		pluck="name",
	)

	params = {"company": filters.company, "accounts": tuple(account_names)}

	opening = 0.0
	if filters.get("from_date"):
		params["from_date"] = filters.from_date
		opening = flt(
			frappe.db.sql(
				"""
				SELECT SUM(gle.debit - gle.credit)
				FROM `tabGL Entry` gle
				WHERE gle.company = %(company)s
					AND gle.is_cancelled = 0
					AND gle.account IN %(accounts)s
					AND gle.posting_date < %(from_date)s
				""",
				params,
			)[0][0]
		)

	conditions = [
		"gle.company = %(company)s",
		"gle.is_cancelled = 0",
		"gle.account IN %(accounts)s",
	]
	if filters.get("from_date"):
		conditions.append("gle.posting_date >= %(from_date)s")
	if filters.get("to_date"):
		conditions.append("gle.posting_date <= %(to_date)s")
		params["to_date"] = filters.to_date

	entries = frappe.db.sql(
		"""
		SELECT
			gle.posting_date,
			gle.voucher_type,
			gle.voucher_no,
			gle.remarks,
			gle.against,
			gle.debit,
			gle.credit
		FROM `tabGL Entry` gle
		WHERE {conditions}
		ORDER BY gle.posting_date, gle.voucher_no, gle.creation
		""".format(conditions=" AND ".join(conditions)),
		params,
		as_dict=True,
	)

	account_label = "{0} - {1}".format(account.account_number or "", account.account_name or "").strip(" -")

	data = [
		{
			"posting_date": None,
			"voucher_type": "",
			"voucher_no": "",
			"remarks": _("Số dư đầu kỳ ({0})").format(account_label),
			"against": "",
			"debit": None,
			"credit": None,
			"balance": opening,
			"bold": 1,
		}
	]

	running = opening
	total_debit = total_credit = 0.0
	for entry in entries:
		running += flt(entry.debit) - flt(entry.credit)
		total_debit += flt(entry.debit)
		total_credit += flt(entry.credit)
		data.append(
			{
				"posting_date": entry.posting_date,
				"voucher_type": entry.voucher_type,
				"voucher_no": entry.voucher_no,
				"remarks": entry.remarks,
				"against": entry.against,
				"debit": flt(entry.debit),
				"credit": flt(entry.credit),
				"balance": running,
			}
		)

	data.append(
		{
			"posting_date": None,
			"voucher_type": "",
			"voucher_no": "",
			"remarks": _("Cộng phát sinh trong kỳ"),
			"against": "",
			"debit": total_debit,
			"credit": total_credit,
			"balance": None,
			"bold": 1,
		}
	)
	data.append(
		{
			"posting_date": None,
			"voucher_type": "",
			"voucher_no": "",
			"remarks": _("Số dư cuối kỳ"),
			"against": "",
			"debit": None,
			"credit": None,
			"balance": running,
			"bold": 1,
		}
	)
	return data
