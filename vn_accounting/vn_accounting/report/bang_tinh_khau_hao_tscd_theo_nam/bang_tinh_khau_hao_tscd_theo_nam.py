# -*- coding: utf-8 -*-
"""Bảng tính khấu hao TSCĐ theo năm (MISA) — Script Report trên Asset.

Nguồn BA: docs/MISA_Report_Catalog.md nhóm "Tài sản, CCDC"
(báo cáo MISA "Bảng tính khấu hao TSCĐ theo năm").

Mỗi Asset (docstatus=1, company) CÓ lịch khấu hao (Asset Depreciation Schedule
docstatus=1) một dòng, số liệu theo NĂM được chọn:
  Mã TS | Tên TS | Nguyên giá (purchase_amount — ERPNext v16 KHÔNG có
  gross_purchase_amount) | KH lũy kế đầu năm (Σ depreciation_amount các dòng lịch
  schedule_date < 01/01) | KH trong năm (Σ dòng lịch trong năm) | Đã book trong năm
  (Σ dòng lịch trong năm có journal_entry) | Giá trị còn lại cuối năm
  (= Nguyên giá - KH lũy kế đầu năm - KH trong năm). Dòng "Cộng" cuối.

Lưu ý: KH lũy kế đầu năm chỉ tính từ các dòng Depreciation Schedule — asset cũ có
hao mòn lũy kế phát sinh NGOÀI lịch (trước khi khai báo vào hệ thống) không được
cộng vào đây. 1 query duy nhất GROUP BY asset.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not cint(filters.get("year")):
		# FE ReportViewer gửi from_date/to_date (không có year) → lấy năm của to_date;
		# không có gì → năm hiện hành.
		if filters.get("to_date"):
			filters.year = cint(str(getdate(filters.to_date))[:4])
		else:
			filters.year = cint(nowdate()[:4])
	filters.year = cint(filters.year)
	if not (1900 <= filters.year <= 2200):
		frappe.throw(_("Năm không hợp lệ"))


def get_columns():
	return [
		{"fieldname": "ma_ts", "label": _("Mã tài sản"), "fieldtype": "Link", "options": "Asset", "width": 150},
		{"fieldname": "ten_ts", "label": _("Tên tài sản"), "fieldtype": "Data", "width": 220},
		{"fieldname": "nguyen_gia", "label": _("Nguyên giá"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "kh_luy_ke_dau_nam", "label": _("KH lũy kế đầu năm"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "kh_trong_nam", "label": _("KH trong năm"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "da_book_trong_nam", "label": _("Đã ghi sổ trong năm"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "gia_tri_con_lai_cuoi_nam", "label": _("Giá trị còn lại cuối năm"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_entries(filters):
	"""1 query: Asset (docstatus=1, company) join lịch khấu hao (ADS docstatus=1)
	+ dòng con Depreciation Schedule, gộp CASE theo mốc năm — GROUP BY asset."""
	year_start = "%04d-01-01" % filters.year
	year_end = "%04d-12-31" % filters.year
	return frappe.db.sql(
		"""
		SELECT
			a.name AS ma_ts,
			a.asset_name AS ten_ts,
			a.purchase_amount AS nguyen_gia,
			IFNULL(SUM(CASE WHEN ds.schedule_date < %(year_start)s
				THEN ds.depreciation_amount ELSE 0 END), 0) AS kh_luy_ke_dau_nam,
			IFNULL(SUM(CASE WHEN ds.schedule_date BETWEEN %(year_start)s AND %(year_end)s
				THEN ds.depreciation_amount ELSE 0 END), 0) AS kh_trong_nam,
			IFNULL(SUM(CASE WHEN ds.schedule_date BETWEEN %(year_start)s AND %(year_end)s
					AND IFNULL(ds.journal_entry, '') != ''
				THEN ds.depreciation_amount ELSE 0 END), 0) AS da_book_trong_nam
		FROM `tabAsset Depreciation Schedule` ads
		INNER JOIN `tabAsset` a ON a.name = ads.asset
		INNER JOIN `tabDepreciation Schedule` ds
			ON ds.parent = ads.name AND ds.parenttype = 'Asset Depreciation Schedule'
		WHERE a.company = %(company)s
			AND a.docstatus = 1
			AND ads.docstatus = 1
		GROUP BY a.name, a.asset_name, a.purchase_amount
		ORDER BY a.name
		""",
		{
			"company": filters.company,
			"year_start": year_start,
			"year_end": year_end,
		},
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	entries = get_entries(filters)

	data = []
	t_nguyen_gia = t_dau_nam = t_trong_nam = t_book = t_con_lai = 0.0
	for row in entries:
		nguyen_gia = flt(row.nguyen_gia)
		dau_nam = flt(row.kh_luy_ke_dau_nam)
		trong_nam = flt(row.kh_trong_nam)
		da_book = flt(row.da_book_trong_nam)
		con_lai = nguyen_gia - dau_nam - trong_nam
		t_nguyen_gia += nguyen_gia
		t_dau_nam += dau_nam
		t_trong_nam += trong_nam
		t_book += da_book
		t_con_lai += con_lai
		data.append(
			{
				"ma_ts": row.ma_ts,
				"ten_ts": row.ten_ts,
				"nguyen_gia": nguyen_gia,
				"kh_luy_ke_dau_nam": dau_nam,
				"kh_trong_nam": trong_nam,
				"da_book_trong_nam": da_book,
				"gia_tri_con_lai_cuoi_nam": con_lai,
				"currency": currency,
			}
		)

	data.append(
		{
			"ten_ts": _("Cộng"),
			"nguyen_gia": t_nguyen_gia,
			"kh_luy_ke_dau_nam": t_dau_nam,
			"kh_trong_nam": t_trong_nam,
			"da_book_trong_nam": t_book,
			"gia_tri_con_lai_cuoi_nam": t_con_lai,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
