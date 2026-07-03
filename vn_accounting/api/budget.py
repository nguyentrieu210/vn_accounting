# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Ngân sách — lập / hủy Budget (ERPNext) ngay trong SPA /kt.

Ba endpoint:
- get_budget_defaults(company): danh mục dựng form Lập ngân sách — fiscal year
  (+ gợi ý năm chứa hôm nay), cost center leaf, TK chi phí leaf (root_type
  Expense — COA TT99: 642/641/811 là NHÓM, chỉ kiểm soát được trên leaf 6421,
  6422…), project, Monthly Distribution + cờ meta (submittable, from/to fiscal
  year) để FE dựng form đúng phiên bản.
- create_budget(payload): tạo Budget server-side (insert + submit nếu doctype
  submittable) — Frappe v16 chặn field Budget (fiscal_year…) qua client API nên
  FE phải đi qua endpoint whitelist này. payload là JSON string / dict.
- cancel_budget(name): Budget nháp → xóa hẳn; đã ghi sổ → cancel (giữ vết).

Mọi endpoint gọi require_accounting_read(company) ở dòng đầu (pattern
api/guards.py). ERPNext v16: Budget dùng from_fiscal_year/to_fiscal_year (không
còn fiscal_year) — code defensive qua frappe.get_meta('Budget').has_field.
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from vn_accounting.api.guards import require_accounting_read

#: Option hợp lệ của docfield Budget (ERPNext) — chặn giá trị lạ từ FE
_ALLOWED_AGAINST = ("Cost Center", "Project")
_ALLOWED_ACTIONS = ("Stop", "Warn", "Ignore")


@frappe.whitelist()
def get_budget_defaults(company):
	"""Danh mục để FE dựng form Lập ngân sách.

	Returns:
		{
			fiscal_years:  [{name, year_start_date, year_end_date}],  # mới nhất trước
			default_fiscal_year: <name|None>,   # năm chứa ngày hôm nay (else năm đầu list)
			cost_centers:  [{name, cost_center_name}],                # leaf của company
			default_cost_center: <name|None>,   # cost center mặc định trên Company
			expense_accounts: [{name, account_number, account_name}], # leaf Expense
			projects:      [{name, project_name}],                    # dự án của company
			monthly_distributions: [{name, fiscal_year}],
			is_submittable: bool,               # Budget có submit được không (meta)
			uses_from_to_fiscal_year: bool,     # v16 from/to_fiscal_year vs fiscal_year cũ
		}
	"""
	require_accounting_read(company)

	fiscal_years = frappe.get_all(
		"Fiscal Year",
		filters={"disabled": 0},
		fields=["name", "year_start_date", "year_end_date"],
		order_by="year_start_date desc",
	)

	# Năm tài chính chứa ngày hôm nay → gợi ý mặc định cho form
	today = getdate(nowdate())
	default_fy = None
	for fy in fiscal_years:
		if getdate(fy["year_start_date"]) <= today <= getdate(fy["year_end_date"]):
			default_fy = fy["name"]
			break
	if not default_fy and fiscal_years:
		default_fy = fiscal_years[0]["name"]

	cost_centers = frappe.get_all(
		"Cost Center",
		filters={"company": company, "is_group": 0, "disabled": 0},
		fields=["name", "cost_center_name"],
		order_by="name",
	)
	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	# TK chi phí leaf (root_type Expense) — COA TT99: 642/641/811… là NHÓM,
	# ngân sách chỉ kiểm soát được trên tài khoản chi tiết (6421, 6422, 8111…)
	expense_accounts = frappe.get_all(
		"Account",
		filters={"company": company, "is_group": 0, "disabled": 0, "root_type": "Expense"},
		fields=["name", "account_number", "account_name"],
		order_by="account_number, name",
	)

	projects = frappe.get_all(
		"Project",
		filters={"company": company},
		fields=["name", "project_name"],
		order_by="name",
	)

	monthly_distributions = frappe.get_all(
		"Monthly Distribution",
		fields=["name", "fiscal_year"],
		order_by="name",
	)

	meta = frappe.get_meta("Budget")
	return {
		"fiscal_years": fiscal_years,
		"default_fiscal_year": default_fy,
		"cost_centers": cost_centers,
		"default_cost_center": default_cc,
		"expense_accounts": expense_accounts,
		"projects": projects,
		"monthly_distributions": monthly_distributions,
		"is_submittable": bool(cint(meta.is_submittable)),
		"uses_from_to_fiscal_year": bool(meta.has_field("from_fiscal_year")),
	}


def _validate_fiscal_year(fiscal_year):
	"""Năm tài chính bắt buộc + phải tồn tại. Throw tiếng Việt nếu sai."""
	if not fiscal_year:
		frappe.throw(_("Vui lòng chọn năm tài chính."))
	if not frappe.db.exists("Fiscal Year", fiscal_year):
		frappe.throw(_("Năm tài chính {0} không tồn tại.").format(fiscal_year))


def _validate_target(company, budget_against, target):
	"""Đối tượng áp ngân sách: Cost Center phải leaf + thuộc company; Project phải
	tồn tại (+ khớp company nếu Project có khai company). Throw tiếng Việt nếu sai."""
	if not target:
		frappe.throw(
			_("Vui lòng chọn {0} áp ngân sách.").format(
				_("trung tâm chi phí") if budget_against == "Cost Center" else _("dự án")
			)
		)
	if budget_against == "Cost Center":
		row = frappe.db.get_value("Cost Center", target, ["company", "is_group"], as_dict=True)
		if not row:
			frappe.throw(_("Trung tâm chi phí {0} không tồn tại.").format(target))
		if row.company != company:
			frappe.throw(
				_("Trung tâm chi phí {0} không thuộc công ty {1}.").format(target, company)
			)
		if row.is_group:
			frappe.throw(
				_("Trung tâm chi phí {0} là nhóm — chọn trung tâm chi tiết.").format(target)
			)
	else:
		row = frappe.db.get_value("Project", target, ["company"], as_dict=True)
		if not row:
			frappe.throw(_("Dự án {0} không tồn tại.").format(target))
		if row.company and row.company != company:
			frappe.throw(_("Dự án {0} không thuộc công ty {1}.").format(target, company))


def _validate_budget_accounts(company, accounts):
	"""Dòng TK ngân sách: account leaf thuộc company, budget_amount > 0, không trùng.
	Dòng trống (không account + không tiền) bị bỏ qua. Trả list đã làm sạch
	[{account, budget_amount}]; throw tiếng Việt nếu dữ liệu sai / rỗng."""
	rows = []
	seen = set()
	for r in accounts or []:
		account = ((r or {}).get("account") or "").strip()
		amount = flt((r or {}).get("budget_amount"))
		if not account and not amount:
			continue  # dòng trống FE chưa nhập — bỏ qua êm
		if not account:
			frappe.throw(_("Có dòng ngân sách chưa chọn tài khoản chi phí."))
		if amount <= 0:
			frappe.throw(
				_("Số tiền ngân sách của tài khoản {0} phải lớn hơn 0.").format(account)
			)
		if account in seen:
			frappe.throw(
				_("Tài khoản {0} bị trùng dòng — gộp số tiền vào một dòng.").format(account)
			)
		acc = frappe.db.get_value("Account", account, ["company", "is_group"], as_dict=True)
		if not acc:
			frappe.throw(_("Tài khoản {0} không tồn tại.").format(account))
		if acc.company != company:
			frappe.throw(_("Tài khoản {0} không thuộc công ty {1}.").format(account, company))
		if acc.is_group:
			frappe.throw(
				_(
					"Tài khoản {0} là tài khoản nhóm — chọn tài khoản chi tiết"
					" (COA TT99: 642/641 là nhóm, kiểm soát trên 6421, 6422…)."
				).format(account)
			)
		seen.add(account)
		rows.append({"account": account, "budget_amount": amount})
	if not rows:
		frappe.throw(_("Chưa có dòng tài khoản chi phí nào có số tiền ngân sách > 0."))
	return rows


@frappe.whitelist()
def create_budget(payload):
	"""Lập ngân sách = tạo Budget (ERPNext) server-side rồi submit (nếu submittable).

	payload (JSON string hoặc dict):
		{
			company:        <bắt buộc>,
			fiscal_year:    <bắt buộc — tên Fiscal Year>,
			budget_against: 'Cost Center' (mặc định) | 'Project',
			cost_center / project: <đối tượng áp theo budget_against>,
			action_if_annual_budget_exceeded:              'Warn'|'Stop'|'Ignore' (mặc định Warn),
			action_if_accumulated_monthly_budget_exceeded: 'Warn'|'Stop'|'Ignore' (mặc định Warn),
			monthly_distribution: <tùy chọn — tên Monthly Distribution>,
			accounts: [{account, budget_amount}],  # TK chi phí leaf + số tiền > 0
			submit: 1 (mặc định) | 0,              # 0 = chỉ cất nháp
		}

	Kiểm soát khi GHI SỔ chứng từ chi (applicable_on_booking_actual_expenses=1);
	tắt kiểm soát ở khâu Purchase Order / Material Request. Fiscal year gán
	defensive: v16 from_fiscal_year/to_fiscal_year, bản cũ fiscal_year — qua
	get_meta('Budget').has_field.

	Trả {name, docstatus, company, fiscal_year, budget_against, target,
	monthly_distribution, total_budget, account_count}.
	"""
	if isinstance(payload, str):
		try:
			payload = json.loads(payload)
		except ValueError:
			frappe.throw(_("payload không phải JSON hợp lệ."))
	payload = payload or {}

	company = payload.get("company")
	require_accounting_read(company)

	fiscal_year = payload.get("fiscal_year")
	_validate_fiscal_year(fiscal_year)

	budget_against = payload.get("budget_against") or "Cost Center"
	if budget_against not in _ALLOWED_AGAINST:
		frappe.throw(
			_("Áp ngân sách theo {0} không hợp lệ (chỉ nhận: {1}).").format(
				budget_against, ", ".join(_ALLOWED_AGAINST)
			)
		)

	target = (
		payload.get("cost_center")
		if budget_against == "Cost Center"
		else payload.get("project")
	)
	_validate_target(company, budget_against, target)

	action_annual = payload.get("action_if_annual_budget_exceeded") or "Warn"
	action_monthly = payload.get("action_if_accumulated_monthly_budget_exceeded") or "Warn"
	for action in (action_annual, action_monthly):
		if action not in _ALLOWED_ACTIONS:
			frappe.throw(
				_("Hành động khi vượt ngân sách {0} không hợp lệ (chỉ nhận: {1}).").format(
					action, ", ".join(_ALLOWED_ACTIONS)
				)
			)

	accounts = payload.get("accounts")
	if isinstance(accounts, str):
		accounts = json.loads(accounts)
	rows = _validate_budget_accounts(company, accounts)

	monthly_distribution = payload.get("monthly_distribution")
	if monthly_distribution and not frappe.db.exists(
		"Monthly Distribution", monthly_distribution
	):
		frappe.throw(_("Phân bổ theo tháng {0} không tồn tại.").format(monthly_distribution))

	meta = frappe.get_meta("Budget")
	uses_from_to = meta.has_field("from_fiscal_year")
	# ERPNext v16 đổi cấu trúc Budget: field 'account' + 'budget_amount' NẰM TRÊN DOC
	# (KHÔNG còn child table 'accounts'). Bản cũ có child accounts. Dò bằng has_field.
	is_flat = meta.has_field("budget_amount") and not meta.has_field("accounts")

	def _fiscal(doc_dict):
		if uses_from_to:
			doc_dict["from_fiscal_year"] = fiscal_year
			if meta.has_field("to_fiscal_year"):
				doc_dict["to_fiscal_year"] = fiscal_year
		elif meta.has_field("fiscal_year"):
			doc_dict["fiscal_year"] = fiscal_year

	def _target(doc_dict):
		if budget_against == "Cost Center":
			doc_dict["cost_center"] = target
		else:
			doc_dict["project"] = target

	def _controls(doc_dict):
		# Chỉ kiểm soát khi ghi sổ chứng từ chi (actual expenses) — đúng scope kế toán VN
		for fieldname, value in (
			("applicable_on_booking_actual_expenses", 1),
			("applicable_on_purchase_order", 0),
			("applicable_on_material_request", 0),
			("action_if_annual_budget_exceeded", action_annual),
			("action_if_accumulated_monthly_budget_exceeded", action_monthly),
		):
			if meta.has_field(fieldname):
				doc_dict[fieldname] = value

	do_submit = cint(payload.get("submit", 1)) and cint(meta.is_submittable)
	created = []

	if is_flat:
		# v16: mỗi TK = 1 Budget riêng (cùng kỳ + đối tượng). Nhiều dòng ⇒ nhiều Budget.
		for row in rows:
			dd = {
				"doctype": "Budget",
				"company": company,
				"budget_against": budget_against,
				"account": row["account"],
				"budget_amount": row["budget_amount"],
			}
			_fiscal(dd)
			_target(dd)
			_controls(dd)
			doc = frappe.get_doc(dd)
			doc.insert(ignore_permissions=True)
			if do_submit:
				doc.submit()
			created.append(doc)
	else:
		# Bản cũ: 1 Budget có child table accounts[{account, budget_amount}].
		dd = {
			"doctype": "Budget",
			"company": company,
			"budget_against": budget_against,
			"accounts": rows,
		}
		_fiscal(dd)
		_target(dd)
		_controls(dd)
		if monthly_distribution and meta.has_field("monthly_distribution"):
			dd["monthly_distribution"] = monthly_distribution
		doc = frappe.get_doc(dd)
		doc.insert(ignore_permissions=True)
		if do_submit:
			doc.submit()
		created.append(doc)

	return {
		"name": created[0].name,
		"names": [d.name for d in created],
		"docstatus": created[0].docstatus,
		"count": len(created),
		"company": company,
		"fiscal_year": fiscal_year,
		"budget_against": budget_against,
		"target": target,
		"monthly_distribution": monthly_distribution or None,
		"total_budget": flt(sum(r["budget_amount"] for r in rows)),
		"account_count": len(rows),
	}


@frappe.whitelist()
def cancel_budget(name):
	"""Hủy / xóa 1 Budget: nháp (docstatus 0) → XÓA hẳn; đã ghi sổ (1) → CANCEL
	giữ vết; đã hủy (2) → trả nguyên trạng. Trả {name, status}."""
	if not name or not frappe.db.exists("Budget", name):
		frappe.throw(_("Ngân sách {0} không tồn tại.").format(name))
	company = frappe.db.get_value("Budget", name, "company")
	require_accounting_read(company)

	doc = frappe.get_doc("Budget", name)
	if doc.docstatus == 0:
		frappe.delete_doc("Budget", name, ignore_permissions=True)
		return {"name": name, "status": "deleted"}
	if doc.docstatus == 1:
		doc.flags.ignore_permissions = True
		doc.cancel()
		return {"name": name, "status": "cancelled"}
	return {"name": name, "status": "already_cancelled"}
