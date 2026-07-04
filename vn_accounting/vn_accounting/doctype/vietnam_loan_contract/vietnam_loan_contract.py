# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Khế ước đi vay / cho vay (KU-.YYYY.-.####) — 2 tab Khế ước phân hệ Tiền gửi MISA.

Nhân bản docs/MISA_Tab_Structure_Audit.md mục 2 (tab "Khế ước đi vay" / "Khế ước
cho vay"). Mỗi khế ước theo dõi: đối tượng, số tiền, lãi suất %/năm, ngày vay,
số kỳ (tháng) + lịch trả nợ tự sinh (child Vietnam Loan Repayment Line):

    Gốc mỗi kỳ  = Số tiền vay ÷ Số kỳ (làm tròn 0; kỳ cuối nhận phần lẻ để
                  tổng gốc = đúng số tiền vay).
    Lãi kỳ i    = Số dư gốc còn lại đầu kỳ × lãi suất ÷ 12 (làm tròn 0)
                  — dư nợ giảm dần.
    Đến hạn kỳ i = Ngày vay + i tháng.

Vòng đời (pattern Vietnam Periodic Valuation):
- validate(): amount/months > 0; TK 112 + TK khoản vay mặc định qua leaf theo
  tiền tố (341/3411 đi vay · 1283/1288/1388/138 cho vay); nháp → tự sinh lại lines.
- on_submit(): JE NHẬN vốn ngày start_date — Đi vay: Nợ 112 / Có 341;
  Cho vay: Nợ 1283 (138x) / Có 112 — rồi status "Đang vay".
- on_cancel(): chặn nếu đã có kỳ trả nợ ghi sổ (line.journal_entry docstatus 1);
  ngược lại hủy JE nhận vốn + status "Đã hủy".
- Trả/thu từng kỳ: api/loans.repay (không nằm trong controller này).

⚠️ TK 341 leaf được setup/coa_party_types.py gắn account_type='Payable' → dòng JE
tới 341 BẮT BUỘC party. Khế ước lưu đối tượng dạng Data (party_name) nên:
- party_type ∈ Customer/Supplier/Employee + party_name đúng mã bản ghi + loại
  khớp account_type (Employee miễn kiểm) → gắn party thật vào dòng JE;
- ngược lại → set Journal Entry.party_not_required = 1 (field Check chuẩn v16,
  cùng cơ chế payroll HRMS) để bút toán vẫn ghi sổ được.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, cint, flt, getdate

STATUS_DRAFT = "Nháp"
STATUS_ACTIVE = "Đang vay"
STATUS_SETTLED = "Đã tất toán"
STATUS_CANCELLED = "Đã hủy"

LOAN_TYPE_BORROW = "Đi vay"
LOAN_TYPE_LEND = "Cho vay"

#: Tiền tố TK khoản vay theo loại khế ước — tra leaf đầu tiên theo thứ tự
#: (api/advance._leaf_account). Đi vay: 341*; Cho vay: 1283 → 1288 → 1388 → 138*.
BORROW_ACCOUNT_PREFIXES = ("341", "3411")
LEND_ACCOUNT_PREFIXES = ("1283", "1288", "1388", "138")
BANK_ACCOUNT_PREFIXES = ("112",)

#: party_type → account_type khớp khi gắn party lên dòng JE (Employee miễn kiểm
#: theo ngoại lệ validate_party của ERPNext).
_PARTY_TYPE_ACCOUNT = {"Supplier": "Payable", "Customer": "Receivable"}


def loan_account_prefixes(loan_type):
	"""Tiền tố TK khoản vay theo loại khế ước ("Đi vay"/"Cho vay")."""
	return BORROW_ACCOUNT_PREFIXES if loan_type == LOAN_TYPE_BORROW else LEND_ACCOUNT_PREFIXES


def resolve_party(party_type, party_name, account):
	"""Xác định party gắn lên dòng JE của ``account`` (TK khoản vay).

	Returns:
		(party_type, party, need_skip_flag)
		- account không phải Receivable/Payable → (None, None, False): không gắn
		  party (an toàn — GL chặn party trên account_type ngoài R/P/Equity).
		- account bắt buộc party: nếu party_type hợp lệ + bản ghi tồn tại + loại
		  khớp account_type (Employee miễn) → (party_type, party_name, False);
		  ngược lại → (None, None, True) — JE phải set party_not_required = 1.
	"""
	account_type = frappe.get_cached_value("Account", account, "account_type")
	if account_type not in ("Receivable", "Payable"):
		return (None, None, False)
	party_type = (party_type or "").strip()
	party_name = (party_name or "").strip()
	if (
		party_type in ("Customer", "Supplier", "Employee")
		and party_name
		and frappe.db.exists(party_type, party_name)
		and (party_type == "Employee" or _PARTY_TYPE_ACCOUNT.get(party_type) == account_type)
	):
		return (party_type, party_name, False)
	return (None, None, True)


def default_cost_center(company):
	"""Cost center mặc định của company (bắt buộc cho dòng JE tới TK 635/515 P&L)."""
	cc = frappe.get_cached_value("Company", company, "cost_center")
	if cc:
		return cc
	rows = frappe.get_all(
		"Cost Center",
		filters={"company": company, "is_group": 0, "disabled": 0},
		pluck="name",
		limit=1,
	)
	return rows[0] if rows else None


class VietnamLoanContract(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._validate_inputs()
		self._set_default_accounts()
		if self.docstatus == 0:
			# Lưu nháp → luôn sinh lại lịch trả nợ từ (amount, months, rate,
			# start_date) hiện tại — chống lịch cũ khi người dùng sửa thông số.
			self._build_schedule()
		if not self.status:
			self.status = STATUS_DRAFT

	def on_submit(self):
		je = self._make_receipt_journal_entry()
		self.db_set({"status": STATUS_ACTIVE, "journal_entry": je.name})

	def before_cancel(self):
		# Chặn TRƯỚC khi Frappe ghi docstatus=2 — cancel bị từ chối không để lại
		# trạng thái dở dang (JE trả nợ đã book thì phải hủy JE đó trước).
		self._block_cancel_if_repaid()

	def on_cancel(self):
		self._cancel_journal_entry(self.journal_entry)
		self.db_set("status", STATUS_CANCELLED)

	# ------------------------------------------------------------------
	# Validate
	# ------------------------------------------------------------------
	def _validate_inputs(self):
		if self.loan_type not in (LOAN_TYPE_BORROW, LOAN_TYPE_LEND):
			frappe.throw(_("Loại khế ước phải là \"Đi vay\" hoặc \"Cho vay\"."))
		if flt(self.amount) <= 0:
			frappe.throw(_("Số tiền vay phải lớn hơn 0."))
		if cint(self.months) <= 0:
			frappe.throw(_("Số kỳ (tháng) phải lớn hơn 0."))
		if flt(self.interest_rate) < 0:
			frappe.throw(_("Lãi suất không được âm."))
		if not self.start_date:
			frappe.throw(_("Vui lòng nhập Ngày vay."))

	def _set_default_accounts(self):
		# Import cục bộ để tránh vòng import (api/loans.py import ngược module này).
		from vn_accounting.api.advance import _leaf_account

		if not self.bank_account:
			self.bank_account = _leaf_account(self.company, *BANK_ACCOUNT_PREFIXES)
		if not self.bank_account:
			frappe.throw(
				_("Công ty {0} chưa có TK tiền gửi (112) chi tiết.").format(self.company)
			)
		if not self.loan_account:
			self.loan_account = _leaf_account(
				self.company, *loan_account_prefixes(self.loan_type)
			)
		if not self.loan_account:
			frappe.throw(
				_(
					"Công ty {0} chưa có TK khoản vay chi tiết ({1})."
				).format(
					self.company,
					"341" if self.loan_type == LOAN_TYPE_BORROW else "1283/1288/1388/138",
				)
			)
		self._validate_account(self.bank_account, _("TK ngân hàng (112)"))
		self._validate_account(self.loan_account, _("TK khoản vay"))

	def _validate_account(self, account, label):
		"""Kiểm 1 TK: tồn tại, thuộc company, là leaf (is_group=0). Throw tiếng Việt."""
		acc = frappe.db.get_value("Account", account, ["company", "is_group"], as_dict=True)
		if not acc:
			frappe.throw(_("{0}: tài khoản {1} không tồn tại.").format(label, account))
		if acc.company != self.company:
			frappe.throw(
				_("{0}: tài khoản {1} không thuộc công ty {2}.").format(label, account, self.company)
			)
		if acc.is_group:
			frappe.throw(
				_("{0}: tài khoản {1} là nhóm — chọn tài khoản chi tiết.").format(label, account)
			)

	# ------------------------------------------------------------------
	# Lịch trả nợ: gốc đều + lãi theo dư nợ giảm dần (làm tròn 0)
	# ------------------------------------------------------------------
	def _build_schedule(self):
		amount = flt(self.amount)
		months = cint(self.months)
		rate = flt(self.interest_rate)
		start = getdate(self.start_date)

		per_principal = flt(amount / months, 0)
		remaining = amount
		self.set("lines", [])
		for ky in range(1, months + 1):
			# Kỳ cuối trả toàn bộ dư nợ còn lại → tổng gốc = đúng số tiền vay
			# kể cả khi amount không chia hết cho months.
			principal = flt(remaining, 0) if ky == months else per_principal
			interest = flt(remaining * rate / 100.0 / 12.0, 0)
			self.append(
				"lines",
				{
					"ky": ky,
					"due_date": add_months(start, ky),
					"principal_amount": principal,
					"interest_amount": interest,
					"paid": 0,
					"journal_entry": None,
				},
			)
			remaining = flt(remaining - principal, 0)

	# ------------------------------------------------------------------
	# Journal Entry nhận vốn (on_submit)
	# ------------------------------------------------------------------
	def _make_receipt_journal_entry(self):
		"""JE nhận vốn ngày start_date:
		- Đi vay:  Nợ bank_account (112) / Có loan_account (341) = amount;
		- Cho vay: Nợ loan_account (1283/138x) / Có bank_account (112) = amount.
		Dòng TK khoản vay gắn party nếu resolve được; TK Payable/Receivable không
		có party → JE.party_not_required = 1 (xem docstring module).
		"""
		amount = flt(self.amount)
		cc = default_cost_center(self.company)
		party_type, party, need_skip = resolve_party(
			self.party_type, self.party_name, self.loan_account
		)

		loan_row = {"account": self.loan_account}
		if cc:
			loan_row["cost_center"] = cc
		if party_type:
			loan_row["party_type"] = party_type
			loan_row["party"] = party
		bank_row = {"account": self.bank_account}
		if cc:
			bank_row["cost_center"] = cc

		if self.loan_type == LOAN_TYPE_BORROW:
			bank_row["debit_in_account_currency"] = amount
			loan_row["credit_in_account_currency"] = amount
			remark = _("Nhận tiền vay theo khế ước {0} — {1}").format(
				self.name, self.party_name or self.loan_type
			)
		else:
			loan_row["debit_in_account_currency"] = amount
			bank_row["credit_in_account_currency"] = amount
			remark = _("Giải ngân cho vay theo khế ước {0} — {1}").format(
				self.name, self.party_name or self.loan_type
			)

		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.start_date
		je.user_remark = remark
		if need_skip:
			je.party_not_required = 1
		je.append("accounts", loan_row)
		je.append("accounts", bank_row)
		je.flags.ignore_permissions = True
		je.flags.ignore_vn_books_closing = True
		je.insert(ignore_permissions=True)
		je.submit()
		return je

	# ------------------------------------------------------------------
	# Hủy chứng từ
	# ------------------------------------------------------------------
	def _block_cancel_if_repaid(self):
		"""Chặn hủy khế ước khi đã có kỳ trả nợ ghi sổ (JE trả nợ docstatus 1) —
		phải hủy các JE trả nợ trước rồi mới hủy được khế ước."""
		for line in self.lines or []:
			if not line.journal_entry:
				continue
			if frappe.db.get_value("Journal Entry", line.journal_entry, "docstatus") == 1:
				frappe.throw(
					_(
						"Không thể hủy khế ước {0}: kỳ {1} đã ghi sổ trả nợ ({2})."
						" Hủy các chứng từ trả nợ trước."
					).format(self.name, line.ky, line.journal_entry),
					title=_("Đã có kỳ trả nợ ghi sổ"),
				)

	def _cancel_journal_entry(self, je_name):
		if not je_name:
			return
		if not frappe.db.exists("Journal Entry", je_name):
			return
		je = frappe.get_doc("Journal Entry", je_name)
		if je.docstatus == 1:
			je.flags.ignore_permissions = True
			je.flags.ignore_vn_books_closing = True
			je.cancel()
