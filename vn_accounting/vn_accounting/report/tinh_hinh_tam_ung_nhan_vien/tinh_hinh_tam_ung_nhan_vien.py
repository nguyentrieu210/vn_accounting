# -*- coding: utf-8 -*-
"""Báo cáo tình hình tạm ứng nhân viên — theo dõi TK 141 theo từng Nhân viên.

Tương đương "Bảng theo dõi tạm ứng" của MISA. Mỗi dòng là 1 nhân viên với:
Dư đầu kỳ | Phát sinh Nợ (tạm ứng thêm) | Phát sinh Có (hoàn/quyết toán) | Dư cuối kỳ.

Nguồn: GL Entry (is_cancelled = 0) trên các tài khoản có account_number bắt đầu
'141', party_type = 'Employee'. TK 141 là tài khoản dư Nợ nên số dư = Nợ - Có
(dương = nhân viên còn tạm ứng chưa quyết toán). Nếu site chưa có bút toán 141
gắn party Employee thì report trả rỗng (vẫn chạy được).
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
	if (
		filters.get("from_date")
		and filters.get("to_date")
		and filters.from_date > filters.to_date
	):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{
			"fieldname": "party",
			"label": _("Mã nhân viên"),
			"fieldtype": "Link",
			"options": "Employee",
			"width": 140,
		},
		{
			"fieldname": "party_name",
			"label": _("Tên nhân viên"),
			"fieldtype": "Data",
			"width": 240,
		},
		{
			"fieldname": "opening",
			"label": _("Dư đầu kỳ"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 140,
		},
		{
			"fieldname": "debit",
			"label": _("Phát sinh Nợ (tạm ứng)"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 160,
		},
		{
			"fieldname": "credit",
			"label": _("Phát sinh Có (hoàn/quyết toán)"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 180,
		},
		{
			"fieldname": "closing",
			"label": _("Dư cuối kỳ"),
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


def _base_conditions(filters, params):
	"""Điều kiện chung: TK 141 (prefix account_number), party_type Employee.

	Nếu người dùng chọn 1 nhân viên cụ thể thì lọc thêm theo party.
	"""
	conditions = (
		" and gle.party_type = 'Employee'"
		" and ifnull(acc.account_number, '') like '141%%'"
	)
	if filters.get("employee"):
		conditions += " and gle.party = %(employee)s"
		params["employee"] = filters.employee
	return conditions


def get_opening_balances(filters):
	"""Dư đầu kỳ theo nhân viên = lũy kế (Nợ - Có) trước from_date."""
	if not filters.get("from_date"):
		return {}
	params = {"company": filters.company, "from_date": filters.from_date}
	conditions = _base_conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select gle.party, sum(gle.debit) - sum(gle.credit) as balance
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and ifnull(gle.party, '') != ''
			and gle.posting_date < %(from_date)s
			{conditions}
		group by gle.party
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.party: flt(r.balance) for r in rows}


def get_period_totals(filters):
	"""Tổng phát sinh Nợ/Có trong kỳ theo nhân viên. Trả dict {party: (debit, credit)}."""
	params = {"company": filters.company}
	conditions = _base_conditions(filters, params)
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and gle.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	rows = frappe.db.sql(
		"""
		select gle.party, sum(gle.debit) as debit, sum(gle.credit) as credit
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and ifnull(gle.party, '') != ''
			{conditions}
		group by gle.party
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.party: (flt(r.debit), flt(r.credit)) for r in rows}


def get_employee_names(parties):
	"""Map {employee: employee_name}."""
	if not parties:
		return {}
	rows = frappe.get_all(
		"Employee",
		filters={"name": ["in", list(parties)]},
		fields=["name", "employee_name"],
	)
	return {r["name"]: r.get("employee_name") or r["name"] for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = get_opening_balances(filters)
	totals = get_period_totals(filters)

	parties = set(openings) | set(totals)
	names = get_employee_names(parties)

	data = []
	t_open = t_debit = t_credit = t_close = 0.0
	for party in sorted(parties):
		opening = flt(openings.get(party, 0.0))
		debit, credit = totals.get(party, (0.0, 0.0))
		debit = flt(debit)
		credit = flt(credit)
		closing = opening + debit - credit
		if not opening and not debit and not credit:
			continue

		data.append(
			{
				"party": party,
				"party_name": names.get(party, party),
				"opening": opening or None,
				"debit": debit or None,
				"credit": credit or None,
				"closing": closing or None,
				"currency": currency,
			}
		)
		t_open += opening
		t_debit += debit
		t_credit += credit
		t_close += closing

	if data:
		data.append(
			{
				"party_name": _("TỔNG CỘNG"),
				"opening": t_open,
				"debit": t_debit,
				"credit": t_credit,
				"closing": t_close,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
