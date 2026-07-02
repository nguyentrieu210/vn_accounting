# -*- coding: utf-8 -*-
"""Sổ quỹ tiền mặt (S07-DN, Thông tư 200) — Script Report trên GL Entry.

Nguồn BA: 05_Report_Specification.md mục D5 "Sổ kế toán chi tiết quỹ tiền mặt"
(cột: Ngày | Số chứng từ | Diễn giải | Thu | Chi | Tồn lũy kế, nguồn GL Entry TK 111).

Cấu trúc dữ liệu trả về:
- Dòng đầu: "Số dư đầu kỳ" (tồn = lũy kế mọi phát sinh trước from_date);
- Các dòng phát sinh trong kỳ, tồn chạy lũy kế;
- Dòng cuối: "Cộng phát sinh trong kỳ" (tổng thu, tổng chi) + tồn cuối kỳ.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)

	columns = get_columns(filters)
	data = get_data(filters)
	return columns, data


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("account"):
		frappe.throw(_("Vui lòng chọn Tài khoản quỹ tiền mặt (TK 111...)"))

	account_company = frappe.db.get_value("Account", filters.account, "company")
	if account_company and account_company != filters.company:
		frappe.throw(
			_("Tài khoản {0} không thuộc Công ty {1}").format(filters.account, filters.company)
		)
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns(filters):
	return [
		{
			"fieldname": "posting_date",
			"label": _("Ngày hạch toán"),
			"fieldtype": "Date",
			"width": 105,
		},
		{
			"fieldname": "voucher_type",
			"label": _("Loại chứng từ"),
			"fieldtype": "Data",
			"width": 120,
		},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{
			"fieldname": "thu_chi",
			"label": _("Loại"),
			"fieldtype": "Data",
			"width": 60,
		},
		{
			"fieldname": "remarks",
			"label": _("Diễn giải"),
			"fieldtype": "Data",
			"width": 320,
		},
		{
			"fieldname": "thu",
			"label": _("Thu"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 130,
		},
		{
			"fieldname": "chi",
			"label": _("Chi"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 130,
		},
		{
			"fieldname": "ton",
			"label": _("Tồn"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 140,
		},
		{
			"fieldname": "currency",
			"label": _("Tiền tệ"),
			"fieldtype": "Link",
			"options": "Currency",
			"width": 70,
			"hidden": 1,
		},
	]


def get_opening_balance(filters):
	"""Số dư đầu kỳ = lũy kế Nợ - Có của tài khoản trước from_date (đã loại chứng từ hủy)."""
	if not filters.get("from_date"):
		return 0.0

	result = frappe.db.sql(
		"""
		select ifnull(sum(debit), 0) - ifnull(sum(credit), 0)
		from `tabGL Entry`
		where company = %(company)s
			and account = %(account)s
			and is_cancelled = 0
			and posting_date < %(from_date)s
		""",
		{
			"company": filters.company,
			"account": filters.account,
			"from_date": filters.from_date,
		},
	)
	return flt(result[0][0]) if result else 0.0


def get_gl_entries(filters):
	conditions = ""
	params = {"company": filters.company, "account": filters.account}
	if filters.get("from_date"):
		conditions += " and posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date

	return frappe.db.sql(
		"""
		select posting_date, voucher_type, voucher_no, remarks,
			ifnull(debit, 0) as debit, ifnull(credit, 0) as credit
		from `tabGL Entry`
		where company = %(company)s
			and account = %(account)s
			and is_cancelled = 0
			{conditions}
		order by posting_date asc, creation asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	opening = get_opening_balance(filters)
	entries = get_gl_entries(filters)

	data = [
		{
			"remarks": _("Số dư đầu kỳ"),
			"ton": opening,
			"currency": currency,
		}
	]

	balance = opening
	total_thu = 0.0
	total_chi = 0.0
	for gle in entries:
		thu = flt(gle.debit)
		chi = flt(gle.credit)
		balance += thu - chi
		total_thu += thu
		total_chi += chi
		data.append(
			{
				"posting_date": gle.posting_date,
				"voucher_type": gle.voucher_type,
				"voucher_no": gle.voucher_no,
				"thu_chi": _("Thu") if thu > 0 else _("Chi"),
				"remarks": gle.remarks,
				"thu": thu or None,
				"chi": chi or None,
				"ton": balance,
				"currency": currency,
			}
		)

	data.append(
		{
			"remarks": _("Cộng phát sinh trong kỳ — Số dư cuối kỳ"),
			"thu": total_thu,
			"chi": total_chi,
			"ton": balance,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
