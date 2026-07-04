# -*- coding: utf-8 -*-
"""Tình hình thực hiện ngân sách (MISA mục 14 — Ngân sách).

MỘT report engine phủ cả 3 báo cáo MISA nhóm Ngân sách qua filter `scope`
(whitelist — 3 entry catalog preset):
	scope = all      → Tình hình thực hiện ngân sách (mọi TK có ngân sách)
	scope = revenue  → Tình hình thực hiện doanh thu so với kế hoạch (TK Income)
	scope = expense  → Tình hình chi phí thực tế so với kế hoạch (TK Expense)

Kế hoạch: Budget (ERPNext, docstatus<2) của company theo NĂM TÀI CHÍNH
(filter fiscal_year, fallback FY chứa to_date/hôm nay). ERPNext v16 Budget PHẲNG
(account/budget_amount trên doc); bản cũ child `tabBudget Account` — dò
get_meta().has_field, cộng dồn theo TK (gộp mọi cost center/project).

Thực tế: phát sinh GL trong khoảng ngày của fiscal year — TK root_type Income
lấy Có−Nợ, còn lại Nợ−Có. Cột: TK | Tên | Loại | Ngân sách năm | Thực tế |
Chênh lệch (NS − TT) | % thực hiện. Dòng TỔNG CỘNG cuối.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

SCOPES = {"all": None, "revenue": ("Income",), "expense": ("Expense",)}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("scope"):
		filters.scope = "all"
	if filters.scope not in SCOPES:
		frappe.throw(_("Phạm vi không hợp lệ: {0}").format(frappe.bold(filters.scope)))
	if not filters.get("fiscal_year"):
		anchor = getdate(filters.get("to_date") or nowdate())
		fy = frappe.db.sql(
			"""
			SELECT name FROM `tabFiscal Year`
			WHERE year_start_date <= %(d)s AND year_end_date >= %(d)s AND disabled = 0
			ORDER BY year_start_date DESC LIMIT 1
			""",
			{"d": anchor},
			as_dict=1,
		)
		if not fy:
			frappe.throw(_("Không tìm thấy Năm tài chính chứa ngày {0}").format(anchor))
		filters.fiscal_year = fy[0].name
	dates = frappe.db.get_value(
		"Fiscal Year", filters.fiscal_year, ["year_start_date", "year_end_date"], as_dict=True
	)
	if not dates:
		frappe.throw(_("Năm tài chính {0} không tồn tại").format(filters.fiscal_year))
	filters.year_start = dates.year_start_date
	filters.year_end = dates.year_end_date


def get_columns():
	return [
		{"fieldname": "tai_khoan", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 230},
		{"fieldname": "ten_tk", "label": _("Tên tài khoản"), "fieldtype": "Data", "width": 200},
		{"fieldname": "loai", "label": _("Loại"), "fieldtype": "Data", "width": 100},
		{"fieldname": "ngan_sach", "label": _("Ngân sách năm"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "thuc_te", "label": _("Thực tế"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "chenh_lech", "label": _("Chênh lệch (NS − TT)"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "pct", "label": _("% thực hiện"), "fieldtype": "Percent", "width": 100},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _budget_by_account(filters):
	"""{account: Σ budget_amount} các Budget docstatus<2 của company + fiscal year.
	Meta-defensive: v16 flat (account/budget_amount trên doc, from/to_fiscal_year);
	bản cũ child tabBudget Account + fiscal_year."""
	meta = frappe.get_meta("Budget")
	is_flat = meta.has_field("budget_amount") and not meta.has_field("accounts")
	uses_from_to = meta.has_field("from_fiscal_year")

	if uses_from_to:
		fy_cond = "b.from_fiscal_year <= %(fy)s AND IFNULL(NULLIF(b.to_fiscal_year, ''), b.from_fiscal_year) >= %(fy)s"
	else:
		fy_cond = "b.fiscal_year = %(fy)s"
	params = {"company": filters.company, "fy": filters.fiscal_year}

	if is_flat:
		rows = frappe.db.sql(
			"""
			SELECT b.account AS account, SUM(b.budget_amount) AS amount
			FROM `tabBudget` b
			WHERE b.docstatus < 2 AND b.company = %(company)s AND {fy_cond}
			GROUP BY b.account
			""".format(fy_cond=fy_cond),
			params,
			as_dict=1,
		)
	else:
		rows = frappe.db.sql(
			"""
			SELECT ba.account AS account, SUM(ba.budget_amount) AS amount
			FROM `tabBudget Account` ba
			INNER JOIN `tabBudget` b ON b.name = ba.parent AND ba.parenttype = 'Budget'
			WHERE b.docstatus < 2 AND b.company = %(company)s AND {fy_cond}
			GROUP BY ba.account
			""".format(fy_cond=fy_cond),
			params,
			as_dict=1,
		)
	return {r.account: flt(r.amount) for r in rows if r.account}


def _actual_by_account(filters, accounts):
	"""{account: PS thuần trong năm tài chính} — Income: Có−Nợ, khác: Nợ−Có."""
	if not accounts:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT gle.account AS account, acc.root_type AS root_type,
			IFNULL(SUM(gle.debit - gle.credit), 0) AS net_debit
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date BETWEEN %(year_start)s AND %(year_end)s
			AND gle.account IN %(accounts)s
		GROUP BY gle.account, acc.root_type
		""",
		{
			"company": filters.company,
			"year_start": filters.year_start,
			"year_end": filters.year_end,
			"accounts": tuple(accounts),
		},
		as_dict=1,
	)
	out = {}
	for r in rows:
		net = flt(r.net_debit)
		out[r.account] = -net if r.root_type == "Income" else net
	return out


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	budgets = _budget_by_account(filters)
	if not budgets:
		return []

	acc_meta = {
		r.name: r
		for r in frappe.get_all(
			"Account",
			filters={"name": ("in", list(budgets))},
			fields=["name", "account_name", "root_type"],
		)
	}
	allowed_roots = SCOPES[filters.scope]
	accounts = [
		a for a in budgets
		if not allowed_roots or (acc_meta.get(a) and acc_meta[a].root_type in allowed_roots)
	]
	actuals = _actual_by_account(filters, accounts)

	root_labels = {"Income": _("Doanh thu"), "Expense": _("Chi phí"), "Asset": _("Tài sản"), "Liability": _("Nợ phải trả"), "Equity": _("Vốn")}
	data = []
	t_ns = t_tt = 0.0
	for account in sorted(accounts):
		meta = acc_meta.get(account) or frappe._dict()
		ngan_sach = flt(budgets[account])
		thuc_te = flt(actuals.get(account))
		t_ns += ngan_sach
		t_tt += thuc_te
		data.append(
			{
				"tai_khoan": account,
				"ten_tk": meta.get("account_name"),
				"loai": root_labels.get(meta.get("root_type"), meta.get("root_type")),
				"ngan_sach": ngan_sach,
				"thuc_te": thuc_te,
				"chenh_lech": ngan_sach - thuc_te,
				"pct": (thuc_te / ngan_sach * 100.0) if ngan_sach else None,
				"currency": currency,
			}
		)

	if data:
		data.append(
			{
				"ten_tk": _("TỔNG CỘNG"),
				"ngan_sach": t_ns,
				"thuc_te": t_tt,
				"chenh_lech": t_ns - t_tt,
				"pct": (t_tt / t_ns * 100.0) if t_ns else None,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
