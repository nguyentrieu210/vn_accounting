# -*- coding: utf-8 -*-
"""Đối chiếu sổ tài sản với sổ cái (MISA mục 9/15 — báo cáo đối chiếu).

So sổ TSCĐ (Asset docstatus=1) với sổ cái tại to_date:
- NGUYÊN GIÁ: Σ purchase_amount các Asset đang theo dõi (available_for_use_date
  ≤ to_date, loại tài sản đã ghi giảm disposal_date ≤ to_date)  ⟷  dư NỢ các
  TK 211% (TSCĐ hữu hình — COA TT99, gồm cả 212/213 nếu muốn soi rộng thì xem
  cột số hiệu; báo cáo này đối chiếu đúng 211).
- HAO MÒN LŨY KẾ: opening_accumulated_depreciation + Σ dòng lịch khấu hao ĐÃ
  ghi sổ (journal_entry, schedule_date ≤ to_date) của các Asset trên  ⟷  dư CÓ
  TK 214%.
Kết cấu: Chỉ tiêu | Sổ tài sản | Sổ cái | Chênh lệch.

GHI CHÚ: Asset đã ghi giảm loại khỏi sổ TS (bút toán ghi giảm đã đưa nguyên
giá/hao mòn ra khỏi 211/214). Hao mòn khai báo đầu kỳ (opening) giả định đã có
số dư 214 tương ứng từ bút toán khai báo đầu kỳ.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

DISPOSED_STATUSES = ("Scrapped", "Sold")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 300},
		{"fieldname": "so_tai_san", "label": _("Sổ tài sản"), "fieldtype": "Currency", "options": "currency", "width": 170},
		{"fieldname": "so_cai", "label": _("Sổ cái"), "fieldtype": "Currency", "options": "currency", "width": 170},
		{"fieldname": "chenh_lech", "label": _("Chênh lệch"), "fieldtype": "Currency", "options": "currency", "width": 170},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _asset_side(filters):
	"""(Σ nguyên giá, Σ hao mòn lũy kế đã ghi sổ) các Asset đang theo dõi tại to_date."""
	to_date = getdate(filters.to_date)
	assets = frappe.get_all(
		"Asset",
		filters={
			"company": filters.company,
			"docstatus": 1,
			"available_for_use_date": ("<=", filters.to_date),
		},
		fields=[
			"name", "purchase_amount", "opening_accumulated_depreciation",
			"disposal_date", "status",
		],
	)
	live = [
		a
		for a in assets
		if not (
			a.status in DISPOSED_STATUSES
			and a.disposal_date
			and getdate(a.disposal_date) <= to_date
		)
	]
	if not live:
		return 0.0, 0.0

	booked_rows = frappe.db.sql(
		"""
		SELECT ads.asset AS asset, IFNULL(SUM(ds.depreciation_amount), 0) AS amount
		FROM `tabAsset Depreciation Schedule` ads
		INNER JOIN `tabDepreciation Schedule` ds
			ON ds.parent = ads.name AND ds.parenttype = 'Asset Depreciation Schedule'
		WHERE ads.docstatus = 1
			AND ads.asset IN %(assets)s
			AND ds.schedule_date <= %(to_date)s
			AND IFNULL(ds.journal_entry, '') != ''
		GROUP BY ads.asset
		""",
		{"assets": tuple(a.name for a in live), "to_date": filters.to_date},
		as_dict=1,
	)
	booked = {r.asset: flt(r.amount) for r in booked_rows}

	nguyen_gia = sum(flt(a.purchase_amount) for a in live)
	hao_mon = sum(
		flt(a.opening_accumulated_depreciation) + flt(booked.get(a.name)) for a in live
	)
	return nguyen_gia, hao_mon


def _gl_balance(filters, prefix, credit_side=False):
	"""Số dư GL các TK account_number LIKE prefix% đến to_date (prefix whitelist nội bộ)."""
	assert prefix in ("211", "214")  # whitelist — không nội suy input người dùng
	row = frappe.db.sql(
		"""
		SELECT IFNULL(SUM(gle.debit - gle.credit), 0) AS balance
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(to_date)s
			AND acc.account_number LIKE %(prefix)s
		""",
		{"company": filters.company, "to_date": filters.to_date, "prefix": prefix + "%"},
		as_dict=1,
	)
	balance = flt(row[0].balance) if row else 0.0
	return -balance if credit_side else balance


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	nguyen_gia_ts, hao_mon_ts = _asset_side(filters)
	du_no_211 = _gl_balance(filters, "211")
	du_co_214 = _gl_balance(filters, "214", credit_side=True)

	rows = [
		{
			"chi_tieu": _("Nguyên giá TSCĐ (⟷ dư Nợ TK 211)"),
			"so_tai_san": nguyen_gia_ts,
			"so_cai": du_no_211,
			"chenh_lech": nguyen_gia_ts - du_no_211,
			"currency": currency,
			"bold": 1,
		},
		{
			"chi_tieu": _("Hao mòn lũy kế (⟷ dư Có TK 214)"),
			"so_tai_san": hao_mon_ts,
			"so_cai": du_co_214,
			"chenh_lech": hao_mon_ts - du_co_214,
			"currency": currency,
			"bold": 1,
		},
		{
			"chi_tieu": _("Giá trị còn lại"),
			"so_tai_san": nguyen_gia_ts - hao_mon_ts,
			"so_cai": du_no_211 - du_co_214,
			"chenh_lech": (nguyen_gia_ts - hao_mon_ts) - (du_no_211 - du_co_214),
			"currency": currency,
			"bold": 1,
		},
	]
	return rows
