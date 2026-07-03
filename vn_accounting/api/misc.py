# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API phụ trợ cho các màn screen-action còn stub của SPA /kt.

- get_bank_reconciliation_data: dữ liệu đối chiếu ngân hàng offline — liệt kê
  chứng từ thu/chi qua 1 TK ngân hàng trong kỳ + số dư sổ đầu/cuối kỳ, để màn
  đối chiếu (mẫu I–VI: số dư sổ, khoản chưa thể hiện trên sao kê...) tự tính
  chênh lệch với số dư sao kê ngân hàng người dùng nhập vào.
- get_opening_entry_prefill: cấu trúc dòng để màn "Số dư ban đầu" mở nhanh 1
  Journal Entry is_opening prefill theo nhóm tài khoản (tiền/công nợ/kho/TSCĐ).

Cả 2 chỉ ĐỌC — không ghi DB. Guard require_accounting_read(company).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from vn_accounting.api.guards import require_accounting_read

TOLERANCE = 0.005

# Nhóm tài khoản cho prefill Số dư ban đầu (đồng bộ với api/utils.get_opening_status).
_OPENING_GROUPS = (
	("cash", "Tiền mặt", ("Cash",)),
	("bank", "Tiền gửi ngân hàng", ("Bank",)),
	("receivable", "Công nợ khách hàng", ("Receivable",)),
	("payable", "Công nợ nhà cung cấp", ("Payable",)),
	("stock", "Tồn kho", ("Stock",)),
	("fixed_asset", "TSCĐ & khấu hao", ("Fixed Asset", "Accumulated Depreciation")),
)

_VALID_GROUP_KEYS = {key for key, _label, _types in _OPENING_GROUPS}


def _validate_bank_account(company, bank_account):
	"""Kiểm TK ngân hàng thuộc company và đúng loại — chặn đọc chéo company."""
	acc = frappe.db.get_value(
		"Account",
		bank_account,
		["company", "account_type", "is_group"],
		as_dict=True,
	)
	if not acc:
		frappe.throw(_("Tài khoản {0} không tồn tại.").format(bank_account))
	if acc.company != company:
		frappe.throw(
			_("Tài khoản {0} không thuộc công ty {1}.").format(
				frappe.bold(bank_account), company
			)
		)
	if acc.is_group:
		frappe.throw(
			_("Tài khoản {0} là tài khoản nhóm — hãy chọn tài khoản chi tiết.").format(
				frappe.bold(bank_account)
			)
		)
	return acc


@frappe.whitelist()
def get_bank_reconciliation_data(company, bank_account, from_date, to_date):
	"""Dữ liệu đối chiếu ngân hàng offline cho 1 TK ngân hàng trong kỳ.

	Trả về:
	- opening_balance: số dư sổ TK ngân hàng đến trước from_date;
	- closing_balance: số dư sổ đến hết to_date (= opening + total_debit - total_credit);
	- total_debit / total_credit: tổng phát sinh Nợ (tiền vào) / Có (tiền ra) trong kỳ;
	- entries: [{posting_date, voucher_type, voucher_no, against, remarks, debit,
	  credit, party, party_type}] các chứng từ thu/chi qua TK ngân hàng, sắp theo
	  ngày rồi số chứng từ.

	Màn đối chiếu offline dùng closing_balance làm số dư sổ (chỉ tiêu I) rồi cộng/
	trừ các khoản chưa thể hiện trên sao kê (II–V) người dùng đánh dấu để ra số
	dư đối chiếu (VI) so với sao kê ngân hàng.
	"""
	require_accounting_read(company)

	if not bank_account:
		frappe.throw(_("Thiếu tham số bank_account."))
	if not (from_date and to_date):
		frappe.throw(_("Vui lòng nhập đầy đủ Từ ngày và Đến ngày."))
	if getdate(from_date) > getdate(to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày."))

	_validate_bank_account(company, bank_account)

	# Số dư đầu kỳ = tổng (Nợ - Có) mọi bút toán TRƯỚC from_date
	opening_row = frappe.db.sql(
		"""
		SELECT SUM(debit) - SUM(credit)
		FROM `tabGL Entry`
		WHERE company = %(company)s
			AND account = %(account)s
			AND is_cancelled = 0
			AND posting_date < %(from_date)s
		""",
		{"company": company, "account": bank_account, "from_date": from_date},
	)
	opening_balance = flt(opening_row[0][0]) if opening_row else 0.0

	entries = frappe.db.sql(
		"""
		SELECT posting_date, voucher_type, voucher_no, against,
			remarks, party, party_type,
			debit, credit
		FROM `tabGL Entry`
		WHERE company = %(company)s
			AND account = %(account)s
			AND is_cancelled = 0
			AND posting_date BETWEEN %(from_date)s AND %(to_date)s
		ORDER BY posting_date, voucher_no, creation
		""",
		{
			"company": company,
			"account": bank_account,
			"from_date": from_date,
			"to_date": to_date,
		},
		as_dict=True,
	)

	total_debit = total_credit = 0.0
	rows = []
	for e in entries:
		debit = flt(e.debit)
		credit = flt(e.credit)
		total_debit += debit
		total_credit += credit
		rows.append(
			{
				"posting_date": e.posting_date,
				"voucher_type": e.voucher_type,
				"voucher_no": e.voucher_no,
				"against": e.against,
				"remarks": e.remarks,
				"party": e.party,
				"party_type": e.party_type,
				"debit": debit,
				"credit": credit,
			}
		)

	closing_balance = flt(opening_balance) + flt(total_debit) - flt(total_credit)

	return {
		"company": company,
		"bank_account": bank_account,
		"from_date": getdate(from_date),
		"to_date": getdate(to_date),
		"opening_balance": flt(opening_balance),
		"total_debit": flt(total_debit),
		"total_credit": flt(total_credit),
		"closing_balance": flt(closing_balance),
		"entries": rows,
	}


def _party_balance_rows(company, account_names):
	"""Số dư sổ theo TỪNG ĐỐI TƯỢNG của các TK công nợ (Receivable/Payable).

	GROUP BY (account, party_type, party) trên GL Entry — trả dict
	{account: [{party_type, party, party_name, balance}]}. Dùng cho prefill
	Số dư ban đầu: công nợ đầu kỳ phải khai theo từng KH/NCC/NV, không gộp TK.
	"""
	if not account_names:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT account, party_type, party,
			SUM(debit) - SUM(credit) AS balance
		FROM `tabGL Entry`
		WHERE company = %(company)s
			AND is_cancelled = 0
			AND account IN %(accounts)s
			AND IFNULL(party, '') != ''
		GROUP BY account, party_type, party
		ORDER BY account, party_type, party
		""",
		{"company": company, "accounts": account_names},
		as_dict=True,
	)

	# Tên hiển thị đối tượng (Tên (mã)) — tra 1 lần theo từng party_type
	names = {}
	by_type = {}
	for r in rows:
		by_type.setdefault(r.party_type, set()).add(r.party)
	name_field = {
		"Customer": "customer_name",
		"Supplier": "supplier_name",
		"Employee": "employee_name",
	}
	for party_type, parties in by_type.items():
		field = name_field.get(party_type)
		if not field:
			continue
		for name, display in frappe.get_all(
			party_type,
			filters={"name": ("in", list(parties))},
			fields=["name", field],
			as_list=True,
		):
			names[(party_type, name)] = display

	out = {}
	for r in rows:
		out.setdefault(r.account, []).append(
			{
				"party_type": r.party_type,
				"party": r.party,
				"party_name": names.get((r.party_type, r.party)) or r.party,
				"balance": flt(r.balance),
			}
		)
	return out


@frappe.whitelist()
def get_opening_entry_prefill(company, group=None):
	"""Cấu trúc dòng để màn Số dư ban đầu mở nhanh Journal Entry is_opening prefill.

	Liệt kê các tài khoản chi tiết (ledger, không nhóm) của công ty theo nhóm
	(cash/bank/receivable/payable/stock/fixed_asset). Mỗi dòng gồm account, số
	hiệu, tên, account_type, root_type và số dư sổ hiện có (existing_balance) để
	FE điền sẵn dòng Journal Entry mở sổ (chiều Nợ/Có gợi ý theo root_type).

	TK CÔNG NỢ (account_type Receivable/Payable) trả theo TỪNG ĐỐI TƯỢNG: mỗi
	(tài khoản × đối tượng) có số dư sổ là 1 dòng {party_type, party, party_name,
	opening_debit/credit theo dấu số dư}; phần dư không gắn đối tượng (nếu có)
	là 1 dòng riêng không party. TK công nợ chưa có số dư nào → 1 dòng trống với
	party_type gợi ý (Receivable→Customer, Payable→Supplier) để người dùng chọn
	đối tượng và nhập tay.

	Tham số group (tùy chọn): 1 key trong _OPENING_GROUPS để lọc; bỏ trống → mọi
	nhóm. Trả về {company, group, accounts: [...]}.
	"""
	require_accounting_read(company)

	if group and group not in _VALID_GROUP_KEYS:
		frappe.throw(
			_("Nhóm tài khoản {0} không hợp lệ (chỉ nhận: {1}).").format(
				group, ", ".join(sorted(_VALID_GROUP_KEYS))
			)
		)

	# Tập account_type cần lấy theo group đã chọn (hoặc tất cả nhóm)
	wanted_types = []
	group_of_type = {}
	for key, _label, types in _OPENING_GROUPS:
		if group and key != group:
			continue
		for t in types:
			wanted_types.append(t)
			group_of_type[t] = key
	if not wanted_types:
		return {"company": company, "group": group, "accounts": []}

	accounts = frappe.db.sql(
		"""
		SELECT name, account_number, account_name, account_type, root_type
		FROM `tabAccount`
		WHERE company = %(company)s
			AND is_group = 0
			AND account_type IN %(types)s
		ORDER BY account_number, name
		""",
		{"company": company, "types": wanted_types},
		as_dict=True,
	)

	from erpnext.accounts.utils import get_balance_on

	# Số dư theo TỪNG ĐỐI TƯỢNG cho các TK công nợ (131/331/1388/3388… có
	# account_type Receivable/Payable) — công nợ đầu kỳ không được gộp theo TK.
	party_accounts = [a.name for a in accounts if a.account_type in ("Receivable", "Payable")]
	party_balances = _party_balance_rows(company, party_accounts)

	def make_row(acc, balance, party_type=None, party=None, party_name=None, signed=False):
		"""Dòng prefill: signed=True → chiều Nợ/Có theo DẤU số dư thật (dòng theo
		đối tượng); signed=False → gợi ý theo bản chất TK (root_type)."""
		balance = flt(balance)
		if signed:
			is_debit = balance >= 0
			amount = abs(balance)
		else:
			is_debit = acc.root_type in ("Asset", "Expense")
			amount = balance
		return {
			"account": acc.name,
			"account_number": acc.account_number,
			"account_name": acc.account_name,
			"account_type": acc.account_type,
			"root_type": acc.root_type,
			"group": group_of_type.get(acc.account_type, "other"),
			"party_type": party_type,
			"party": party,
			"party_name": party_name,
			"existing_balance": balance,
			"opening_debit": flt(amount) if is_debit else 0.0,
			"opening_credit": 0.0 if is_debit else flt(amount),
		}

	rows = []
	for acc in accounts:
		if acc.account_type in ("Receivable", "Payable"):
			by_party = party_balances.get(acc.name) or []
			party_total = 0.0
			for pb in by_party:
				party_total += flt(pb["balance"])
				rows.append(
					make_row(
						acc,
						pb["balance"],
						party_type=pb["party_type"],
						party=pb["party"],
						party_name=pb["party_name"],
						signed=True,
					)
				)
			# Phần dư KHÔNG gắn đối tượng (nếu có) → 1 dòng riêng để đối chiếu;
			# TK công nợ chưa có số dư nào → 1 dòng trống với party_type gợi ý.
			residual = flt(get_balance_on(account=acc.name, company=company)) - party_total
			if abs(residual) > TOLERANCE or not by_party:
				suggested = "Customer" if acc.account_type == "Receivable" else "Supplier"
				rows.append(
					make_row(acc, residual, party_type=suggested, signed=bool(by_party))
				)
			continue

		balance = flt(get_balance_on(account=acc.name, company=company))
		# Gợi ý chiều ghi sổ mở đầu theo root_type: Asset/Expense → dư Nợ, còn lại
		# → dư Có. FE có thể đảo lại; đây chỉ là prefill.
		rows.append(make_row(acc, balance))

	return {"company": company, "group": group, "accounts": rows}


# ---------------------------------------------------------------------------
# Số liệu phân hệ TSCĐ / Ngân sách cho màn Module (kt/module/*)
# Frappe v16 chặn chọn field gross_purchase_amount (Asset) / fiscal_year (Budget)
# qua API list (frappe.client.get_list, /api/resource) — "Field not permitted in
# query". Query server-side bằng frappe.get_all (code app tin cậy) để lấy đủ field.
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_asset_summary(company=None):
	"""Tổng hợp TSCĐ: tổng nguyên giá/giá trị còn lại + danh sách 20 tài sản gần nhất."""
	require_accounting_read(company) if company else require_accounting_read()
	base = {"company": company} if company else {}
	# ERPNext v16: nguyên giá là purchase_amount (không phải gross_purchase_amount).
	agg = frappe.get_all(
		"Asset",
		filters={**base, "docstatus": 1},
		fields=["purchase_amount", "value_after_depreciation"],
		limit_page_length=0,
	)
	docs = frappe.get_all(
		"Asset",
		filters={**base, "docstatus": ["<", 2]},
		fields=[
			"name", "asset_name", "purchase_date",
			"purchase_amount", "value_after_depreciation", "status",
		],
		order_by="purchase_date desc",
		limit_page_length=20,
	)
	return {"agg": agg, "docs": docs}


@frappe.whitelist()
def get_budget_summary(company=None):
	"""Tổng hợp Ngân sách: đếm theo trạng thái + danh sách 20 bản ghi gần nhất."""
	require_accounting_read(company) if company else require_accounting_read()
	base = {"company": company} if company else {}
	# ERPNext v16: Budget dùng from_fiscal_year/to_fiscal_year (không phải fiscal_year).
	docs = frappe.get_all(
		"Budget",
		filters={**base, "docstatus": ["<", 2]},
		fields=[
			"name", "from_fiscal_year", "to_fiscal_year",
			"budget_against", "cost_center", "project", "docstatus",
		],
		order_by="modified desc",
		limit_page_length=20,
	)
	counts = {
		"total": frappe.db.count("Budget", {**base, "docstatus": ["<", 2]}),
		"approved": frappe.db.count("Budget", {**base, "docstatus": 1}),
		"draft": frappe.db.count("Budget", {**base, "docstatus": 0}),
	}
	return {"docs": docs, "counts": counts}
