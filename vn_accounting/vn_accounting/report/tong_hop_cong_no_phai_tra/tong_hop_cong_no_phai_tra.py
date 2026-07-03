# -*- coding: utf-8 -*-
"""Tổng hợp công nợ phải trả — 1 dòng / 1 nhà cung cấp.

Nguồn BA: 05_Report_Specification.md mục F4 "Tổng hợp công nợ phải trả nhà cung cấp".
Cột: Mã NCC | Tên NCC | Dư đầu kỳ (Nợ/Có) | Phát sinh Nợ | Phát sinh Có | Dư cuối kỳ (Nợ/Có).
Nguồn: GL Entry party_type = Supplier, account_type = Payable (TK 331).
"""

import frappe
from frappe import _

from vn_accounting.vn_accounting.report import cong_no_common
from vn_accounting.vn_accounting.report.tong_hop_cong_no_phai_thu.tong_hop_cong_no_phai_thu import (
	build_summary,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters._party_type = "Supplier"
	filters._account_type = "Payable"
	cong_no_common.validate_filters(filters)
	return get_columns(), build_summary(filters, "Supplier")


def get_columns():
	return [
		{"fieldname": "party", "label": _("Mã nhà cung cấp"), "fieldtype": "Link", "options": "Supplier", "width": 130},
		{"fieldname": "party_name", "label": _("Tên nhà cung cấp"), "fieldtype": "Data", "width": 240},
		{"fieldname": "open_no", "label": _("Dư đầu kỳ (Nợ)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "open_co", "label": _("Dư đầu kỳ (Có)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "debit", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "credit", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "close_no", "label": _("Dư cuối kỳ (Nợ)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "close_co", "label": _("Dư cuối kỳ (Có)"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
