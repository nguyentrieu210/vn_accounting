# -*- coding: utf-8 -*-
"""Bảng phân bổ CCDC theo năm (MISA mục 8 — "phân bổ CCDC theo năm").

Mỗi CCDC (Vietnam Tool and Supplies docstatus=1) một dòng, 12 cột tháng =
số tiền phân bổ trong tháng đó của NĂM được chọn, lấy từ chứng từ phân bổ
Vietnam Tool Allocation Entry (docstatus=1, source_type='CCDC') — cột kỳ theo
(entry.year, entry.month). Kèm Nguyên giá / Số kỳ / Cộng năm / Lũy kế đã phân bổ
(allocated_value hiện hành) / Còn lại. Dòng "Cộng" cuối.

Năm: filter `year`; FE ReportViewer chỉ gửi from_date/to_date → fallback năm của
to_date (pattern bang_tinh_khau_hao_tscd_theo_nam). Aggregate qua frappe.db.sql
tham số hóa (v16 chặn SQL function trong fields của get_all).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

MONTH_FIELDS = ["t%d" % m for m in range(1, 13)]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not cint(filters.get("year")):
		if filters.get("to_date"):
			filters.year = cint(str(getdate(filters.to_date))[:4])
		else:
			filters.year = cint(nowdate()[:4])
	filters.year = cint(filters.year)
	if not (1900 <= filters.year <= 2200):
		frappe.throw(_("Năm không hợp lệ"))


def get_columns(filters):
	columns = [
		{"fieldname": "ma_ccdc", "label": _("Mã CCDC"), "fieldtype": "Link", "options": "Vietnam Tool and Supplies", "width": 140},
		{"fieldname": "ten_ccdc", "label": _("Tên CCDC"), "fieldtype": "Data", "width": 180},
		{"fieldname": "nguyen_gia", "label": _("Nguyên giá"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "so_ky", "label": _("Số kỳ"), "fieldtype": "Int", "width": 60},
	]
	for m in range(1, 13):
		columns.append(
			{"fieldname": "t%d" % m, "label": _("Tháng {0}").format(m), "fieldtype": "Currency", "options": "currency", "width": 105}
		)
	columns += [
		{"fieldname": "cong_nam", "label": _("Cộng năm {0}").format(filters.year), "fieldtype": "Currency", "options": "currency", "width": 125},
		{"fieldname": "luy_ke", "label": _("Lũy kế đã phân bổ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "con_lai", "label": _("Còn lại"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_month_amounts(filters):
	"""{ccdc: {month: amount}} — Σ dòng phân bổ CCDC theo tháng của năm."""
	rows = frappe.db.sql(
		"""
		SELECT l.source_document AS ccdc, e.month AS month, SUM(l.amount) AS amount
		FROM `tabVietnam Tool Allocation Line` l
		INNER JOIN `tabVietnam Tool Allocation Entry` e
			ON e.name = l.parent AND l.parenttype = 'Vietnam Tool Allocation Entry'
		WHERE e.docstatus = 1
			AND e.company = %(company)s
			AND e.year = %(year)s
			AND l.source_type = 'CCDC'
		GROUP BY l.source_document, e.month
		""",
		{"company": filters.company, "year": filters.year},
		as_dict=1,
	)
	out = {}
	for r in rows:
		out.setdefault(r.ccdc, {})[cint(r.month)] = flt(r.amount)
	return out


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	by_month = get_month_amounts(filters)

	tools = frappe.get_all(
		"Vietnam Tool and Supplies",
		filters={"company": filters.company, "docstatus": 1},
		fields=[
			"name", "tool_name", "total_value", "allocation_periods",
			"allocated_value", "remaining_value",
		],
		order_by="posting_date asc, name asc",
	)

	data = []
	totals = {f: 0.0 for f in MONTH_FIELDS}
	t_nguyen_gia = t_cong_nam = t_luy_ke = t_con_lai = 0.0
	for tool in tools:
		months = by_month.get(tool.name) or {}
		row = {
			"ma_ccdc": tool.name,
			"ten_ccdc": tool.tool_name,
			"nguyen_gia": flt(tool.total_value),
			"so_ky": cint(tool.allocation_periods),
			"luy_ke": flt(tool.allocated_value),
			"con_lai": flt(tool.remaining_value),
			"currency": currency,
		}
		cong_nam = 0.0
		for m in range(1, 13):
			amount = flt(months.get(m))
			row["t%d" % m] = amount
			totals["t%d" % m] += amount
			cong_nam += amount
		row["cong_nam"] = cong_nam
		data.append(row)
		t_nguyen_gia += row["nguyen_gia"]
		t_cong_nam += cong_nam
		t_luy_ke += row["luy_ke"]
		t_con_lai += row["con_lai"]

	if data:
		total_row = {
			"ten_ccdc": _("Cộng"),
			"nguyen_gia": t_nguyen_gia,
			"cong_nam": t_cong_nam,
			"luy_ke": t_luy_ke,
			"con_lai": t_con_lai,
			"currency": currency,
			"bold": 1,
		}
		total_row.update(totals)
		data.append(total_row)
	return data
