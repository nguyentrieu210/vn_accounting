# -*- coding: utf-8 -*-
"""Tình hình phân bổ chi phí trả trước — CPTT (MISA mục 8, nhóm CPTT).

Nguồn: Vietnam Prepaid Expense (docstatus=1) + chứng từ phân bổ Vietnam Tool
Allocation Entry (docstatus=1, dòng source_type='Chi phí trả trước').

2 chế độ hiển thị (filter `view`, whitelist — cũng là 2 entry catalog):
- view='period' (mặc định): mỗi CPTT 1 dòng — Tổng giá trị | Số kỳ | Phân bổ
  TRONG KỲ from_date..to_date (Σ dòng phân bổ theo entry.posting_date) | Lũy kế
  đã phân bổ (allocated_value hiện hành) | Còn lại | TK chi phí | Bộ phận.
- view='year': 12 cột tháng của NĂM (filter year, fallback năm to_date) theo
  (entry.year, entry.month) + Cộng năm + Lũy kế + Còn lại
  ("tình hình phân bổ CPTT theo năm").
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

VIEWS = ("period", "year")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("view"):
		filters.view = "period"
	if filters.view not in VIEWS:
		frappe.throw(_("Chế độ xem không hợp lệ: {0}").format(frappe.bold(filters.view)))
	if filters.view == "year":
		if not cint(filters.get("year")):
			if filters.get("to_date"):
				filters.year = cint(str(getdate(filters.to_date))[:4])
			else:
				filters.year = cint(nowdate()[:4])
		filters.year = cint(filters.year)
		if not (1900 <= filters.year <= 2200):
			frappe.throw(_("Năm không hợp lệ"))
	else:
		if not filters.get("to_date"):
			filters.to_date = nowdate()


def get_columns(filters):
	columns = [
		{"fieldname": "ma_cptt", "label": _("Mã CPTT"), "fieldtype": "Link", "options": "Vietnam Prepaid Expense", "width": 140},
		{"fieldname": "ten_cptt", "label": _("Tên khoản chi phí trả trước"), "fieldtype": "Data", "width": 220},
		{"fieldname": "ngay_bat_dau", "label": _("Ngày bắt đầu"), "fieldtype": "Date", "width": 105},
		{"fieldname": "tong_gia_tri", "label": _("Tổng giá trị"), "fieldtype": "Currency", "options": "currency", "width": 125},
		{"fieldname": "so_ky", "label": _("Số kỳ"), "fieldtype": "Int", "width": 60},
	]
	if filters.view == "year":
		for m in range(1, 13):
			columns.append(
				{"fieldname": "t%d" % m, "label": _("Tháng {0}").format(m), "fieldtype": "Currency", "options": "currency", "width": 105}
			)
		columns.append(
			{"fieldname": "cong_nam", "label": _("Cộng năm {0}").format(filters.year), "fieldtype": "Currency", "options": "currency", "width": 125}
		)
	else:
		columns.append(
			{"fieldname": "pb_trong_ky", "label": _("Phân bổ trong kỳ"), "fieldtype": "Currency", "options": "currency", "width": 135}
		)
	columns += [
		{"fieldname": "luy_ke", "label": _("Lũy kế đã phân bổ"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "con_lai", "label": _("Còn lại"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "tk_chi_phi", "label": _("TK chi phí"), "fieldtype": "Link", "options": "Account", "width": 150},
		{"fieldname": "bo_phan", "label": _("Bộ phận"), "fieldtype": "Link", "options": "Cost Center", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_allocations(filters):
	"""view=year → {cptt: {month: amount}} của năm; view=period → {cptt: amount trong kỳ}."""
	if filters.view == "year":
		rows = frappe.db.sql(
			"""
			SELECT l.source_document AS src, e.month AS month, SUM(l.amount) AS amount
			FROM `tabVietnam Tool Allocation Line` l
			INNER JOIN `tabVietnam Tool Allocation Entry` e
				ON e.name = l.parent AND l.parenttype = 'Vietnam Tool Allocation Entry'
			WHERE e.docstatus = 1
				AND e.company = %(company)s
				AND e.year = %(year)s
				AND l.source_type = 'Chi phí trả trước'
			GROUP BY l.source_document, e.month
			""",
			{"company": filters.company, "year": filters.year},
			as_dict=1,
		)
		out = {}
		for r in rows:
			out.setdefault(r.src, {})[cint(r.month)] = flt(r.amount)
		return out

	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions = " AND e.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	rows = frappe.db.sql(
		"""
		SELECT l.source_document AS src, SUM(l.amount) AS amount
		FROM `tabVietnam Tool Allocation Line` l
		INNER JOIN `tabVietnam Tool Allocation Entry` e
			ON e.name = l.parent AND l.parenttype = 'Vietnam Tool Allocation Entry'
		WHERE e.docstatus = 1
			AND e.company = %(company)s
			AND e.posting_date <= %(to_date)s
			AND l.source_type = 'Chi phí trả trước'
			{conditions}
		GROUP BY l.source_document
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.src: flt(r.amount) for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	allocations = get_allocations(filters)

	expenses = frappe.get_all(
		"Vietnam Prepaid Expense",
		filters={"company": filters.company, "docstatus": 1},
		fields=[
			"name", "expense_name", "start_date", "total_value", "allocation_periods",
			"allocated_value", "remaining_value", "expense_account", "cost_center",
		],
		order_by="start_date asc, name asc",
	)

	data = []
	totals = {"tong_gia_tri": 0.0, "luy_ke": 0.0, "con_lai": 0.0, "pb_trong_ky": 0.0, "cong_nam": 0.0}
	month_totals = {"t%d" % m: 0.0 for m in range(1, 13)}
	for exp in expenses:
		row = {
			"ma_cptt": exp.name,
			"ten_cptt": exp.expense_name,
			"ngay_bat_dau": exp.start_date,
			"tong_gia_tri": flt(exp.total_value),
			"so_ky": cint(exp.allocation_periods),
			"luy_ke": flt(exp.allocated_value),
			"con_lai": flt(exp.remaining_value),
			"tk_chi_phi": exp.expense_account,
			"bo_phan": exp.cost_center,
			"currency": currency,
		}
		if filters.view == "year":
			months = allocations.get(exp.name) or {}
			cong_nam = 0.0
			for m in range(1, 13):
				amount = flt(months.get(m))
				row["t%d" % m] = amount
				month_totals["t%d" % m] += amount
				cong_nam += amount
			row["cong_nam"] = cong_nam
			totals["cong_nam"] += cong_nam
		else:
			row["pb_trong_ky"] = flt(allocations.get(exp.name))
			totals["pb_trong_ky"] += row["pb_trong_ky"]
		totals["tong_gia_tri"] += row["tong_gia_tri"]
		totals["luy_ke"] += row["luy_ke"]
		totals["con_lai"] += row["con_lai"]
		data.append(row)

	if data:
		total_row = {
			"ten_cptt": _("Cộng"),
			"tong_gia_tri": totals["tong_gia_tri"],
			"luy_ke": totals["luy_ke"],
			"con_lai": totals["con_lai"],
			"currency": currency,
			"bold": 1,
		}
		if filters.view == "year":
			total_row.update(month_totals)
			total_row["cong_nam"] = totals["cong_nam"]
		else:
			total_row["pb_trong_ky"] = totals["pb_trong_ky"]
		data.append(total_row)
	return data
