# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""B03-DN — Báo cáo lưu chuyển tiền tệ (phương pháp trực tiếp).

Data-driven qua Vietnam Financial Statement Template (fs_engine), giống B02-DN:
- Kỳ này  = phát sinh từ "Từ ngày" đến "Đến ngày".
- Kỳ trước = khoảng thời gian liền trước cùng độ dài với kỳ này.

Mẫu mặc định "B03-DN TT99 Truc Tiep": các dòng chi tiết thu/chi để 'Nhập tay'
(cần phân tích đối ứng phát sinh TK tiền theo nội dung), các dòng tổng dùng
'Tổng mã số'. Mapping chỉ tiêu ↔ TK là DRAFT — cần kế toán trưởng xác nhận."""

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, getdate

from vn_accounting.vn_accounting.report import fs_engine

INDENT = " " * 4


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))

	from_date = getdate(filters.from_date)
	to_date = getdate(filters.to_date)
	if from_date > to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))

	# Không chọn mẫu → lấy mẫu mặc định theo chế độ kế toán của Company
	# (vn_accounting_standard: TT99/2025 → TT99, TT200/2014 → TT200, fallback TT200)
	template = filters.get("template") or fs_engine.get_default_template("B03-DN", filters.company)
	_validate_template_type(template)

	# Kỳ trước = khoảng liền trước cùng độ dài với kỳ này
	period_days = date_diff(to_date, from_date)
	prev_to = add_days(from_date, -1)
	prev_from = add_days(prev_to, -period_days)

	periods = [
		{"key": "so_ky_nay", "mode": "period", "from_date": from_date, "to_date": to_date},
		{"key": "so_ky_truoc", "mode": "period", "from_date": prev_from, "to_date": prev_to},
	]
	rows = fs_engine.compute_statement(template, filters.company, periods)

	data = []
	for row in rows:
		data.append(
			{
				"chi_tieu": (INDENT * (row["indent"] or 0)) + (row["chi_tieu"] or ""),
				"ma_so": row["ma_so"],
				"thuyet_minh": row["thuyet_minh"],
				"so_ky_nay": row["so_ky_nay"],
				"so_ky_truoc": row["so_ky_truoc"],
				"bold": row["is_bold"],
			}
		)
	return get_columns(), data


def _validate_template_type(template):
	statement_type = frappe.db.get_value(
		"Vietnam Financial Statement Template", template, "statement_type"
	)
	if statement_type != "B03-DN":
		frappe.throw(
			_("Mẫu {0} không phải mẫu B03-DN (loại hiện tại: {1})").format(template, statement_type)
		)


def get_columns():
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 460},
		{"fieldname": "ma_so", "label": _("Mã số"), "fieldtype": "Data", "width": 80},
		{"fieldname": "thuyet_minh", "label": _("Thuyết minh"), "fieldtype": "Data", "width": 100},
		{"fieldname": "so_ky_nay", "label": _("Kỳ này"), "fieldtype": "Currency", "width": 160},
		{"fieldname": "so_ky_truoc", "label": _("Kỳ trước"), "fieldtype": "Currency", "width": 160},
	]
