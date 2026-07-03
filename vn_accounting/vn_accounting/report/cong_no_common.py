# -*- coding: utf-8 -*-
"""Helper dùng chung cho báo cáo công nợ phải thu (KH) / phải trả (NCC).

Nguồn dữ liệu: GL Entry (is_cancelled = 0) lọc theo party_type + account_type
(Receivable / Payable) của Account. SQL tham số hóa, hàm thuần đọc (idempotent).

- Chi tiết: liệt kê từng chứng từ của một/mọi đối tượng, số dư lũy kế.
- Tổng hợp: 1 dòng / 1 đối tượng — Dư đầu kỳ, Phát sinh Nợ/Có, Dư cuối kỳ.

Nguồn BA: 05_Report_Specification.md mục F2/F4 (phải trả), G2/G4 (phải thu).
"""

import frappe
from frappe import _
from frappe.utils import flt


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if (
		filters.get("from_date")
		and filters.get("to_date")
		and filters.from_date > filters.to_date
	):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def _account_conditions(filters, params):
	"""Điều kiện lọc theo loại tài khoản (Receivable/Payable) + party_type.

	party_type: "Customer" hoặc "Supplier".
	account_type: "Receivable" hoặc "Payable".
	Nếu người dùng chọn account cụ thể thì ưu tiên account đó.
	"""
	conditions = " and gle.party_type = %(party_type)s"
	params["party_type"] = filters._party_type
	if filters.get("account"):
		conditions += " and gle.account = %(account)s"
		params["account"] = filters.account
	else:
		conditions += " and acc.account_type = %(account_type)s"
		params["account_type"] = filters._account_type
	if filters.get("party"):
		conditions += " and gle.party = %(party)s"
		params["party"] = filters.party
	return conditions


def get_opening_balances(filters):
	"""Số dư đầu kỳ theo party (Nợ - Có lũy kế trước from_date). Trả dict {party: balance}."""
	if not filters.get("from_date"):
		return {}
	params = {"company": filters.company}
	conditions = _account_conditions(filters, params)
	params["from_date"] = filters.from_date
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


def get_period_entries(filters):
	"""Các bút toán trong kỳ theo party, order theo party + thời gian."""
	params = {"company": filters.company}
	conditions = _account_conditions(filters, params)
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and gle.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	return frappe.db.sql(
		"""
		select gle.posting_date, gle.voucher_type, gle.voucher_no,
			gle.party, gle.against, gle.remarks,
			ifnull(gle.debit, 0) as debit, ifnull(gle.credit, 0) as credit
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and ifnull(gle.party, '') != ''
			{conditions}
		order by gle.party asc, gle.posting_date asc, gle.creation asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_party_names(party_type, parties):
	"""Map {party: display_name}. Customer/Supplier có field <type>_name."""
	if not parties:
		return {}
	name_field = "customer_name" if party_type == "Customer" else "supplier_name"
	rows = frappe.get_all(
		party_type,
		filters={"name": ["in", list(parties)]},
		fields=["name", name_field],
	)
	return {r["name"]: r.get(name_field) or r["name"] for r in rows}


def get_period_totals(filters):
	"""Tổng phát sinh Nợ/Có trong kỳ theo party. Trả dict {party: (debit, credit)}."""
	params = {"company": filters.company}
	conditions = _account_conditions(filters, params)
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
