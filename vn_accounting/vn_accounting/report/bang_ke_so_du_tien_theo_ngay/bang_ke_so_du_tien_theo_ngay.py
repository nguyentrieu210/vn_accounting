# -*- coding: utf-8 -*-
"""Bảng kê số dư tiền theo ngày (MISA) — Script Report trên GL Entry.

Nguồn BA: docs/MISA_Report_Catalog.md nhóm "Tiền mặt"/"Tiền gửi"
(báo cáo MISA "Bảng kê số dư tiền theo ngày").

Mỗi NGÀY trong kỳ 1 dòng: số dư CUỐI NGÀY của
  - Tiền mặt  = tổng các TK leaf account_number LIKE '111%'
  - Tiền gửi  = tổng các TK leaf account_number LIKE '112%'
  - Tổng      = Tiền mặt + Tiền gửi
Số dư cuối ngày = số dư đầu kỳ (lũy kế Nợ - Có GL Entry posting_date < from_date)
+ lũy kế phát sinh từ from_date đến hết ngày đó.

Cách tính: đúng 2 query (số dư đầu kỳ + phát sinh GROUP BY posting_date),
cộng dồn trong Python — KHÔNG query từng ngày.
"""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate

CASH_LIKE = "111%"  # tiền mặt
BANK_LIKE = "112%"  # tiền gửi ngân hàng


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "ngay", "label": _("Ngày"), "fieldtype": "Date", "width": 110},
		{
			"fieldname": "tien_mat",
			"label": _("Tiền mặt (111)"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 160,
		},
		{
			"fieldname": "tien_gui",
			"label": _("Tiền gửi (112)"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 160,
		},
		{
			"fieldname": "tong",
			"label": _("Tổng"),
			"fieldtype": "Currency",
			"options": "currency",
			"width": 170,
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


def get_opening_balances(filters):
	"""(số dư tiền mặt, số dư tiền gửi) đầu kỳ = lũy kế Nợ - Có GL Entry
	trước from_date của các TK leaf 111* / 112* (loại chứng từ hủy)."""
	row = frappe.db.sql(
		"""
		SELECT
			IFNULL(SUM(CASE WHEN acc.account_number LIKE %(cash)s
				THEN gle.debit - gle.credit ELSE 0 END), 0) AS cash_open,
			IFNULL(SUM(CASE WHEN acc.account_number LIKE %(bank)s
				THEN gle.debit - gle.credit ELSE 0 END), 0) AS bank_open
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date < %(from_date)s
			AND acc.is_group = 0
			AND (acc.account_number LIKE %(cash)s OR acc.account_number LIKE %(bank)s)
		""",
		{
			"company": filters.company,
			"from_date": filters.from_date,
			"cash": CASH_LIKE,
			"bank": BANK_LIKE,
		},
	)
	if not row:
		return 0.0, 0.0
	return flt(row[0][0]), flt(row[0][1])


def get_daily_movements(filters):
	"""{posting_date: (phát sinh ròng tiền mặt, phát sinh ròng tiền gửi)} trong kỳ
	— 1 query GROUP BY posting_date."""
	rows = frappe.db.sql(
		"""
		SELECT
			gle.posting_date AS posting_date,
			IFNULL(SUM(CASE WHEN acc.account_number LIKE %(cash)s
				THEN gle.debit - gle.credit ELSE 0 END), 0) AS cash_mov,
			IFNULL(SUM(CASE WHEN acc.account_number LIKE %(bank)s
				THEN gle.debit - gle.credit ELSE 0 END), 0) AS bank_mov
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date BETWEEN %(from_date)s AND %(to_date)s
			AND acc.is_group = 0
			AND (acc.account_number LIKE %(cash)s OR acc.account_number LIKE %(bank)s)
		GROUP BY gle.posting_date
		""",
		{
			"company": filters.company,
			"from_date": filters.from_date,
			"to_date": filters.to_date,
			"cash": CASH_LIKE,
			"bank": BANK_LIKE,
		},
		as_dict=1,
	)
	return {getdate(r.posting_date): (flt(r.cash_mov), flt(r.bank_mov)) for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	cash_balance, bank_balance = get_opening_balances(filters)
	movements = get_daily_movements(filters)

	data = []
	day = getdate(filters.from_date)
	end = getdate(filters.to_date)
	while day <= end:
		cash_mov, bank_mov = movements.get(day, (0.0, 0.0))
		cash_balance += cash_mov
		bank_balance += bank_mov
		data.append(
			{
				"ngay": day,
				"tien_mat": cash_balance,
				"tien_gui": bank_balance,
				"tong": cash_balance + bank_balance,
				"currency": currency,
			}
		)
		day = add_days(day, 1)
	return data
