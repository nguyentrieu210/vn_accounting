# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API phân hệ Tiền lương (Vietnam Salary Sheet) — bảng lương đơn giản kiểu MISA.

Ba endpoint đọc cho SPA /kt (màn module Tiền lương + modal Lập bảng lương):
- get_payroll_defaults(company): nhân viên đang làm việc + TK chi phí lương leaf
  gợi ý (642/641/627) + tỷ lệ bảo hiểm mặc định để FE dựng form.
- list_salary_sheets(company, limit): danh sách bảng lương gần đây (kèm số NV
  mỗi bảng) cho tab "Bảng lương" — company bỏ trống thì lấy mọi company user
  được đọc (cùng ngữ nghĩa misc.get_asset_summary).
- get_salary_sheet(name): chi tiết 1 bảng lương + các dòng lương (FE hiện số
  chứng từ / JE sau khi ghi sổ).

Mọi endpoint gọi require_accounting_read ở dòng đầu. Đọc bằng frappe.get_all /
frappe.db.sql server-side (né field-permission v16 — pattern api/misc.py,
api/asset_ccdc.py). Việc GHI (insert/submit) đi qua /api/resource +
frappe.client.submit theo role permission chuẩn của DocType.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from vn_accounting.api.advance import _leaf_account
from vn_accounting.api.asset_ccdc import _leaf_accounts
from vn_accounting.api.guards import require_accounting_read
from vn_accounting.vn_accounting.doctype.vietnam_salary_sheet.vietnam_salary_sheet import (
	DEFAULT_INSURANCE_COMPANY_RATE,
	DEFAULT_INSURANCE_EMPLOYEE_RATE,
)


@frappe.whitelist()
def get_payroll_defaults(company):
	"""Danh mục để FE dựng form Lập bảng lương.

	Returns:
		{
			employees:        [{name, employee_name}],                 # NV Active của company
			expense_accounts: [{name, account_number, account_name}],  # 642/641/627 leaf
			cost_centers:     [{name}],
			default_expense_account: <name|None>,                      # leaf 642 đầu tiên
			default_cost_center:     <name|None>,
			insurance_company_rate:  21.5,                             # % BH DN đóng mặc định
			insurance_employee_rate: 10.5,                             # % BH trừ lương NV mặc định
		}
	"""
	require_accounting_read(company)

	employees = frappe.get_all(
		"Employee",
		filters={"company": company, "status": "Active"},
		fields=["name", "employee_name"],
		order_by="employee_name, name",
	)

	expense_accounts = _leaf_accounts(company, "642", "641", "627")
	cost_centers = frappe.get_all(
		"Cost Center",
		filters={"company": company, "is_group": 0, "disabled": 0},
		fields=["name"],
		order_by="name",
	)

	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	return {
		"employees": employees,
		"expense_accounts": expense_accounts,
		"cost_centers": cost_centers,
		# Ưu tiên 642 (chi phí quản lý) — cùng thứ tự resolve của controller
		"default_expense_account": _leaf_account(company, "642", "641", "627"),
		"default_cost_center": default_cc,
		"insurance_company_rate": DEFAULT_INSURANCE_COMPANY_RATE,
		"insurance_employee_rate": DEFAULT_INSURANCE_EMPLOYEE_RATE,
	}


@frappe.whitelist()
def list_salary_sheets(company=None, limit=50):
	"""Danh sách Vietnam Salary Sheet gần đây (mọi trạng thái, trừ đã xóa).

	Returns list [{name, posting_date, month, year, total_gross, total_allowance,
	total_net, employee_count, status, docstatus, journal_entry}] sắp
	posting_date giảm dần. company bỏ trống → mọi company user được đọc.
	"""
	require_accounting_read(company) if company else require_accounting_read()
	limit = min(max(cint(limit) or 50, 1), 500)

	filters = {"company": company} if company else {}
	rows = frappe.get_all(
		"Vietnam Salary Sheet",
		filters=filters,
		fields=[
			"name",
			"company",
			"posting_date",
			"month",
			"year",
			"total_gross",
			"total_allowance",
			"total_net",
			"status",
			"docstatus",
			"journal_entry",
		],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)

	# Số nhân viên mỗi bảng — đếm child table 1 lượt (GROUP BY parent)
	counts = {}
	names = [r["name"] for r in rows]
	if names:
		for c in frappe.db.sql(
			"""
			SELECT parent, COUNT(*) AS cnt
			FROM `tabVietnam Salary Sheet Line`
			WHERE parent IN %(names)s
			GROUP BY parent
			""",
			{"names": names},
			as_dict=True,
		):
			counts[c.parent] = cint(c.cnt)

	for r in rows:
		r["total_gross"] = flt(r.get("total_gross"))
		r["total_allowance"] = flt(r.get("total_allowance"))
		r["total_net"] = flt(r.get("total_net"))
		r["employee_count"] = counts.get(r["name"], 0)
	return rows


@frappe.whitelist()
def get_salary_sheet(name):
	"""Chi tiết 1 bảng lương + các dòng lương — FE hiện số chứng từ/JE sau ghi sổ."""
	require_accounting_read()
	if not name:
		frappe.throw(_("Thiếu tham số name."))
	company = frappe.db.get_value("Vietnam Salary Sheet", name, "company")
	if not company:
		frappe.throw(_("Không tìm thấy bảng lương {0}.").format(name))
	require_accounting_read(company)

	doc = frappe.get_doc("Vietnam Salary Sheet", name)
	return {
		"name": doc.name,
		"company": doc.company,
		"posting_date": doc.posting_date,
		"month": cint(doc.month),
		"year": cint(doc.year),
		"salary_expense_account": doc.salary_expense_account,
		"cost_center": doc.cost_center,
		"insurance_company_rate": flt(doc.insurance_company_rate),
		"insurance_employee_rate": flt(doc.insurance_employee_rate),
		"total_gross": flt(doc.total_gross),
		"total_allowance": flt(doc.total_allowance),
		"total_insurance_company": flt(doc.total_insurance_company),
		"total_insurance_employee": flt(doc.total_insurance_employee),
		"total_pit": flt(doc.total_pit),
		"total_other_deduction": flt(doc.total_other_deduction),
		"total_net": flt(doc.total_net),
		"status": doc.status,
		"docstatus": doc.docstatus,
		"journal_entry": doc.journal_entry,
		"lines": [
			{
				"employee": l.employee,
				"employee_name": l.employee_name,
				"gross_amount": flt(l.gross_amount),
				"allowance_amount": flt(l.allowance_amount),
				"insurance_base": flt(l.insurance_base),
				"insurance_company_amount": flt(l.insurance_company_amount),
				"insurance_employee_amount": flt(l.insurance_employee_amount),
				"pit_amount": flt(l.pit_amount),
				"other_deduction": flt(l.other_deduction),
				"net_amount": flt(l.net_amount),
			}
			for l in doc.lines
		],
	}
