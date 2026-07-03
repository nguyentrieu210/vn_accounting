# -*- coding: utf-8 -*-
"""Sổ tài sản cố định (S21-DN, Thông tư 200) — Script Report trên Asset.

Nguồn BA: 05_Report_Specification.md mục "Sổ tài sản cố định".
Sổ theo dõi TSCĐ — mỗi Asset (docstatus = 1) một dòng.
Cột: Mã TS | Tên TS | Nhóm TS | Ngày sử dụng | Nguyên giá |
     Hao mòn lũy kế (= Nguyên giá - Giá trị còn lại) | Giá trị còn lại | Trạng thái.
Có dòng tổng cộng cuối kỳ. Sắp theo available_for_use_date.
Nguồn: Asset (docstatus = 1) filter company (+ to_date tùy chọn, mặc định hôm nay).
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


def get_columns():
	return [
		{"fieldname": "name", "label": _("Mã tài sản"), "fieldtype": "Link", "options": "Asset", "width": 150},
		{"fieldname": "asset_name", "label": _("Tên tài sản"), "fieldtype": "Data", "width": 200},
		{"fieldname": "asset_category", "label": _("Nhóm tài sản"), "fieldtype": "Data", "width": 150},
		{"fieldname": "available_for_use_date", "label": _("Ngày sử dụng"), "fieldtype": "Date", "width": 110},
		{"fieldname": "gross_purchase_amount", "label": _("Nguyên giá"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "accumulated", "label": _("Hao mòn lũy kế"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "value_after_depreciation", "label": _("Giá trị còn lại"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "status", "label": _("Trạng thái"), "fieldtype": "Data", "width": 120},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "width": 70, "hidden": 1},
	]


def get_entries(filters):
	asset_filters = {"company": filters.company, "docstatus": 1}
	if filters.get("to_date"):
		asset_filters["available_for_use_date"] = ["<=", getdate(filters.to_date)]
	return frappe.get_all(
		"Asset",
		filters=asset_filters,
		fields=[
			"name",
			"asset_name",
			"asset_category",
			"available_for_use_date",
			"purchase_amount",
			"value_after_depreciation",
			"status",
		],
		order_by="available_for_use_date asc, name asc",
	)


def get_data(filters):
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	entries = get_entries(filters)

	data = []
	t_gross = t_accumulated = t_remaining = 0.0
	for asset in entries:
		# ERPNext v16: nguyên giá là purchase_amount (không phải gross_purchase_amount)
		gross = flt(asset.purchase_amount)
		remaining = flt(asset.value_after_depreciation)
		accumulated = gross - remaining
		t_gross += gross
		t_accumulated += accumulated
		t_remaining += remaining
		data.append(
			{
				"name": asset.name,
				"asset_name": asset.asset_name,
				"asset_category": asset.asset_category,
				"available_for_use_date": asset.available_for_use_date,
				"gross_purchase_amount": gross,
				"accumulated": accumulated,
				"value_after_depreciation": remaining,
				"status": asset.status,
				"currency": currency,
			}
		)

	data.append(
		{
			"asset_name": _("Cộng"),
			"gross_purchase_amount": t_gross,
			"accumulated": t_accumulated,
			"value_after_depreciation": t_remaining,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
