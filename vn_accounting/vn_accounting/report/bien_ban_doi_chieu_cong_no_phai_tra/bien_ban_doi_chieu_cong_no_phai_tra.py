# -*- coding: utf-8 -*-
"""Biên bản đối chiếu & xác nhận công nợ phải trả — số liệu đối chiếu với 1 NCC.

MISA_Report_Catalog.md mục 5 — "Biên bản đối chiếu & xác nhận công nợ phải trả":
chọn 1 nhà cung cấp + kỳ đối chiếu, xuất đúng khung số liệu để in biên bản:
	Dư đầu kỳ (Có) → từng chứng từ phát sinh trong kỳ (PS Nợ / PS Có / số dư
	lũy kế) → Cộng phát sinh → Dư cuối kỳ (Có).
Nguồn: GL Entry party_type = Supplier, account_type = Payable (TK 331) qua helper
cong_no_common (SQL tham số hóa). Quy ước dấu PHẢI TRẢ: dư CÓ trình bày DƯƠNG.
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report import cong_no_common


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters._party_type = "Supplier"
	filters._account_type = "Payable"
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	cong_no_common.validate_filters(filters)
	if not filters.get("supplier"):
		frappe.throw(_("Vui lòng chọn Nhà cung cấp"))
	# helper cong_no_common lọc theo key `party`
	filters.party = filters.supplier


def get_columns():
	return [
		{"fieldname": "dien_giai", "label": _("Diễn giải"), "fieldtype": "Data", "width": 240},
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 170,
		},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 130},
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "so_du", "label": _("Số dư (Có)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	# openings trả Nợ − Có → đổi dấu để trình bày dư Có dương
	openings = cong_no_common.get_opening_balances(filters)
	opening = -flt(openings.get(filters.party, 0.0))
	entries = cong_no_common.get_period_entries(filters)

	data = [
		{
			"dien_giai": _("Dư đầu kỳ"),
			"so_du": opening,
			"currency": currency,
			"bold": 1,
		}
	]
	balance = opening
	sum_no = sum_co = 0.0
	for e in entries:
		no = flt(e.debit)
		co = flt(e.credit)
		balance += co - no
		sum_no += no
		sum_co += co
		data.append(
			{
				"dien_giai": e.remarks,
				"posting_date": e.posting_date,
				"voucher_type": e.voucher_type,
				"voucher_no": e.voucher_no,
				"ps_no": no or None,
				"ps_co": co or None,
				"so_du": balance,
				"currency": currency,
			}
		)

	data.append(
		{
			"dien_giai": _("Cộng phát sinh trong kỳ"),
			"ps_no": sum_no,
			"ps_co": sum_co,
			"currency": currency,
			"bold": 1,
		}
	)
	data.append(
		{
			"dien_giai": _("Dư cuối kỳ"),
			"so_du": balance,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
