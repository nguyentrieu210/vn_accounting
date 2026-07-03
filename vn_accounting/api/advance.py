# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Quyết toán tạm ứng nhân viên (TK 141) — nghiệp vụ MISA "Quyết toán tạm ứng".

Bối cảnh: TK 141 "Tạm ứng" theo dõi chi tiết theo NHÂN VIÊN (party_type='Employee').
Khi tạm ứng: Nợ 141 / Có 111 (party Employee). Khi nhân viên nộp chứng từ chi tiêu,
kế toán QUYẾT TOÁN:
  - Phần đã chi thực tế → Nợ TK chi phí (627/641/642) / Có 141 (party Employee).
  - Chi > tạm ứng (thiếu, chi bù thêm) → chi thêm tiền cho nhân viên (ngoài phạm vi
    endpoint này — kế toán lập phiếu chi bổ sung).
  - Chi < tạm ứng (thừa, thu hồi) → nhân viên nộp lại tiền: Nợ 111 (refund_account)
    / Có 141 (party Employee).
Tổng Có 141 = tổng chi phí quyết toán + tiền thu hồi = số tạm ứng được tất toán.

Hai endpoint:
- get_employee_advance_balance(company, employee): số dư tạm ứng còn lại (lũy kế
  Nợ − Có TK 141 theo party) — dương = nhân viên còn nợ tạm ứng chưa quyết toán.
- settle_advance(company, employee, settle_date, expense_lines, refund_amount,
  refund_account): tạo + ghi sổ (submit) Journal Entry quyết toán.

Guard require_accounting_read(company) ở dòng đầu mọi endpoint. Đọc số dư bằng SQL
tham số hóa trên GL Entry (né field-permission v16), cùng phong cách api/stock.py +
api/asset_ccdc.py. JE gắn party Employee trên dòng TK 141 — TK 141 đã được
setup/coa_party_types.py gắn account_type='Receivable' nên JE chấp nhận party.
"""

import json

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from vn_accounting.api.guards import require_accounting_read


def _leaf_account(company, *prefixes):
	"""TK chi tiết (is_group=0) đầu tiên của company có account_number bắt đầu bằng 1
	trong các tiền tố (dùng cho TK 111 thu hồi mặc định). None nếu không có."""
	for p in prefixes:
		if not p:
			continue
		row = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": ("like", f"{p}%"),
			},
			pluck="name",
			order_by="account_number, name",
			limit=1,
		)
		if row:
			return row[0]
	return None


def _advance_account(company):
	"""TK 141 (Tạm ứng) leaf của company — đối ứng Có khi quyết toán. Ưu tiên
	account_number bắt đầu '141'. None nếu company chưa có TK tạm ứng."""
	return _leaf_account(company, "141")


def _validate_expense_account(company, account):
	"""Kiểm 1 TK chi phí do FE truyền: tồn tại, thuộc company, là leaf (is_group=0).
	Trả (company_ok). Throw tiếng Việt nếu sai."""
	acc = frappe.db.get_value(
		"Account", account, ["company", "is_group"], as_dict=True
	)
	if not acc:
		frappe.throw(_("Tài khoản chi phí {0} không tồn tại.").format(account))
	if acc.company != company:
		frappe.throw(
			_("Tài khoản chi phí {0} không thuộc công ty {1}.").format(account, company)
		)
	if acc.is_group:
		frappe.throw(
			_("Tài khoản chi phí {0} là nhóm — chọn tài khoản chi tiết.").format(account)
		)


@frappe.whitelist()
def get_employee_advance_defaults(company):
	"""Danh mục để FE dựng form quyết toán tạm ứng.

	Returns:
		{
			employees:        [{name, employee_name}],                    # NV của company
			expense_accounts: [{name, account_number, account_name}],     # 627/641/642 leaf
			refund_accounts:  [{name, account_number, account_name}],     # 111 leaf (thu hồi)
			cost_centers:     [{name}],
			default_refund_account: <name|None>,
			default_cost_center:    <name|None>,
			advance_account:  <name|None>,                                # TK 141 (Có)
		}
	"""
	require_accounting_read(company)

	employees = frappe.get_all(
		"Employee",
		filters={"company": company},
		fields=["name", "employee_name"],
		order_by="employee_name, name",
	)

	def _leaves(*prefixes):
		like = " OR ".join(["account_number LIKE %s" for _p in prefixes])
		params = [company] + [f"{p}%" for p in prefixes]
		return frappe.db.sql(
			f"""
			SELECT name, account_number, account_name
			FROM `tabAccount`
			WHERE company = %s AND is_group = 0 AND disabled = 0 AND ({like})
			ORDER BY account_number, name
			""",
			params,
			as_dict=True,
		)

	expense_accounts = _leaves("627", "641", "642")
	refund_accounts = _leaves("111")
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
		"refund_accounts": refund_accounts,
		"cost_centers": cost_centers,
		"default_refund_account": refund_accounts[0]["name"] if refund_accounts else None,
		"default_cost_center": default_cc,
		"advance_account": _advance_account(company),
	}


@frappe.whitelist()
def get_employee_advance_balance(company, employee):
	"""Số dư tạm ứng còn lại của 1 nhân viên trên TK 141 (party=employee).

	Số dư = lũy kế (Nợ − Có) mọi GL Entry chưa hủy trên TK có account_number bắt đầu
	'141', party_type='Employee', party=employee. Dương = nhân viên còn tạm ứng chưa
	quyết toán (TK 141 là tài khoản dư Nợ). Trả {employee, balance}.
	"""
	require_accounting_read(company)
	if not employee:
		frappe.throw(_("Vui lòng chọn nhân viên."))

	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(gle.debit) - SUM(gle.credit), 0) AS balance
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
		  AND gle.is_cancelled = 0
		  AND gle.party_type = 'Employee'
		  AND gle.party = %(employee)s
		  AND IFNULL(acc.account_number, '') LIKE '141%%'
		""",
		{"company": company, "employee": employee},
		as_dict=True,
	)
	balance = flt(row[0]["balance"]) if row else 0.0
	return {"employee": employee, "balance": balance}


@frappe.whitelist()
def settle_advance(
	company,
	employee,
	settle_date=None,
	expense_lines=None,
	refund_amount=0,
	refund_account=None,
):
	"""Quyết toán tạm ứng nhân viên — tạo + ghi sổ (submit) Journal Entry.

	Định khoản:
	  - Mỗi dòng expense_lines: Nợ <TK chi phí 627/641/642> (số tiền đã chi).
	  - refund_amount > 0 (thu hồi tiền thừa): Nợ <refund_account 111> (số nộp lại).
	  - Đối ứng: Có TK 141 (party=Employee) = tổng chi phí + tiền thu hồi.

	Args:
		expense_lines: list [{account, amount, cost_center?, description?}] hoặc JSON string.
			account = TK chi phí (627/641/642, leaf, thuộc company); amount > 0.
		refund_amount: tiền nhân viên nộp lại (chi < tạm ứng). 0 nếu chi đúng/vượt.
		refund_account: TK nhận tiền thu hồi (111). Bỏ trống → tự tra 111 leaf của company.

	Trả {journal_entry, employee, total_settled, total_expense, refund_amount}.
	total_settled = tổng Có 141 = total_expense + refund_amount.

	Guard require_accounting_read + JE insert/submit (ignore_permissions, cùng phong
	cách asset_ccdc.revalue_asset). Không rollback tự động — throw trước khi ghi nếu
	dữ liệu sai; JE lỗi khi submit sẽ tự rollback theo Frappe.
	"""
	require_accounting_read(company)
	if not employee:
		frappe.throw(_("Vui lòng chọn nhân viên."))
	if not frappe.db.exists("Employee", {"name": employee, "company": company}):
		frappe.throw(
			_("Nhân viên {0} không tồn tại hoặc không thuộc công ty {1}.").format(
				employee, company
			)
		)

	# expense_lines / refund có thể tới dạng JSON string (callMethod của FE).
	if isinstance(expense_lines, str):
		expense_lines = json.loads(expense_lines or "[]")
	expense_lines = expense_lines or []
	refund_amount = flt(refund_amount)

	advance_account = _advance_account(company)
	if not advance_account:
		frappe.throw(
			_("Chưa có tài khoản tạm ứng (TK 141) cho công ty {0}.").format(company)
		)

	default_cc = frappe.get_cached_value("Company", company, "cost_center")

	accounts = []
	total_expense = 0.0
	for line in expense_lines:
		line = line or {}
		account = (line.get("account") or "").strip()
		amount = flt(line.get("amount"))
		if not account or amount <= 0:
			continue
		_validate_expense_account(company, account)
		total_expense += amount
		row = {"account": account, "debit_in_account_currency": amount}
		cc = (line.get("cost_center") or "").strip() or default_cc
		if cc:
			row["cost_center"] = cc
		desc = (line.get("description") or "").strip()
		if desc:
			row["user_remark"] = desc
		accounts.append(row)

	if not accounts and refund_amount <= 0:
		frappe.throw(
			_("Chưa có khoản chi phí hoặc tiền thu hồi nào để quyết toán.")
		)

	# Dòng thu hồi tiền thừa: Nợ 111 (refund_account).
	if refund_amount > 0:
		refund_account = (refund_account or "").strip() or _leaf_account(company, "111")
		if not refund_account:
			frappe.throw(
				_("Chưa có tài khoản tiền mặt (TK 111) để ghi nhận tiền thu hồi.")
			)
		racc = frappe.db.get_value(
			"Account", refund_account, ["company", "is_group"], as_dict=True
		)
		if not racc or racc.company != company or racc.is_group:
			frappe.throw(
				_("Tài khoản thu hồi {0} không hợp lệ cho công ty {1}.").format(
					refund_account, company
				)
			)
		refund_row = {"account": refund_account, "debit_in_account_currency": refund_amount}
		if default_cc:
			refund_row["cost_center"] = default_cc
		accounts.append(refund_row)

	total_settled = flt(total_expense + refund_amount)

	# Đối ứng Có TK 141 party Employee = tổng đã ghi Nợ.
	credit_row = {
		"account": advance_account,
		"credit_in_account_currency": total_settled,
		"party_type": "Employee",
		"party": employee,
	}
	if default_cc:
		credit_row["cost_center"] = default_cc
	accounts.append(credit_row)

	emp_name = frappe.db.get_value("Employee", employee, "employee_name") or employee
	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": settle_date or nowdate(),
			"user_remark": _("Quyết toán tạm ứng nhân viên {0} ({1})").format(
				emp_name, employee
			),
			"accounts": accounts,
		}
	)
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()
	frappe.db.commit()

	return {
		"journal_entry": je.name,
		"employee": employee,
		"total_settled": total_settled,
		"total_expense": flt(total_expense),
		"refund_amount": refund_amount,
	}
