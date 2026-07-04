# -*- coding: utf-8 -*-
"""Báo cáo tổng hợp lương nhân viên (MISA mục 10 — "BC tổng hợp lương nhân viên").

Tổng hợp NHIỀU KỲ lương theo từng nhân viên: mỗi Employee 1 dòng, cộng dồn các
bảng lương Vietnam Salary Sheet (docstatus=1) có posting_date trong kỳ lọc:
	NV | Tên | Số kỳ lương | Lương | Phụ cấp | BH DN đóng | BH trừ lương |
	Thuế TNCN | Khấu trừ khác | Thực lĩnh. Dòng TỔNG CỘNG cuối.

v16 chặn aggregate trong fields của frappe.get_all → frappe.db.sql tham số hóa.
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
	if not filters.get("to_date"):
		filters.to_date = nowdate()


def get_columns():
	return [
		{"fieldname": "nhan_vien", "label": _("Nhân viên"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "ten_nv", "label": _("Tên nhân viên"), "fieldtype": "Data", "width": 190},
		{"fieldname": "so_ky", "label": _("Số kỳ lương"), "fieldtype": "Int", "width": 90},
		{"fieldname": "luong", "label": _("Lương"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "phu_cap", "label": _("Phụ cấp"), "fieldtype": "Currency", "options": "currency", "width": 115},
		{"fieldname": "bh_dn", "label": _("BH DN đóng"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "bh_nv", "label": _("BH trừ lương"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "thue_tncn", "label": _("Thuế TNCN"), "fieldtype": "Currency", "options": "currency", "width": 115},
		{"fieldname": "khau_tru_khac", "label": _("Khấu trừ khác"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "thuc_linh", "label": _("Thực lĩnh"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " AND s.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("employee"):
		conditions += " AND l.employee = %(employee)s"
		params["employee"] = filters.employee
	return frappe.db.sql(
		"""
		SELECT
			l.employee,
			MAX(l.employee_name) AS employee_name,
			COUNT(DISTINCT s.name) AS so_ky,
			SUM(l.gross_amount) AS luong,
			SUM(l.allowance_amount) AS phu_cap,
			SUM(l.insurance_company_amount) AS bh_dn,
			SUM(l.insurance_employee_amount) AS bh_nv,
			SUM(l.pit_amount) AS thue_tncn,
			SUM(l.other_deduction) AS khau_tru_khac,
			SUM(l.net_amount) AS thuc_linh
		FROM `tabVietnam Salary Sheet Line` l
		INNER JOIN `tabVietnam Salary Sheet` s
			ON s.name = l.parent AND l.parenttype = 'Vietnam Salary Sheet'
		WHERE s.docstatus = 1
			AND s.company = %(company)s
			AND s.posting_date <= %(to_date)s
			{conditions}
		GROUP BY l.employee
		ORDER BY employee_name, l.employee
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	rows = get_rows(filters)

	data = []
	tot = {k: 0.0 for k in ("luong", "phu_cap", "bh_dn", "bh_nv", "thue_tncn", "khau_tru_khac", "thuc_linh")}
	for r in rows:
		row = {
			"nhan_vien": r.employee,
			"ten_nv": r.employee_name,
			"so_ky": r.so_ky,
			"luong": flt(r.luong),
			"phu_cap": flt(r.phu_cap),
			"bh_dn": flt(r.bh_dn),
			"bh_nv": flt(r.bh_nv),
			"thue_tncn": flt(r.thue_tncn),
			"khau_tru_khac": flt(r.khau_tru_khac),
			"thuc_linh": flt(r.thuc_linh),
			"currency": currency,
		}
		data.append(row)
		for k in tot:
			tot[k] += row[k]

	if data:
		total_row = {"ten_nv": _("TỔNG CỘNG"), "currency": currency, "bold": 1}
		total_row.update(tot)
		data.append(total_row)
	return data
