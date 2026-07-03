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

Ba endpoint GHI cho nghiệp vụ THANH TOÁN bảng lương ĐÃ GHI SỔ (docstatus=1):
- get_salary_settlement_status(salary_sheet): tổng thực lĩnh / BH phải nộp (338)
  / TNCN (3335) TÍNH LẠI từ từng dòng NV + trạng thái đã/chưa chi từng khoản.
- pay_salary(salary_sheet, paid_from, posting_date): JE Nợ 334 TỪNG NV (party
  Employee) / Có 111|112 = tổng thực lĩnh; đánh dấu vn_salary_paid + link JE,
  chặn chi 2 lần.
- pay_statutory(salary_sheet, paid_from, kind, posting_date, fund): kind='insurance'
  → JE Nợ 3383/3384/3386 (tách quỹ BHXH/BHYT/BHTN) / Có 112 (tổng BH DN+NV);
  kind='pit' → JE Nợ 3335 / Có 112 (tổng TNCN); kind='kpcd' → JE Nợ 3382 / Có 112
  (tổng KPCĐ phần DN — quỹ công đoàn riêng, cờ vn_kpcd_paid). fund='bhxh'|'bhyt'|'bhtn'
  nộp riêng 1 quỹ (không đặt cờ), fund=None nộp tất cả (đặt cờ vn_insurance_paid);
  fund=None với insurance CHỈ gồm 3383/3384/3386, KPCĐ nộp riêng qua kind='kpcd'.
  posting_date tùy chọn (mặc định = posting_date bảng lương). Bỏ qua khi số tiền 0.

Mọi endpoint gọi require_accounting_read ở dòng đầu. Đọc bằng frappe.get_all /
frappe.db.sql server-side (né field-permission v16 — pattern api/misc.py,
api/asset_ccdc.py). Việc GHI bảng lương (insert/submit) đi qua /api/resource +
frappe.client.submit theo role permission chuẩn của DocType; JE thanh toán tạo
trực tiếp qua code (ignore_permissions + ignore_vn_books_closing như api/payment.py).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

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


# ---------------------------------------------------------------------------
# THANH TOÁN bảng lương đã ghi sổ: chi trả lương + nộp nghĩa vụ (BH / TNCN)
# ---------------------------------------------------------------------------

#: Loại nghĩa vụ nộp hộ NSNN / cơ quan BHXH / tổ chức công đoàn — Nợ TK trung gian
#: / Có 112 (tiền). 'kpcd' = kinh phí công đoàn (Nợ 3382) — quỹ công đoàn riêng.
_STATUTORY_KINDS = ("insurance", "pit", "kpcd")


def _load_submitted_sheet(salary_sheet):
	"""Đọc bảng lương ĐÃ GHI SỔ (docstatus=1) + guard company; throw nếu sai.

	Trả frappe Document (đã guard require_accounting_read theo company của bảng).
	Mọi endpoint thanh toán chỉ chạy trên bảng đã ghi sổ — nháp/đã hủy bị chặn.
	"""
	if not salary_sheet:
		frappe.throw(_("Thiếu tham số bảng lương."))
	company = frappe.db.get_value("Vietnam Salary Sheet", salary_sheet, "company")
	if not company:
		frappe.throw(_("Không tìm thấy bảng lương {0}.").format(salary_sheet))
	require_accounting_read(company)

	doc = frappe.get_doc("Vietnam Salary Sheet", salary_sheet)
	if doc.docstatus != 1:
		frappe.throw(
			_("Bảng lương {0} chưa ghi sổ (hoặc đã hủy) — không thể thanh toán.").format(
				salary_sheet
			)
		)
	return doc


def _recompute_settlement_amounts(doc):
	"""Tính LẠI các tổng cần cho thanh toán từ TỪNG DÒNG NV (không tin số tổng trên
	bảng). Trả dict:
		- net_by_employee: {employee: thực lĩnh}  (chỉ NV thực lĩnh > 0)
		- total_net:       tổng thực lĩnh
		- total_insurance: tổng BH phải nộp = BH DN + BH NV (Nợ 3383+3384+3386 khi nộp)
		- fund_bhxh / fund_bhyt / fund_bhtn: tổng từng quỹ (DN + NV) — P2 tách quỹ
		- total_kpcd:      tổng KPCĐ phần DN (Nợ 3382 khi nộp) — quỹ công đoàn riêng
		- total_pit:       tổng TNCN đã khấu trừ (Nợ 3335 khi nộp)
	"""
	net_by_employee = {}
	total_net = 0.0
	total_insurance = 0.0
	fund_bhxh = 0.0
	fund_bhyt = 0.0
	fund_bhtn = 0.0
	total_kpcd = 0.0
	total_pit = 0.0
	for l in doc.lines:
		net = flt(l.net_amount, 2)
		if net > 0:
			# Cộng dồn theo NV (controller đã chặn trùng NV nhưng vẫn cộng an toàn)
			net_by_employee[l.employee] = flt(net_by_employee.get(l.employee, 0.0) + net, 2)
			total_net = flt(total_net + net, 2)
		total_insurance = flt(
			total_insurance + flt(l.insurance_company_amount) + flt(l.insurance_employee_amount), 2
		)
		# Cột từng quỹ (bhxh_amount/... đã gộp DN + NV do controller P2 tính).
		fund_bhxh = flt(fund_bhxh + flt(l.get("bhxh_amount")), 2)
		fund_bhyt = flt(fund_bhyt + flt(l.get("bhyt_amount")), 2)
		fund_bhtn = flt(fund_bhtn + flt(l.get("bhtn_amount")), 2)
		# KPCĐ (3382) — chỉ phần DN, quỹ công đoàn riêng (không gộp vào total_insurance)
		total_kpcd = flt(total_kpcd + flt(l.get("kpcd_amount")), 2)
		total_pit = flt(total_pit + flt(l.pit_amount), 2)

	# Bảng lương CŨ (trước P2, cột quỹ = 0 sau migrate) → tổng quỹ không khớp tổng BH:
	# dồn toàn bộ bảo hiểm vào quỹ BHXH (3383) để nộp all vẫn cân, không mất số.
	if abs(flt(fund_bhxh + fund_bhyt + fund_bhtn, 2) - flt(total_insurance)) > 0.01:
		fund_bhxh = flt(total_insurance)
		fund_bhyt = 0.0
		fund_bhtn = 0.0

	return {
		"net_by_employee": net_by_employee,
		"total_net": total_net,
		"total_insurance": total_insurance,
		"fund_bhxh": fund_bhxh,
		"fund_bhyt": fund_bhyt,
		"fund_bhtn": fund_bhtn,
		"total_kpcd": total_kpcd,
		"total_pit": total_pit,
	}


def _resolve_cash_account(company, paid_from):
	"""TK tiền (111/112) leaf để chi/nộp. Truyền paid_from → validate; bỏ trống →
	tự tra 112 (ngân hàng) rồi 111 (tiền mặt). Throw tiếng Việt nếu không hợp lệ."""
	if paid_from:
		acc = frappe.db.get_value(
			"Account", paid_from, ["company", "is_group", "account_number"], as_dict=True
		)
		if not acc:
			frappe.throw(_("Tài khoản chi tiền {0} không tồn tại.").format(paid_from))
		if acc.company != company:
			frappe.throw(
				_("Tài khoản chi tiền {0} không thuộc công ty {1}.").format(paid_from, company)
			)
		if acc.is_group:
			frappe.throw(
				_("Tài khoản chi tiền {0} là nhóm — chọn tài khoản chi tiết.").format(paid_from)
			)
		num = (acc.account_number or "").strip()
		if not (num.startswith("111") or num.startswith("112")):
			frappe.throw(
				_("Tài khoản chi tiền {0} phải là TK tiền mặt 111 hoặc tiền gửi 112.").format(
					paid_from
				)
			)
		return paid_from
	# Bỏ trống → ưu tiên TK ngân hàng 112, fallback tiền mặt 111
	account = _leaf_account(company, "112", "111")
	if not account:
		frappe.throw(
			_("Chưa có tài khoản tiền (111/112) chi tiết cho công ty {0}.").format(company)
		)
	return account


#: Map fund key → (tiền tố số hiệu ưu tiên, có fallback về 3383/338 hay không).
#: P2 — nộp bảo hiểm tách quỹ: Nợ 3383/3384/3386 riêng / Có 112.
_FUND_KEYS = ("bhxh", "bhyt", "bhtn")


def _resolve_fund_account(company, fund):
	"""Resolve leaf TK quỹ bảo hiểm theo P2 — cùng quy tắc controller ghi sổ.

	bhxh → 3383 (fallback 338 leaf); bhyt → 3384 (fallback 3383/338); bhtn → 3386
	(fallback 3383/338). Nhờ fallback, COA thiếu 3384/3386 vẫn nộp được (gộp về BHXH).
	Throw tiếng Việt nếu không có cả 3383/338.
	"""
	bhxh = _leaf_account(company, "3383", "338")
	if not bhxh:
		frappe.throw(
			_("Chưa có tài khoản 338 (3383 — BHXH) chi tiết cho công ty {0}.").format(company)
		)
	if fund == "bhxh":
		return bhxh
	if fund == "bhyt":
		return _leaf_account(company, "3384") or bhxh
	if fund == "bhtn":
		return _leaf_account(company, "3386") or bhxh
	frappe.throw(_("Quỹ bảo hiểm {0} không hợp lệ.").format(fund))


def _resolve_kpcd_account(company):
	"""Resolve leaf TK 3382 (KPCĐ — kinh phí công đoàn); fallback 338 leaf nếu COA
	thiếu 3382 — cùng quy tắc controller ghi sổ. Throw tiếng Việt nếu cả 3382/338
	đều thiếu."""
	acc = _leaf_account(company, "3382", "338")
	if not acc:
		frappe.throw(
			_("Chưa có tài khoản 3382 (KPCĐ) hoặc 338 chi tiết cho công ty {0}.").format(company)
		)
	return acc


def _default_cost_center(company):
	"""Cost center mặc định của company (để gắn lên dòng JE — không bắt buộc với TK
	111/112/334/338/3335 nhưng gắn cho nhất quán). None nếu company chưa có."""
	cc = frappe.get_cached_value("Company", company, "cost_center")
	if cc:
		return cc
	ccs = frappe.get_all(
		"Cost Center",
		filters={"company": company, "is_group": 0, "disabled": 0},
		pluck="name",
		limit=1,
	)
	return ccs[0] if ccs else None


@frappe.whitelist()
def get_salary_settlement_status(salary_sheet):
	"""Trạng thái thanh toán 1 bảng lương ĐÃ GHI SỔ — cho FE dựng modal Chi trả / nộp.

	Trả:
		{
			salary_sheet, company, month, year, posting_date,
			total_net:        <tổng thực lĩnh>,       # Nợ 334 khi chi lương
			total_insurance:  <tổng BH DN + BH NV>,   # Nợ 338 khi nộp bảo hiểm
			total_kpcd:       <tổng KPCĐ phần DN>,    # Nợ 3382 khi nộp KPCĐ (quỹ riêng)
			total_pit:        <tổng TNCN>,            # Nợ 3335 khi nộp TNCN
			salary_paid, insurance_paid, kpcd_paid, pit_paid: <bool>,  # đã chi từng khoản chưa
			salary_je, insurance_je, kpcd_je, pit_je: <name|None>,     # JE đã tạo
			cash_accounts:    [{name, account_number, account_name}],  # 111/112 leaf
			default_paid_from: <name|None>,          # 112 rồi 111
		}
	Số tiền TÍNH LẠI từ từng dòng NV (không tin số tổng lưu trên bảng).
	"""
	doc = _load_submitted_sheet(salary_sheet)
	amt = _recompute_settlement_amounts(doc)

	cash_accounts = _leaf_accounts(doc.company, "111", "112")
	default_paid_from = _leaf_account(doc.company, "112", "111")

	return {
		"salary_sheet": doc.name,
		"company": doc.company,
		"month": cint(doc.month),
		"year": cint(doc.year),
		"posting_date": doc.posting_date,
		"total_net": flt(amt["total_net"]),
		"total_insurance": flt(amt["total_insurance"]),
		# P2 — tách quỹ: FE có thể hiển thị / nộp từng quỹ (bhxh|bhyt|bhtn)
		"fund_bhxh": flt(amt["fund_bhxh"]),
		"fund_bhyt": flt(amt["fund_bhyt"]),
		"fund_bhtn": flt(amt["fund_bhtn"]),
		# KPCĐ (3382) — quỹ công đoàn riêng, nộp qua kind='kpcd' (không lẫn với BH)
		"total_kpcd": flt(amt["total_kpcd"]),
		"total_pit": flt(amt["total_pit"]),
		"salary_paid": bool(cint(doc.get("vn_salary_paid"))),
		"insurance_paid": bool(cint(doc.get("vn_insurance_paid"))),
		"kpcd_paid": bool(cint(doc.get("vn_kpcd_paid"))),
		"pit_paid": bool(cint(doc.get("vn_pit_paid"))),
		"salary_je": doc.get("vn_salary_je") or None,
		"insurance_je": doc.get("vn_insurance_je") or None,
		"kpcd_je": doc.get("vn_kpcd_je") or None,
		"pit_je": doc.get("vn_pit_je") or None,
		"cash_accounts": cash_accounts,
		"default_paid_from": default_paid_from,
	}


@frappe.whitelist()
def pay_salary(salary_sheet, paid_from=None, posting_date=None):
	"""Chi trả lương thực lĩnh cho người lao động — tạo + ghi sổ 1 Journal Entry.

	Định khoản (bảng lương đã ghi sổ Có 334 từng NV khi lập → nay tất toán 334):
		Nợ 334 TỪNG NHÂN VIÊN (party Employee) = thực lĩnh của NV đó
		  Có <paid_from: 111 hoặc 112>         = tổng thực lĩnh

	Chặn chi 2 lần (vn_salary_paid đã =1). Số tiền tính LẠI từ từng dòng NV. Đánh dấu
	vn_salary_paid=1 + vn_salary_je=<JE> sau khi ghi sổ. Trả {journal_entry, total_net}.
	"""
	doc = _load_submitted_sheet(salary_sheet)
	if cint(doc.get("vn_salary_paid")):
		frappe.throw(
			_("Bảng lương {0} đã chi trả lương (bút toán {1}) — không chi lần 2.").format(
				doc.name, doc.get("vn_salary_je") or "?"
			)
		)

	amt = _recompute_settlement_amounts(doc)
	net_by_employee = amt["net_by_employee"]
	total_net = flt(amt["total_net"])
	if total_net <= 0:
		frappe.throw(_("Tổng thực lĩnh của bảng lương {0} bằng 0 — không cần chi.").format(doc.name))

	liability = _leaf_account(doc.company, "334")
	if not liability:
		frappe.throw(
			_("Chưa có tài khoản 334 (Phải trả người lao động) chi tiết cho công ty {0}.").format(
				doc.company
			)
		)
	cash_account = _resolve_cash_account(doc.company, paid_from)
	cost_center = _default_cost_center(doc.company)
	pdate = posting_date or doc.posting_date or nowdate()

	accounts = []
	# Nợ 334 từng NV (party Employee bắt buộc — TK 334 account_type Payable)
	for employee, net in sorted(net_by_employee.items()):
		emp_name = frappe.db.get_value("Employee", employee, "employee_name") or employee
		row = {
			"account": liability,
			"debit_in_account_currency": flt(net, 2),
			"party_type": "Employee",
			"party": employee,
			"user_remark": _("Chi lương {0} ({1})").format(emp_name, employee),
		}
		if cost_center:
			row["cost_center"] = cost_center
		accounts.append(row)
	# Có 111/112 = tổng thực lĩnh
	credit_row = {"account": cash_account, "credit_in_account_currency": total_net}
	if cost_center:
		credit_row["cost_center"] = cost_center
	accounts.append(credit_row)

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = doc.company
	je.posting_date = pdate
	je.user_remark = _("Chi trả lương tháng {0}/{1} — bảng lương {2}").format(
		doc.month, doc.year, doc.name
	)
	for row in accounts:
		je.append("accounts", row)
	je.flags.ignore_permissions = True
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	doc.db_set({"vn_salary_paid": 1, "vn_salary_je": je.name})
	return {"journal_entry": je.name, "total_net": total_net}


@frappe.whitelist()
def pay_statutory(salary_sheet, paid_from=None, kind="insurance", posting_date=None, fund=None):
	"""Nộp nghĩa vụ khấu trừ trên bảng lương đã ghi sổ — bảo hiểm, thuế TNCN hoặc KPCĐ.

	kind='insurance': Nợ 3383/3384/3386 (từng quỹ, tổng BH DN + BH NV) / Có <paid_from 112|111>.
	kind='pit':       Nợ 3335 (tổng TNCN)                              / Có <paid_from 112|111>.
	kind='kpcd':      Nợ 3382 (tổng KPCĐ phần DN)                       / Có <paid_from 112|111>.
	                  KPCĐ nộp RIÊNG (quỹ công đoàn khác cơ quan BHXH) — fund bỏ qua với kpcd.

	P2 tách quỹ (chỉ kind='insurance'):
	- fund=None (mặc định): nộp TẤT CẢ quỹ — 1 JE nhiều dòng Nợ 3383 + Nợ 3384 + Nợ 3386
	  / Có tiền = tổng bảo hiểm. Đánh dấu vn_insurance_paid=1 + link JE, chặn nộp 2 lần.
	  fund=None với insurance KHÔNG gồm KPCĐ (KPCĐ nộp qua kind='kpcd' riêng).
	- fund='bhxh'|'bhyt'|'bhtn': nộp RIÊNG 1 quỹ — Nợ TK quỹ đó / Có tiền = số quỹ đó.
	  KHÔNG đặt cờ vn_insurance_paid (vẫn còn quỹ khác) và KHÔNG ghi đè vn_insurance_je.
	  (open_issue: chưa có cờ per-quỹ nên nộp riêng lặp lại không bị chặn — dùng thận trọng.)

	posting_date: ngày ghi JE thanh toán (bỏ trống → posting_date bảng lương → nowdate).
	Số tiền tính LẠI từ từng dòng NV. Bỏ qua (không tạo JE) nếu số tiền = 0. Trả
	{journal_entry, amount, kind, fund} (journal_entry=None nếu số tiền 0 & nộp all).
	"""
	if kind not in _STATUTORY_KINDS:
		frappe.throw(
			_(
				"Loại nghĩa vụ {0} không hợp lệ — chỉ 'insurance' (bảo hiểm), 'pit' (TNCN) hoặc 'kpcd' (kinh phí công đoàn)."
			).format(kind)
		)
	doc = _load_submitted_sheet(salary_sheet)

	is_insurance = kind == "insurance"
	is_kpcd = kind == "kpcd"
	# fund (tách quỹ) chỉ áp dụng cho bảo hiểm; pit / kpcd luôn nộp trọn gói.
	fund = (fund or None) if is_insurance else None
	if fund is not None and fund not in _FUND_KEYS:
		frappe.throw(
			_("Quỹ bảo hiểm {0} không hợp lệ — chỉ 'bhxh', 'bhyt', 'bhtn' hoặc để trống (nộp tất cả).").format(
				fund
			)
		)

	if is_insurance:
		paid_field, je_field, label = "vn_insurance_paid", "vn_insurance_je", _("bảo hiểm")
	elif is_kpcd:
		paid_field, je_field, label = "vn_kpcd_paid", "vn_kpcd_je", _("kinh phí công đoàn")
	else:
		paid_field, je_field, label = "vn_pit_paid", "vn_pit_je", _("thuế TNCN")
	# Nộp riêng 1 quỹ = thanh toán từng phần → không đặt/không kiểm cờ tổng.
	mark_paid = fund is None

	if mark_paid and cint(doc.get(paid_field)):
		frappe.throw(
			_("Bảng lương {0} đã nộp {1} (bút toán {2}) — không nộp lần 2.").format(
				doc.name, label, doc.get(je_field) or "?"
			)
		)

	amt = _recompute_settlement_amounts(doc)
	if is_kpcd:
		amount = flt(amt["total_kpcd"])
	elif not is_insurance:
		amount = flt(amt["total_pit"])
	elif fund is None:
		amount = flt(amt["total_insurance"])
	else:
		amount = flt(amt["fund_" + fund])

	# Số tiền 0 → không cần bút toán. Nộp all thì đánh dấu đã xử lý (khỏi vướng nút FE);
	# nộp riêng 1 quỹ = 0 thì chỉ trả về (không có cờ per-quỹ để đặt).
	if amount <= 0:
		if mark_paid:
			doc.db_set(paid_field, 1)
		return {"journal_entry": None, "amount": 0.0, "kind": kind, "fund": fund}

	# TK Nợ: PIT = 3335; KPCĐ = 3382; bảo hiểm all = 3 quỹ (nhiều dòng); bảo hiểm 1 quỹ = TK quỹ đó.
	debit_rows = []  # [(account, amount, remark_suffix)]
	if is_kpcd:
		debit_rows.append((_resolve_kpcd_account(doc.company), amount, ""))
	elif not is_insurance:
		payable = _leaf_account(doc.company, "3335")
		if not payable:
			frappe.throw(
				_("Chưa có tài khoản 3335 (Thuế TNCN) chi tiết cho công ty {0}.").format(doc.company)
			)
		debit_rows.append((payable, amount, ""))
	elif fund is None:
		# Nộp tất cả: 1 dòng Nợ / quỹ (3383/3384/3386) = tổng quỹ đó (DN + NV).
		# _recompute_settlement_amounts đã đảm bảo tổng 3 quỹ == total_insurance (kể cả
		# bảng lương cũ đã dồn về BHXH) → JE luôn cân.
		for fk in _FUND_KEYS:
			fund_amount = flt(amt["fund_" + fk])
			if fund_amount <= 0:
				continue
			acc = _resolve_fund_account(doc.company, fk)
			debit_rows.append((acc, fund_amount, " " + fk.upper()))
	else:
		acc = _resolve_fund_account(doc.company, fund)
		debit_rows.append((acc, amount, " " + fund.upper()))

	cash_account = _resolve_cash_account(doc.company, paid_from)
	cost_center = _default_cost_center(doc.company)
	pdate = posting_date or doc.posting_date or nowdate()

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = doc.company
	je.posting_date = pdate
	je.user_remark = _("Nộp {0}{1} bảng lương tháng {2}/{3} — {4}").format(
		label, (" " + fund.upper()) if fund else "", doc.month, doc.year, doc.name
	)
	for acc, amt_row, suffix in debit_rows:
		row = {"account": acc, "debit_in_account_currency": flt(amt_row, 2)}
		if cost_center:
			row["cost_center"] = cost_center
		je.append("accounts", row)
	credit_row = {"account": cash_account, "credit_in_account_currency": flt(amount, 2)}
	if cost_center:
		credit_row["cost_center"] = cost_center
	je.append("accounts", credit_row)

	je.flags.ignore_permissions = True
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	if mark_paid:
		doc.db_set({paid_field: 1, je_field: je.name})
	return {"journal_entry": je.name, "amount": amount, "kind": kind, "fund": fund}
