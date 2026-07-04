# -*- coding: utf-8 -*-
"""Sổ theo dõi CCDC theo đơn vị sử dụng (MISA mục 8).

Như Sổ theo dõi CCDC nhưng GROUP theo Bộ phận (cost_center — field thật trên
Vietnam Tool and Supplies): mỗi bộ phận 1 dòng header đậm + các CCDC thuộc bộ
phận + dòng cộng nhóm; CCDC không gán bộ phận gom vào nhóm "(Chưa gán bộ phận)".
Dòng TỔNG CỘNG cuối. Filter cost_center tùy chọn để soi 1 bộ phận.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "ma_ccdc", "label": _("Mã CCDC / Bộ phận"), "fieldtype": "Data", "width": 220},
		{"fieldname": "ten_ccdc", "label": _("Tên CCDC"), "fieldtype": "Data", "width": 200},
		{"fieldname": "ngay_ghi_tang", "label": _("Ngày ghi tăng"), "fieldtype": "Date", "width": 110},
		{"fieldname": "nguyen_gia", "label": _("Nguyên giá"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "so_ky", "label": _("Số kỳ"), "fieldtype": "Int", "width": 70},
		{"fieldname": "da_phan_bo", "label": _("Đã phân bổ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "con_lai", "label": _("Còn lại"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "trang_thai", "label": _("Trạng thái"), "fieldtype": "Data", "width": 120},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	tool_filters = {"company": filters.company, "docstatus": 1}
	if filters.get("cost_center"):
		tool_filters["cost_center"] = filters.cost_center

	tools = frappe.get_all(
		"Vietnam Tool and Supplies",
		filters=tool_filters,
		fields=[
			"name", "tool_name", "posting_date", "total_value", "allocation_periods",
			"allocated_value", "remaining_value", "cost_center", "status",
		],
		order_by="cost_center asc, posting_date asc, name asc",
	)

	# Gom theo bộ phận (cost_center) — None gom nhóm riêng cuối danh sách
	groups = {}
	for tool in tools:
		groups.setdefault(tool.cost_center or "", []).append(tool)

	data = []
	g_total = g_alloc = g_remain = 0.0
	for cc in sorted(groups, key=lambda k: (k == "", k)):
		rows = groups[cc]
		data.append({"ma_ccdc": cc or _("(Chưa gán bộ phận)"), "bold": 1, "currency": currency})
		s_total = s_alloc = s_remain = 0.0
		for tool in rows:
			total_value = flt(tool.total_value)
			allocated = flt(tool.allocated_value)
			remaining = flt(tool.remaining_value)
			s_total += total_value
			s_alloc += allocated
			s_remain += remaining
			data.append(
				{
					"ma_ccdc": tool.name,
					"ten_ccdc": tool.tool_name,
					"ngay_ghi_tang": tool.posting_date,
					"nguyen_gia": total_value,
					"so_ky": tool.allocation_periods,
					"da_phan_bo": allocated,
					"con_lai": remaining,
					"trang_thai": tool.status,
					"currency": currency,
				}
			)
		data.append(
			{
				"ten_ccdc": _("Cộng bộ phận"),
				"nguyen_gia": s_total,
				"da_phan_bo": s_alloc,
				"con_lai": s_remain,
				"currency": currency,
				"bold": 1,
			}
		)
		g_total += s_total
		g_alloc += s_alloc
		g_remain += s_remain

	if data:
		data.append(
			{
				"ten_ccdc": _("TỔNG CỘNG"),
				"nguyen_gia": g_total,
				"da_phan_bo": g_alloc,
				"con_lai": g_remain,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
