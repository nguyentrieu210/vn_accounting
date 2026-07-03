# -*- coding: utf-8 -*-
"""Sổ theo dõi công cụ dụng cụ (CCDC) — Script Report phân bổ chi phí trả trước TK 242.

Theo dõi từng CCDC ghi tăng: nguyên giá, số kỳ phân bổ, giá trị đã phân bổ và giá trị còn lại.
Nguồn: Vietnam Tool and Supplies (docstatus = 1), lọc theo Công ty.
Cột: Mã CCDC | Tên CCDC | Ngày ghi tăng | Nguyên giá | Số kỳ | Đã phân bổ | Còn lại | TK chi phí | Bộ phận.
Dòng tổng cộng nguyên giá / đã phân bổ / còn lại. Sắp theo Ngày ghi tăng.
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


def get_columns():
	return [
		{
			"fieldname": "name",
			"label": _("Mã CCDC"),
			"fieldtype": "Link",
			"options": "Vietnam Tool and Supplies",
			"width": 150,
		},
		{"fieldname": "tool_name", "label": _("Tên CCDC"), "fieldtype": "Data", "width": 200},
		{"fieldname": "posting_date", "label": _("Ngày ghi tăng"), "fieldtype": "Date", "width": 120},
		{"fieldname": "total_value", "label": _("Nguyên giá"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "allocation_periods", "label": _("Số kỳ"), "fieldtype": "Int", "width": 80},
		{"fieldname": "allocated_value", "label": _("Đã phân bổ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "remaining_value", "label": _("Còn lại"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{
			"fieldname": "expense_account",
			"label": _("TK chi phí"),
			"fieldtype": "Link",
			"options": "Account",
			"width": 160,
		},
		{
			"fieldname": "cost_center",
			"label": _("Bộ phận"),
			"fieldtype": "Link",
			"options": "Cost Center",
			"width": 160,
		},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	tools = frappe.get_all(
		"Vietnam Tool and Supplies",
		filters={"company": filters.company, "docstatus": 1},
		fields=[
			"name",
			"tool_name",
			"posting_date",
			"total_value",
			"allocation_periods",
			"allocated_value",
			"remaining_value",
			"expense_account",
			"cost_center",
		],
		order_by="posting_date asc",
	)

	data = []
	t_total = t_allocated = t_remaining = 0.0
	for tool in tools:
		total_value = flt(tool.total_value)
		allocated_value = flt(tool.allocated_value)
		remaining_value = flt(tool.remaining_value)
		t_total += total_value
		t_allocated += allocated_value
		t_remaining += remaining_value
		data.append(
			{
				"name": tool.name,
				"tool_name": tool.tool_name,
				"posting_date": tool.posting_date,
				"total_value": total_value,
				"allocation_periods": tool.allocation_periods,
				"allocated_value": allocated_value,
				"remaining_value": remaining_value,
				"expense_account": tool.expense_account,
				"cost_center": tool.cost_center,
				"currency": currency,
			}
		)

	data.append(
		{
			"tool_name": _("Cộng"),
			"total_value": t_total,
			"allocated_value": t_allocated,
			"remaining_value": t_remaining,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
