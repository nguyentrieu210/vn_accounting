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
- pay_statutory(salary_sheet, paid_from, kind): kind='insurance' → JE Nợ 338 /
  Có 112 (tổng BH DN+NV); kind='pit' → JE Nợ 3335 / Có 112 (tổng TNCN). Bỏ qua
  khi số tiền 0; đánh dấu vn_insurance_paid / vn_pit_paid + link JE.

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

#: Loại nghĩa vụ nộp hộ NSNN / cơ quan BHXH — Nợ TK trung gian / Có 112 (tiền).
_STATUTORY_KINDS = ("insurance", "pit")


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
		- total_insurance: tổng BH phải nộp = BH DN + BH NV (Nợ 338 khi nộp)
		- total_pit:       tổng TNCN đã khấu trừ (Nợ 3335 khi nộp)
	"""
	net_by_employee = {}
	total_net = 0.0
	total_insurance = 0.0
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
		total_pit = flt(total_pit + flt(l.pit_amount), 2)
	return {
		"net_by_employee": net_by_employee,
		"total_net": total_net,
		"total_insurance": total_insurance,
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
			total_pit:        <tổng TNCN>,            # Nợ 3335 khi nộp TNCN
			salary_paid, insurance_paid, pit_paid: <bool>,   # đã chi từng khoản chưa
			salary_je, insurance_je, pit_je:       <name|None>,  # JE đã tạo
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
		"total_pit": flt(amt["total_pit"]),
		"salary_paid": bool(cint(doc.get("vn_salary_paid"))),
		"insurance_paid": bool(cint(doc.get("vn_insurance_paid"))),
		"pit_paid": bool(cint(doc.get("vn_pit_paid"))),
		"salary_je": doc.get("vn_salary_je") or None,
		"insurance_je": doc.get("vn_insurance_je") or None,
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
def pay_statutory(salary_sheet, paid_from=None, kind="insurance"):
	"""Nộp nghĩa vụ khấu trừ trên bảng lương đã ghi sổ — bảo hiểm hoặc thuế TNCN.

	kind='insurance': Nợ 338 (tổng BH DN + BH NV) / Có <paid_from 112|111>.
	kind='pit':       Nợ 3335 (tổng TNCN)          / Có <paid_from 112|111>.

	Số tiền tính LẠI từ từng dòng NV. Bỏ qua (không tạo JE) nếu số tiền = 0. Chặn nộp
	2 lần (cờ vn_insurance_paid / vn_pit_paid). Đánh dấu cờ + link JE sau khi ghi sổ.
	Trả {journal_entry, amount, kind} (journal_entry=None nếu số tiền 0 — đã đánh dấu).
	"""
	if kind not in _STATUTORY_KINDS:
		frappe.throw(
			_("Loại nghĩa vụ {0} không hợp lệ — chỉ 'insurance' (bảo hiểm) hoặc 'pit' (TNCN).").format(
				kind
			)
		)
	doc = _load_submitted_sheet(salary_sheet)

	is_insurance = kind == "insurance"
	paid_field = "vn_insurance_paid" if is_insurance else "vn_pit_paid"
	je_field = "vn_insurance_je" if is_insurance else "vn_pit_je"
	label = _("bảo hiểm") if is_insurance else _("thuế TNCN")

	if cint(doc.get(paid_field)):
		frappe.throw(
			_("Bảng lương {0} đã nộp {1} (bút toán {2}) — không nộp lần 2.").format(
				doc.name, label, doc.get(je_field) or "?"
			)
		)

	amt = _recompute_settlement_amounts(doc)
	amount = flt(amt["total_insurance"]) if is_insurance else flt(amt["total_pit"])

	# Số tiền 0 → không cần bút toán, chỉ đánh dấu đã xử lý (khỏi vướng nút FE).
	if amount <= 0:
		doc.db_set(paid_field, 1)
		return {"journal_entry": None, "amount": 0.0, "kind": kind}

	if is_insurance:
		payable = _leaf_account(doc.company, "3383", "338")
		if not payable:
			frappe.throw(
				_("Chưa có tài khoản 338 (3383 — BHXH) chi tiết cho công ty {0}.").format(doc.company)
			)
	else:
		payable = _leaf_account(doc.company, "3335")
		if not payable:
			frappe.throw(
				_("Chưa có tài khoản 3335 (Thuế TNCN) chi tiết cho công ty {0}.").format(doc.company)
			)

	cash_account = _resolve_cash_account(doc.company, paid_from)
	cost_center = _default_cost_center(doc.company)

	debit_row = {"account": payable, "debit_in_account_currency": amount}
	credit_row = {"account": cash_account, "credit_in_account_currency": amount}
	if cost_center:
		debit_row["cost_center"] = cost_center
		credit_row["cost_center"] = cost_center

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = doc.company
	je.posting_date = doc.posting_date or nowdate()
	je.user_remark = _("Nộp {0} bảng lương tháng {1}/{2} — {3}").format(
		label, doc.month, doc.year, doc.name
	)
	je.append("accounts", debit_row)
	je.append("accounts", credit_row)
	je.flags.ignore_permissions = True
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	doc.db_set({paid_field: 1, je_field: je.name})
	return {"journal_entry": je.name, "amount": amount, "kind": kind}
