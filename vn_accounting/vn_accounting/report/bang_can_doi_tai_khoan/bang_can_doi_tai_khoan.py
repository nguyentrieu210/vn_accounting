# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Bảng cân đối tài khoản (Thông tư 200): số dư đầu kỳ / phát sinh / số dư
cuối kỳ Nợ-Có của mọi tài khoản theo cây (gộp nhóm cha bằng lft/rgt)."""

import frappe
from frappe import _
from frappe.utils import flt

TOLERANCE = 0.005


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
			"fieldname": "account_number",
			"label": _("Số hiệu TK"),
			"fieldtype": "Data",
			"width": 110,
		},
		{
			"fieldname": "account_name",
			"label": _("Tên tài khoản"),
			"fieldtype": "Data",
			"width": 300,
		},
		{
			"fieldname": "opening_debit",
			"label": _("Dư đầu kỳ Nợ"),
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"fieldname": "opening_credit",
			"label": _("Dư đầu kỳ Có"),
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"fieldname": "debit",
			"label": _("Phát sinh Nợ"),
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"fieldname": "credit",
			"label": _("Phát sinh Có"),
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"fieldname": "closing_debit",
			"label": _("Dư cuối kỳ Nợ"),
			"fieldtype": "Currency",
			"width": 140,
		},
		{
			"fieldname": "closing_credit",
			"label": _("Dư cuối kỳ Có"),
			"fieldtype": "Currency",
			"width": 140,
		},
	]


def get_data(filters):
	accounts = frappe.get_all(
		"Account",
		filters={"company": filters.company},
		fields=[
			"name",
			"account_number",
			"account_name",
			"parent_account",
			"is_group",
			"lft",
			"rgt",
		],
		order_by="lft asc",
	)
	if not accounts:
		return []

	opening = (
		_get_gl_sums(filters.company, before_date=filters.get("from_date"))
		if filters.get("from_date")
		else {}
	)
	period = _get_gl_sums(
		filters.company,
		from_date=filters.get("from_date"),
		to_date=filters.get("to_date"),
	)

	# Giá trị cấp lá: dư đầu = tổng GL trước from_date (tách Nợ/Có theo dư thuần)
	leaf_values = {}
	for acc in accounts:
		if acc.is_group:
			continue
		o_debit, o_credit = opening.get(acc.name, (0.0, 0.0))
		p_debit, p_credit = period.get(acc.name, (0.0, 0.0))
		opening_net = flt(o_debit) - flt(o_credit)
		closing_net = opening_net + flt(p_debit) - flt(p_credit)
		leaf_values[acc.name] = {
			"opening_debit": max(opening_net, 0.0),
			"opening_credit": max(-opening_net, 0.0),
			"debit": flt(p_debit),
			"credit": flt(p_credit),
			"closing_debit": max(closing_net, 0.0),
			"closing_credit": max(-closing_net, 0.0),
		}

	keys = ("opening_debit", "opening_credit", "debit", "credit", "closing_debit", "closing_credit")
	leaves = [acc for acc in accounts if not acc.is_group]

	data = []
	stack = []
	for acc in accounts:
		while stack and acc.lft > stack[-1]["rgt"]:
			stack.pop()
		depth = len(stack)
		if acc.is_group:
			stack.append({"rgt": acc.rgt})
			# Gộp nhóm cha: tổng mọi tài khoản lá nằm trong khoảng lft/rgt
			values = {key: 0.0 for key in keys}
			for leaf in leaves:
				if acc.lft < leaf.lft and leaf.rgt < acc.rgt and leaf.name in leaf_values:
					for key in keys:
						values[key] += leaf_values[leaf.name][key]
		else:
			values = leaf_values.get(acc.name) or {key: 0.0 for key in keys}

		if not any(abs(values[key]) > TOLERANCE for key in keys):
			continue

		row = {
			"account_number": acc.account_number,
			"account_name": (" " * 4 * depth) + (acc.account_name or acc.name),
			"bold": 1 if acc.is_group else 0,
		}
		row.update(values)
		data.append(row)

	# Dòng tổng cộng (chỉ cộng cấp lá để không đếm trùng)
	total = {key: 0.0 for key in keys}
	for values in leaf_values.values():
		for key in keys:
			total[key] += values[key]
	total_row = {"account_number": "", "account_name": _("Tổng cộng"), "bold": 1}
	total_row.update(total)
	data.append(total_row)
	return data


def _get_gl_sums(company, from_date=None, to_date=None, before_date=None):
	"""Tổng phát sinh Nợ/Có theo account → {account: (debit, credit)}."""
	conditions = ["gle.company = %(company)s", "gle.is_cancelled = 0"]
	params = {"company": company}
	if before_date:
		conditions.append("gle.posting_date < %(before_date)s")
		params["before_date"] = before_date
	else:
		if from_date:
			conditions.append("gle.posting_date >= %(from_date)s")
			params["from_date"] = from_date
		if to_date:
			conditions.append("gle.posting_date <= %(to_date)s")
			params["to_date"] = to_date

	rows = frappe.db.sql(
		"""
		SELECT gle.account, SUM(gle.debit), SUM(gle.credit)
		FROM `tabGL Entry` gle
		WHERE {conditions}
		GROUP BY gle.account
		""".format(conditions=" AND ".join(conditions)),
		params,
	)
	return {row[0]: (flt(row[1]), flt(row[2])) for row in rows}
