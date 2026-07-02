# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Phân bổ chi phí CCDC + chi phí trả trước hàng kỳ (PBCC).

Quy tắc quan sát từ MISA AMIS (04_Accounting_Logic_and_Posting_Rules.md mục 2.6,
_raw/tscd-ccdc-giathanh-tonghop.md phần CCDC):
- Số tiền phân bổ mỗi kỳ = Tổng giá trị / Số kỳ phân bổ; kỳ cuối lấy trọn phần còn lại.
- Ghi sổ sinh 1 Journal Entry gộp: mỗi dòng phân bổ = 1 cặp
  Nợ TK chi phí (627/641/642...) / Có TK chờ phân bổ (242).
- Không được phân bổ vượt quá giá trị còn lại của từng khoản.

Scheduler hàng tháng (tasks.monthly → generate_monthly_allocations) chỉ tạo
chứng từ NHÁP gợi ý — kế toán kiểm tra rồi tự ghi sổ, không tự động ghi sổ.

DRAFT — cần kế toán trưởng xác nhận (bút toán suy luận từ cấu trúc form MISA,
chưa có bút toán thật xác nhận).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, cint, flt, get_last_day, getdate, today

# Loại nguồn trên dòng phân bổ → DocType nguồn
SOURCE_TYPE_DOCTYPE_MAP = {
	"CCDC": "Vietnam Tool and Supplies",
	"Chi phí trả trước": "Vietnam Prepaid Expense",
}

STATUS_IN_USE = "Đang sử dụng"


class VietnamToolAllocationEntry(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._set_period()
		self._validate_lines()
		self.total_amount = sum(flt(line.amount) for line in self.allocations)

	def on_submit(self):
		if not self.allocations:
			frappe.throw(
				_("Chưa có dòng phân bổ nào. Bấm \"Lấy khoản chờ phân bổ\" trước khi ghi sổ."),
				title=_("Thiếu dữ liệu phân bổ"),
			)
		self._validate_against_remaining()
		je = self._make_journal_entry()
		self.db_set("journal_entry", je.name)
		self._update_sources(direction=1)

	def on_cancel(self):
		self._cancel_journal_entry()
		self._update_sources(direction=-1)

	# ------------------------------------------------------------------
	# Validate
	# ------------------------------------------------------------------
	def _set_period(self):
		d = getdate(self.posting_date)
		if not cint(self.month):
			self.month = d.month
		if not cint(self.year):
			self.year = d.year
		if not (1 <= cint(self.month) <= 12):
			frappe.throw(_("Tháng phân bổ phải nằm trong khoảng 1–12."))

	def _validate_lines(self):
		for line in self.allocations:
			line.source_doctype = SOURCE_TYPE_DOCTYPE_MAP.get(line.source_type)
			if not line.source_doctype:
				frappe.throw(
					_("Dòng {0}: Loại nguồn không hợp lệ ({1}).").format(line.idx, line.source_type)
				)
			if not line.source_document:
				frappe.throw(_("Dòng {0}: Chưa chọn chứng từ nguồn.").format(line.idx))
			if flt(line.amount) <= 0:
				frappe.throw(_("Dòng {0}: Số tiền phân bổ phải lớn hơn 0.").format(line.idx))

			src = frappe.db.get_value(
				line.source_doctype,
				line.source_document,
				["docstatus", "company", "expense_account", "source_account", "cost_center"],
				as_dict=True,
			)
			if not src:
				frappe.throw(
					_("Dòng {0}: Không tìm thấy chứng từ nguồn {1}.").format(
						line.idx, line.source_document
					)
				)
			if src.company != self.company:
				frappe.throw(
					_("Dòng {0}: Chứng từ nguồn {1} không thuộc công ty {2}.").format(
						line.idx, line.source_document, self.company
					)
				)

			# Điền TK mặc định từ chứng từ nguồn nếu người dùng chưa nhập
			if not line.debit_account:
				line.debit_account = src.expense_account
			if not line.credit_account:
				line.credit_account = src.source_account
			if not line.cost_center:
				line.cost_center = src.cost_center

			if not (line.debit_account and line.credit_account):
				frappe.throw(
					_("Dòng {0}: Thiếu TK Nợ (chi phí) hoặc TK Có (chờ phân bổ).").format(line.idx)
				)

	def _validate_against_remaining(self):
		"""Khóa từng chứng từ nguồn (SELECT ... FOR UPDATE) và chặn phân bổ vượt giá trị còn lại."""
		amount_by_source = {}
		for line in self.allocations:
			key = (line.source_doctype, line.source_document)
			amount_by_source[key] = amount_by_source.get(key, 0.0) + flt(line.amount)

		for (doctype, name), amount in amount_by_source.items():
			src = frappe.db.get_value(
				doctype,
				name,
				["docstatus", "status", "remaining_value"],
				as_dict=True,
				for_update=True,
			)
			if not src or cint(src.docstatus) != 1:
				frappe.throw(
					_("Chứng từ nguồn {0} chưa được ghi sổ — không thể phân bổ.").format(name)
				)
			if src.status != STATUS_IN_USE:
				frappe.throw(
					_("Chứng từ nguồn {0} đang ở trạng thái \"{1}\" — không thể phân bổ.").format(
						name, src.status
					)
				)
			if amount > flt(src.remaining_value) + 0.005:
				frappe.throw(
					_(
						"Tổng phân bổ {0} cho {1} vượt quá giá trị còn lại {2}."
					).format(
						frappe.format_value(amount, {"fieldtype": "Currency"}),
						name,
						frappe.format_value(src.remaining_value, {"fieldtype": "Currency"}),
					),
					title=_("Phân bổ vượt giá trị còn lại"),
				)

	# ------------------------------------------------------------------
	# Journal Entry
	# ------------------------------------------------------------------
	def _make_journal_entry(self):
		default_cost_center = frappe.get_cached_value("Company", self.company, "cost_center")
		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.user_remark = _("Phân bổ CCDC / chi phí trả trước kỳ {0}/{1} — chứng từ {2}").format(
			self.month, self.year, self.name
		)
		for line in self.allocations:
			cost_center = line.cost_center or default_cost_center
			je.append(
				"accounts",
				{
					"account": line.debit_account,
					"debit_in_account_currency": flt(line.amount),
					"cost_center": cost_center,
				},
			)
			je.append(
				"accounts",
				{
					"account": line.credit_account,
					"credit_in_account_currency": flt(line.amount),
					"cost_center": cost_center,
				},
			)
		je.flags.ignore_permissions = True
		je.insert(ignore_permissions=True)
		je.submit()
		return je

	def _cancel_journal_entry(self):
		if not self.journal_entry:
			return
		je = frappe.get_doc("Journal Entry", self.journal_entry)
		if je.docstatus == 1:
			je.flags.ignore_permissions = True
			je.cancel()

	# ------------------------------------------------------------------
	# Cập nhật chứng từ nguồn
	# ------------------------------------------------------------------
	def _update_sources(self, direction):
		"""Cộng (direction=1) / trừ (direction=-1) giá trị đã phân bổ vào từng chứng từ nguồn."""
		for line in self.allocations:
			source = frappe.get_doc(line.source_doctype, line.source_document)
			source.apply_allocation(direction * flt(line.amount))


# ----------------------------------------------------------------------
# API cho client + scheduler
# ----------------------------------------------------------------------
def _period_amount(source):
	"""Số tiền phân bổ kỳ này của 1 khoản: đều theo số kỳ, kỳ cuối lấy trọn phần còn lại."""
	periods = cint(source.allocation_periods) or 1
	total = flt(source.total_value)
	remaining = flt(source.remaining_value)
	per_period = flt(total / periods, 2)
	if per_period <= 0:
		return remaining
	periods_done = int(round(flt(source.allocated_value) / per_period))
	if periods_done >= periods - 1 or remaining <= per_period:
		return remaining
	return per_period


@frappe.whitelist()
def get_pending_allocations(company, posting_date=None):
	"""Gom mọi CCDC / chi phí trả trước đang sử dụng của công ty còn giá trị chờ phân bổ.

	Trả về danh sách dict khớp field của child "Vietnam Tool Allocation Line".
	"""
	frappe.has_permission("Vietnam Tool Allocation Entry", ptype="read", throw=True)
	if not company:
		frappe.throw(_("Vui lòng chọn Công ty."))
	posting_date = getdate(posting_date or today())

	rows = []

	tools = frappe.get_all(
		"Vietnam Tool and Supplies",
		filters={
			"docstatus": 1,
			"company": company,
			"status": STATUS_IN_USE,
			"remaining_value": [">", 0],
			"posting_date": ["<=", posting_date],
		},
		fields=[
			"name",
			"total_value",
			"allocation_periods",
			"allocated_value",
			"remaining_value",
			"expense_account",
			"source_account",
			"cost_center",
		],
		order_by="name asc",
	)
	for source in tools:
		amount = flt(_period_amount(source))
		if amount <= 0:
			continue
		rows.append(
			{
				"source_type": "CCDC",
				"source_doctype": "Vietnam Tool and Supplies",
				"source_document": source.name,
				"amount": amount,
				"debit_account": source.expense_account,
				"credit_account": source.source_account,
				"cost_center": source.cost_center,
			}
		)

	prepaids = frappe.get_all(
		"Vietnam Prepaid Expense",
		filters={
			"docstatus": 1,
			"company": company,
			"status": STATUS_IN_USE,
			"remaining_value": [">", 0],
			"start_date": ["<=", posting_date],
		},
		fields=[
			"name",
			"total_value",
			"allocation_periods",
			"allocated_value",
			"remaining_value",
			"expense_account",
			"source_account",
			"cost_center",
		],
		order_by="name asc",
	)
	for source in prepaids:
		amount = flt(_period_amount(source))
		if amount <= 0:
			continue
		rows.append(
			{
				"source_type": "Chi phí trả trước",
				"source_doctype": "Vietnam Prepaid Expense",
				"source_document": source.name,
				"amount": amount,
				"debit_account": source.expense_account,
				"credit_account": source.source_account,
				"cost_center": source.cost_center,
			}
		)

	return rows


def generate_monthly_allocations(posting_date=None):
	"""Tạo chứng từ Phân bổ CCDC dạng NHÁP cho mỗi công ty có khoản chờ phân bổ.

	Gọi từ tasks.monthly (scheduler chạy ngày đầu tháng) → kỳ phân bổ mặc định là
	THÁNG TRƯỚC, ngày hạch toán = ngày cuối tháng trước. Không tự ghi sổ — kế toán
	kiểm tra bản nháp rồi tự Submit.

	Idempotent: bỏ qua công ty đã có chứng từ (nháp hoặc đã ghi sổ) cùng tháng/năm.
	"""
	if posting_date:
		posting_date = getdate(posting_date)
	else:
		posting_date = get_last_day(add_months(getdate(today()), -1))
	month, year = posting_date.month, posting_date.year

	for company in frappe.get_all("Company", pluck="name"):
		try:
			if frappe.db.exists(
				"Vietnam Tool Allocation Entry",
				{"company": company, "month": month, "year": year, "docstatus": ["<", 2]},
			):
				continue

			rows = get_pending_allocations(company, posting_date)
			if not rows:
				continue

			doc = frappe.new_doc("Vietnam Tool Allocation Entry")
			doc.company = company
			doc.posting_date = posting_date
			doc.month = month
			doc.year = year
			for row in rows:
				doc.append("allocations", row)
			doc.flags.ignore_permissions = True
			doc.insert(ignore_permissions=True)
		except Exception:
			frappe.log_error(
				title=f"vn_accounting: generate_monthly_allocations {company}",
				message=frappe.get_traceback(),
			)
