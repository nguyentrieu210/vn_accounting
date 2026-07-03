# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Kiểm kê quỹ tiền mặt (Vietnam Cash Count).

Đối chiếu số dư sổ quỹ TK 111 với số thực tế đếm được (nhập tay hoặc cộng từ bảng
mệnh giá). Chênh lệch = thực tế - sổ:
- Thừa quỹ (difference > 0): Nợ 111 / Có 3381 (tài sản thừa chờ xử lý);
- Thiếu quỹ (difference < 0): Nợ 1381 (tài sản thiếu chờ xử lý) / Có 111.

Mặc định KHI GHI SỔ chỉ ghi nhận biên bản (status = "Da ghi nhan"), KHÔNG sinh bút
toán. Nếu tích create_adjustment và có chênh lệch → sinh 1 Journal Entry điều chỉnh
(status = "Da dieu chinh"), khi hủy sẽ hủy luôn Journal Entry liên kết.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, formatdate, getdate

# Tiền tố account_number của TK tiền mặt và TK thừa/thiếu chờ xử lý
CASH_PREFIX = "111"
SHORTAGE_PREFIX = "1381"
SURPLUS_PREFIX = "3381"

TOLERANCE = 0.005


class VietnamCashCount(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._validate_account()
		self._compute_denominations()
		self._compute_difference()
		self._set_status_draft()

	def on_submit(self):
		# Chốt lại số dư sổ tại thời điểm ghi sổ để biên bản phản ánh đúng
		self.db_set("book_balance", self._fetch_book_balance())
		self._compute_difference()
		self.db_set("difference", self.difference)
		if self.create_adjustment and abs(flt(self.difference)) >= TOLERANCE:
			self._make_journal_entry()
			self.db_set("status", "Da dieu chinh")
		else:
			self.db_set("status", "Da ghi nhan")

	def on_cancel(self):
		self._cancel_journal_entry()
		self.db_set("status", "Da huy")

	# ------------------------------------------------------------------
	# Validate & tính toán
	# ------------------------------------------------------------------
	def _set_status_draft(self):
		if self.docstatus == 0:
			self.status = "Nhap"

	def _validate_account(self):
		if not (self.account and self.company):
			return
		acc = frappe.db.get_value(
			"Account",
			self.account,
			["company", "account_number", "is_group"],
			as_dict=True,
		)
		if not acc:
			frappe.throw(_("Tài khoản {0} không tồn tại.").format(self.account))
		if acc.company != self.company:
			frappe.throw(
				_("Tài khoản {0} không thuộc công ty {1}.").format(
					frappe.bold(self.account), self.company
				)
			)
		if acc.is_group:
			frappe.throw(
				_("Tài khoản kiểm kê {0} là tài khoản nhóm — hãy chọn tài khoản chi tiết (ledger).").format(
					frappe.bold(self.account)
				)
			)
		number = (acc.account_number or "").strip()
		if not number.startswith(CASH_PREFIX):
			frappe.throw(
				_(
					"Tài khoản kiểm kê quỹ phải là tài khoản tiền mặt (số hiệu bắt đầu bằng 111)."
					" Tài khoản {0} có số hiệu {1}."
				).format(frappe.bold(self.account), number or _("(trống)"))
			)

	def _compute_denominations(self):
		"""Tính thành tiền từng dòng mệnh giá; nếu có dòng thì cộng tổng ghi đè
		counted_amount để số thực tế nhất quán với bảng kê."""
		if not self.denominations:
			return
		total = 0.0
		for d in self.denominations:
			amount = flt(d.denomination) * flt(d.quantity)
			d.amount = amount
			total += amount
		self.counted_amount = flt(total)

	def _compute_difference(self):
		self.difference = flt(self.counted_amount) - flt(self.book_balance)

	def _fetch_book_balance(self):
		"""Số dư sổ TK tiền mặt đến hết Ngày kiểm kê (erpnext get_balance_on)."""
		from erpnext.accounts.utils import get_balance_on

		return flt(
			get_balance_on(
				account=self.account,
				date=self.count_date or None,
				company=self.company or None,
			)
		)

	# ------------------------------------------------------------------
	# Lấy số dư sổ (gọi từ client)
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def get_book_balance(self):
		"""Lấy số dư sổ quỹ đến hết Ngày kiểm kê, gán vào book_balance và tính lại
		chênh lệch. Trả về dict {book_balance, counted_amount, difference}."""
		if not (self.account and self.company):
			frappe.throw(_("Vui lòng chọn Công ty và Tài khoản quỹ tiền mặt trước khi lấy số dư."))
		self._validate_account()
		self.book_balance = self._fetch_book_balance()
		self._compute_difference()
		return {
			"book_balance": flt(self.book_balance),
			"counted_amount": flt(self.counted_amount),
			"difference": flt(self.difference),
		}

	# ------------------------------------------------------------------
	# Journal Entry điều chỉnh
	# ------------------------------------------------------------------
	def _resolve_account(self, chosen, prefix, label):
		"""TK ghi bút toán điều chỉnh: ưu tiên TK người dùng chọn (validate cùng
		công ty), nếu trống thì tự tìm theo tiền tố số hiệu."""
		if chosen:
			acc = frappe.db.get_value(
				"Account", chosen, ["company", "is_group"], as_dict=True
			)
			if not acc:
				frappe.throw(_("Tài khoản {0} không tồn tại.").format(chosen))
			if acc.company != self.company:
				frappe.throw(
					_("{0} {1} không thuộc công ty {2}.").format(
						label, frappe.bold(chosen), self.company
					)
				)
			if acc.is_group:
				frappe.throw(
					_("{0} {1} là tài khoản nhóm — hãy chọn tài khoản chi tiết.").format(
						label, frappe.bold(chosen)
					)
				)
			return chosen
		return self._find_account_by_prefix(prefix, label)

	def _find_account_by_prefix(self, prefix, label):
		rows = frappe.db.sql(
			"""
			select name
			from `tabAccount`
			where company = %(company)s
				and is_group = 0
				and account_number like %(prefix)s
			order by char_length(account_number), account_number, name
			limit 1
			""",
			{"company": self.company, "prefix": prefix + "%"},
		)
		if not rows:
			frappe.throw(
				_(
					"Không tìm thấy tài khoản {0} (dạng ledger) trong hệ thống tài khoản"
					" của công ty {1}. Hãy khai báo TK {0} hoặc chọn tay {2}."
				).format(frappe.bold(prefix), self.company, label),
				title=_("Thiếu tài khoản điều chỉnh"),
			)
		return rows[0][0]

	def _make_journal_entry(self):
		diff = flt(self.difference)
		amount = abs(diff)
		if diff > 0:
			# Thừa quỹ: Nợ 111 / Có 3381
			debit_account = self.account
			credit_account = self._resolve_account(
				self.surplus_account, SURPLUS_PREFIX, _("TK tài sản thừa chờ xử lý")
			)
			remark = _("Điều chỉnh thừa quỹ tiền mặt theo biên bản kiểm kê {0}").format(self.name)
		else:
			# Thiếu quỹ: Nợ 1381 / Có 111
			debit_account = self._resolve_account(
				self.shortage_account, SHORTAGE_PREFIX, _("TK tài sản thiếu chờ xử lý")
			)
			credit_account = self.account
			remark = _("Điều chỉnh thiếu quỹ tiền mặt theo biên bản kiểm kê {0}").format(self.name)

		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.count_date
		je.user_remark = remark
		je.append(
			"accounts",
			{
				"account": debit_account,
				"debit_in_account_currency": amount,
				"credit_in_account_currency": 0,
				"user_remark": remark,
			},
		)
		je.append(
			"accounts",
			{
				"account": credit_account,
				"debit_in_account_currency": 0,
				"credit_in_account_currency": amount,
				"user_remark": remark,
			},
		)
		# Quyền nghiệp vụ đã kiểm ở chính chứng từ kiểm kê (submit); bút toán sinh
		# kèm hệ thống nên bỏ qua permission trên Journal Entry — nhất quán với
		# Vietnam Profit Allocation Voucher / Vietnam Tool Allocation Entry.
		je.flags.ignore_permissions = True
		je.insert(ignore_permissions=True)
		je.submit()
		self.db_set("journal_entry", je.name)
		frappe.msgprint(
			_("Đã ghi sổ bút toán điều chỉnh chênh lệch quỹ {0}.").format(frappe.bold(je.name)),
			alert=True,
			indicator="green",
		)

	def _cancel_journal_entry(self):
		if not self.journal_entry:
			return
		if not frappe.db.exists("Journal Entry", self.journal_entry):
			return
		je = frappe.get_doc("Journal Entry", self.journal_entry)
		if je.docstatus == 1:
			je.flags.ignore_permissions = True
			je.cancel()
			frappe.msgprint(
				_("Đã hủy bút toán điều chỉnh chênh lệch quỹ {0}.").format(frappe.bold(je.name)),
				alert=True,
				indicator="orange",
			)
