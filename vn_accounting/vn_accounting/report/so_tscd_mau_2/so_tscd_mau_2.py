# -*- coding: utf-8 -*-
"""Sổ tài sản cố định — mẫu 2 (MISA mục 9 "Sổ TSCĐ (mẫu 2)").

Biến thể S21-DN: GROUP theo NHÓM TSCĐ (asset_category) + theo dõi cả phần GHI
GIẢM. Mỗi nhóm 1 dòng header đậm, mỗi Asset (docstatus=1) 1 dòng:
	Mã TS | Tên TS | Ngày sử dụng | Số kỳ KH | Nguyên giá (purchase_amount —
	v16 KHÔNG có gross_purchase_amount) | Hao mòn lũy kế ĐÃ GHI SỔ đến to_date
	(khấu hao đầu kỳ khai báo opening_accumulated_depreciation + Σ dòng lịch
	Depreciation Schedule có journal_entry, schedule_date ≤ to_date) | Giá trị
	còn lại | Ngày ghi giảm (disposal_date) | Trạng thái.
Cộng nhóm + TỔNG CỘNG. Asset đã ghi giảm (Scrapped/Sold) vẫn liệt kê (có ngày
ghi giảm) để đúng tính chất sổ theo dõi tăng giảm — không cộng vào tổng nếu
đã ghi giảm TRƯỚC to_date.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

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
		{"fieldname": "ma_ts", "label": _("Mã TS / Nhóm TS"), "fieldtype": "Data", "width": 220},
		{"fieldname": "ten_ts", "label": _("Tên tài sản"), "fieldtype": "Data", "width": 200},
		{"fieldname": "ngay_su_dung", "label": _("Ngày sử dụng"), "fieldtype": "Date", "width": 105},
		{"fieldname": "so_ky_kh", "label": _("Số kỳ KH"), "fieldtype": "Int", "width": 80},
		{"fieldname": "nguyen_gia", "label": _("Nguyên giá"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "hao_mon", "label": _("Hao mòn lũy kế"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "con_lai", "label": _("Giá trị còn lại"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "ngay_ghi_giam", "label": _("Ngày ghi giảm"), "fieldtype": "Date", "width": 105},
		{"fieldname": "trang_thai", "label": _("Trạng thái"), "fieldtype": "Data", "width": 110},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _booked_depreciation(filters):
	"""{asset: Σ depreciation_amount đã ghi sổ (có JE) đến to_date}."""
	rows = frappe.db.sql(
		"""
		SELECT a.name AS asset, IFNULL(SUM(ds.depreciation_amount), 0) AS amount
		FROM `tabAsset Depreciation Schedule` ads
		INNER JOIN `tabAsset` a ON a.name = ads.asset
		INNER JOIN `tabDepreciation Schedule` ds
			ON ds.parent = ads.name AND ds.parenttype = 'Asset Depreciation Schedule'
		WHERE a.company = %(company)s
			AND a.docstatus = 1
			AND ads.docstatus = 1
			AND ds.schedule_date <= %(to_date)s
			AND IFNULL(ds.journal_entry, '') != ''
		GROUP BY a.name
		""",
		{"company": filters.company, "to_date": filters.to_date},
		as_dict=1,
	)
	return {r.asset: flt(r.amount) for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	booked = _booked_depreciation(filters)
	to_date = getdate(filters.to_date)

	assets = frappe.get_all(
		"Asset",
		filters={
			"company": filters.company,
			"docstatus": 1,
			"available_for_use_date": ("<=", filters.to_date),
		},
		fields=[
			"name", "asset_name", "asset_category", "available_for_use_date",
			"purchase_amount", "opening_accumulated_depreciation",
			"total_number_of_depreciations", "disposal_date", "status",
		],
		order_by="asset_category asc, available_for_use_date asc, name asc",
	)

	groups = {}
	for a in assets:
		groups.setdefault(a.asset_category or "", []).append(a)

	data = []
	g_ng = g_hm = g_cl = 0.0
	for category in sorted(groups, key=lambda k: (k == "", k)):
		data.append({"ma_ts": category or _("(Chưa phân nhóm)"), "bold": 1, "currency": currency})
		s_ng = s_hm = s_cl = 0.0
		for a in groups[category]:
			nguyen_gia = flt(a.purchase_amount)
			hao_mon = flt(a.opening_accumulated_depreciation) + flt(booked.get(a.name))
			con_lai = nguyen_gia - hao_mon
			disposed = (
				a.status in DISPOSED_STATUSES
				and a.disposal_date
				and getdate(a.disposal_date) <= to_date
			)
			if not disposed:
				s_ng += nguyen_gia
				s_hm += hao_mon
				s_cl += con_lai
			data.append(
				{
					"ma_ts": a.name,
					"ten_ts": a.asset_name,
					"ngay_su_dung": a.available_for_use_date,
					"so_ky_kh": cint(a.total_number_of_depreciations),
					"nguyen_gia": nguyen_gia,
					"hao_mon": hao_mon,
					"con_lai": con_lai,
					"ngay_ghi_giam": a.disposal_date if a.status in DISPOSED_STATUSES else None,
					"trang_thai": a.status,
					"currency": currency,
				}
			)
		data.append(
			{
				"ten_ts": _("Cộng nhóm"),
				"nguyen_gia": s_ng,
				"hao_mon": s_hm,
				"con_lai": s_cl,
				"currency": currency,
				"bold": 1,
			}
		)
		g_ng += s_ng
		g_hm += s_hm
		g_cl += s_cl

	if data:
		data.append(
			{
				"ten_ts": _("TỔNG CỘNG (đang sử dụng)"),
				"nguyen_gia": g_ng,
				"hao_mon": g_hm,
				"con_lai": g_cl,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
