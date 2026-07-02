# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""B01-DN — Bảng cân đối kế toán (Báo cáo tình hình tài chính) Thông tư 200.

Data-driven qua Vietnam Financial Statement Template (fs_engine):
- Số cuối kỳ  = số dư các TK đến hết ngày "Đến ngày".
- Số đầu năm = số dư đến hết ngày liền trước ngày bắt đầu năm tài chính.
Mapping chỉ tiêu ↔ TK là DRAFT — cần kế toán trưởng xác nhận."""

import datetime

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

from vn_accounting.vn_accounting.report import fs_engine

INDENT = " " * 4


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))

	to_date = getdate(filters.get("to_date") or nowdate())
	# Không chọn mẫu → lấy mẫu mặc định theo chế độ kế toán của Company
	# (vn_accounting_standard: TT99/2025 → TT99, TT200/2014 → TT200, fallback TT200)
	template = filters.get("template") or fs_engine.get_default_template("B01-DN", filters.company)
	_validate_template_type(template)
	opening_date = add_days(_fiscal_year_start(filters.company, to_date), -1)

	periods = [
		{"key": "so_cuoi_ky", "mode": "balance", "to_date": to_date},
		{"key": "so_dau_nam", "mode": "balance", "to_date": opening_date},
	]
	rows = fs_engine.compute_statement(template, filters.company, periods)

	data = []
	for row in rows:
		data.append(
			{
				"chi_tieu": (INDENT * (row["indent"] or 0)) + (row["chi_tieu"] or ""),
				"ma_so": row["ma_so"],
				"thuyet_minh": row["thuyet_minh"],
				"so_cuoi_ky": row["so_cuoi_ky"],
				"so_dau_nam": row["so_dau_nam"],
				"bold": row["is_bold"],
			}
		)
	return get_columns(), data


def get_columns():
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 380},
		{"fieldname": "ma_so", "label": _("Mã số"), "fieldtype": "Data", "width": 80},
		{"fieldname": "thuyet_minh", "label": _("Thuyết minh"), "fieldtype": "Data", "width": 100},
		{"fieldname": "so_cuoi_ky", "label": _("Số cuối kỳ"), "fieldtype": "Currency", "width": 160},
		{"fieldname": "so_dau_nam", "label": _("Số đầu năm"), "fieldtype": "Currency", "width": 160},
	]


def _validate_template_type(template):
	statement_type = frappe.db.get_value(
		"Vietnam Financial Statement Template", template, "statement_type"
	)
	if statement_type != "B01-DN":
		frappe.throw(_("Mẫu {0} không phải mẫu B01-DN (loại hiện tại: {1})").format(template, statement_type))


def _fiscal_year_start(company, to_date):
	"""Ngày bắt đầu năm tài chính chứa to_date (fallback: 1/1 dương lịch)."""
	try:
		from erpnext.accounts.utils import get_fiscal_year

		return getdate(get_fiscal_year(to_date, company=company)[1])
	except Exception:
		return datetime.date(getdate(to_date).year, 1, 1)
