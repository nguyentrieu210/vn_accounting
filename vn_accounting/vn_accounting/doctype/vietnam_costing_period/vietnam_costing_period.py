# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Kỳ tính giá thành theo Đối tượng tập hợp chi phí (GT-.YYYY.-.####).

Quy tắc quan sát từ MISA AMIS (giá thành công trình/đơn hàng, scope v1 tối giản):
- Chi phí công trình/sản phẩm treo TK 154* và gắn dimension "Đối tượng tập hợp
  chi phí" (Vietnam Cost Object) ngay trên chứng từ chi phí.
- Kỳ tính giá thành TẬP HỢP: mỗi đối tượng 1 dòng — dở dang đầu kỳ (lũy kế
  Nợ − Có 154* trước from_date) + chi phí tập hợp trong kỳ (Nợ − Có 154* trong
  [from_date, to_date]). Hai cột readonly — luôn đổ lại từ sổ cái khi Cất.
- NGHIỆM THU (ghi sổ): 1 Journal Entry gộp, mỗi dòng nghiệm thu > 0 là 1 cặp
  Nợ TK giá vốn (632) / Có TK 154 (wip_account), số tiền = giá trị nghiệm thu,
  gắn dimension đối tượng trên CẢ 2 dòng. Không được nghiệm thu vượt quá
  dở dang đầu kỳ + tập hợp trong kỳ của từng đối tượng.
- Hủy chứng từ → hủy Journal Entry nghiệm thu.

Scope v1: tập hợp TRỰC TIẾP + nghiệm thu — CHƯA phân bổ chi phí chung
(627/642 → 154) và chưa tính giá thành đơn vị sản phẩm nhập kho.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from vn_accounting.api.costing import (
	COST_OBJECT_FIELD,
	collect_costs_by_object,
	get_default_cogs_account,
	get_default_wip_account,
	has_cost_object_dimension,
)

TOLERANCE = 0.005

STATUS_DRAFT = "Nháp"
STATUS_ACCEPTED = "Đã nghiệm thu"
STATUS_CANCELLED = "Đã hủy"


class VietnamCostingPeriod(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._validate_dates()
		self._set_default_accounts()
		self._validate_lines()
		if self.docstatus == 0:
			# Cất nháp → luôn đổ lại số tập hợp từ sổ cái (chống số liệu cũ khi
			# người dùng sửa kỳ hoặc có chứng từ chi phí mới sau khi preview)
			self._refresh_costs_from_gl()
		self._compute_totals()
		self._validate_acceptance()
		if not self.status:
			self.status = STATUS_DRAFT

	def on_submit(self):
		if not self.lines:
			frappe.throw(
				_("Chưa có dòng đối tượng nào. Bấm \"Tập hợp chi phí\" trước khi nghiệm thu."),
				title=_("Thiếu dữ liệu tập hợp"),
			)
		je = self._make_acceptance_journal_entry()
		self.db_set({"journal_entry": je.name, "status": STATUS_ACCEPTED})

	def on_cancel(self):
		self._cancel_journal_entry()
		self.db_set("status", STATUS_CANCELLED)

	# ------------------------------------------------------------------
	# Validate
	# ------------------------------------------------------------------
	def _validate_dates(self):
		if not (self.from_date and self.to_date):
			frappe.throw(_("Vui lòng nhập đầy đủ Từ ngày và Đến ngày."))
		if getdate(self.from_date) > getdate(self.to_date):
			frappe.throw(_("Từ ngày không được lớn hơn Đến ngày."))
		if not self.posting_date:
			self.posting_date = self.to_date

	def _set_default_accounts(self):
		"""Điền TK mặc định: header 154 (Có khi nghiệm thu), từng dòng 632 (Nợ)."""
		if not self.wip_account:
			self.wip_account = get_default_wip_account(self.company)
		if not self.wip_account:
			frappe.throw(
				_("Công ty {0} chưa có TK chi phí dở dang (154) chi tiết.").format(self.company)
			)
		self._validate_account(self.wip_account, _("TK chi phí dở dang (154)"))

		default_cogs = None
		for line in self.lines:
			if not line.cogs_account:
				if default_cogs is None:
					default_cogs = get_default_cogs_account(self.company)
				line.cogs_account = default_cogs
			if not line.cogs_account:
				frappe.throw(
					_("Dòng {0}: Công ty {1} chưa có TK giá vốn (632) chi tiết.").format(
						line.idx, self.company
					)
				)
			self._validate_account(line.cogs_account, _("Dòng {0}: TK giá vốn").format(line.idx))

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

	def _validate_lines(self):
		seen = set()
		for line in self.lines:
			if not line.cost_object:
				frappe.throw(_("Dòng {0}: Chưa chọn đối tượng tập hợp chi phí.").format(line.idx))
			if line.cost_object in seen:
				frappe.throw(
					_("Dòng {0}: Đối tượng {1} bị lặp — mỗi đối tượng chỉ 1 dòng.").format(
						line.idx, line.cost_object
					)
				)
			seen.add(line.cost_object)
			if flt(line.acceptance_value) < 0:
				frappe.throw(
					_("Dòng {0}: Giá trị nghiệm thu không được âm.").format(line.idx)
				)

	def _refresh_costs_from_gl(self):
		"""Đổ lại dở dang đầu kỳ + chi phí tập hợp trong kỳ của từng dòng từ GL Entry.

		Chỉ cập nhật 2 cột readonly; giá trị nghiệm thu người dùng nhập giữ nguyên
		(dòng chưa nhập/None → mặc định = dở dang + tập hợp).
		"""
		if not self.lines:
			return
		if not has_cost_object_dimension():
			# Site chưa cài dimension — giữ nguyên số đã nhập, on_submit sẽ chặn
			# kèm hướng dẫn (tránh lỗi SQL khó hiểu khi cất nháp).
			return
		objects, _unassigned = collect_costs_by_object(self.company, self.from_date, self.to_date)
		for line in self.lines:
			agg = objects.get(line.cost_object) or {"opening": 0.0, "period": 0.0}
			line.opening_wip = flt(agg["opening"])
			line.period_cost = flt(agg["period"])
			if line.acceptance_value is None:
				line.acceptance_value = max(flt(line.opening_wip) + flt(line.period_cost), 0.0)

	def _compute_totals(self):
		self.total_period_cost = sum(flt(line.period_cost) for line in self.lines)
		self.total_acceptance = sum(flt(line.acceptance_value) for line in self.lines)

	def _validate_acceptance(self):
		"""Chặn nghiệm thu vượt quá dở dang đầu kỳ + tập hợp trong kỳ của từng đối tượng."""
		for line in self.lines:
			acceptance = flt(line.acceptance_value)
			if acceptance <= TOLERANCE:
				# Không nghiệm thu dòng này — luôn hợp lệ (kể cả đối tượng dư Có)
				continue
			available = flt(line.opening_wip) + flt(line.period_cost)
			if acceptance > available + TOLERANCE:
				frappe.throw(
					_(
						"Dòng {0}: Giá trị nghiệm thu {1} của đối tượng {2} vượt quá"
						" dở dang đầu kỳ + chi phí tập hợp trong kỳ ({3})."
					).format(
						line.idx,
						frappe.format_value(line.acceptance_value, {"fieldtype": "Currency"}),
						line.cost_object,
						frappe.format_value(available, {"fieldtype": "Currency"}),
					),
					title=_("Nghiệm thu vượt chi phí tập hợp"),
				)

	# ------------------------------------------------------------------
	# Journal Entry nghiệm thu
	# ------------------------------------------------------------------
	def _make_acceptance_journal_entry(self):
		if not has_cost_object_dimension():
			frappe.throw(
				_(
					"Chưa cài dimension \"Đối tượng tập hợp chi phí\" trên sổ cái —"
					" chạy vn_accounting.setup.dimensions.create_accounting_dimensions"
					" trước khi nghiệm thu."
				),
				title=_("Thiếu Accounting Dimension"),
			)

		accept_lines = [line for line in self.lines if flt(line.acceptance_value) > TOLERANCE]
		if not accept_lines:
			frappe.throw(
				_("Không có dòng nào có giá trị nghiệm thu lớn hơn 0 — không thể ghi sổ."),
				title=_("Chưa có giá trị nghiệm thu"),
			)

		default_cost_center = frappe.get_cached_value("Company", self.company, "cost_center")
		if not default_cost_center:
			cc = frappe.get_all(
				"Cost Center",
				filters={"company": self.company, "is_group": 0, "disabled": 0},
				pluck="name",
				limit=1,
			)
			default_cost_center = cc[0] if cc else None

		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.user_remark = _(
			"Nghiệm thu giá thành kỳ {0} – {1} — chứng từ {2}"
		).format(self.from_date, self.to_date, self.name)
		for line in accept_lines:
			amount = flt(line.acceptance_value)
			# Nợ 632 (giá vốn) — gắn dimension đối tượng để soi lại theo đối tượng
			je.append(
				"accounts",
				{
					"account": line.cogs_account,
					"debit_in_account_currency": amount,
					"cost_center": default_cost_center,
					COST_OBJECT_FIELD: line.cost_object,
				},
			)
			# Có 154 (dở dang) — gắn dimension để dở dang kỳ sau trừ đúng đối tượng
			je.append(
				"accounts",
				{
					"account": self.wip_account,
					"credit_in_account_currency": amount,
					"cost_center": default_cost_center,
					COST_OBJECT_FIELD: line.cost_object,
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
	# Tập hợp chi phí (gọi từ client — run_doc_method)
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def collect_costs(self):
		"""Dựng lại toàn bộ dòng đối tượng từ GL Entry TK 154* theo dimension.

		Mỗi đối tượng còn dở dang đầu kỳ / có phát sinh trong kỳ = 1 dòng; đề xuất
		nghiệm thu = dở dang + tập hợp (không âm). Chỉ chạy trên bản nháp — lưu
		luôn doc rồi trả {lines, total_period_cost, unassigned_period} cho FE.
		"""
		if self.docstatus != 0:
			frappe.throw(_("Chỉ tập hợp lại chi phí trên chứng từ nháp."))
		self._validate_dates()
		if not has_cost_object_dimension():
			frappe.throw(
				_(
					"Chưa cài dimension \"Đối tượng tập hợp chi phí\" trên sổ cái —"
					" chạy vn_accounting.setup.dimensions.create_accounting_dimensions."
				),
				title=_("Thiếu Accounting Dimension"),
			)

		objects, unassigned = collect_costs_by_object(self.company, self.from_date, self.to_date)
		default_cogs = get_default_cogs_account(self.company)

		self.set("lines", [])
		for cost_object in sorted(objects.keys()):
			agg = objects[cost_object]
			opening = flt(agg["opening"])
			period = flt(agg["period"])
			if abs(opening) < TOLERANCE and abs(period) < TOLERANCE:
				continue
			self.append(
				"lines",
				{
					"cost_object": cost_object,
					"opening_wip": opening,
					"period_cost": period,
					"acceptance_value": max(opening + period, 0.0),
					"cogs_account": default_cogs,
				},
			)
		self.save()

		return {
			"lines": [
				{
					"cost_object": line.cost_object,
					"cost_object_name": line.cost_object_name,
					"opening_wip": flt(line.opening_wip),
					"period_cost": flt(line.period_cost),
					"acceptance_value": flt(line.acceptance_value),
					"cogs_account": line.cogs_account,
				}
				for line in self.lines
			],
			"total_period_cost": flt(self.total_period_cost),
			"unassigned_period": flt(unassigned["period"]),
		}
