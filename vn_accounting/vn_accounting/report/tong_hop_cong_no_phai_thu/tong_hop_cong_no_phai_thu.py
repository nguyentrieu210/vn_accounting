# -*- coding: utf-8 -*-
"""Tổng hợp công nợ phải thu — 1 dòng / 1 khách hàng.

Nguồn BA: 05_Report_Specification.md mục G4 "Tổng hợp công nợ phải thu khách hàng".
Cột: Mã KH | Tên KH | Dư đầu kỳ (Nợ/Có) | Phát sinh Nợ | Phát sinh Có | Dư cuối kỳ (Nợ/Có).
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
	return get_columns(), get_data(filters, "Customer")


def get_columns():
	return [
		{"fieldname": "party", "label": _("Mã khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 130},
		{"fieldname": "party_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 240},
		{"fieldname": "open_no", "label": _("Dư đầu kỳ (Nợ)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "open_co", "label": _("Dư đầu kỳ (Có)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "debit", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "credit", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "close_no", "label": _("Dư cuối kỳ (Nợ)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "close_co", "label": _("Dư cuối kỳ (Có)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters, party_type):
	return build_summary(filters, party_type)


def build_summary(filters, party_type):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = cong_no_common.get_opening_balances(filters)
	totals = cong_no_common.get_period_totals(filters)

	parties = set(openings) | set(totals)
	names = cong_no_common.get_party_names(party_type, parties)

	data = []
	t_open_no = t_open_co = t_debit = t_credit = t_close_no = t_close_co = 0.0
	for party in sorted(parties):
		opening = flt(openings.get(party, 0.0))
		debit, credit = totals.get(party, (0.0, 0.0))
		debit = flt(debit)
		credit = flt(credit)
		closing = opening + debit - credit
		if not opening and not debit and not credit:
			continue

		open_no = opening if opening > 0 else 0.0
		open_co = -opening if opening < 0 else 0.0
		close_no = closing if closing > 0 else 0.0
		close_co = -closing if closing < 0 else 0.0

		data.append(
			{
				"party": party,
				"party_name": names.get(party, party),
				"open_no": open_no or None,
				"open_co": open_co or None,
				"debit": debit or None,
				"credit": credit or None,
				"close_no": close_no or None,
				"close_co": close_co or None,
				"currency": currency,
			}
		)
		t_open_no += open_no
		t_open_co += open_co
		t_debit += debit
		t_credit += credit
		t_close_no += close_no
		t_close_co += close_co

	if data:
		data.append(
			{
				"party_name": _("TỔNG CỘNG"),
				"open_no": t_open_no,
				"open_co": t_open_co,
				"debit": t_debit,
				"credit": t_credit,
				"close_no": t_close_no,
				"close_co": t_close_co,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
