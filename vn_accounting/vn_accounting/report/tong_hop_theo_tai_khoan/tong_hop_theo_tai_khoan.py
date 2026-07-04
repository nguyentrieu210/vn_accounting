# -*- coding: utf-8 -*-
"""Báo cáo tổng hợp theo tài khoản — mỗi TK 1 dòng: dư đầu / phát sinh / dư cuối.

Tương đương MISA "BC tổng hợp theo tài khoản" (catalog mục 13 — Sổ sách):
giống Bảng cân đối tài khoản S06 nhưng PHẲNG — chỉ liệt kê TK chi tiết (leaf)
có số dư/phát sinh, không dựng cây nhóm TK.

Nguồn: GL Entry (is_cancelled = 0) join Account:
	Dư đầu   = lũy kế (Nợ − Có) trước from_date — dương ghi cột Dư đầu Nợ,
	           âm ghi Dư đầu Có (quy ước 1 bên như S06 phẳng; TK lưỡng tính
	           theo dõi chi tiết đối tượng ở report công nợ riêng).
	PS Nợ/Có = tổng phát sinh trong kỳ.
	Dư cuối  = Dư đầu + PS Nợ − PS Có (cùng quy ước 1 bên).

Filter `account` tùy chọn: xem 1 tài khoản cụ thể.

v16 chặn aggregate trong fields của frappe.get_all → frappe.db.sql tham số hóa.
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
	if filters.get("account"):
		acc_company = frappe.db.get_value("Account", filters.account, "company")
		if not acc_company:
			frappe.throw(_("Tài khoản {0} không tồn tại.").format(frappe.bold(filters.account)))
		if acc_company != filters.company:
			frappe.throw(
				_("Tài khoản {0} không thuộc công ty {1}.").format(
					frappe.bold(filters.account), frappe.bold(filters.company)
				)
			)
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "account_name", "label": _("Tên tài khoản"), "fieldtype": "Data", "width": 220},
		{"fieldname": "du_dau_no", "label": _("Dư đầu Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "du_dau_co", "label": _("Dư đầu Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "du_cuoi_no", "label": _("Dư cuối Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "du_cuoi_co", "label": _("Dư cuối Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _account_condition(filters, params):
	if filters.get("account"):
		params["account"] = filters.account
		return " and gle.account = %(account)s"
	return ""


def get_openings(filters):
	"""{account: lũy kế Nợ − Có trước from_date} — {} nếu không có from_date."""
	if not filters.get("from_date"):
		return {}
	params = {"company": filters.company, "from_date": filters.from_date}
	conditions = _account_condition(filters, params)
	rows = frappe.db.sql(
		"""
		select gle.account, sum(gle.debit) - sum(gle.credit) as balance
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.posting_date < %(from_date)s
			{conditions}
		group by gle.account
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.account: flt(r.balance) for r in rows}


def get_period_totals(filters):
	"""{account: (PS Nợ, PS Có)} trong kỳ."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = _account_condition(filters, params)
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	rows = frappe.db.sql(
		"""
		select gle.account, sum(gle.debit) as ps_no, sum(gle.credit) as ps_co
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.posting_date <= %(to_date)s
			{conditions}
		group by gle.account
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.account: (flt(r.ps_no), flt(r.ps_co)) for r in rows}


def get_account_meta(accounts):
	"""{account: (account_number, account_name)} để sort theo số hiệu TT99."""
	if not accounts:
		return {}
	rows = frappe.get_all(
		"Account",
		filters={"name": ["in", list(accounts)]},
		fields=["name", "account_number", "account_name"],
	)
	return {r["name"]: (r.get("account_number") or "", r.get("account_name") or r["name"]) for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = get_openings(filters)
	totals = get_period_totals(filters)

	accounts = set(openings) | set(totals)
	meta = get_account_meta(accounts)

	data = []
	tot = {"du_dau_no": 0.0, "du_dau_co": 0.0, "ps_no": 0.0, "ps_co": 0.0, "du_cuoi_no": 0.0, "du_cuoi_co": 0.0}
	for account in sorted(accounts, key=lambda a: meta.get(a, ("", ""))[0] or a):
		opening = flt(openings.get(account, 0.0))
		ps_no, ps_co = totals.get(account, (0.0, 0.0))
		closing = opening + ps_no - ps_co
		if not opening and not ps_no and not ps_co:
			continue
		row = {
			"account": account,
			"account_name": meta.get(account, ("", account))[1],
			"du_dau_no": opening if opening > 0 else None,
			"du_dau_co": -opening if opening < 0 else None,
			"ps_no": ps_no or None,
			"ps_co": ps_co or None,
			"du_cuoi_no": closing if closing > 0 else None,
			"du_cuoi_co": -closing if closing < 0 else None,
			"currency": currency,
		}
		data.append(row)
		for key in tot:
			tot[key] += flt(row.get(key))

	if data:
		total_row = {"account_name": _("TỔNG CỘNG"), "currency": currency, "bold": 1}
		total_row.update(tot)
		data.append(total_row)
	return data
