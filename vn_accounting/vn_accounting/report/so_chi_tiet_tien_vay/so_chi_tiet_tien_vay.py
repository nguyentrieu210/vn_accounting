# -*- coding: utf-8 -*-
"""Sổ chi tiết tiền vay — S34-DN, Thông tư 200 (MISA mục 4 — Tiền gửi/Khế ước).

Sổ GL các TK VAY (account_number LIKE '341%' — TK 341/3411/3412 COA TT99):
mỗi TK 1 phân đoạn — Dư CÓ đầu kỳ | từng phát sinh trong kỳ (ngày, chứng từ,
diễn giải, KHẾ ƯỚC nếu chứng từ thuộc khế ước, Nợ = trả nợ, Có = vay thêm,
dư Có lũy kế) | Cộng phát sinh + dư cuối kỳ. TỔNG CỘNG cuối.

Khế ước gắn qua field journal_entry thật: map JE → Vietnam Loan Contract từ
contract.journal_entry (nhận vốn) + repayment line.journal_entry (trả nợ).
Filter account (tùy chọn — 1 TK 341 leaf); party đối tượng hiển thị theo GL.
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
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "ngay", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "chung_tu", "label": _("Chứng từ"), "fieldtype": "Data", "width": 170},
		{"fieldname": "dien_giai", "label": _("Diễn giải"), "fieldtype": "Data", "width": 320},
		{"fieldname": "khe_uoc", "label": _("Khế ước"), "fieldtype": "Link", "options": "Vietnam Loan Contract", "width": 140},
		{"fieldname": "doi_tuong", "label": _("Đối tượng"), "fieldtype": "Data", "width": 150},
		{"fieldname": "no", "label": _("PS Nợ (trả nợ)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "co", "label": _("PS Có (vay)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "du_co", "label": _("Dư Có"), "fieldtype": "Currency", "options": "currency", "width": 145},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _loan_accounts(filters):
	acc_filters = {
		"company": filters.company,
		"is_group": 0,
		"account_number": ("like", "341%"),
	}
	if filters.get("account"):
		acc_filters["name"] = filters.account
	return frappe.get_all(
		"Account", filters=acc_filters, fields=["name"], order_by="account_number, name", pluck="name"
	)


def _je_to_loan(filters):
	"""{journal_entry: loan_name} từ khế ước + lịch trả nợ."""
	out = {}
	for r in frappe.get_all(
		"Vietnam Loan Contract",
		filters={"company": filters.company, "journal_entry": ("!=", "")},
		fields=["name", "journal_entry"],
	):
		out[r.journal_entry] = r.name
	rows = frappe.db.sql(
		"""
		SELECT l.journal_entry AS je, l.parent AS loan
		FROM `tabVietnam Loan Repayment Line` l
		INNER JOIN `tabVietnam Loan Contract` c
			ON c.name = l.parent AND l.parenttype = 'Vietnam Loan Contract'
		WHERE c.company = %(company)s AND IFNULL(l.journal_entry, '') != ''
		""",
		{"company": filters.company},
		as_dict=1,
	)
	for r in rows:
		out[r.je] = r.loan
	return out


def _opening(filters, account):
	row = frappe.db.sql(
		"""
		SELECT IFNULL(SUM(credit - debit), 0) AS balance
		FROM `tabGL Entry`
		WHERE company = %(company)s
			AND is_cancelled = 0
			AND account = %(account)s
			AND posting_date < %(from_date)s
		""",
		{"company": filters.company, "account": account, "from_date": filters.from_date},
		as_dict=1,
	)
	return flt(row[0].balance) if row else 0.0


def _entries(filters, account):
	return frappe.db.sql(
		"""
		SELECT posting_date, voucher_type, voucher_no, remarks, party,
			debit, credit
		FROM `tabGL Entry`
		WHERE company = %(company)s
			AND is_cancelled = 0
			AND account = %(account)s
			AND posting_date BETWEEN %(from_date)s AND %(to_date)s
		ORDER BY posting_date, creation
		""",
		{
			"company": filters.company,
			"account": account,
			"from_date": filters.from_date,
			"to_date": filters.to_date,
		},
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	accounts = _loan_accounts(filters)
	if not accounts:
		return []
	je_loan = _je_to_loan(filters)

	data = []
	g_no = g_co = g_du = 0.0
	for account in accounts:
		opening = _opening(filters, account)
		entries = _entries(filters, account)
		if not entries and not opening:
			continue

		data.append({"chung_tu": account, "bold": 1, "currency": currency})
		data.append(
			{"dien_giai": _("Dư Có đầu kỳ"), "du_co": opening, "currency": currency, "bold": 1}
		)
		balance = opening
		s_no = s_co = 0.0
		for e in entries:
			no = flt(e.debit)
			co = flt(e.credit)
			balance += co - no
			s_no += no
			s_co += co
			data.append(
				{
					"ngay": e.posting_date,
					"chung_tu": e.voucher_no,
					"dien_giai": e.remarks,
					"khe_uoc": je_loan.get(e.voucher_no) if e.voucher_type == "Journal Entry" else None,
					"doi_tuong": e.party,
					"no": no,
					"co": co,
					"du_co": balance,
					"currency": currency,
				}
			)
		data.append(
			{
				"dien_giai": _("Cộng phát sinh + dư cuối kỳ"),
				"no": s_no,
				"co": s_co,
				"du_co": balance,
				"currency": currency,
				"bold": 1,
			}
		)
		g_no += s_no
		g_co += s_co
		g_du += balance

	if data:
		data.append(
			{
				"dien_giai": _("TỔNG CỘNG các TK tiền vay"),
				"no": g_no,
				"co": g_co,
				"du_co": g_du,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
