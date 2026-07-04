# -*- coding: utf-8 -*-
"""Bảng kê số dư ngân hàng — MISA_Report_Catalog.md mục 4 "Bảng kê số dư ngân hàng".

Mỗi tài khoản tiền gửi ngân hàng (TK 112 leaf) 1 dòng: số dư tại NGÀY cuối kỳ
(as-of to_date) — cả số dư NGUYÊN TỆ (theo account_currency của TK) lẫn số dư
QUY ĐỔI đồng tiền sổ sách. Kết thúc bằng dòng TỔNG CỘNG (chỉ cộng cột quy đổi —
nguyên tệ nhiều loại tiền không cộng được).

COA TT99 nhiều TK group → giải leaf theo account_number LIKE '112%' (is_group = 0).
TK chưa từng có phát sinh bị ẨN. Nguồn: GL Entry (is_cancelled = 0), lũy kế từ
đầu sổ đến hết to_date. v16: frappe.db.sql tham số hóa, không aggregate qua get_all.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()


def get_columns():
	return [
		{"fieldname": "account", "label": _("Tài khoản ngân hàng"), "fieldtype": "Link", "options": "Account", "width": 220},
		{"fieldname": "account_name", "label": _("Tên tài khoản"), "fieldtype": "Data", "width": 220},
		{"fieldname": "account_number", "label": _("Số hiệu TK"), "fieldtype": "Data", "width": 100},
		{"fieldname": "account_currency", "label": _("Loại tiền"), "fieldtype": "Link", "options": "Currency", "width": 90},
		{"fieldname": "balance_cur", "label": _("Số dư nguyên tệ"), "fieldtype": "Currency", "options": "account_currency", "width": 150},
		{"fieldname": "balance", "label": _("Số dư quy đổi"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_bank_accounts(filters):
	return frappe.get_all(
		"Account",
		filters={
			"company": filters.company,
			"is_group": 0,
			"account_number": ("like", "112%"),
		},
		fields=["name", "account_name", "account_number", "account_currency"],
		order_by="account_number, name",
	)


def get_balances(filters, accounts):
	"""{account: (balance quy đổi, balance nguyên tệ)} lũy kế đến hết to_date."""
	if not accounts:
		return {}
	rows = frappe.db.sql(
		"""
		select account,
			sum(debit - credit) as balance,
			sum(debit_in_account_currency - credit_in_account_currency) as balance_cur
		from `tabGL Entry`
		where company = %(company)s
			and is_cancelled = 0
			and account in %(accounts)s
			and posting_date <= %(to_date)s
		group by account
		""",
		{"company": filters.company, "accounts": tuple(accounts), "to_date": filters.to_date},
		as_dict=1,
	)
	return {r.account: r for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	accounts = get_bank_accounts(filters)
	balances = get_balances(filters, [a.name for a in accounts])

	data = []
	total = 0.0
	for acc in accounts:
		b = balances.get(acc.name)
		if not b:
			continue
		balance = flt(b.balance)
		data.append(
			{
				"account": acc.name,
				"account_name": acc.account_name,
				"account_number": acc.account_number,
				"account_currency": acc.account_currency or currency,
				"balance_cur": flt(b.balance_cur),
				"balance": balance,
				"currency": currency,
			}
		)
		total += balance

	if data:
		data.append(
			{
				"account_name": _("TỔNG CỘNG"),
				"balance": total,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
