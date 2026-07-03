# -*- coding: utf-8 -*-
"""Sổ chi tiết công nợ phải thu (S31-DN) — chi tiết theo khách hàng.

Nguồn BA: 05_Report_Specification.md mục G2 "Chi tiết công nợ phải thu khách hàng".
Cột: Ngày | Số chứng từ | Diễn giải | Phát sinh Nợ | Phát sinh Có | Số dư lũy kế,
nhóm theo từng khách hàng (Dư đầu kỳ → phát sinh → Cộng/Dư cuối kỳ).
Nguồn: GL Entry party_type = Customer, account_type = Receivable (TK 131).
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report import cong_no_common


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters._party_type = "Customer"
	filters._account_type = "Receivable"
	cong_no_common.validate_filters(filters)
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	return [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
		{
			"fieldname": "party",
			"label": _("Khách hàng"),
			"fieldtype": "Link",
			"options": "Customer",
			"width": 130,
		},
		{"fieldname": "party_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 200},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 120},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 260},
		{"fieldname": "debit", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "credit", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "balance", "label": _("Số dư lũy kế"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = cong_no_common.get_opening_balances(filters)
	entries = cong_no_common.get_period_entries(filters)

	parties = set(openings) | {e.party for e in entries}
	names = cong_no_common.get_party_names("Customer", parties)

	# gom bút toán theo party
	by_party = {}
	for e in entries:
		by_party.setdefault(e.party, []).append(e)

	data = []
	grand_debit = grand_credit = 0.0
	for party in sorted(parties):
		opening = flt(openings.get(party, 0.0))
		party_entries = by_party.get(party, [])
		if not party_entries and not opening:
			continue

		data.append(
			{
				"party": party,
				"party_name": names.get(party, party),
				"remarks": _("Số dư đầu kỳ"),
				"balance": opening,
				"currency": currency,
				"bold": 1,
			}
		)
		balance = opening
		sub_debit = sub_credit = 0.0
		for e in party_entries:
			debit = flt(e.debit)
			credit = flt(e.credit)
			balance += debit - credit
			sub_debit += debit
			sub_credit += credit
			data.append(
				{
					"posting_date": e.posting_date,
					"party": party,
					"party_name": names.get(party, party),
					"voucher_type": e.voucher_type,
					"voucher_no": e.voucher_no,
					"remarks": e.remarks,
					"debit": debit or None,
					"credit": credit or None,
					"balance": balance,
					"currency": currency,
				}
			)
		data.append(
			{
				"party_name": _("Cộng phát sinh — Số dư cuối kỳ ({0})").format(names.get(party, party)),
				"debit": sub_debit,
				"credit": sub_credit,
				"balance": balance,
				"currency": currency,
				"bold": 1,
			}
		)
		grand_debit += sub_debit
		grand_credit += sub_credit

	if data:
		data.append(
			{
				"party_name": _("TỔNG CỘNG"),
				"debit": grand_debit,
				"credit": grand_credit,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
