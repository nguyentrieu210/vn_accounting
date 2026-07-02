# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Kết chuyển lãi lỗ minh bạch từng dòng (thay Period Closing Voucher).

Quy tắc quan sát từ MISA AMIS (04_Accounting_Logic_and_Posting_Rules.md, bút toán #6-10):
- TK đầu 5, 7 (doanh thu, thu nhập khác):  Nợ TK đó / Có 911
- TK đầu 6, 8 (chi phí, chi phí khác):     Nợ 911 / Có TK đó
- Dòng cuối: lãi → Nợ 911 / Có 4212; lỗ → Nợ 4212 / Có 911

Khi Submit sinh 1 Journal Entry chi tiết (mỗi dòng kết chuyển = 1 cặp Nợ/Có),
giữ nguyên audit trail như MISA. Khi Cancel hủy Journal Entry liên kết.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, formatdate, getdate

# Tiền tố account_number của các nhóm tài khoản
INCOME_PREFIXES = ("5", "7")
EXPENSE_PREFIXES = ("6", "8")


class VietnamProfitAllocationVoucher(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		if not self.posting_date and self.to_date:
			self.posting_date = self.to_date
		self._validate_dates()
		self._check_overlapping_period()
		self._validate_lines()
		self._compute_totals()

	def on_submit(self):
		if not self.allocations:
			frappe.throw(
				_("Chưa có dòng kết chuyển nào. Bấm \"Lấy số liệu kết chuyển\" trước khi ghi sổ."),
				title=_("Thiếu dữ liệu kết chuyển"),
			)
		self._make_journal_entry()

	def on_cancel(self):
		self._cancel_journal_entry()

	# ------------------------------------------------------------------
	# Validate
	# ------------------------------------------------------------------
	def _validate_dates(self):
		if not (self.from_date and self.to_date):
			frappe.throw(_("Vui lòng nhập đầy đủ Từ ngày và Đến ngày của kỳ kết chuyển."))
		if getdate(self.from_date) > getdate(self.to_date):
			frappe.throw(_("Từ ngày không được lớn hơn Đến ngày."))

	def _check_overlapping_period(self):
		"""Chặn 2 chứng từ kết chuyển đã ghi sổ của cùng công ty có kỳ giao nhau."""
		overlapping = frappe.db.sql(
			"""
			select name, from_date, to_date
			from `tabVietnam Profit Allocation Voucher`
			where docstatus = 1
				and company = %(company)s
				and name != %(name)s
				and from_date <= %(to_date)s
				and to_date >= %(from_date)s
			limit 1
			""",
			{
				"company": self.company,
				"name": self.name or "",
				"from_date": self.from_date,
				"to_date": self.to_date,
			},
			as_dict=True,
		)
		if overlapping:
			ov = overlapping[0]
			frappe.throw(
				_(
					"Đã tồn tại chứng từ kết chuyển {0} (đã ghi sổ) của công ty {1}"
					" cho kỳ {2} — {3} giao với kỳ của chứng từ này ({4} — {5})."
					" Mỗi kỳ chỉ được kết chuyển lãi lỗ 1 lần."
				).format(
					frappe.bold(ov.name),
					self.company,
					formatdate(ov.from_date),
					formatdate(ov.to_date),
					formatdate(self.from_date),
					formatdate(self.to_date),
				),
				title=_("Trùng kỳ kết chuyển"),
			)

	def _validate_lines(self):
		account_companies = self._get_account_map(
			[d.account for d in self.allocations if d.account]
			+ [d.debit_account for d in self.allocations if d.debit_account]
			+ [d.credit_account for d in self.allocations if d.credit_account]
		)
		for d in self.allocations:
			if not d.debit_account or not d.credit_account:
				frappe.throw(
					_("Dòng {0}: thiếu TK ghi Nợ hoặc TK ghi Có của bút toán kết chuyển.").format(d.idx)
				)
			if d.debit_account == d.credit_account:
				frappe.throw(
					_("Dòng {0}: TK ghi Nợ và TK ghi Có không được trùng nhau.").format(d.idx)
				)
			if flt(d.balance) <= 0:
				frappe.throw(
					_(
						"Dòng {0}: Số tiền kết chuyển phải lớn hơn 0"
						" (chiều Nợ/Có thể hiện bằng 2 cột TK ghi Nợ / TK ghi Có)."
					).format(d.idx)
				)
			for fieldname, label in (
				("account", _("Tài khoản kết chuyển")),
				("debit_account", _("TK ghi Nợ")),
				("credit_account", _("TK ghi Có")),
			):
				account = d.get(fieldname)
				if account and account_companies.get(account, {}).get("company") != self.company:
					frappe.throw(
						_("Dòng {0}: {1} {2} không thuộc công ty {3}.").format(
							d.idx, label, frappe.bold(account), self.company
						)
					)

	def _compute_totals(self):
		"""Tính lại tổng doanh thu / chi phí / lãi lỗ từ các dòng kết chuyển."""
		account_map = self._get_account_map([d.account for d in self.allocations if d.account])
		total_income = total_expense = 0.0
		for d in self.allocations:
			info = account_map.get(d.account) or {}
			number = (info.get("account_number") or "").strip()
			amount = flt(d.balance)
			if number.startswith(INCOME_PREFIXES):
				# Chiều thuận: Nợ TK doanh thu / Có 911. Nếu bị đảo vế (phát sinh
				# ngược chiều) thì trừ ngược lại để tổng phản ánh đúng.
				total_income += amount if d.account == d.debit_account else -amount
			elif number.startswith(EXPENSE_PREFIXES):
				# Chiều thuận: Nợ 911 / Có TK chi phí
				total_expense += amount if d.account == d.credit_account else -amount
			# TK 4212 (dòng chốt lãi/lỗ) không cộng vào 2 tổng trên
		self.total_income = flt(total_income)
		self.total_expense = flt(total_expense)
		self.profit_amount = flt(total_income) - flt(total_expense)

	def _get_account_map(self, accounts):
		"""Trả về {account_name: {account_number, company}} — truy vấn tham số hóa."""
		if not accounts:
			return {}
		rows = frappe.db.sql(
			"""
			select name, account_number, company
			from `tabAccount`
			where name in %(accounts)s
			""",
			{"accounts": list(set(accounts))},
			as_dict=True,
		)
		return {row.name: row for row in rows}

	# ------------------------------------------------------------------
	# Lấy số liệu kết chuyển (gọi từ client)
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def get_allocation_lines(self):
		"""Tổng hợp số phát sinh thuần trong kỳ của các TK đầu 5/6/7/8 (từ GL Entry)
		và sinh sẵn các dòng kết chuyển về TK 911, dòng cuối 911↔4212.

		Trả về dict: {lines, total_income, total_expense, profit_amount}.
		"""
		if not (self.company and self.from_date and self.to_date):
			frappe.throw(_("Vui lòng nhập Công ty, Từ ngày, Đến ngày trước khi lấy số liệu."))
		self._validate_dates()

		account_911 = self._get_target_account("911")
		account_4212 = self._get_target_account("4212")

		pl_accounts = frappe.db.sql(
			"""
			select name, account_number, account_name
			from `tabAccount`
			where company = %(company)s
				and is_group = 0
				and ifnull(account_number, '') != ''
				and (
					account_number like '5%%'
					or account_number like '6%%'
					or account_number like '7%%'
					or account_number like '8%%'
				)
			order by account_number, name
			""",
			{"company": self.company},
			as_dict=True,
		)

		net_by_account = {}
		if pl_accounts:
			for row in frappe.db.sql(
				"""
				select account, sum(debit) - sum(credit) as net_debit
				from `tabGL Entry`
				where is_cancelled = 0
					and company = %(company)s
					and posting_date between %(from_date)s and %(to_date)s
					and account in %(accounts)s
				group by account
				""",
				{
					"company": self.company,
					"from_date": self.from_date,
					"to_date": self.to_date,
					"accounts": [d.name for d in pl_accounts],
				},
				as_dict=True,
			):
				net_by_account[row.account] = flt(row.net_debit)

		lines = []
		total_income = total_expense = 0.0
		for acc in pl_accounts:
			net_debit = flt(net_by_account.get(acc.name))
			if not net_debit:
				# Bỏ qua tài khoản không phát sinh trong kỳ
				continue

			number = (acc.account_number or "").strip()
			if number.startswith(INCOME_PREFIXES):
				# Doanh thu/thu nhập: số dư Có trong kỳ, kết chuyển Nợ TK đó / Có 911
				amount = -net_debit
				total_income += amount
				debit_account, credit_account = acc.name, account_911.name
				remark = _("Kết chuyển doanh thu, thu nhập: {0} - {1}").format(
					number, acc.account_name
				)
			else:
				# Chi phí: số dư Nợ trong kỳ, kết chuyển Nợ 911 / Có TK đó
				amount = net_debit
				total_expense += amount
				debit_account, credit_account = account_911.name, acc.name
				remark = _("Kết chuyển chi phí: {0} - {1}").format(number, acc.account_name)

			if amount < 0:
				# Phát sinh ngược chiều thông thường (hiếm) — đảo vế để số tiền luôn dương
				amount = -amount
				debit_account, credit_account = credit_account, debit_account
				remark += _(" (phát sinh ngược chiều, đảo vế Nợ/Có)")

			lines.append(
				{
					"account": acc.name,
					"account_name": acc.account_name,
					"balance": amount,
					"debit_account": debit_account,
					"credit_account": credit_account,
					"remarks": remark,
				}
			)

		profit_amount = flt(total_income) - flt(total_expense)
		if lines and profit_amount:
			if profit_amount > 0:
				lines.append(
					{
						"account": account_4212.name,
						"account_name": account_4212.account_name,
						"balance": profit_amount,
						"debit_account": account_911.name,
						"credit_account": account_4212.name,
						"remarks": _("Kết chuyển lãi hoạt động kinh doanh trong kỳ"),
					}
				)
			else:
				lines.append(
					{
						"account": account_4212.name,
						"account_name": account_4212.account_name,
						"balance": -profit_amount,
						"debit_account": account_4212.name,
						"credit_account": account_911.name,
						"remarks": _("Kết chuyển lỗ hoạt động kinh doanh trong kỳ"),
					}
				)

		return {
			"lines": lines,
			"total_income": flt(total_income),
			"total_expense": flt(total_expense),
			"profit_amount": profit_amount,
		}

	def _get_target_account(self, number_prefix):
		"""Tìm TK ledger (is_group=0) của company có account_number bắt đầu bằng
		number_prefix (911/4212) — ưu tiên số hiệu ngắn nhất (TK tổng hợp nhất)."""
		rows = frappe.db.sql(
			"""
			select name, account_name, account_number
			from `tabAccount`
			where company = %(company)s
				and is_group = 0
				and account_number like %(prefix)s
			order by char_length(account_number), account_number, name
			limit 1
			""",
			{"company": self.company, "prefix": number_prefix + "%"},
			as_dict=True,
		)
		if not rows:
			frappe.throw(
				_(
					"Không tìm thấy tài khoản {0} (dạng ledger, không phải nhóm) trong"
					" hệ thống tài khoản của công ty {1}. Hãy kiểm tra lại Chart of Accounts"
					" (trường Số hiệu tài khoản / Account Number)."
				).format(frappe.bold(number_prefix), self.company),
				title=_("Thiếu tài khoản kết chuyển"),
			)
		return rows[0]

	# ------------------------------------------------------------------
	# Journal Entry
	# ------------------------------------------------------------------
	def _make_journal_entry(self):
		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.user_remark = _("Kết chuyển lãi lỗ kỳ {0} — {1} (chứng từ {2})").format(
			formatdate(self.from_date), formatdate(self.to_date), self.name
		)
		for d in self.allocations:
			amount = flt(d.balance)
			je.append(
				"accounts",
				{
					"account": d.debit_account,
					"debit_in_account_currency": amount,
					"credit_in_account_currency": 0,
					"user_remark": d.remarks,
				},
			)
			je.append(
				"accounts",
				{
					"account": d.credit_account,
					"debit_in_account_currency": 0,
					"credit_in_account_currency": amount,
					"user_remark": d.remarks,
				},
			)
		# Thống nhất với Vietnam Tool Allocation Entry: quyền nghiệp vụ đã được
		# kiểm ở chính voucher (submit/cancel), bút toán sinh ra đi kèm hệ thống
		# nên bỏ qua permission trên Journal Entry (role VN không cần cấp quyền JE).
		je.flags.ignore_permissions = True
		je.insert(ignore_permissions=True)
		je.submit()
		self.db_set("journal_entry", je.name)
		frappe.msgprint(
			_("Đã ghi sổ bút toán kết chuyển {0}.").format(frappe.bold(je.name)),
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
				_("Đã hủy bút toán kết chuyển {0}.").format(frappe.bold(je.name)),
				alert=True,
				indicator="orange",
			)
