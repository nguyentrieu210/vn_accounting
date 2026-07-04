# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""So sánh chi phí DỰ TOÁN (Budget) với THỰC TẾ (GL Entry) theo công trình.

Dự toán = ERPNext Budget (docstatus=1) + child Budget Account. Budget chuẩn
v16 có budget_against = Cost Center / Project (field cost_center/project) và
được Accounting Dimension bơm thêm field vietnam_cost_object (dimension Đối
tượng THCP — Budget nằm trong hooks accounting_dimension_doctypes).

Trục so sánh (filter axis — WHITELIST dict, không nội suy input vào SQL):
	axis=project     → Budget theo Project chuẩn ERPNext vs GL Entry.project
	axis=cost_object → Budget theo dimension Đối tượng THCP vs GL Entry (trục
	                   "công trình" của engine giá thành app; cần dimension đã cài)
	axis=cost_center → Budget theo Cost Center vs GL Entry.cost_center

GHI CHÚ: MISA so sánh dự toán theo CÔNG TRÌNH; app có 2 cách biểu diễn công
trình (Project chuẩn / Vietnam Cost Object) nên hỗ trợ cả 2 trục + fallback
cost_center. Lập Budget theo dimension THCP: chọn Budget Against = "Đối tượng
tập hợp chi phí" trên Budget.

Mỗi dòng = (giá trị trục, TK trong Budget Account): Dự toán | Thực tế (Nợ − Có
GL trong kỳ lọc — mặc định trọn năm tài chính của Budget) | Chênh lệch | % thực
hiện. Chỉ so các TK ĐÃ lập dự toán (thực tế ngoài dự toán không hiện — báo cáo
đối chiếu dự toán, không phải sổ chi phí).
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	company_currency,
	validate_dates,
)

#: Whitelist trục so sánh — biểu thức cột cố định trong code, an toàn SQL.
AXES = {
	"project": {
		"label": _("Công trình (Project)"),
		"budget_field": "project",
		"gl_field": "project",
		"options": "Project",
		"needs_dimension": False,
	},
	"cost_object": {
		"label": _("Đối tượng THCP"),
		"budget_field": COST_OBJECT_FIELD,
		"gl_field": COST_OBJECT_FIELD,
		"options": "Vietnam Cost Object",
		"needs_dimension": True,
	},
	"cost_center": {
		"label": _("Trung tâm chi phí"),
		"budget_field": "cost_center",
		"gl_field": "cost_center",
		"options": "Cost Center",
		"needs_dimension": False,
	},
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("fiscal_year"):
		frappe.throw(_("Vui lòng chọn Năm tài chính (năm lập dự toán)"))
	if filters.get("axis") not in AXES:
		filters.axis = "project"
	axis = AXES[filters.axis]
	if axis["needs_dimension"] and not frappe.get_meta("Budget").has_field(axis["budget_field"]):
		frappe.throw(
			_(
				"Budget chưa có chiều 'Đối tượng tập hợp chi phí' — chạy "
				"vn_accounting.setup.dimensions.create_accounting_dimensions rồi thử lại, "
				"hoặc dùng trục Công trình (Project) / Trung tâm chi phí."
			)
		)
	set_period(filters)
	validate_dates(filters)
	return get_columns(filters), get_data(filters)


def set_period(filters):
	"""Kỳ so thực tế: mặc định trọn năm tài chính của Budget, cho ghi đè from/to."""
	fy = frappe.db.get_value(
		"Fiscal Year", filters.fiscal_year, ["year_start_date", "year_end_date"], as_dict=True
	)
	if not fy:
		frappe.throw(_("Không tìm thấy Năm tài chính {0}").format(frappe.bold(filters.fiscal_year)))
	filters.from_date = filters.get("from_date") or fy.year_start_date
	filters.to_date = filters.get("to_date") or fy.year_end_date


def get_columns(filters):
	axis = AXES[filters.axis]
	return [
		{"fieldname": "axis_value", "label": axis["label"], "fieldtype": "Link", "options": axis["options"], "width": 180},
		{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 220},
		{"fieldname": "budget_name", "label": _("Bản dự toán"), "fieldtype": "Link", "options": "Budget", "width": 140},
		{"fieldname": "du_toan", "label": _("Dự toán"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "thuc_te", "label": _("Thực tế (Nợ − Có)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "chenh_lech", "label": _("Chênh lệch (TT − DT)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "ty_le", "label": _("% thực hiện"), "fieldtype": "Percent", "width": 100},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_budget_rows(filters):
	axis = AXES[filters.axis]
	field = axis["budget_field"]
	params = {"company": filters.company, "fiscal_year": filters.fiscal_year}
	conditions = ""
	if filters.get("axis_value"):
		conditions += f" and b.{field} = %(axis_value)s"
		params["axis_value"] = filters.axis_value

	# ERPNext v16 Budget là FLAT model: budget_amount + account nằm NGAY trên Budget,
	# fiscal_year tách thành from_fiscal_year/to_fiscal_year (KHÔNG còn child Budget Account).
	is_flat = frappe.db.has_column("Budget", "budget_amount") and not frappe.db.table_exists(
		"Budget Account"
	)
	if not is_flat and frappe.db.table_exists("Budget Account"):
		# đề phòng site còn schema cũ: giữ nhánh child-table
		fy_cond = (
			"b.fiscal_year = %(fiscal_year)s"
			if frappe.db.has_column("Budget", "fiscal_year")
			else "%(fiscal_year)s between b.from_fiscal_year and b.to_fiscal_year"
		)
		return frappe.db.sql(
			f"""
			select b.name as budget_name, b.{field} as axis_value,
				ba.account, sum(ba.budget_amount) as du_toan
			from `tabBudget Account` ba
			inner join `tabBudget` b on b.name = ba.parent
			where b.docstatus = 1
				and b.company = %(company)s
				and {fy_cond}
				and ifnull(b.{field}, '') != ''
				{conditions}
			group by b.name, b.{field}, ba.account
			order by b.{field}, ba.account
			""",
			params,
			as_dict=1,
		)
	return frappe.db.sql(
		f"""
		select b.name as budget_name, b.{field} as axis_value,
			b.account, sum(b.budget_amount) as du_toan
		from `tabBudget` b
		where b.docstatus = 1
			and b.company = %(company)s
			and %(fiscal_year)s between b.from_fiscal_year and b.to_fiscal_year
			and ifnull(b.{field}, '') != ''
			{conditions}
		group by b.name, b.{field}, b.account
		order by b.{field}, b.account
		""",
		params,
		as_dict=1,
	)


def get_actuals(filters, keys):
	"""{(axis_value, account): Nợ − Có GL trong kỳ} cho các cặp có trong dự toán."""
	if not keys:
		return {}
	axis = AXES[filters.axis]
	field = axis["gl_field"]
	if not frappe.get_meta("GL Entry").has_field(field):
		return {}
	params = {
		"company": filters.company,
		"from_date": filters.from_date,
		"to_date": filters.to_date,
		"axis_values": list({k[0] for k in keys}),
		"accounts": list({k[1] for k in keys}),
	}
	rows = frappe.db.sql(
		f"""
		select gle.{field} as axis_value, gle.account,
			sum(gle.debit - gle.credit) as thuc_te
		from `tabGL Entry` gle
		where gle.is_cancelled = 0
			and gle.company = %(company)s
			and gle.posting_date between %(from_date)s and %(to_date)s
			and gle.{field} in %(axis_values)s
			and gle.account in %(accounts)s
		group by gle.{field}, gle.account
		""",
		params,
		as_dict=1,
	)
	return {(r.axis_value, r.account): flt(r.thuc_te) for r in rows}


def get_data(filters):
	currency = company_currency(filters.company)
	budget_rows = get_budget_rows(filters)
	actuals = get_actuals(filters, [(r.axis_value, r.account) for r in budget_rows])

	data = []
	total_budget = total_actual = 0.0
	for r in budget_rows:
		du_toan = flt(r.du_toan)
		thuc_te = actuals.get((r.axis_value, r.account), 0.0)
		data.append(
			{
				"axis_value": r.axis_value,
				"account": r.account,
				"budget_name": r.budget_name,
				"du_toan": du_toan,
				"thuc_te": thuc_te,
				"chenh_lech": thuc_te - du_toan,
				"ty_le": flt(thuc_te / du_toan * 100.0, 2) if du_toan else 0.0,
				"currency": currency,
			}
		)
		total_budget += du_toan
		total_actual += thuc_te

	if data:
		data.append(
			{
				"account": _("TỔNG CỘNG"),
				"du_toan": total_budget,
				"thuc_te": total_actual,
				"chenh_lech": total_actual - total_budget,
				"ty_le": flt(total_actual / total_budget * 100.0, 2) if total_budget else 0.0,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
