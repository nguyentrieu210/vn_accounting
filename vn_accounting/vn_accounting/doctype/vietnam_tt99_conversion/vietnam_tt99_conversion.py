# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Chuyển đổi số dư TT200/2014 → TT99/2025 (Điều 29, Điều 30 TT99/2025/TT-BTC).

Quy trình:
1. get_conversion_lines() (whitelisted, gọi từ nút "Lấy số dư cần chuyển đổi"):
   quét các Account leaf của company còn số dư đến conversion_date (từ GL Entry,
   is_cancelled=0) mà số hiệu TK KHÔNG tồn tại trong cây TT99
   (data/vn_tt99_coa.json) HOẶC bảng mapping (data/tt200_to_tt99_mapping.json)
   bảo phải chuyển sang số hiệu khác. Dòng auto=1: máy tìm/tự tạo TK đích theo
   cây TT99; dòng auto=0 (xử lý theo bản chất — 161/461, tách số dư 138/2413/3388):
   TK đích để trống, kế toán tự chọn.
2. on_submit: sinh 1 Journal Entry đảo số dư ngày conversion_date
   (dư Nợ → Có TK cũ / Nợ TK mới; dư Có → Nợ TK cũ / Có TK mới), submit, link lại.
3. on_cancel: hủy Journal Entry liên kết.

DRAFT — cần kế toán trưởng xác nhận: bảng mapping tổng hợp từ nguồn thứ cấp
(MISA/Fast/AMnote/Crowe + Hỏi đáp CSTC), chưa đối chiếu nguyên văn Điều 29 bản gốc.
"""

import json

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, formatdate

# Node props trong JSON chart template (theo erpnext create_charts) — không phải TK con
CHART_NODE_PROPS = {"account_number", "account_type", "root_type", "is_group", "tax_rate"}

NOTE_AUTO_CREATED = "TK đích tự tạo"


def _get_data_file(filename):
	path = frappe.get_app_path("vn_accounting", "vn_accounting", "data", filename)
	with open(path, encoding="utf-8") as f:
		return json.load(f)


def get_mapping_rows():
	"""Bảng mapping TT200 → TT99 dạng {tk_tt200: row} (data/tt200_to_tt99_mapping.json)."""
	data = _get_data_file("tt200_to_tt99_mapping.json")
	rows = {}
	for row in data.get("mapping") or []:
		number = (row.get("tk_tt200") or "").strip()
		if number:
			rows[number] = row
	return rows


def get_tt99_chart_index():
	"""Cây TT99 (data/vn_tt99_coa.json) dạng phẳng:
	{account_number: {"account_name": ..., "parent_numbers": [cha gần nhất, ..., xa nhất]}}.
	"""
	chart = _get_data_file("vn_tt99_coa.json")
	index = {}

	def walk(node, parent_numbers):
		for key, value in node.items():
			if key in CHART_NODE_PROPS or not isinstance(value, dict):
				continue
			number = (value.get("account_number") or "").strip()
			if number:
				index[number] = {"account_name": key, "parent_numbers": list(parent_numbers)}
				walk(value, [number] + parent_numbers)
			else:
				walk(value, parent_numbers)

	walk(chart.get("tree") or {}, [])
	return index


class VietnamTT99Conversion(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._check_company_has_coa()
		self._check_duplicate_conversion()
		self._validate_lines()
		if self.docstatus == 0:
			self.status = "Nháp"

	def on_submit(self):
		if not self.lines:
			frappe.throw(
				_(
					"Chưa có dòng chuyển đổi nào."
					" Bấm \"Lấy số dư cần chuyển đổi\" trước khi ghi sổ."
				),
				title=_("Thiếu dữ liệu chuyển đổi"),
			)
		self._make_journal_entry()
		self.db_set("status", "Đã ghi sổ")

	def on_cancel(self):
		self._cancel_journal_entry()
		self.db_set("status", "Đã hủy")

	# ------------------------------------------------------------------
	# Validate
	# ------------------------------------------------------------------
	def _check_company_has_coa(self):
		if not self.company:
			return
		if not frappe.db.exists("Account", {"company": self.company, "is_group": 0}):
			frappe.throw(
				_(
					"Công ty {0} chưa có hệ thống tài khoản (Chart of Accounts)."
					" Hãy dựng COA TT200 (số dư nguồn) trước khi chuyển đổi."
				).format(frappe.bold(self.company)),
				title=_("Thiếu hệ thống tài khoản"),
			)

	def _check_duplicate_conversion(self):
		"""Mỗi công ty chỉ có 1 chứng từ chuyển đổi đã ghi sổ (nghĩa vụ 1 lần đầu 2026)."""
		existing = frappe.db.get_value(
			"Vietnam TT99 Conversion",
			{"company": self.company, "docstatus": 1, "name": ("!=", self.name or "")},
		)
		if existing:
			frappe.throw(
				_(
					"Đã tồn tại chứng từ chuyển đổi {0} (đã ghi sổ) của công ty {1}."
					" Mỗi công ty chỉ chuyển đổi số dư TT200 → TT99 một lần;"
					" nếu cần làm lại hãy hủy chứng từ cũ trước."
				).format(frappe.bold(existing), self.company),
				title=_("Trùng chứng từ chuyển đổi"),
			)

	def _validate_lines(self):
		account_map = self._get_account_map(
			[d.old_account for d in self.lines if d.old_account]
			+ [d.new_account for d in self.lines if d.new_account]
		)
		for d in self.lines:
			if d.old_account and d.new_account and d.old_account == d.new_account:
				frappe.throw(
					_("Dòng {0}: TK cũ và TK mới không được trùng nhau.").format(d.idx)
				)
			if flt(d.balance_debit) and flt(d.balance_credit):
				frappe.throw(
					_(
						"Dòng {0}: chỉ được nhập 1 trong 2 cột Số dư Nợ / Số dư Có"
						" (số dư chốt của 1 tài khoản chỉ nằm 1 bên)."
					).format(d.idx)
				)
			for fieldname, label in (
				("old_account", _("TK cũ")),
				("new_account", _("TK mới")),
			):
				account = d.get(fieldname)
				if not account:
					continue
				info = account_map.get(account) or {}
				if info.get("company") != self.company:
					frappe.throw(
						_("Dòng {0}: {1} {2} không thuộc công ty {3}.").format(
							d.idx, label, frappe.bold(account), self.company
						)
					)
				if info.get("is_group"):
					frappe.throw(
						_(
							"Dòng {0}: {1} {2} là tài khoản nhóm (group),"
							" không hạch toán trực tiếp được."
						).format(d.idx, label, frappe.bold(account))
					)
		if self.docstatus == 1:
			# Khi ghi sổ: mọi dòng phải có TK đích (dòng auto=0 bắt kế toán tự chọn)
			missing = [d.idx for d in self.lines if not d.new_account]
			if missing:
				frappe.throw(
					_(
						"Các dòng {0} chưa có TK mới (TT99)."
						" Dòng cảnh báo (Tự động = 0) phải rà soát bản chất số dư"
						" và tự chọn TK đích trước khi ghi sổ."
					).format(frappe.bold(", ".join(str(i) for i in missing))),
					title=_("Thiếu tài khoản đích"),
				)

	def _get_account_map(self, accounts):
		"""{account_name: {account_number, company, is_group}} — truy vấn tham số hóa."""
		if not accounts:
			return {}
		rows = frappe.db.sql(
			"""
			select name, account_number, company, is_group
			from `tabAccount`
			where name in %(accounts)s
			""",
			{"accounts": list(set(accounts))},
			as_dict=True,
		)
		return {row.name: row for row in rows}

	# ------------------------------------------------------------------
	# Lấy số dư cần chuyển đổi (gọi từ client)
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def get_conversion_lines(self):
		"""Quét TK TT200 còn số dư đến conversion_date cần chuyển sang TT99.

		Trả về dict {lines, auto_count, manual_count}.
		"""
		if not (self.company and self.conversion_date):
			frappe.throw(
				_("Vui lòng nhập Công ty và Ngày chuyển đổi trước khi lấy số dư.")
			)
		self._check_company_has_coa()

		mapping = get_mapping_rows()
		tt99_index = get_tt99_chart_index()

		accounts = frappe.db.sql(
			"""
			select name, account_number, account_name
			from `tabAccount`
			where company = %(company)s
				and is_group = 0
				and ifnull(account_number, '') != ''
			order by account_number, name
			""",
			{"company": self.company},
			as_dict=True,
		)

		balances = {}
		if accounts:
			for row in frappe.db.sql(
				"""
				select account, sum(debit) - sum(credit) as net_debit
				from `tabGL Entry`
				where is_cancelled = 0
					and company = %(company)s
					and posting_date <= %(conversion_date)s
					and account in %(accounts)s
				group by account
				""",
				{
					"company": self.company,
					"conversion_date": self.conversion_date,
					"accounts": [d.name for d in accounts],
				},
				as_dict=True,
			):
				balances[row.account] = flt(row.net_debit)

		lines = []
		for acc in accounts:
			net_debit = flt(balances.get(acc.name))
			if not net_debit:
				continue  # không còn số dư — không phải chuyển

			number = (acc.account_number or "").strip()
			row = mapping.get(number)
			if row:
				target_number = (row.get("tk_tt99") or "").strip() or None
				if target_number == number:
					# Giữ nguyên số hiệu theo TT99 — không phát sinh bút toán chuyển
					continue
				line = self._build_line(acc, net_debit, row, target_number)
			elif number in tt99_index:
				# TK vẫn tồn tại trong TT99 và mapping không bảo chuyển — giữ nguyên
				continue
			else:
				# TK TT200 bị bỏ nhưng chưa có trong bảng mapping — bắt chọn tay
				line = self._build_line(acc, net_debit, None, None)
			lines.append(line)

		return {
			"lines": lines,
			"auto_count": sum(1 for line in lines if line["auto"]),
			"manual_count": sum(1 for line in lines if not line["auto"]),
		}

	def _build_line(self, acc, net_debit, mapping_row, target_number):
		"""Dựng 1 dòng chuyển đổi từ Account + số dư + dòng mapping (có thể None)."""
		notes = []
		new_account = new_account_number = None
		auto = 0

		if mapping_row:
			if mapping_row.get("dieu_kien"):
				notes.append(mapping_row["dieu_kien"])
			if cint_bool(mapping_row.get("auto")) and target_number:
				auto = 1
				new_account, created = self._get_or_create_target_account(target_number)
				new_account_number = target_number
				if created:
					notes.insert(
						0,
						"{0} (số hiệu {1}, theo cây TT99) — kiểm tra lại vị trí trên COA.".format(
							NOTE_AUTO_CREATED, target_number
						),
					)
			else:
				# auto=false: bắt kế toán rà soát bản chất, tự chọn TK đích
				if target_number:
					notes.append(
						_("Gợi ý TK đích theo mapping: {0} — tự chọn sau khi tách/rà soát số dư.").format(
							target_number
						)
					)
				if not mapping_row.get("dieu_kien") and mapping_row.get("ghi_chu"):
					notes.append(mapping_row["ghi_chu"])
		else:
			notes.append(
				_(
					"TK {0} không có trong hệ thống tài khoản TT99 và chưa có trong"
					" bảng mapping chuyển đổi — kế toán tự chọn TK đích."
				).format(acc.account_number)
			)

		return {
			"old_account": acc.name,
			"old_account_number": acc.account_number,
			"balance_debit": net_debit if net_debit > 0 else 0,
			"balance_credit": -net_debit if net_debit < 0 else 0,
			"new_account": new_account,
			"new_account_number": new_account_number,
			"auto": auto,
			"note": "\n".join(notes),
		}

	def _get_or_create_target_account(self, number):
		"""Tìm Account đích (leaf) của company theo account_number; chưa có thì tự tạo
		theo cây TT99 (data/vn_tt99_coa.json) dưới TK cha gần nhất đang tồn tại.

		Trả về (account_name, created_bool).
		"""
		existing = frappe.db.get_value(
			"Account", {"company": self.company, "account_number": number, "is_group": 0}
		)
		if existing:
			return existing, False

		tt99_index = get_tt99_chart_index()
		node = tt99_index.get(number)
		if not node:
			frappe.throw(
				_(
					"Không tìm thấy TK {0} trong cây tài khoản TT99"
					" (data/vn_tt99_coa.json) để tự tạo TK đích."
				).format(frappe.bold(number)),
				title=_("Thiếu tài khoản đích"),
			)

		parent_account = None
		for parent_number in node["parent_numbers"]:
			parent_account = frappe.db.get_value(
				"Account",
				{"company": self.company, "account_number": parent_number, "is_group": 1},
			)
			if parent_account:
				break
		if not parent_account:
			frappe.throw(
				_(
					"Không tìm thấy TK cha (dạng nhóm) nào của TK {0} ({1}) trong COA"
					" của công ty {2} để tự tạo TK đích. Hãy tạo tay Account số hiệu {0}"
					" rồi chọn vào cột TK mới."
				).format(
					frappe.bold(number),
					" → ".join(node["parent_numbers"]) or _("gốc"),
					self.company,
				),
				title=_("Không tự tạo được tài khoản đích"),
			)

		account = frappe.get_doc(
			{
				"doctype": "Account",
				"company": self.company,
				"parent_account": parent_account,
				"account_name": node["account_name"],
				"account_number": number,
				"is_group": 0,
			}
		)
		account.flags.ignore_permissions = True
		account.insert(ignore_permissions=True)
		return account.name, True

	# ------------------------------------------------------------------
	# Journal Entry
	# ------------------------------------------------------------------
	def _make_journal_entry(self):
		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.conversion_date
		je.user_remark = _(
			"Chuyển đổi số dư TT200 → TT99 theo Điều 29 TT99/2025/TT-BTC,"
			" chốt số dư ngày {0} (chứng từ {1})"
		).format(formatdate(self.conversion_date), self.name)

		count = 0
		for d in self.lines:
			amount = flt(d.balance_debit) - flt(d.balance_credit)
			if not amount:
				continue
			remark = _("Chuyển số dư TK {0} → TK {1}").format(
				d.old_account_number, d.new_account_number or d.new_account
			)
			if amount > 0:
				# Dư Nợ: Có TK cũ / Nợ TK mới
				debit_account, credit_account = d.new_account, d.old_account
			else:
				# Dư Có: Nợ TK cũ / Có TK mới
				debit_account, credit_account = d.old_account, d.new_account
				amount = -amount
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
			count += 1

		if not count:
			frappe.throw(
				_(
					"Không có dòng nào có số dư khác 0 —"
					" không sinh được bút toán chuyển đổi."
				),
				title=_("Thiếu số dư chuyển đổi"),
			)

		# Thống nhất với Vietnam Profit Allocation Voucher: quyền nghiệp vụ đã kiểm
		# ở chính chứng từ này, JE sinh kèm hệ thống nên bỏ qua permission JE.
		je.flags.ignore_permissions = True
		je.insert(ignore_permissions=True)
		je.submit()
		self.db_set("journal_entry", je.name)
		frappe.msgprint(
			_("Đã ghi sổ bút toán chuyển đổi {0}.").format(frappe.bold(je.name)),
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
				_("Đã hủy bút toán chuyển đổi {0}.").format(frappe.bold(je.name)),
				alert=True,
				indicator="orange",
			)


def cint_bool(value):
	"""true/1/'1' → True; None/false/0 → False (mapping json dùng bool chuẩn)."""
	return bool(value) and value not in ("0", "false", "False")
