# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Kỳ tính giá thành theo Đối tượng tập hợp chi phí (GT-.YYYY.-.####).

Quy tắc quan sát từ MISA AMIS (giá thành công trình/đơn hàng/sản xuất):
- Chi phí công trình/sản phẩm treo TK 154* và gắn dimension "Đối tượng tập hợp
  chi phí" (Vietnam Cost Object) ngay trên chứng từ chi phí.
- PHÂN BỔ CHI PHÍ CHUNG (627*): chi phí SX chung phát sinh KHÔNG gắn 1 đối tượng
  (treo 627* không có dimension) → phân bổ về từng đối tượng theo tiêu thức (mặc
  định = tỷ lệ CP trực tiếp 154 đã tập hợp; cho phép nhập tay % ty_le_phan_bo).
  Ghi sổ: mỗi đối tượng 1 cặp Nợ 154 (gắn dimension) / Có 627 (nguồn) — dở dang
  đối tượng tăng, kết chuyển tính trên tổng mới.
- Kỳ tính giá thành TẬP HỢP: mỗi đối tượng 1 dòng — dở dang đầu kỳ (lũy kế
  Nợ − Có 154* trước from_date) + chi phí tập hợp trong kỳ (Nợ − Có 154* trong
  [from_date, to_date]) + CP chung phân bổ. Ba cột readonly — đổ lại khi Cất.
- KẾT CHUYỂN (ghi sổ) theo chế độ từng dòng (che_do_ket_chuyen):
  * "Nghiệm thu 632": Nợ TK giá vốn (632) / Có TK 154 (gộp 1 Journal Entry, gắn
    dimension đối tượng trên cả 2 dòng) — dịch vụ/công trình. Chỉ dòng chế độ này
    nằm trong JE kết chuyển.
  * "Nhập kho thành phẩm 155": kế toán qua JE Nợ 155 / Có 154 (gắn dimension đối
    tượng cả 2 vế) — đúng cho công ty hạch toán kho ĐỊNH KỲ (non-perpetual, phổ
    biến ở VN). Tồn kho: non-perpetual → thêm Stock Entry Material Receipt tăng số
    lượng thật (phiếu KHÔNG sinh GL nên không trùng JE); BẬT perpetual inventory →
    BỎ QUA Stock Entry để tránh trùng GL (tồn kho perpetual của thành phẩm cần
    cấu hình kho map 155 riêng — để v2). unit_cost = giá trị / số lượng. Không kết
    chuyển vượt dở dang + tập hợp + CP chung phân bổ.
- Hủy chứng từ → hủy JE phân bổ CP chung + JE kết chuyển + (mỗi dòng nhập kho) JE
  Nợ 155 / Có 154 + Stock Entry (nếu có).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from vn_accounting.api.costing import (
	BASIS_DIRECT,
	BASIS_HESO,
	BASIS_MANUAL,
	COST_OBJECT_FIELD,
	METHOD_COEFF,
	METHOD_SIMPLE,
	allocate_overhead,
	collect_costs_by_object,
	collect_overhead,
	compute_coefficient_allocation,
	filter_objects_by_type,
	get_default_cogs_account,
	get_default_wip_account,
	has_cost_object_dimension,
	method_object_types,
)

TOLERANCE = 0.005

STATUS_DRAFT = "Nháp"
STATUS_ACCEPTED = "Đã nghiệm thu"
STATUS_CANCELLED = "Đã hủy"

MODE_COGS = "Nghiệm thu 632"
MODE_FG = "Nhập kho thành phẩm 155"


class VietnamCostingPeriod(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._validate_dates()
		self._set_default_accounts()
		self._validate_lines()
		if self.docstatus == 0:
			# Cất nháp → luôn đổ lại số tập hợp + CP chung từ sổ cái (chống số liệu
			# cũ khi người dùng sửa kỳ hoặc có chứng từ chi phí mới sau khi preview)
			self._refresh_costs_from_gl()
			# Phương pháp "Hệ số, tỷ lệ": engine phân bổ tổng chi phí khả dụng toàn kỳ
			# cho từng dòng thành phẩm theo (SL × hệ số quy đổi) — sau khi đã refresh số
			# tập hợp. Các phương pháp khác (kể cả doc cũ không có costing_method) bỏ qua.
			self._apply_coefficient_allocation()
		self._compute_totals()
		self._validate_acceptance()
		self._validate_fg_lines()
		if not self.status:
			self.status = STATUS_DRAFT

	def on_submit(self):
		if not self.lines:
			frappe.throw(
				_("Chưa có dòng đối tượng nào. Bấm \"Tập hợp chi phí\" trước khi kết chuyển."),
				title=_("Thiếu dữ liệu tập hợp"),
			)
		if not has_cost_object_dimension():
			frappe.throw(
				_(
					"Chưa cài dimension \"Đối tượng tập hợp chi phí\" trên sổ cái —"
					" chạy vn_accounting.setup.dimensions.create_accounting_dimensions"
					" trước khi kết chuyển."
				),
				title=_("Thiếu Accounting Dimension"),
			)
		# [0] Phương pháp "Hệ số, tỷ lệ": dựng pool rút Có 154 theo dòng góp chi phí
		#     (đối tượng NHÓM) — dòng thành phẩm không có 154 nên Có 154 phải mang
		#     dimension nơi chi phí thực nằm, tránh SP âm 154 / nhóm treo dở dang ảo.
		self._init_coeff_pool()
		# [1] Phân bổ chi phí chung 627* → Nợ 154 / Có 627 (nếu có)
		oh_je = self._make_overhead_journal_entry()
		# [2] Kết chuyển các dòng "Nghiệm thu 632" gộp 1 JE: Nợ 632 / Có 154 (dimension
		#     cả 2 vế). Dòng "Nhập kho thành phẩm 155" KHÔNG nằm trong JE này.
		accept_je = self._make_acceptance_journal_entry()
		# [3] Nhập kho thành phẩm 155: mỗi dòng 1 Stock Entry (Material Receipt) TĂNG
		#     TỒN KHO + JE đảo Nợ TK trung gian / Có 154 → NET Nợ 155 / Có 154. (Né bẫy
		#     v16: 154 stock-type không làm Difference Account của Stock Entry.)
		self._make_finished_goods_entries()
		updates = {"status": STATUS_ACCEPTED}
		if accept_je:
			updates["journal_entry"] = accept_je.name
		if oh_je:
			updates["journal_entry_overhead"] = oh_je.name
		self.db_set(updates)

	def on_cancel(self):
		self._cancel_journal_entry(self.journal_entry)
		self._cancel_journal_entry(self.journal_entry_overhead)
		self._cancel_finished_goods_entries()
		self.db_set("status", STATUS_CANCELLED)

	# ------------------------------------------------------------------
	# Phương pháp tính giá thành
	# ------------------------------------------------------------------
	def _method(self):
		"""Phương pháp tính giá thành — doc cũ không có costing_method = "Giản đơn"
		(backward-compat tuyệt đối: engine y hệt trước khi thêm trường)."""
		return (getattr(self, "costing_method", None) or METHOD_SIMPLE).strip() or METHOD_SIMPLE

	def _line_available(self, line):
		"""Chi phí khả dụng của 1 dòng = dở dang đầu kỳ + tập hợp trong kỳ + CP chung."""
		return flt(line.opening_wip) + flt(line.period_cost) + flt(line.cp_chung_phan_bo)

	def _apply_coefficient_allocation(self):
		"""Engine phương pháp "Hệ số, tỷ lệ" (MISA): phân tổng chi phí khả dụng toàn kỳ
		cho từng dòng THÀNH PHẨM theo sản lượng quy đổi (so_luong_nhap × sp_he_so).

		- Pool = Σ phần dương (dở dang + tập hợp + CP chung) của MỌI dòng — thường là
		  1 đối tượng NHÓM duy nhất chứa tổng chi phí kỳ.
		- Dòng thành phẩm (sp_he_so > 0 VÀ so_luong_nhap > 0): acceptance_value = phần
		  được phân theo (SL × hệ số)/Σ(SL × hệ số); unit_cost = phần / SL.
		- Dòng không có hệ số/SL (dòng nhóm chi phí): acceptance_value = 0 — chi phí
		  của nó được kết chuyển qua các dòng thành phẩm (Có 154 rút từ pool khi ghi sổ).
		- Chưa nhập hệ số/SL dòng nào → GIỮ NGUYÊN acceptance người dùng (hành vi Giản
		  đơn) để không phá dữ liệu khi cất nháp dở.
		"""
		if self._method() != METHOD_COEFF or not self.lines:
			return
		product_lines = [
			{"key": line.name or line.idx, "qty": flt(line.so_luong_nhap), "he_so": flt(line.sp_he_so)}
			for line in self.lines
			if flt(line.sp_he_so) > 0 and flt(line.so_luong_nhap) > 0
		]
		if not product_lines:
			return
		pool = sum(max(self._line_available(line), 0.0) for line in self.lines)
		allocation = compute_coefficient_allocation(pool, product_lines)
		for line in self.lines:
			alloc = allocation.get(line.name or line.idx)
			if alloc:
				line.acceptance_value = flt(alloc["amount"])
				line.unit_cost = flt(alloc["unit_cost"])
			else:
				line.acceptance_value = 0.0
				line.unit_cost = 0.0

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
		"""Điền TK mặc định: header 154 (Có khi kết chuyển), dòng chế độ 632 → TK 632."""
		if not self.wip_account:
			self.wip_account = get_default_wip_account(self.company)
		if not self.wip_account:
			frappe.throw(
				_("Công ty {0} chưa có TK chi phí dở dang (154) chi tiết.").format(self.company)
			)
		self._validate_account(self.wip_account, _("TK chi phí dở dang (154)"))

		default_cogs = None
		for line in self.lines:
			# Chỉ dòng chế độ Nghiệm thu 632 mới cần TK giá vốn
			if (line.che_do_ket_chuyen or MODE_COGS) != MODE_COGS:
				continue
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
					_("Dòng {0}: Giá trị kết chuyển không được âm.").format(line.idx)
				)
			if not line.che_do_ket_chuyen:
				line.che_do_ket_chuyen = MODE_COGS

	def _validate_fg_lines(self):
		"""Dòng chế độ Nhập kho thành phẩm 155 phải có Item + Kho + Số lượng > 0.

		Cũng tính giá thành đơn vị (unit_cost) = giá trị kết chuyển / số lượng để
		hiển thị + làm basic_rate khi nhập kho.
		"""
		coeff = self._method() == METHOD_COEFF
		for line in self.lines:
			mode = line.che_do_ket_chuyen or MODE_COGS
			if mode != MODE_FG:
				# Dòng 632: xóa số liệu nhập kho (nếu người dùng đổi chế độ). Riêng
				# phương pháp Hệ số, tỷ lệ: unit_cost = giá thành đơn vị theo hệ số
				# (_apply_coefficient_allocation đã tính) — giữ lại kể cả chế độ 632.
				if not (coeff and flt(line.sp_he_so) > 0 and flt(line.so_luong_nhap) > 0):
					line.unit_cost = 0.0
				continue
			amount = flt(line.acceptance_value)
			if amount <= TOLERANCE:
				# Không kết chuyển dòng này → bỏ qua (kể cả thiếu Item/kho)
				line.unit_cost = 0.0
				continue
			if not line.fg_item:
				frappe.throw(
					_("Dòng {0}: Chế độ nhập kho thành phẩm 155 phải chọn Thành phẩm (Item).").format(
						line.idx
					)
				)
			if not line.fg_warehouse:
				frappe.throw(
					_("Dòng {0}: Chế độ nhập kho thành phẩm 155 phải chọn Kho nhập.").format(line.idx)
				)
			if flt(line.so_luong_nhap) <= 0:
				frappe.throw(
					_("Dòng {0}: Số lượng nhập kho thành phẩm phải lớn hơn 0.").format(line.idx)
				)
			# Kiểm kho thuộc company
			wh_company = frappe.db.get_value("Warehouse", line.fg_warehouse, "company")
			if wh_company and wh_company != self.company:
				frappe.throw(
					_("Dòng {0}: Kho {1} không thuộc công ty {2}.").format(
						line.idx, line.fg_warehouse, self.company
					)
				)
			line.unit_cost = flt(amount / flt(line.so_luong_nhap))

	def _refresh_costs_from_gl(self):
		"""Đổ lại dở dang đầu kỳ + tập hợp trong kỳ + CP chung phân bổ của từng dòng.

		Chỉ cập nhật cột readonly (opening_wip, period_cost, cp_chung_phan_bo,
		ty_le_phan_bo); giá trị kết chuyển (acceptance_value) người dùng nhập giữ
		nguyên (None → mặc định = dở dang + tập hợp + CP chung phân bổ).
		"""
		if not self.lines:
			return
		if not has_cost_object_dimension():
			# Site chưa cài dimension — giữ nguyên số đã nhập, on_submit sẽ chặn
			# kèm hướng dẫn (tránh lỗi SQL khó hiểu khi cất nháp).
			return
		objects, _unassigned = collect_costs_by_object(self.company, self.from_date, self.to_date)

		# CP chung 627* CHỈ tính khi người dùng BẬT apply_overhead — tránh tự quét mọi
		# phát sinh 627 chưa gắn đối tượng của công ty vào MỌI kỳ giá thành (phá dịch
		# vụ/công trình + backward-compat). Tắt → chỉ kết chuyển CP trực tiếp trên 154.
		active = {}
		overrides = {}
		he_so = {}
		for line in self.lines:
			agg = objects.get(line.cost_object) or {"opening": 0.0, "period": 0.0}
			active[line.cost_object] = agg
			# % nhập tay (đọc TRƯỚC khi writeback ghi đè) — chỉ dùng khi tiêu thức "Nhập tay".
			if flt(line.ty_le_phan_bo):
				overrides[line.cost_object] = flt(line.ty_le_phan_bo)
			# Hệ số phân bổ định mức — chỉ dùng khi tiêu thức "Định mức (hệ số)".
			if flt(line.he_so_phan_bo):
				he_so[line.cost_object] = flt(line.he_so_phan_bo)
		if self.apply_overhead:
			total_overhead, _by_account = collect_overhead(self.company, self.from_date, self.to_date)
			allocation = allocate_overhead(
				self.company,
				self.from_date,
				self.to_date,
				active,
				total_overhead,
				self.overhead_basis,
				overrides,
				he_so,
			)
		else:
			total_overhead = 0.0
			allocation = {}

		self.total_overhead_period = flt(total_overhead)
		for line in self.lines:
			agg = active.get(line.cost_object) or {"opening": 0.0, "period": 0.0}
			line.opening_wip = flt(agg["opening"])
			line.period_cost = flt(agg["period"])
			alloc = allocation.get(line.cost_object) or {"ty_le": 0.0, "cp_chung": 0.0}
			line.cp_chung_phan_bo = flt(alloc["cp_chung"])
			line.ty_le_phan_bo = flt(alloc["ty_le"])
			available = flt(line.opening_wip) + flt(line.period_cost) + flt(line.cp_chung_phan_bo)
			if line.acceptance_value is None:
				line.acceptance_value = max(available, 0.0)

	def _compute_totals(self):
		self.total_period_cost = sum(flt(line.period_cost) for line in self.lines)
		self.total_overhead_allocated = sum(flt(line.cp_chung_phan_bo) for line in self.lines)
		self.total_acceptance = sum(flt(line.acceptance_value) for line in self.lines)

	def _validate_acceptance(self):
		"""Chặn kết chuyển vượt dở dang đầu kỳ + tập hợp trong kỳ + CP chung phân bổ.

		Phương pháp "Hệ số, tỷ lệ": chi phí tập hợp trên đối tượng NHÓM nhưng kết
		chuyển trên dòng THÀNH PHẨM (dòng SP available = 0) → kiểm ở CẤP NHÓM:
		Σ kết chuyển ≤ Σ phần dương khả dụng toàn kỳ. Các phương pháp khác giữ
		nguyên kiểm từng dòng (backward-compat).
		"""
		if self._method() == METHOD_COEFF:
			total_acceptance = sum(flt(line.acceptance_value) for line in self.lines)
			total_available = sum(max(self._line_available(line), 0.0) for line in self.lines)
			if total_acceptance > total_available + TOLERANCE:
				frappe.throw(
					_(
						"Tổng giá trị kết chuyển {0} vượt quá tổng chi phí khả dụng toàn kỳ"
						" ({1}) — phương pháp Hệ số, tỷ lệ kiểm ở cấp nhóm sản phẩm."
					).format(
						frappe.format_value(total_acceptance, {"fieldtype": "Currency"}),
						frappe.format_value(total_available, {"fieldtype": "Currency"}),
					),
					title=_("Kết chuyển vượt chi phí tập hợp"),
				)
			return
		for line in self.lines:
			acceptance = flt(line.acceptance_value)
			if acceptance <= TOLERANCE:
				# Không kết chuyển dòng này — luôn hợp lệ (kể cả đối tượng dư Có)
				continue
			available = (
				flt(line.opening_wip) + flt(line.period_cost) + flt(line.cp_chung_phan_bo)
			)
			if acceptance > available + TOLERANCE:
				frappe.throw(
					_(
						"Dòng {0}: Giá trị kết chuyển {1} của đối tượng {2} vượt quá"
						" dở dang đầu kỳ + chi phí tập hợp + CP chung phân bổ ({3})."
					).format(
						line.idx,
						frappe.format_value(line.acceptance_value, {"fieldtype": "Currency"}),
						line.cost_object,
						frappe.format_value(available, {"fieldtype": "Currency"}),
					),
					title=_("Kết chuyển vượt chi phí tập hợp"),
				)

	# ------------------------------------------------------------------
	# Journal Entry phân bổ chi phí chung 627* → Nợ 154 / Có 627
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

	def _make_overhead_journal_entry(self):
		"""Phân bổ CP chung 627* về các đối tượng: mỗi đối tượng Nợ 154 / Có 627 (nguồn).

		Đọc lại tổng + phân bổ theo TK nguồn từ collect_overhead để ghi Có đúng từng
		TK 627 leaf. Có nhiều đối tượng nhận phân bổ + nhiều TK nguồn → JE gộp cân đối
		bằng cách: mỗi đối tượng ghi Nợ 154 = phần được phân bổ (gắn dimension); phần
		Có 627 chia theo tỷ trọng số dư từng TK nguồn (tổng Có = tổng Nợ). None nếu
		không có CP chung để phân bổ.
		"""
		total_overhead = flt(self.total_overhead_period)
		total_allocated = sum(flt(line.cp_chung_phan_bo) for line in self.lines)
		if total_allocated <= TOLERANCE:
			return None

		_total, by_account = collect_overhead(self.company, self.from_date, self.to_date)
		# Chuẩn hóa TK nguồn có số dư Nợ dương (chi phí phát sinh) để ghi Có phân bổ.
		sources = [(acc, flt(amt)) for acc, amt in by_account.items() if flt(amt) > TOLERANCE]
		src_sum = sum(amt for _acc, amt in sources)
		if not sources or src_sum <= TOLERANCE:
			frappe.throw(
				_(
					"Không tìm thấy chi phí sản xuất chung 627* dương chưa phân bổ trong kỳ"
					" để phân bổ ({0}). Kiểm tra lại phát sinh 627 không gắn đối tượng."
				).format(
					frappe.format_value(total_allocated, {"fieldtype": "Currency"})
				),
				title=_("Không có nguồn CP chung"),
			)

		default_cc = self._default_cost_center()
		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.user_remark = _(
			"Phân bổ chi phí SX chung 627 kỳ {0} – {1} — chứng từ {2}"
		).format(self.from_date, self.to_date, self.name)

		# Nợ 154 từng đối tượng (gắn dimension) = phần được phân bổ
		for line in self.lines:
			amount = flt(line.cp_chung_phan_bo)
			if amount <= TOLERANCE:
				continue
			je.append(
				"accounts",
				{
					"account": self.wip_account,
					"debit_in_account_currency": amount,
					"cost_center": default_cc,
					COST_OBJECT_FIELD: line.cost_object,
				},
			)
		# Có 627 chia theo tỷ trọng số dư từng TK nguồn (tổng Có = total_allocated)
		credited = 0.0
		for idx, (acc, amt) in enumerate(sources):
			if idx == len(sources) - 1:
				credit = flt(total_allocated - credited, 2)  # dồn chênh lệch làm tròn
			else:
				credit = flt(total_allocated * amt / src_sum, 2)
			credited += credit
			if credit <= TOLERANCE:
				continue
			je.append(
				"accounts",
				{
					"account": acc,
					"credit_in_account_currency": credit,
					"cost_center": default_cc,
				},
			)
		je.flags.ignore_permissions = True
		je.flags.ignore_vn_books_closing = True
		je.insert(ignore_permissions=True)
		je.submit()
		return je

	# ------------------------------------------------------------------
	# Pool rút Có 154 — phương pháp "Hệ số, tỷ lệ"
	# ------------------------------------------------------------------
	def _init_coeff_pool(self):
		"""Pool chi phí khả dụng theo dòng (thứ tự dòng, chỉ phần dương) để rút Có 154.

		Chỉ phương pháp "Hệ số, tỷ lệ" mới dựng pool (khác None); phương pháp khác
		self._coeff_pool = None → JE ghi Có 154 theo dimension dòng như cũ.
		"""
		self._coeff_pool = None
		if self._method() != METHOD_COEFF:
			return
		self._coeff_pool = []
		for line in self.lines:
			available = self._line_available(line)
			if available > TOLERANCE:
				self._coeff_pool.append([line.cost_object, flt(available)])

	def _draw_coeff_pool(self, amount, fallback_cost_object):
		"""Rút ``amount`` khỏi pool theo thứ tự dòng → [(cost_object, số rút)].

		Nguồn hết trước (validate đã chặn tổng vượt — chỉ lệch làm tròn) → phần còn
		lại dồn vào dòng cuối / fallback_cost_object để JE luôn cân đối tuyệt đối.
		"""
		rows = []
		remaining = flt(amount)
		for slot in self._coeff_pool or []:
			if remaining <= TOLERANCE:
				break
			take = min(flt(slot[1]), remaining)
			if take <= TOLERANCE:
				continue
			slot[1] = flt(slot[1]) - take
			remaining -= take
			rows.append([slot[0], take])
		if remaining > TOLERANCE:
			if rows:
				rows[-1][1] = flt(rows[-1][1] + remaining)
			else:
				rows.append([fallback_cost_object, flt(remaining)])
		# Làm tròn 2 số lẻ, dồn chênh lệch vào dòng cuối để tổng Có = amount tuyệt đối
		out = [[obj, flt(amt, 2)] for obj, amt in rows]
		if out:
			out[-1][1] = flt(flt(amount) - sum(a for _o, a in out[:-1]), 2)
		return [(obj, amt) for obj, amt in out if flt(amt) > TOLERANCE]

	# ------------------------------------------------------------------
	# Journal Entry nghiệm thu (CHỈ chế độ 632) — Nợ 632 / Có 154
	# ------------------------------------------------------------------
	def _make_acceptance_journal_entry(self):
		# Chỉ dòng "Nghiệm thu 632" mới vào JE này; dòng "Nhập kho thành phẩm 155" đi
		# Stock Entry + JE đảo riêng (_make_finished_goods_entries).
		accept_lines = [
			line
			for line in self.lines
			if (line.che_do_ket_chuyen or MODE_COGS) == MODE_COGS
			and flt(line.acceptance_value) > TOLERANCE
		]
		if not accept_lines:
			return None

		default_cost_center = self._default_cost_center()
		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.user_remark = _(
			"Kết chuyển giá thành kỳ {0} – {1} — chứng từ {2}"
		).format(self.from_date, self.to_date, self.name)
		for line in accept_lines:
			amount = flt(line.acceptance_value)
			# Nợ TK giá vốn 632 — gắn dimension đối tượng để soi lại theo đối tượng.
			je.append(
				"accounts",
				{
					"account": line.cogs_account,
					"debit_in_account_currency": amount,
					"cost_center": default_cost_center,
					COST_OBJECT_FIELD: line.cost_object,
				},
			)
			# Có 154 (dở dang) — gắn dimension để dở dang kỳ sau trừ đúng đối tượng.
			# Phương pháp "Hệ số, tỷ lệ": rút từ pool dòng góp chi phí (đối tượng NHÓM)
			# vì chi phí không nằm trên đối tượng thành phẩm; phương pháp khác giữ nguyên.
			if getattr(self, "_coeff_pool", None) is not None:
				credit_rows = self._draw_coeff_pool(amount, line.cost_object)
			else:
				credit_rows = [(line.cost_object, amount)]
			for credit_object, credit_amount in credit_rows:
				je.append(
					"accounts",
					{
						"account": self.wip_account,
						"credit_in_account_currency": credit_amount,
						"cost_center": default_cost_center,
						COST_OBJECT_FIELD: credit_object,
					},
				)
		je.flags.ignore_permissions = True
		je.flags.ignore_vn_books_closing = True
		je.insert(ignore_permissions=True)
		je.submit()
		return je

	# ------------------------------------------------------------------
	# Nhập kho thành phẩm (chế độ 155) — Stock Entry + JE đảo, NET Nợ 155 / Có 154
	# ------------------------------------------------------------------
	def _stock_adjustment_account(self):
		"""TK trung gian hợp lệ (KHÔNG stock-type) làm đối ứng Stock Entry + đảo về 154.

		Ưu tiên Company.stock_adjustment_account (ERPNext cấu hình chuẩn); fallback TK
		632 (giá vốn) rồi 1381 (tài sản thiếu chờ xử lý) leaf của company. TK này chỉ là
		trạm trung chuyển: Stock Entry ghi Có nó, JE đảo ghi Nợ nó → tổng = 0.
		"""
		acc = frappe.get_cached_value("Company", self.company, "stock_adjustment_account")
		if not acc:
			rows = frappe.get_all(
				"Account",
				filters={
					"company": self.company,
					"is_group": 0,
					"disabled": 0,
					"account_number": ("like", "632%"),
				},
				pluck="name",
				order_by="account_number, name",
				limit=1,
			)
			acc = rows[0] if rows else None
		if not acc:
			rows = frappe.get_all(
				"Account",
				filters={
					"company": self.company,
					"is_group": 0,
					"disabled": 0,
					"account_number": ("like", "1381%"),
				},
				pluck="name",
				order_by="account_number, name",
				limit=1,
			)
			acc = rows[0] if rows else None
		if not acc:
			frappe.throw(
				_(
					"Không tìm thấy TK trung gian điều chỉnh tồn kho — cấu hình"
					" 'Stock Adjustment Account' cho công ty {0} hoặc bổ sung TK 632/1381"
					" vào COA để nhập kho thành phẩm 155."
				).format(self.company),
				title=_("Thiếu TK điều chỉnh tồn kho"),
			)
		return acc

	def _fg_inventory_account(self, line):
		"""TK kho thành phẩm (155): ưu tiên Item Default default_inventory_account của
		thành phẩm, else TK 155 chi tiết đầu tiên của công ty."""
		acc = None
		if line.fg_item:
			acc = frappe.db.get_value(
				"Item Default",
				{"parent": line.fg_item, "company": self.company},
				"default_inventory_account",
			)
		if not acc:
			rows = frappe.get_all(
				"Account",
				filters={"company": self.company, "is_group": 0, "disabled": 0, "account_number": ("like", "155%")},
				pluck="name",
				order_by="account_number, name",
				limit=1,
			)
			acc = rows[0] if rows else None
		if not acc:
			frappe.throw(_("Dòng {0}: Không tìm thấy TK kho thành phẩm (155) — cấu hình TK kho cho thành phẩm hoặc bổ sung 155 vào COA.").format(line.idx))
		return acc

	def _warehouse_155_account(self, warehouse):
		"""TK của KHO nếu là leaf số hiệu bắt đầu '155', ngược lại None.

		Trên perpetual, Stock Entry post GL vào TK của KHO (Warehouse.account), KHÔNG
		theo Item Default. Muốn nhập kho thành phẩm ghi Nợ 155 thì kho phải map TK 155.
		CHỈ ĐỌC master data (không tự set Warehouse.account để tránh side-effect); kho
		chưa map 155 → trả None → controller fallback JE-only + open_issue hướng dẫn.
		"""
		if not warehouse:
			return None
		wh_account = frappe.db.get_value("Warehouse", warehouse, "account")
		if not wh_account:
			return None
		acc = frappe.db.get_value(
			"Account", wh_account, ["account_number", "is_group"], as_dict=True
		)
		if not acc or acc.is_group:
			return None
		if not (acc.account_number or "").startswith("155"):
			return None
		return wh_account

	def _make_finished_goods_entries(self):
		"""Mỗi dòng "Nhập kho thành phẩm 155": JE Nợ 155 / Có 154 (kế toán, gắn dimension)
		+ Stock Entry tăng tồn kho CHỈ khi công ty KHÔNG bật perpetual inventory.

		Kế toán LUÔN qua JE Nợ 155 / Có 154 (đúng mọi cấu hình). Tồn kho: công ty
		non-perpetual → thêm Stock Entry Material Receipt tăng số lượng (phiếu không sinh
		GL nên không trùng JE). Công ty BẬT perpetual → KHÔNG tạo Stock Entry: (a) phiếu
		nhập post GL theo TK kho (thường ≠ 155) gây lệch; (b) nếu có Stock Ledger Entry
		cho TK stock 155 thì ERPNext validate_stock_accounts CHẶN JE Nợ155/Có154. ⇒ trên
		perpetual chỉ ghi JE Nợ 155 / Có 154 (kế toán đúng), tồn kho perpetual của thành
		phẩm để v2 (cần luồng Manufacture/kho map 155 chuyên biệt). Lưu line.fg_reclass_je
		(+ line.stock_entry khi non-perpetual).
		"""
		fg_lines = [
			line
			for line in self.lines
			if (line.che_do_ket_chuyen or MODE_COGS) == MODE_FG and flt(line.acceptance_value) > TOLERANCE
		]
		if not fg_lines:
			return

		default_cc = self._default_cost_center()
		perpetual = frappe.utils.cint(
			frappe.get_cached_value("Company", self.company, "enable_perpetual_inventory")
		)
		adjust_account = self._stock_adjustment_account()
		has_dim_on_sed = frappe.get_meta("Stock Entry Detail").has_field(COST_OBJECT_FIELD)
		for line in fg_lines:
			qty = flt(line.so_luong_nhap)
			amount = flt(line.acceptance_value)
			fg_account = self._fg_inventory_account(line)

			# (1) Kế toán: JE Nợ 155 / Có 154 (gắn dimension đối tượng cả 2 vế)
			je = frappe.new_doc("Journal Entry")
			je.voucher_type = "Journal Entry"
			je.company = self.company
			je.posting_date = self.posting_date
			je.user_remark = _("Nhập kho thành phẩm 155 — đối tượng {0}, kỳ {1} – {2} — chứng từ {3}").format(line.cost_object, self.from_date, self.to_date, self.name)
			je.append("accounts", {"account": fg_account, "debit_in_account_currency": amount, "cost_center": default_cc, COST_OBJECT_FIELD: line.cost_object})
			# Có 154: phương pháp "Hệ số, tỷ lệ" rút từ pool dòng góp chi phí (nhóm) —
			# cùng lý do _make_acceptance_journal_entry; phương pháp khác theo dòng như cũ.
			if getattr(self, "_coeff_pool", None) is not None:
				fg_credit_rows = self._draw_coeff_pool(amount, line.cost_object)
			else:
				fg_credit_rows = [(line.cost_object, amount)]
			for credit_object, credit_amount in fg_credit_rows:
				je.append("accounts", {"account": self.wip_account, "credit_in_account_currency": credit_amount, "cost_center": default_cc, COST_OBJECT_FIELD: credit_object})
			je.flags.ignore_permissions = True
			je.flags.ignore_vn_books_closing = True
			je.insert(ignore_permissions=True)
			je.submit()
			line.db_set("fg_reclass_je", je.name)

			# (2) Tồn kho: chỉ non-perpetual (phiếu nhập không sinh GL → không trùng JE trên)
			if not perpetual and line.fg_item and line.fg_warehouse and qty > 0:
				basic_rate = flt(line.unit_cost) or (flt(amount / qty) if qty else 0.0)
				item_row = {
					"item_code": line.fg_item,
					"qty": qty,
					"t_warehouse": line.fg_warehouse,
					"expense_account": adjust_account,
					"basic_rate": basic_rate,
					"allow_zero_valuation_rate": 1,
				}
				if default_cc:
					item_row["cost_center"] = default_cc
				if has_dim_on_sed:
					item_row[COST_OBJECT_FIELD] = line.cost_object
				se = frappe.new_doc("Stock Entry")
				se.stock_entry_type = "Material Receipt"
				se.purpose = "Material Receipt"
				se.company = self.company
				se.posting_date = self.posting_date
				se.set_posting_time = 1
				if frappe.get_meta("Stock Entry").has_field("vn_stock_voucher_type"):
					se.vn_stock_voucher_type = "Nhập kho thành phẩm sản xuất"
				se.append("items", item_row)
				se.flags.ignore_permissions = True
				se.flags.ignore_vn_books_closing = True
				se.insert(ignore_permissions=True)
				se.submit()
				line.db_set("stock_entry", se.name)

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

	def _cancel_finished_goods_entries(self):
		"""Hủy JE đảo tồn kho trước, rồi hủy Stock Entry của mỗi dòng nhập kho 155."""
		for line in self.lines:
			# JE đảo (Nợ TK trung gian / Có 154) — hủy trước cho gọn
			self._cancel_journal_entry(line.fg_reclass_je)
			# Stock Entry (Material Receipt) — hủy để rút tồn kho về
			if not line.stock_entry:
				continue
			if not frappe.db.exists("Stock Entry", line.stock_entry):
				continue
			se = frappe.get_doc("Stock Entry", line.stock_entry)
			if se.docstatus == 1:
				se.flags.ignore_permissions = True
				se.flags.ignore_vn_books_closing = True
				se.cancel()

	# ------------------------------------------------------------------
	# Tập hợp chi phí (gọi từ client — run_doc_method)
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def collect_costs(self):
		"""Dựng lại toàn bộ dòng đối tượng từ GL Entry TK 154* theo dimension.

		Mỗi đối tượng còn dở dang đầu kỳ / có phát sinh trong kỳ = 1 dòng; phân bổ
		CP chung 627* theo tiêu thức CP trực tiếp; đề xuất kết chuyển = dở dang +
		tập hợp + CP chung phân bổ (không âm). Chỉ chạy trên bản nháp — lưu luôn
		doc rồi trả {lines, total_period_cost, total_overhead, unassigned_period}.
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

		# Đọc TRƯỚC khi rebuild lines: hệ số phân bổ định mức người dùng đã nhập trên từng
		# đối tượng (tiêu thức "Định mức (hệ số)") + % nhập tay — để collect_costs phân bổ
		# đúng ngay lần đầu nếu người dùng đã điền, giữ lại khi dựng lại dòng.
		prev_he_so = {
			line.cost_object: flt(line.he_so_phan_bo)
			for line in self.lines
			if line.cost_object and flt(line.he_so_phan_bo)
		}
		prev_ty_le = {
			line.cost_object: flt(line.ty_le_phan_bo)
			for line in self.lines
			if line.cost_object and flt(line.ty_le_phan_bo)
		}
		# Phương pháp "Hệ số, tỷ lệ": giữ lại hệ số quy đổi SP + số lượng người dùng đã
		# nhập trên từng dòng (kể cả dòng thành phẩm KHÔNG có phát sinh 154 — dựng lại sau).
		prev_sp = {
			line.cost_object: {
				"sp_he_so": flt(line.sp_he_so),
				"so_luong_nhap": flt(line.so_luong_nhap),
				"che_do_ket_chuyen": line.che_do_ket_chuyen or MODE_COGS,
				"cogs_account": line.cogs_account,
				"fg_item": line.fg_item,
				"fg_warehouse": line.fg_warehouse,
			}
			for line in self.lines
			if line.cost_object and flt(line.sp_he_so) > 0
		}

		# Chỉ giữ đối tượng còn số dư/phát sinh làm tiêu thức phân bổ CP chung.
		active = {
			c: objects[c]
			for c in objects
			if abs(flt(objects[c]["opening"])) >= TOLERANCE
			or abs(flt(objects[c]["period"])) >= TOLERANCE
		}
		# Lọc theo phương pháp tính giá thành: "Đơn hàng"/"Công trình" chỉ tập hợp đối
		# tượng đúng object_type; Giản đơn / Hệ số, tỷ lệ / doc cũ không lọc (engine y hệt).
		object_types = method_object_types(getattr(self, "costing_method", None))
		if object_types:
			active = filter_objects_by_type(active, object_types)
		# CP chung chỉ tính khi BẬT apply_overhead (mặc định tắt — chỉ CP trực tiếp).
		# Tiêu thức theo overhead_basis; "Nhập tay (%)" khi collect chưa có % người dùng
		# → gợi ý theo CP trực tiếp cho tới khi người dùng sửa cột Tỷ lệ % rồi Cất lại.
		# "Định mức (hệ số)" dùng hệ số đã nhập (prev_he_so) nếu có.
		if self.apply_overhead:
			total_overhead, _by_account = collect_overhead(self.company, self.from_date, self.to_date)
			basis = self.overhead_basis or BASIS_DIRECT
			if basis == BASIS_MANUAL:
				basis = BASIS_DIRECT
			allocation = allocate_overhead(
				self.company,
				self.from_date,
				self.to_date,
				active,
				total_overhead,
				basis,
				overrides=prev_ty_le,
				he_so=prev_he_so,
			)
		else:
			total_overhead = 0.0
			allocation = {}

		self.set("lines", [])
		for cost_object in sorted(active.keys()):
			agg = active[cost_object]
			opening = flt(agg["opening"])
			period = flt(agg["period"])
			alloc = allocation.get(cost_object) or {"ty_le": 0.0, "cp_chung": 0.0}
			overhead_alloc = flt(alloc["cp_chung"])
			sp = prev_sp.get(cost_object) or {}
			self.append(
				"lines",
				{
					"cost_object": cost_object,
					"opening_wip": opening,
					"period_cost": period,
					"cp_chung_phan_bo": overhead_alloc,
					"ty_le_phan_bo": flt(alloc["ty_le"]),
					# Giữ lại hệ số định mức người dùng đã nhập cho đối tượng này (nếu có)
					"he_so_phan_bo": flt(prev_he_so.get(cost_object)),
					# Giữ lại hệ số quy đổi SP + SL (phương pháp Hệ số, tỷ lệ)
					"sp_he_so": flt(sp.get("sp_he_so")),
					"so_luong_nhap": flt(sp.get("so_luong_nhap")),
					"acceptance_value": max(opening + period + overhead_alloc, 0.0),
					"che_do_ket_chuyen": sp.get("che_do_ket_chuyen") or MODE_COGS,
					"cogs_account": sp.get("cogs_account") or default_cogs,
					"fg_item": sp.get("fg_item"),
					"fg_warehouse": sp.get("fg_warehouse"),
				},
			)
		# Phương pháp "Hệ số, tỷ lệ": dựng lại cả dòng THÀNH PHẨM không có phát sinh 154
		# (người dùng đã nhập hệ số/SL — chi phí nằm trên đối tượng nhóm, dòng SP chỉ nhận
		# phân bổ). validate khi save() sẽ chạy _apply_coefficient_allocation tính lại.
		if self._method() == METHOD_COEFF:
			for cost_object, sp in prev_sp.items():
				if cost_object in active:
					continue
				self.append(
					"lines",
					{
						"cost_object": cost_object,
						"opening_wip": 0.0,
						"period_cost": 0.0,
						"cp_chung_phan_bo": 0.0,
						"sp_he_so": flt(sp.get("sp_he_so")),
						"so_luong_nhap": flt(sp.get("so_luong_nhap")),
						"acceptance_value": 0.0,
						"che_do_ket_chuyen": sp.get("che_do_ket_chuyen") or MODE_COGS,
						"cogs_account": sp.get("cogs_account") or default_cogs,
						"fg_item": sp.get("fg_item"),
						"fg_warehouse": sp.get("fg_warehouse"),
					},
				)
		self.total_overhead_period = flt(total_overhead)
		self.save()

		return {
			"lines": [
				{
					"cost_object": line.cost_object,
					"cost_object_name": line.cost_object_name,
					"opening_wip": flt(line.opening_wip),
					"period_cost": flt(line.period_cost),
					"cp_chung_phan_bo": flt(line.cp_chung_phan_bo),
					"ty_le_phan_bo": flt(line.ty_le_phan_bo),
					"he_so_phan_bo": flt(line.he_so_phan_bo),
					"sp_he_so": flt(line.sp_he_so),
					"so_luong_nhap": flt(line.so_luong_nhap),
					"unit_cost": flt(line.unit_cost),
					"acceptance_value": flt(line.acceptance_value),
					"che_do_ket_chuyen": line.che_do_ket_chuyen or MODE_COGS,
					"cogs_account": line.cogs_account,
				}
				for line in self.lines
			],
			"total_period_cost": flt(self.total_period_cost),
			"total_overhead": flt(total_overhead),
			"unassigned_period": flt(unassigned["period"]),
		}
