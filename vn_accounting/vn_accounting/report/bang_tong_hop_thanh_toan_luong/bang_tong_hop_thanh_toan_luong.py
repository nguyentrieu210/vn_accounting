# -*- coding: utf-8 -*-
"""Bảng tổng hợp thanh toán tiền lương (MISA mục 10 — Bảng TH thanh toán tiền lương).

Nguồn: Vietnam Salary Sheet (docstatus=1, posting_date trong kỳ) — mỗi dòng
nhân viên (Vietnam Salary Sheet Line) 1 dòng báo cáo, kèm cột Kỳ lương
(tháng/năm bảng lương):
	Kỳ lương | Bảng lương | NV | Tên NV | Lương | Phụ cấp | Tổng thu nhập |
	BH trừ lương (insurance_employee_amount) | Thuế TNCN | Khấu trừ khác |
	Thực lĩnh. Dòng TỔNG CỘNG cuối.

GHI CHÚ MISA: catalog tách "Bảng lương cố định" và "Bảng lương thời gian" —
phân hệ lương app chỉ có MỘT loại bảng lương (nhập gross + phụ cấp, không chấm
công), nên CẢ HAI mẫu catalog cùng trỏ report này (2 entry, cùng số liệu).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate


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
		{"fieldname": "ky_luong", "label": _("Kỳ lương"), "fieldtype": "Data", "width": 90},
		{"fieldname": "bang_luong", "label": _("Bảng lương"), "fieldtype": "Link", "options": "Vietnam Salary Sheet", "width": 150},
		{"fieldname": "nhan_vien", "label": _("Nhân viên"), "fieldtype": "Link", "options": "Employee", "width": 130},
		{"fieldname": "ten_nv", "label": _("Tên nhân viên"), "fieldtype": "Data", "width": 180},
		{"fieldname": "luong", "label": _("Lương"), "fieldtype": "Currency", "options": "currency", "width": 125},
		{"fieldname": "phu_cap", "label": _("Phụ cấp"), "fieldtype": "Currency", "options": "currency", "width": 115},
		{"fieldname": "tong_thu_nhap", "label": _("Tổng thu nhập"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "bao_hiem_nv", "label": _("BH trừ lương"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "thue_tncn", "label": _("Thuế TNCN"), "fieldtype": "Currency", "options": "currency", "width": 115},
		{"fieldname": "khau_tru_khac", "label": _("Khấu trừ khác"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "thuc_linh", "label": _("Thực lĩnh"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions = " AND s.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	return frappe.db.sql(
		"""
		SELECT
			s.name AS bang_luong, s.month AS month, s.year AS year,
			l.employee, l.employee_name,
			l.gross_amount, l.allowance_amount, l.insurance_employee_amount,
			l.pit_amount, l.other_deduction, l.net_amount
		FROM `tabVietnam Salary Sheet Line` l
		INNER JOIN `tabVietnam Salary Sheet` s
			ON s.name = l.parent AND l.parenttype = 'Vietnam Salary Sheet'
		WHERE s.docstatus = 1
			AND s.company = %(company)s
			AND s.posting_date <= %(to_date)s
			{conditions}
		ORDER BY s.year, s.month, s.name, l.idx
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	rows = get_rows(filters)

	data = []
	tot = {k: 0.0 for k in ("luong", "phu_cap", "tong_thu_nhap", "bao_hiem_nv", "thue_tncn", "khau_tru_khac", "thuc_linh")}
	for r in rows:
		luong = flt(r.gross_amount)
		phu_cap = flt(r.allowance_amount)
		row = {
			"ky_luong": "%02d/%s" % (cint(r.month), r.year),
			"bang_luong": r.bang_luong,
			"nhan_vien": r.employee,
			"ten_nv": r.employee_name,
			"luong": luong,
			"phu_cap": phu_cap,
			"tong_thu_nhap": luong + phu_cap,
			"bao_hiem_nv": flt(r.insurance_employee_amount),
			"thue_tncn": flt(r.pit_amount),
			"khau_tru_khac": flt(r.other_deduction),
			"thuc_linh": flt(r.net_amount),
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
