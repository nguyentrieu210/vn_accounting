# -*- coding: utf-8 -*-
"""Báo cáo tiền gửi — MISA_Report_Catalog.md mục 4 "Báo cáo tiền gửi".

Tổng hợp theo TỪNG tài khoản tiền gửi ngân hàng (TK 112 leaf) trong kỳ:
	Dư đầu kỳ | Phát sinh Nợ (thu) | Phát sinh Có (chi) | Dư cuối kỳ.
Mỗi tài khoản 112 chi tiết = 1 tài khoản ngân hàng (quy ước COA TT99/TT133:
mỗi TK ngân hàng mở 1 sub-account của 112). Kết thúc bằng dòng TỔNG CỘNG.

COA TT99 nhiều tài khoản group → giải leaf theo account_number LIKE '112%'
(is_group = 0), KHÔNG dựa cây parent_account. Tài khoản không có phát sinh
và không có số dư bị ẨN (tránh liệt kê cả dàn TK trống).

Nguồn: GL Entry (is_cancelled = 0) — company + posting_date. v16 chặn aggregate
trong fields của frappe.get_all → dùng frappe.db.sql tham số hóa.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	if filters.get("account"):
		acc = frappe.db.get_value(
			"Account", filters.account, ["company", "account_number"], as_dict=True
		)
		if not acc:
			frappe.throw(_("Tài khoản {0} không tồn tại").format(filters.account))
		if acc.company != filters.company:
			frappe.throw(
				_("Tài khoản {0} không thuộc Công ty {1}").format(filters.account, filters.company)
			)


def get_columns():
	return [
		{"fieldname": "account", "label": _("Tài khoản ngân hàng"), "fieldtype": "Link", "options": "Account", "width": 220},
		{"fieldname": "account_name", "label": _("Tên tài khoản"), "fieldtype": "Data", "width": 220},
		{"fieldname": "account_number", "label": _("Số hiệu TK"), "fieldtype": "Data", "width": 100},
		{"fieldname": "opening", "label": _("Dư đầu kỳ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "debit", "label": _("PS Nợ (thu)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "credit", "label": _("PS Có (chi)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "closing", "label": _("Dư cuối kỳ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_bank_accounts(filters):
	"""TK 112 leaf của company — giải theo account_number LIKE (COA TT99 nhiều TK group)."""
	account_filters = {
		"company": filters.company,
		"is_group": 0,
		"account_number": ("like", "112%"),
	}
	if filters.get("account"):
		account_filters["name"] = filters.account
	return frappe.get_all(
		"Account",
		filters=account_filters,
		fields=["name", "account_name", "account_number"],
		order_by="account_number, name",
	)


def get_gl_sums(filters, accounts):
	"""Trả {account: {opening, debit, credit}} — 1 query gộp cho cả dàn TK 112."""
	if not accounts:
		return {}
	params = {
		"company": filters.company,
		"accounts": tuple(accounts),
		"to_date": filters.to_date,
		"from_date": filters.get("from_date") or "1900-01-01",
	}
	rows = frappe.db.sql(
		"""
		select account,
			sum(if(posting_date < %(from_date)s, debit - credit, 0)) as opening,
			sum(if(posting_date >= %(from_date)s, debit, 0)) as debit,
			sum(if(posting_date >= %(from_date)s, credit, 0)) as credit
		from `tabGL Entry`
		where company = %(company)s
			and is_cancelled = 0
			and account in %(accounts)s
			and posting_date <= %(to_date)s
		group by account
		""",
		params,
		as_dict=1,
	)
	return {r.account: r for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	accounts = get_bank_accounts(filters)
	sums = get_gl_sums(filters, [a.name for a in accounts])

	data = []
	tot = {"opening": 0.0, "debit": 0.0, "credit": 0.0, "closing": 0.0}
	for acc in accounts:
		s = sums.get(acc.name)
		if not s:
			# TK không có phát sinh + không số dư → ẩn
			continue
		opening = flt(s.opening)
		debit = flt(s.debit)
		credit = flt(s.credit)
		closing = opening + debit - credit
		if not (opening or debit or credit):
			continue
		data.append(
			{
				"account": acc.name,
				"account_name": acc.account_name,
				"account_number": acc.account_number,
				"opening": opening,
				"debit": debit,
				"credit": credit,
				"closing": closing,
				"currency": currency,
			}
		)
		tot["opening"] += opening
		tot["debit"] += debit
		tot["credit"] += credit
		tot["closing"] += closing

	if data:
		data.append(
			{
				"account_name": _("TỔNG CỘNG"),
				"opening": tot["opening"],
				"debit": tot["debit"],
				"credit": tot["credit"],
				"closing": tot["closing"],
				"currency": currency,
				"bold": 1,
			}
		)
	return data
