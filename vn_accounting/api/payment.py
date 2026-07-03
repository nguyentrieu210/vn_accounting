# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Thanh toán theo hóa đơn — "Trả tiền theo hóa đơn" / "Thu tiền theo hóa đơn".

MISA AMIS: chọn đối tượng (NCC/KH) → liệt kê hóa đơn còn nợ (outstanding) → tick +
phân bổ số tiền → tạo Payment Entry allocate vào đúng các hóa đơn đó (thay cho việc
nhập tay Nợ 331 / Có 111 không đối trừ được công nợ chi tiết).

Hai endpoint:
- get_outstanding_invoices(company, party_type, party): danh sách hóa đơn còn nợ của
  đối tượng — Purchase Invoice (Supplier) hoặc Sales Invoice (Customer), docstatus=1,
  outstanding_amount != 0.
- create_payment_against_invoices(...): tạo + ghi sổ Payment Entry (Pay cho Supplier,
  Receive cho Customer) với references allocate theo từng hóa đơn đã chọn.

Cả hai gọi require_accounting_read(company) ở dòng đầu (guards.py). Payment Entry theo
phong cách createInstantPayment của salesUtils.js (references, source/target_exchange_rate=1).
"""

import json

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from vn_accounting.api.guards import require_accounting_read


#: Ánh xạ party_type → doctype hóa đơn tương ứng.
_INVOICE_DOCTYPE = {
	"Supplier": "Purchase Invoice",
	"Customer": "Sales Invoice",
}


def _invoice_doctype(party_type):
	"""Doctype hóa đơn theo party_type; throw nếu không hợp lệ."""
	dt = _INVOICE_DOCTYPE.get(party_type)
	if not dt:
		frappe.throw(
			_("Loại đối tượng {0} không hợp lệ — chỉ hỗ trợ Supplier hoặc Customer.").format(party_type)
		)
	return dt


def _resolve_cash_bank_account(company, mode):
	"""TK tiền của company theo mode: 'cash' → TK 111 (account_type Cash),
	'bank' → TK 112 (account_type Bank).

	Ưu tiên Company.default_cash_account / default_bank_account; fallback tra Account
	leaf (is_group=0, chưa disable) theo account_type. Trả tên Account hoặc throw.
	"""
	is_bank = mode == "bank"
	acc_type = "Bank" if is_bank else "Cash"
	field = "default_bank_account" if is_bank else "default_cash_account"

	acc = frappe.get_cached_value("Company", company, field)
	if acc:
		return acc

	row = frappe.get_all(
		"Account",
		filters={
			"company": company,
			"account_type": acc_type,
			"is_group": 0,
			"disabled": 0,
		},
		pluck="name",
		order_by="account_number, name",
		limit=1,
	)
	if row:
		return row[0]

	frappe.throw(
		_("Không tìm thấy tài khoản {0} của công ty {1}.").format(
			"ngân hàng (TK 112)" if is_bank else "tiền mặt (TK 111)", company
		)
	)


@frappe.whitelist()
def get_outstanding_invoices(company, party_type, party):
	"""Danh sách hóa đơn CÒN NỢ (outstanding) của một đối tượng.

	Purchase Invoice nếu party_type='Supplier', Sales Invoice nếu 'Customer'. Chỉ lấy
	hóa đơn đã ghi sổ (docstatus=1) còn số dư (outstanding_amount != 0) của party.

	Returns list [{name, posting_date, grand_total, outstanding_amount, due_date}] sắp
	theo posting_date tăng dần (hóa đơn cũ trước — thanh toán theo thứ tự phát sinh).
	Guard require_accounting_read(company).
	"""
	require_accounting_read(company)
	doctype = _invoice_doctype(party_type)
	if not party:
		frappe.throw(_("Vui lòng chọn đối tượng cần thanh toán."))

	party_field = "supplier" if party_type == "Supplier" else "customer"
	rows = frappe.get_all(
		doctype,
		filters={
			"company": company,
			party_field: party,
			"docstatus": 1,
			"outstanding_amount": ("!=", 0),
		},
		fields=["name", "posting_date", "grand_total", "outstanding_amount", "due_date"],
		order_by="posting_date asc, name asc",
	)
	for r in rows:
		r["grand_total"] = flt(r.get("grand_total"))
		r["outstanding_amount"] = flt(r.get("outstanding_amount"))
	return rows


@frappe.whitelist()
def create_payment_against_invoices(
	company,
	party_type,
	party,
	mode,
	allocations,
	posting_date=None,
	account=None,
	reference_no=None,
):
	"""Tạo + ghi sổ Payment Entry đối trừ các hóa đơn đã chọn.

	- party_type='Supplier' → payment_type='Pay', chi tiền cho NCC (Nợ 331 / Có 111|112);
	  party_type='Customer' → payment_type='Receive', thu tiền của KH (Nợ 111|112 / Có 131).
	- mode: 'cash' (TK 111) | 'bank' (TK 112). TK tiền lấy từ Company.default_*_account,
	  fallback tra theo account_type; hoặc truyền thẳng qua tham số ``account``.
	- allocations: list dict [{invoice, amount}] (nhận cả JSON string). Mỗi phần tử tạo 1
	  dòng references allocate vào hóa đơn đó; tổng allocated = paid_amount = received_amount.
	- mode='bank' bắt buộc reference_no (số UNC/GD) — ERPNext yêu cầu khi liên quan TK ngân hàng.

	insert + submit. Trả {name, allocated_total}. Guard require_accounting_read(company).
	"""
	require_accounting_read(company)
	_invoice_doctype(party_type)  # validate party_type sớm
	if not party:
		frappe.throw(_("Vui lòng chọn đối tượng cần thanh toán."))
	if mode not in ("cash", "bank"):
		frappe.throw(_("Hình thức thanh toán {0} không hợp lệ — chỉ 'cash' hoặc 'bank'.").format(mode))

	if isinstance(allocations, str):
		allocations = json.loads(allocations or "[]")
	allocations = allocations or []

	invoice_doctype = _invoice_doctype(party_type)
	is_pay = party_type == "Supplier"

	# ---- Dựng references + tính tổng phân bổ ----
	references = []
	allocated_total = 0.0
	for a in allocations:
		inv = (a or {}).get("invoice")
		amt = flt((a or {}).get("amount"))
		if not inv or amt <= 0:
			continue
		# Đọc lại total/outstanding từ DB (không tin số FE gửi) để references chuẩn.
		info = frappe.db.get_value(
			invoice_doctype,
			inv,
			["company", "grand_total", "outstanding_amount", "docstatus"],
			as_dict=True,
		)
		if not info:
			frappe.throw(_("Không tìm thấy hóa đơn {0}.").format(inv))
		if info.company != company:
			frappe.throw(_("Hóa đơn {0} không thuộc công ty {1}.").format(inv, company))
		if info.docstatus != 1:
			frappe.throw(_("Hóa đơn {0} chưa ghi sổ — không thể thanh toán.").format(inv))
		references.append(
			{
				"reference_doctype": invoice_doctype,
				"reference_name": inv,
				"total_amount": flt(info.grand_total),
				"outstanding_amount": flt(info.outstanding_amount),
				"allocated_amount": amt,
			}
		)
		allocated_total += amt

	if not references:
		frappe.throw(_("Chưa chọn hóa đơn nào để thanh toán (hoặc số tiền phân bổ = 0)."))

	allocated_total = flt(allocated_total)
	pay_account = account or _resolve_cash_bank_account(company, mode)
	acc_currency = frappe.get_cached_value("Account", pay_account, "account_currency")
	pdate = posting_date or nowdate()
	ref_no = (reference_no or "").strip()
	if mode == "bank" and not ref_no:
		frappe.throw(_("Chuyển khoản cần Số UNC / tham chiếu (reference_no)."))

	pe = {
		"doctype": "Payment Entry",
		"payment_type": "Pay" if is_pay else "Receive",
		"company": company,
		"posting_date": pdate,
		"party_type": party_type,
		"party": party,
		"paid_amount": allocated_total,
		"received_amount": allocated_total,
		"source_exchange_rate": 1,
		"target_exchange_rate": 1,
		"references": references,
	}
	# Chi (Pay): tiền RA khỏi TK 111/112 → paid_from; Thu (Receive): tiền VÀO → paid_to.
	if is_pay:
		pe["paid_from"] = pay_account
		if acc_currency:
			pe["paid_from_account_currency"] = acc_currency
	else:
		pe["paid_to"] = pay_account
		if acc_currency:
			pe["paid_to_account_currency"] = acc_currency
	if mode == "bank":
		pe["reference_no"] = ref_no
		pe["reference_date"] = pdate

	doc = frappe.get_doc(pe)
	doc.flags.ignore_vn_books_closing = True
	doc.insert(ignore_permissions=True)
	doc.submit()
	return {"name": doc.name, "allocated_total": allocated_total}
