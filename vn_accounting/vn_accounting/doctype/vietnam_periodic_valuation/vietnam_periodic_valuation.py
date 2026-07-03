# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Kỳ tính giá xuất kho bình quân gia quyền CUỐI KỲ (GXK-.YYYY.-.####).

Nhân bản MISA "Tính giá xuất kho". ERPNext ghi giá vốn theo bình quân DI ĐỘNG
(hoặc FIFO) tại từng lần xuất; kế toán VN thường dùng bình quân gia quyền CẢ KỲ:

    Đơn giá BQGQ = (GT tồn đầu kỳ + GT nhập trong kỳ) / (SL tồn đầu + SL nhập)

Doc này TÍNH lại đơn giá BQGQ cả kỳ cho mỗi (Mã hàng, Kho) — tái dùng engine của
report tinh_gia_xuat_kho_dinh_ky (get_opening/get_movement, KHÔNG chép SQL) — suy
ra giá trị xuất theo BQGQ và so với giá vốn ĐÃ GHI trên sổ, rồi GHI SỔ điều chỉnh:

- collect(): dựng lại toàn bộ dòng từ Stock Ledger Entry (chỉ trên bản nháp).
- validate(): docstatus 0 + có dòng → tự đổ lại (chống số cũ); tính total_*.
- on_submit(): sinh 1 JE điều chỉnh giá vốn. Gộp chênh lệch theo TK tồn kho:
  acct_diff = Σ diff các dòng cùng TK tồn. Với mỗi TK tồn có |acct_diff| > tolerance:
    * acct_diff > 0 (BQGQ > đã ghi → tăng giá vốn): Nợ 632 / Có <TK tồn> = acct_diff;
    * acct_diff < 0 (giảm giá vốn):                   Nợ <TK tồn> / Có 632 = |acct_diff|.
  JE gộp CÂN Nợ = Có (mỗi cặp tự cân). Tổng chênh lệch ≈ 0 → KHÔNG tạo JE.
- on_cancel(): hủy JE + status "Đã hủy".

⚠️ Site này kho.account = null → JE thẳng vào TK 15x (stock-type) CHẠY được (ERPNext
chỉ chặn khi warehouse map vào TK đó). Guard leaf account + company như các controller
khác (Vietnam Costing Period).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from vn_accounting.vn_accounting.report.tinh_gia_xuat_kho_dinh_ky.tinh_gia_xuat_kho_dinh_ky import (
	get_movement,
	get_opening,
)

TOLERANCE = 0.005

STATUS_DRAFT = "Nháp"
STATUS_DONE = "Đã kết chuyển"
STATUS_CANCELLED = "Đã hủy"


class VietnamPeriodicValuation(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._validate_dates()
		self._set_default_cogs_account()
		if self.docstatus == 0 and self.lines:
			# Cất nháp → luôn đổ lại số từ Stock Ledger Entry (chống số liệu cũ khi
			# người dùng sửa kỳ hoặc có chứng từ kho mới sau khi preview).
			self._rebuild_lines()
		self._compute_totals()
		if not self.status:
			self.status = STATUS_DRAFT

	def on_submit(self):
		if not self.lines:
			frappe.throw(
				_("Chưa có dòng mặt hàng nào. Bấm \"Tính giá BQGQ\" trước khi kết chuyển."),
				title=_("Thiếu dữ liệu tính giá"),
			)
		je = self._make_adjustment_journal_entry()
		updates = {"status": STATUS_DONE}
		if je:
			updates["journal_entry"] = je.name
		self.db_set(updates)

	def on_cancel(self):
		self._cancel_journal_entry(self.journal_entry)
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

	def _set_default_cogs_account(self):
		if not self.cogs_account:
			self.cogs_account = get_default_cogs_account(self.company)
		if not self.cogs_account:
			frappe.throw(
				_("Công ty {0} chưa có TK giá vốn (632) chi tiết.").format(self.company)
			)
		self._validate_account(self.cogs_account, _("TK giá vốn (632)"))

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

	def _compute_totals(self):
		self.total_bqgq_cogs = sum(flt(line.out_val_bqgq) for line in self.lines)
		self.total_booked_cogs = sum(flt(line.out_val_booked) for line in self.lines)
		self.total_diff = sum(flt(line.diff) for line in self.lines)

	# ------------------------------------------------------------------
	# Dựng lại dòng từ Stock Ledger Entry (engine report BQGQ)
	# ------------------------------------------------------------------
	def _filters(self):
		return frappe._dict(
			{
				"company": self.company,
				"from_date": self.from_date,
				"to_date": self.to_date,
			}
		)

	def _build_rows(self):
		"""Dựng list dòng (dict) cho MỌI (item, warehouse) có out_qty > 0 HOẶC
		(open_qty + in_qty) > 0. Đơn giá BQGQ làm tròn; resolve inventory_account mỗi item."""
		filters = self._filters()
		openings = get_opening(filters)
		movements = get_movement(filters)

		keys = set(openings) | set(movements)
		item_codes = {k[0] for k in keys}
		item_names = _item_names(item_codes)
		inv_cache = {}

		rows = []
		for item_code, warehouse in sorted(keys):
			open_qty, open_val = openings.get((item_code, warehouse), (0.0, 0.0))
			in_qty, in_val, out_qty, out_val_booked = movements.get(
				(item_code, warehouse), (0.0, 0.0, 0.0, 0.0)
			)
			avail_qty = flt(open_qty) + flt(in_qty)
			# Chỉ giữ dòng có xuất trong kỳ HOẶC có sẵn tồn/nhập để tính đơn giá.
			if not (flt(out_qty) > 0 or avail_qty > 0):
				continue

			avail_val = flt(open_val) + flt(in_val)
			avg_rate = flt(avail_val / avail_qty, 6) if avail_qty else 0.0
			out_val_bqgq = flt(flt(out_qty) * avg_rate, 2)
			diff = flt(out_val_bqgq - flt(out_val_booked), 2)

			if item_code not in inv_cache:
				inv_cache[item_code] = self._resolve_inventory_account(item_code)

			rows.append(
				{
					"item_code": item_code,
					"item_name": item_names.get(item_code, item_code),
					"warehouse": warehouse,
					"open_qty": flt(open_qty),
					"open_val": flt(open_val),
					"in_qty": flt(in_qty),
					"in_val": flt(in_val),
					"avg_rate": avg_rate,
					"out_qty": flt(out_qty),
					"out_val_bqgq": out_val_bqgq,
					"out_val_booked": flt(out_val_booked),
					"diff": diff,
					"inventory_account": inv_cache[item_code],
				}
			)
		return rows

	def _rebuild_lines(self):
		rows = self._build_rows()
		self.set("lines", [])
		for row in rows:
			self.append("lines", row)

	def _resolve_inventory_account(self, item_code):
		"""TK tồn kho (15x) của item: Item Default default_inventory_account của company
		→ else TK 156 leaf đầu tiên → else 155/152 leaf đầu tiên của company (None nếu
		không có — dòng đó sẽ bị bỏ khi gộp JE, kèm cảnh báo)."""
		acc = None
		if item_code:
			acc = frappe.db.get_value(
				"Item Default",
				{"parent": item_code, "company": self.company},
				"default_inventory_account",
			)
		if acc:
			return acc
		for prefix in ("156", "155", "152"):
			rows = _leaf_accounts_by_prefix(self.company, prefix)
			if rows:
				return rows[0]
		return None

	# ------------------------------------------------------------------
	# Journal Entry điều chỉnh giá vốn theo BQGQ
	# ------------------------------------------------------------------
	def _default_cost_center(self):
		cc = frappe.get_cached_value("Company", self.company, "cost_center")
		if cc:
			return cc
		rows = frappe.get_all(
			"Cost Center",
			filters={"company": self.company, "is_group": 0, "disabled": 0},
			pluck="name",
			limit=1,
		)
		return rows[0] if rows else None

	def _make_adjustment_journal_entry(self):
		"""Sinh 1 JE điều chỉnh giá vốn: gộp chênh lệch theo TK tồn kho.

		acct_diff = Σ diff các dòng cùng inventory_account. Với mỗi TK tồn có
		|acct_diff| > TOLERANCE:
		- acct_diff > 0 (BQGQ > đã ghi → tăng giá vốn): Nợ 632 / Có <TK tồn>;
		- acct_diff < 0 (giảm giá vốn):                 Nợ <TK tồn> / Có 632.
		Mỗi cặp tự cân → JE gộp CÂN Nợ = Có. Tổng ≈ 0 → trả None (không tạo JE).
		"""
		by_account = {}
		for line in self.lines:
			inv = line.inventory_account
			if not inv:
				frappe.throw(
					_(
						"Dòng {0} ({1}): chưa xác định được TK tồn kho — cấu hình TK kho"
						" (Item Default) cho mặt hàng hoặc bổ sung TK 156/155/152 vào COA."
					).format(line.idx, line.item_code),
					title=_("Thiếu TK tồn kho"),
				)
			by_account[inv] = flt(by_account.get(inv, 0.0)) + flt(line.diff)

		# Bỏ TK có chênh lệch ≈ 0; nếu không còn TK nào → không cần điều chỉnh.
		pairs = [(acc, flt(amt, 2)) for acc, amt in by_account.items() if abs(flt(amt)) > TOLERANCE]
		if not pairs:
			return None

		# Guard leaf + company cho từng TK tồn kho trước khi ghi sổ.
		for acc, _amt in pairs:
			self._validate_account(acc, _("TK tồn kho"))

		default_cc = self._default_cost_center()
		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.user_remark = _(
			"Điều chỉnh giá vốn BQGQ cuối kỳ {0} – {1} — chứng từ {2}"
		).format(self.from_date, self.to_date, self.name)

		for acc, amount in sorted(pairs):
			if amount > 0:
				# Tăng giá vốn: Nợ 632 / Có TK tồn kho
				je.append(
					"accounts",
					{
						"account": self.cogs_account,
						"debit_in_account_currency": amount,
						"cost_center": default_cc,
					},
				)
				je.append(
					"accounts",
					{
						"account": acc,
						"credit_in_account_currency": amount,
						"cost_center": default_cc,
					},
				)
			else:
				# Giảm giá vốn: Nợ TK tồn kho / Có 632
				abs_amt = -amount
				je.append(
					"accounts",
					{
						"account": acc,
						"debit_in_account_currency": abs_amt,
						"cost_center": default_cc,
					},
				)
				je.append(
					"accounts",
					{
						"account": self.cogs_account,
						"credit_in_account_currency": abs_amt,
						"cost_center": default_cc,
					},
				)
		je.flags.ignore_permissions = True
		je.flags.ignore_vn_books_closing = True
		je.insert(ignore_permissions=True)
		je.submit()
		return je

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

	# ------------------------------------------------------------------
	# Tính giá BQGQ (gọi từ client — run_doc_method HOẶC api)
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def collect(self):
		"""Dựng lại toàn bộ dòng mặt hàng/kho từ Stock Ledger Entry theo BQGQ cả kỳ.

		Chỉ chạy trên bản nháp (docstatus 0) — lưu luôn doc rồi trả payload lines +
		tổng số để FE dựng bảng.
		"""
		if self.docstatus != 0:
			frappe.throw(_("Chỉ tính lại giá xuất kho trên chứng từ nháp."))
		self._validate_dates()
		self._set_default_cogs_account()
		self._rebuild_lines()
		self._compute_totals()
		self.save()

		return {
			"lines": [
				{
					"item_code": line.item_code,
					"item_name": line.item_name,
					"warehouse": line.warehouse,
					"open_qty": flt(line.open_qty),
					"open_val": flt(line.open_val),
					"in_qty": flt(line.in_qty),
					"in_val": flt(line.in_val),
					"avg_rate": flt(line.avg_rate),
					"out_qty": flt(line.out_qty),
					"out_val_bqgq": flt(line.out_val_bqgq),
					"out_val_booked": flt(line.out_val_booked),
					"diff": flt(line.diff),
					"inventory_account": line.inventory_account,
				}
				for line in self.lines
			],
			"total_bqgq_cogs": flt(self.total_bqgq_cogs),
			"total_booked_cogs": flt(self.total_booked_cogs),
			"total_diff": flt(self.total_diff),
		}


# ---------------------------------------------------------------------------
# Helper module-level (tái dùng ở api/periodic_valuation.py)
# ---------------------------------------------------------------------------
def _leaf_accounts_by_prefix(company, prefix):
	"""Các TK chi tiết (is_group=0) của company có account_number bắt đầu bằng prefix —
	sắp theo account_number. Trả list tên TK. Prefix cố định trong code (an toàn SQL)."""
	rows = frappe.db.sql(
		"""
		SELECT name FROM `tabAccount`
		WHERE company = %s AND is_group = 0 AND disabled = 0
		  AND account_number LIKE %s
		ORDER BY account_number, name
		""",
		(company, f"{prefix}%"),
	)
	return [r[0] for r in rows]


def get_default_cogs_account(company):
	"""TK 632 (giá vốn hàng bán) leaf đầu tiên của company — None nếu chưa có."""
	rows = _leaf_accounts_by_prefix(company, "632")
	return rows[0] if rows else None


def _item_names(item_codes):
	if not item_codes:
		return {}
	rows = frappe.get_all(
		"Item",
		filters={"name": ["in", list(item_codes)]},
		fields=["name", "item_name"],
	)
	return {r["name"]: (r.get("item_name") or r["name"]) for r in rows}
