# -*- coding: utf-8 -*-
"""Chi tiết giảm CCDC (MISA mục 8 — "chi tiết giảm CCDC").

Liệt kê CCDC đã GHI GIẢM: Vietnam Tool and Supplies docstatus=1 có
status = "Đã ghi giảm". Cột: Mã | Tên | Ngày ghi tăng | Nguyên giá | Đã phân bổ |
Giá trị còn lại khi giảm | Số kỳ | TK chi phí | Bộ phận | Ngày cập nhật cuối.

GHI CHÚ: doctype không có field "ngày ghi giảm" riêng — cột cuối dùng `modified`
(thời điểm chuyển trạng thái, xấp xỉ ngày ghi giảm). Lọc kỳ from_date/to_date
(nếu FE gửi) áp lên NGÀY CẬP NHẬT đó; bỏ trống → toàn bộ.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate

STATUS_WRITTEN_OFF = "Đã ghi giảm"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "ma_ccdc", "label": _("Mã CCDC"), "fieldtype": "Link", "options": "Vietnam Tool and Supplies", "width": 150},
		{"fieldname": "ten_ccdc", "label": _("Tên CCDC"), "fieldtype": "Data", "width": 200},
		{"fieldname": "ngay_ghi_tang", "label": _("Ngày ghi tăng"), "fieldtype": "Date", "width": 110},
		{"fieldname": "nguyen_gia", "label": _("Nguyên giá"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "da_phan_bo", "label": _("Đã phân bổ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "gia_tri_giam", "label": _("Giá trị còn lại khi giảm"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "so_ky", "label": _("Số kỳ"), "fieldtype": "Int", "width": 70},
		{"fieldname": "tk_chi_phi", "label": _("TK chi phí"), "fieldtype": "Link", "options": "Account", "width": 160},
		{"fieldname": "bo_phan", "label": _("Bộ phận"), "fieldtype": "Link", "options": "Cost Center", "width": 150},
		{"fieldname": "ngay_cap_nhat", "label": _("Ngày cập nhật cuối"), "fieldtype": "Date", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	tools = frappe.get_all(
		"Vietnam Tool and Supplies",
		filters={"company": filters.company, "docstatus": 1, "status": STATUS_WRITTEN_OFF},
		fields=[
			"name", "tool_name", "posting_date", "total_value", "allocation_periods",
			"allocated_value", "remaining_value", "expense_account", "cost_center", "modified",
		],
		order_by="modified asc, name asc",
	)

	data = []
	t_nguyen_gia = t_da_pb = t_giam = 0.0
	for tool in tools:
		modified_date = getdate(tool.modified) if tool.modified else None
		if filters.get("from_date") and modified_date and modified_date < getdate(filters.from_date):
			continue
		if filters.get("to_date") and modified_date and modified_date > getdate(filters.to_date):
			continue
		nguyen_gia = flt(tool.total_value)
		da_pb = flt(tool.allocated_value)
		giam = flt(tool.remaining_value)
		t_nguyen_gia += nguyen_gia
		t_da_pb += da_pb
		t_giam += giam
		data.append(
			{
				"ma_ccdc": tool.name,
				"ten_ccdc": tool.tool_name,
				"ngay_ghi_tang": tool.posting_date,
				"nguyen_gia": nguyen_gia,
				"da_phan_bo": da_pb,
				"gia_tri_giam": giam,
				"so_ky": tool.allocation_periods,
				"tk_chi_phi": tool.expense_account,
				"bo_phan": tool.cost_center,
				"ngay_cap_nhat": modified_date,
				"currency": currency,
			}
		)

	if data:
		data.append(
			{
				"ten_ccdc": _("Cộng"),
				"nguyen_gia": t_nguyen_gia,
				"da_phan_bo": t_da_pb,
				"gia_tri_giam": t_giam,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
