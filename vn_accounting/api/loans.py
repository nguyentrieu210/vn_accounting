# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Khế ước đi vay / cho vay — 2 tab Khế ước phân hệ Tiền gửi (MISA BA).

Bối cảnh: DocType Vietnam Loan Contract (KU-.YYYY.-.####, submittable) theo dõi
từng khế ước + lịch trả nợ (child Vietnam Loan Repayment Line). Ghi sổ khế ước
sinh JE nhận vốn (controller on_submit); module này phục vụ SPA /kt tab
"Khế ước đi vay"/"Khế ước cho vay" (frontend/src/pages/bank/LoanTab.vue):

- get_loan_defaults(company, loan_type): danh mục TK 112 + TK khoản vay leaf
  (341* đi vay · 1283/1288/1388/138 cho vay) + TK lãi (635/515) để FE dựng form.
- list_loans(company, loan_type=None): danh sách khế ước + số kỳ đã trả/tổng kỳ.
- create_loan(payload): tạo + ghi sổ (insert + submit) khế ước → JE nhận vốn.
- get_loan(name): chi tiết khế ước + lịch trả nợ (lines).
- repay(loan, line_name|row_idx, posting_date=None): ghi sổ TRẢ/THU 1 kỳ:
    Đi vay : Nợ 341 (gốc) + Nợ 635 (lãi)  / Có 112 (gốc+lãi)
    Cho vay: Nợ 112 (gốc+lãi) / Có 1283 (gốc) + Có 515 (lãi)
  đánh dấu line.paid + line.journal_entry; đủ kỳ → status "Đã tất toán".

Guard require_accounting_read(company) ở dòng đầu mọi endpoint (api/guards.py).
TK lãi 635/515 tra leaf qua api/advance._leaf_account. Dòng JE tới TK
Payable/Receivable không resolve được party → JE.party_not_required = 1 (xem
docstring vietnam_loan_contract.py). KHÔNG frappe.db.commit() thủ công — để
Frappe tự commit cuối request (script nghiệm thu rollback được).
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from vn_accounting.api.advance import _leaf_account
from vn_accounting.api.guards import require_accounting_read
from vn_accounting.vn_accounting.doctype.vietnam_loan_contract.vietnam_loan_contract import (
	BANK_ACCOUNT_PREFIXES,
	LOAN_TYPE_BORROW,
	LOAN_TYPE_LEND,
	STATUS_CANCELLED,
	STATUS_SETTLED,
	default_cost_center,
	loan_account_prefixes,
	resolve_party,
)

#: Tiền tố TK lãi theo loại khế ước: Đi vay = chi phí lãi vay 635; Cho vay =
#: doanh thu tài chính 515.
INTEREST_EXPENSE_PREFIXES = ("635",)
INTEREST_INCOME_PREFIXES = ("515",)


def _validate_loan_type(loan_type):
	if loan_type not in (LOAN_TYPE_BORROW, LOAN_TYPE_LEND):
		frappe.throw(_("Loại khế ước phải là \"Đi vay\" hoặc \"Cho vay\"."))


def _interest_prefixes(loan_type):
	return (
		INTEREST_EXPENSE_PREFIXES
		if loan_type == LOAN_TYPE_BORROW
		else INTEREST_INCOME_PREFIXES
	)


def _leaves(company, prefixes):
	"""TK chi tiết (is_group=0) của company theo danh sách tiền tố — giữ thứ tự
	ưu tiên tiền tố, khử trùng lặp. Trả [{name, account_number, account_name}]."""
	seen = set()
	out = []
	for p in prefixes:
		if not p:
			continue
		rows = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": ("like", f"{p}%"),
			},
			fields=["name", "account_number", "account_name"],
			order_by="account_number, name",
		)
		for r in rows:
			if r["name"] in seen:
				continue
			seen.add(r["name"])
			out.append(r)
	return out


# ---------------------------------------------------------------------------
# Danh mục dựng form
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_loan_defaults(company, loan_type):
	"""Danh mục để FE dựng form "Lập khế ước".

	Returns:
		{
			bank_accounts:        [{name, account_number, account_name}],  # 112 leaf
			loan_accounts:        [{name, account_number, account_name}],  # 341* | 1283/1288/1388/138
			default_bank_account: <name|None>,
			default_loan_account: <name|None>,
			interest_account:     <name|None>,   # 635 (đi vay) / 515 (cho vay) — preview định khoản
		}
	"""
	require_accounting_read(company)
	_validate_loan_type(loan_type)

	bank_accounts = _leaves(company, BANK_ACCOUNT_PREFIXES)
	loan_accounts = _leaves(company, loan_account_prefixes(loan_type))
	return {
		"bank_accounts": bank_accounts,
		"loan_accounts": loan_accounts,
		"default_bank_account": bank_accounts[0]["name"] if bank_accounts else None,
		"default_loan_account": loan_accounts[0]["name"] if loan_accounts else None,
		"interest_account": _leaf_account(company, *_interest_prefixes(loan_type)),
	}


# ---------------------------------------------------------------------------
# Danh sách + chi tiết
# ---------------------------------------------------------------------------
@frappe.whitelist()
def list_loans(company, loan_type=None):
	"""Danh sách khế ước của company (lọc thêm theo loan_type nếu truyền).

	Trả list dict: name, loan_type, party_type, party_name, amount, interest_rate,
	start_date, months, bank_account, loan_account, status, journal_entry,
	docstatus + paid_periods/total_periods (đếm kỳ đã trả từ child table).
	"""
	require_accounting_read(company)
	filters = {"company": company}
	if loan_type:
		_validate_loan_type(loan_type)
		filters["loan_type"] = loan_type

	loans = frappe.get_all(
		"Vietnam Loan Contract",
		filters=filters,
		fields=[
			"name",
			"loan_type",
			"party_type",
			"party_name",
			"amount",
			"interest_rate",
			"start_date",
			"months",
			"bank_account",
			"loan_account",
			"status",
			"journal_entry",
			"docstatus",
		],
		order_by="start_date desc, name desc",
	)
	if not loans:
		return []

	# v16 chặn SQL function dạng chuỗi trong fields của get_all → dùng frappe.db.sql
	counts = frappe.db.sql(
		"""
		SELECT parent, COUNT(name) AS total_periods, SUM(paid) AS paid_periods
		FROM `tabVietnam Loan Repayment Line`
		WHERE parenttype = 'Vietnam Loan Contract' AND parent IN %(parents)s
		GROUP BY parent
		""",
		{"parents": tuple(l["name"] for l in loans)},
		as_dict=True,
	)
	by_parent = {c["parent"]: c for c in counts}
	for loan in loans:
		c = by_parent.get(loan["name"]) or {}
		loan["total_periods"] = cint(c.get("total_periods"))
		loan["paid_periods"] = cint(c.get("paid_periods"))
	return loans


@frappe.whitelist()
def get_loan(name):
	"""Chi tiết 1 khế ước + lịch trả nợ. Trả dict cha + lines (mỗi dòng kèm
	child name để FE gọi repay theo line_name)."""
	doc = frappe.get_doc("Vietnam Loan Contract", name)
	require_accounting_read(doc.company)
	return {
		"name": doc.name,
		"company": doc.company,
		"loan_type": doc.loan_type,
		"party_type": doc.party_type,
		"party_name": doc.party_name,
		"amount": flt(doc.amount),
		"interest_rate": flt(doc.interest_rate),
		"start_date": str(doc.start_date) if doc.start_date else None,
		"months": cint(doc.months),
		"bank_account": doc.bank_account,
		"loan_account": doc.loan_account,
		"status": doc.status,
		"journal_entry": doc.journal_entry,
		"docstatus": doc.docstatus,
		"lines": [
			{
				"name": line.name,
				"ky": cint(line.ky),
				"due_date": str(line.due_date) if line.due_date else None,
				"principal_amount": flt(line.principal_amount),
				"interest_amount": flt(line.interest_amount),
				"paid": cint(line.paid),
				"journal_entry": line.journal_entry,
			}
			for line in doc.lines
		],
	}


# ---------------------------------------------------------------------------
# Lập khế ước (insert + submit)
# ---------------------------------------------------------------------------
@frappe.whitelist()
def create_loan(payload):
	"""Tạo + ghi sổ (insert + submit) 1 khế ước — MISA "cất là ghi sổ ngay".

	Args:
		payload: dict hoặc JSON string với các khóa:
			company (bắt buộc), loan_type ("Đi vay"|"Cho vay", bắt buộc),
			party_type, party_name, amount, interest_rate, start_date, months,
			bank_account?, loan_account? (bỏ trống → controller tự tra leaf).

	Trả {name, status, journal_entry, total_periods}. Validate số liệu (amount,
	months, TK leaf/company) nằm trong controller Vietnam Loan Contract.
	"""
	if isinstance(payload, str):
		payload = json.loads(payload or "{}")
	payload = payload or {}
	company = (payload.get("company") or "").strip()
	require_accounting_read(company)
	_validate_loan_type(payload.get("loan_type"))

	doc = frappe.get_doc(
		{
			"doctype": "Vietnam Loan Contract",
			"company": company,
			"loan_type": payload.get("loan_type"),
			"party_type": payload.get("party_type") or "Khác",
			"party_name": (payload.get("party_name") or "").strip(),
			"amount": flt(payload.get("amount")),
			"interest_rate": flt(payload.get("interest_rate")),
			"start_date": payload.get("start_date"),
			"months": cint(payload.get("months")),
			"bank_account": (payload.get("bank_account") or "").strip() or None,
			"loan_account": (payload.get("loan_account") or "").strip() or None,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert(ignore_permissions=True)
	doc.submit()
	return {
		"name": doc.name,
		"status": doc.status,
		"journal_entry": doc.journal_entry,
		"total_periods": len(doc.lines),
	}


# ---------------------------------------------------------------------------
# Trả nợ / thu nợ 1 kỳ
# ---------------------------------------------------------------------------
@frappe.whitelist()
def repay(loan, line_name=None, row_idx=None, posting_date=None):
	"""Ghi sổ TRẢ (đi vay) / THU (cho vay) 1 kỳ trong lịch trả nợ.

	Args:
		loan: name khế ước (Vietnam Loan Contract, đã ghi sổ).
		line_name: name dòng child Vietnam Loan Repayment Line — HOẶC
		row_idx: số kỳ (1-based, khớp cột "Kỳ"/idx của lịch).
		posting_date: ngày hạch toán JE trả nợ — bỏ trống → hôm nay.

	Định khoản:
		Đi vay : Nợ loan_account 341 (gốc) + Nợ 635 (lãi) / Có 112 (gốc+lãi)
		Cho vay: Nợ 112 (gốc+lãi) / Có loan_account 1283 (gốc) + Có 515 (lãi)

	Đánh dấu line.paid = 1 + line.journal_entry; tất cả kỳ đã trả → status
	"Đã tất toán". Trả {journal_entry, loan, ky, principal_amount,
	interest_amount, total, status}.
	"""
	doc = frappe.get_doc("Vietnam Loan Contract", loan)
	require_accounting_read(doc.company)
	if doc.docstatus != 1:
		frappe.throw(_("Khế ước {0} chưa ghi sổ — không thể trả/thu nợ.").format(loan))
	if doc.status == STATUS_CANCELLED:
		frappe.throw(_("Khế ước {0} đã hủy.").format(loan))

	line = _find_line(doc, line_name, row_idx)
	if cint(line.paid):
		frappe.throw(
			_("Kỳ {0} của khế ước {1} đã trả/thu rồi ({2}).").format(
				line.ky, loan, line.journal_entry or ""
			)
		)

	principal = flt(line.principal_amount)
	interest = flt(line.interest_amount)
	total = flt(principal + interest)
	if total <= 0:
		frappe.throw(_("Kỳ {0} không có số tiền gốc/lãi để trả.").format(line.ky))

	borrow = doc.loan_type == LOAN_TYPE_BORROW
	interest_account = None
	if interest > 0:
		interest_account = _leaf_account(doc.company, *_interest_prefixes(doc.loan_type))
		if not interest_account:
			frappe.throw(
				_("Công ty {0} chưa có TK lãi vay chi tiết ({1}).").format(
					doc.company, "635" if borrow else "515"
				)
			)

	cc = default_cost_center(doc.company)
	party_type, party, need_skip = resolve_party(
		doc.party_type, doc.party_name, doc.loan_account
	)

	def _row(account, debit=0, credit=0, with_party=False):
		r = {"account": account}
		if cc:
			r["cost_center"] = cc
		if flt(debit) > 0:
			r["debit_in_account_currency"] = flt(debit)
		if flt(credit) > 0:
			r["credit_in_account_currency"] = flt(credit)
		if with_party and party_type:
			r["party_type"] = party_type
			r["party"] = party
		return r

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = doc.company
	je.posting_date = posting_date or nowdate()
	if need_skip:
		je.party_not_required = 1
	if borrow:
		# Trả nợ vay: Nợ 341 (gốc) + Nợ 635 (lãi) / Có 112 (gốc+lãi)
		je.user_remark = _("Trả nợ gốc + lãi kỳ {0} khế ước đi vay {1} — {2}").format(
			line.ky, doc.name, doc.party_name or ""
		)
		je.append("accounts", _row(doc.loan_account, debit=principal, with_party=True))
		if interest > 0:
			je.append("accounts", _row(interest_account, debit=interest))
		je.append("accounts", _row(doc.bank_account, credit=total))
	else:
		# Thu nợ cho vay: Nợ 112 (gốc+lãi) / Có 1283 (gốc) + Có 515 (lãi)
		je.user_remark = _("Thu nợ gốc + lãi kỳ {0} khế ước cho vay {1} — {2}").format(
			line.ky, doc.name, doc.party_name or ""
		)
		je.append("accounts", _row(doc.bank_account, debit=total))
		je.append("accounts", _row(doc.loan_account, credit=principal, with_party=True))
		if interest > 0:
			je.append("accounts", _row(interest_account, credit=interest))
	je.flags.ignore_permissions = True
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	# Đánh dấu kỳ đã trả trên child (doc cha đã submit → ghi thẳng DB, không save cha).
	frappe.db.set_value(
		"Vietnam Loan Repayment Line",
		line.name,
		{"paid": 1, "journal_entry": je.name},
		update_modified=False,
	)

	# Đủ kỳ → tất toán khế ước.
	unpaid = frappe.db.count(
		"Vietnam Loan Repayment Line",
		{"parenttype": "Vietnam Loan Contract", "parent": doc.name, "paid": 0},
	)
	status = doc.status
	if unpaid == 0:
		doc.db_set("status", STATUS_SETTLED)
		status = STATUS_SETTLED

	return {
		"journal_entry": je.name,
		"loan": doc.name,
		"ky": cint(line.ky),
		"principal_amount": principal,
		"interest_amount": interest,
		"total": total,
		"status": status,
	}


def _find_line(doc, line_name=None, row_idx=None):
	"""Tìm dòng kỳ trả nợ theo child name HOẶC số kỳ (1-based). Throw nếu thiếu/sai."""
	if line_name:
		for line in doc.lines:
			if line.name == line_name:
				return line
		frappe.throw(_("Không tìm thấy kỳ trả nợ {0} trong khế ước {1}.").format(line_name, doc.name))
	idx = cint(row_idx)
	if idx > 0:
		for line in doc.lines:
			if cint(line.ky) == idx or cint(line.idx) == idx:
				return line
		frappe.throw(_("Khế ước {0} không có kỳ số {1}.").format(doc.name, idx))
	frappe.throw(_("Thiếu tham số kỳ trả nợ (line_name hoặc row_idx)."))
