# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Bảng lương đơn giản kiểu MISA Kế toán (BL) — nhập lương → hạch toán.

Phạm vi: chỉ phần HẠCH TOÁN lương (không chấm công, không hợp đồng — không phải
HRM đầy đủ). Mỗi nhân viên 1 dòng: lương gross, phụ cấp, lương đóng BH (mặc định
= gross), TNCN nhập tay, khấu trừ khác; bảo hiểm tự tính theo tỷ lệ trên bảng:

	BH DN = lương đóng BH × insurance_company_rate% (mặc định 21.5 — tính vào chi phí)
	BH NV = lương đóng BH × insurance_employee_rate% (mặc định 10.5 — trừ vào lương)
	Thực lĩnh = gross + phụ cấp − BH NV − TNCN − khấu trừ khác

Ghi sổ sinh 1 Journal Entry CÂN Nợ=Có (04_Accounting_Logic_and_Posting_Rules.md
mục chi phí lương — MISA "Tính lương → Hạch toán chi phí lương"):
	Nợ TK chi phí lương (642 leaf)      = tổng gross + phụ cấp + BH DN
	  Có 334 leaf TỪNG NHÂN VIÊN        = gross + phụ cấp (party Employee — TK 334
	                                      account_type Payable, party BẮT BUỘC,
	                                      xem setup/coa_party_types.py)
	  Có 3383 / 3384 / 3386             = BH DN từng quỹ (BHXH / BHYT / BHTN)
	Nợ 334 leaf TỪNG NHÂN VIÊN          = BH NV + TNCN + khấu trừ khác (party Employee)
	  Có 3383 / 3384 / 3386             = BH NV từng quỹ (BHXH / BHYT / BHTN)
	  Có 3335 leaf                      = TNCN (nếu > 0)
	  Có 3388 leaf                      = khấu trừ khác (nếu > 0)

P2 — TÁCH QUỸ bảo hiểm: mỗi quỹ hạch toán riêng TK (3383 BHXH / 3384 BHYT /
3386 BHTN). Tỷ lệ từng quỹ khai trên header (mặc định DN 17.5/3/1, NV 8/1.5/1);
bỏ trống cả 3 quỹ một bên sẽ tự chia từ tỷ lệ gộp cũ. Nếu COA thiếu 3384/3386
thì quỹ đó fallback gộp về 3383 (vẫn cân, mất chi tiết quỹ — xem open_issue).

KPCĐ (kinh phí công đoàn — TK 3382): header kpcd_dn_rate (mặc định 0 → OPT-IN,
không phá backward-compat). CHỈ phần DN chịu (NV không đóng). Mỗi dòng
kpcd_amount = lương đóng BH × kpcd_dn_rate%; total_kpcd = Σ. Khi total_kpcd > 0,
on_submit ghi THÊM cặp Nợ TK chi phí lương (cùng 642 với BH DN) / Có 3382
(fallback 338 nếu COA thiếu 3382) = total_kpcd — cặp tự cân, tăng chi phí lương
mà KHÔNG động vào 334 / thực lĩnh NV.

on_cancel hủy Journal Entry. Resolve TK leaf theo số hiệu tái dùng helper
_leaf_account của api/advance.py (COA TT99: 642/338/334 là GROUP — phải giải
xuống leaf mới hạch toán được).

DRAFT — cần kế toán trưởng xác nhận tỷ lệ bảo hiểm mặc định và TK 3388 cho
khấu trừ khác (suy luận từ cấu trúc form MISA, chưa có bút toán thật xác nhận).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate

# Tái dùng resolve TK leaf theo tiền tố số hiệu (api/advance.py)
from vn_accounting.api.advance import _leaf_account

# Tỷ lệ bảo hiểm mặc định (BHXH+BHYT+BHTN+KPCĐ) — DN đóng 21.5%, NV đóng 10.5%
DEFAULT_INSURANCE_COMPANY_RATE = 21.5
DEFAULT_INSURANCE_EMPLOYEE_RATE = 10.5

# Tỷ lệ TÁCH QUỸ mặc định theo luật hiện hành (P2 — hạch toán Có 3383/3384/3386 riêng).
# DN đóng: BHXH 17.5% + BHYT 3% + BHTN 1% = 21.5% (khớp DEFAULT_INSURANCE_COMPANY_RATE)
# NV đóng: BHXH 8%   + BHYT 1.5% + BHTN 1% = 10.5% (khớp DEFAULT_INSURANCE_EMPLOYEE_RATE)
DEFAULT_BHXH_DN_RATE = 17.5
DEFAULT_BHYT_DN_RATE = 3.0
DEFAULT_BHTN_DN_RATE = 1.0
DEFAULT_BHXH_NV_RATE = 8.0
DEFAULT_BHYT_NV_RATE = 1.5
DEFAULT_BHTN_NV_RATE = 1.0

# KPCĐ (kinh phí công đoàn — TK 3382): mặc định 0 để OPT-IN, không phá backward-compat.
# Luật hiện hành 2% trên lương đóng BH, CHỈ phần DOANH NGHIỆP chịu (người lao động
# không đóng KPCĐ). Bảng lương cũ (không set kpcd_dn_rate) giữ nguyên hành vi.
DEFAULT_KPCD_DN_RATE = 0.0

STATUS_DRAFT = "Nháp"
STATUS_SUBMITTED = "Đã ghi sổ"
STATUS_CANCELLED = "Đã hủy"


class VietnamSalarySheet(Document):
	# ------------------------------------------------------------------
	# Vòng đời chứng từ
	# ------------------------------------------------------------------
	def validate(self):
		self._set_period()
		self._validate_rates()
		self._resolve_expense_account()
		self._validate_and_compute_lines()
		self._compute_totals()
		if self.docstatus == 0:
			self.status = STATUS_DRAFT

	def on_submit(self):
		if not self.lines:
			frappe.throw(
				_("Chưa có dòng lương nhân viên nào — thêm ít nhất 1 dòng trước khi ghi sổ."),
				title=_("Thiếu dòng lương"),
			)
		je = self._make_journal_entry()
		self.db_set({"journal_entry": je.name, "status": STATUS_SUBMITTED})

	def on_cancel(self):
		# Hủy các bút toán thanh toán (chi lương / nộp BH / nộp TNCN) TRƯỚC khi hủy
		# bút toán ghi sổ — mọi JE con phải rời trạng thái submit thì mới nhất quán.
		self._cancel_settlement_entries()
		self._cancel_journal_entry()
		self.db_set("status", STATUS_CANCELLED)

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
			frappe.throw(_("Tháng lương phải nằm trong khoảng 1–12."))

	def _validate_rates(self):
		# None → mặc định; 0 là giá trị hợp lệ (không tính bảo hiểm)
		if self.insurance_company_rate is None:
			self.insurance_company_rate = DEFAULT_INSURANCE_COMPANY_RATE
		if self.insurance_employee_rate is None:
			self.insurance_employee_rate = DEFAULT_INSURANCE_EMPLOYEE_RATE
		for label, rate in (
			(_("Tỷ lệ BH doanh nghiệp đóng"), self.insurance_company_rate),
			(_("Tỷ lệ BH trừ lương NV"), self.insurance_employee_rate),
		):
			if flt(rate) < 0 or flt(rate) > 100:
				frappe.throw(_("{0} phải nằm trong khoảng 0–100%.").format(label))
		# KPCĐ (3382) — None → mặc định 0 (OPT-IN); 0 hợp lệ (không tính KPCĐ)
		if self.kpcd_dn_rate is None:
			self.kpcd_dn_rate = DEFAULT_KPCD_DN_RATE
		if flt(self.kpcd_dn_rate) < 0 or flt(self.kpcd_dn_rate) > 100:
			frappe.throw(_("Tỷ lệ KPCĐ DN đóng phải nằm trong khoảng 0–100%."))
		self._resolve_fund_rates()

	def _resolve_fund_rates(self):
		"""Tỷ lệ TÁCH QUỸ (P2): BHXH 3383 / BHYT 3384 / BHTN 3386 cho cả DN lẫn NV.

		Backward-compat: nếu CẢ 3 quỹ một bên (DN hoặc NV) đều bỏ trống (None) thì
		tự chia từ tỷ lệ BH gộp hiện có (insurance_company_rate / insurance_employee_rate)
		theo tỷ lệ luật 17.5 : 3 : 1 (DN) và 8 : 1.5 : 1 (NV) — bảng lương cũ giữ nguyên
		hành vi (tổng BH không đổi). Nếu nhập tay ít nhất 1 quỹ thì dùng số nhập, quỹ
		bỏ trống coi = 0. Kết thúc: aggregate rate được ĐỒNG BỘ lại = tổng 3 quỹ để
		expense/334/JE luôn khớp Có 3383+3384+3386.
		"""
		for side, gross_rate, defaults, fields in (
			(
				"dn",
				self.insurance_company_rate,
				(DEFAULT_BHXH_DN_RATE, DEFAULT_BHYT_DN_RATE, DEFAULT_BHTN_DN_RATE),
				("bhxh_dn_rate", "bhyt_dn_rate", "bhtn_dn_rate"),
			),
			(
				"nv",
				self.insurance_employee_rate,
				(DEFAULT_BHXH_NV_RATE, DEFAULT_BHYT_NV_RATE, DEFAULT_BHTN_NV_RATE),
				("bhxh_nv_rate", "bhyt_nv_rate", "bhtn_nv_rate"),
			),
		):
			vals = [self.get(f) for f in fields]
			# "Bỏ trống" = cả 3 quỹ đều None HOẶC đều 0 (form Desk khởi tạo Percent = 0,
			# SPA omit = None) → tự chia từ tỷ lệ gộp. Nhập tay ≥1 quỹ > 0 thì tôn trọng số nhập.
			all_blank = all(v is None or flt(v) == 0 for v in vals)
			if all_blank:
				# Chia tỷ lệ gộp theo trọng số luật (17.5:3:1 hoặc 8:1.5:1). Nếu gộp = 0
				# thì cả 3 quỹ = 0. Nếu gộp = default tổng thì ra đúng default từng quỹ.
				weight_total = sum(defaults)
				gr = flt(gross_rate)
				if weight_total > 0 and gr > 0:
					for f, w in zip(fields, defaults):
						self.set(f, flt(gr * w / weight_total, 4))
				else:
					for f in fields:
						self.set(f, 0.0)
			else:
				for f in fields:
					self.set(f, flt(self.get(f) or 0.0))
			# Validate biên 0–100 từng quỹ
			for f in fields:
				r = flt(self.get(f))
				if r < 0 or r > 100:
					frappe.throw(_("Tỷ lệ quỹ {0} phải nằm trong khoảng 0–100%.").format(f))
			# Đồng bộ tỷ lệ gộp = tổng 3 quỹ (nguồn sự thật cho amount là quỹ)
			total = flt(sum(flt(self.get(f)) for f in fields), 4)
			if side == "dn":
				self.insurance_company_rate = total
			else:
				self.insurance_employee_rate = total

	def _resolve_expense_account(self):
		"""TK chi phí lương: bỏ trống → leaf 642 đầu tiên (COA TT99: 642 là GROUP)."""
		if not self.salary_expense_account:
			self.salary_expense_account = _leaf_account(self.company, "642", "641", "627")
		if not self.salary_expense_account:
			frappe.throw(
				_("Chưa có tài khoản chi phí lương (642/641/627 chi tiết) cho công ty {0}.").format(
					self.company
				)
			)
		acc = frappe.db.get_value(
			"Account", self.salary_expense_account, ["company", "is_group"], as_dict=True
		)
		if not acc:
			frappe.throw(
				_("Tài khoản chi phí lương {0} không tồn tại.").format(self.salary_expense_account)
			)
		if acc.company != self.company:
			frappe.throw(
				_("Tài khoản chi phí lương {0} không thuộc công ty {1}.").format(
					self.salary_expense_account, self.company
				)
			)
		if acc.is_group:
			frappe.throw(
				_("Tài khoản chi phí lương {0} là nhóm — chọn tài khoản chi tiết.").format(
					self.salary_expense_account
				)
			)

	def _validate_and_compute_lines(self):
		"""Tính lại TOÀN BỘ số trên từng dòng theo tỷ lệ — không tin số FE gửi lên.

		P2: tách từng quỹ BHXH/BHYT/BHTN (mỗi quỹ = phần DN + phần NV) rồi suy ra
		BH DN = tổng phần DN 3 quỹ, BH NV = tổng phần NV 3 quỹ — đảm bảo
		insurance_company_amount / insurance_employee_amount luôn khớp tổng 3 quỹ
		(bút toán Có 3383+3384+3386 = Nợ chi phí BH DN + Nợ khấu trừ 334 BH NV).
		"""
		# Tỷ lệ từng quỹ (đã resolve + đồng bộ trong _resolve_fund_rates)
		bhxh_dn = flt(self.bhxh_dn_rate)
		bhyt_dn = flt(self.bhyt_dn_rate)
		bhtn_dn = flt(self.bhtn_dn_rate)
		bhxh_nv = flt(self.bhxh_nv_rate)
		bhyt_nv = flt(self.bhyt_nv_rate)
		bhtn_nv = flt(self.bhtn_nv_rate)
		# KPCĐ (3382) — chỉ phần DN, tính trên lương đóng BH; KHÔNG trừ vào thực lĩnh NV
		kpcd_dn = flt(self.kpcd_dn_rate)
		seen = set()
		for line in self.lines:
			if not line.employee:
				frappe.throw(_("Dòng {0}: Chưa chọn nhân viên.").format(line.idx))
			if line.employee in seen:
				frappe.throw(
					_("Dòng {0}: Nhân viên {1} bị trùng — mỗi nhân viên chỉ 1 dòng.").format(
						line.idx, line.employee
					)
				)
			seen.add(line.employee)

			emp = frappe.db.get_value(
				"Employee", line.employee, ["employee_name", "company"], as_dict=True
			)
			if not emp:
				frappe.throw(_("Dòng {0}: Không tìm thấy nhân viên {1}.").format(line.idx, line.employee))
			if emp.company != self.company:
				frappe.throw(
					_("Dòng {0}: Nhân viên {1} không thuộc công ty {2}.").format(
						line.idx, line.employee, self.company
					)
				)
			line.employee_name = emp.employee_name or line.employee

			gross = flt(line.gross_amount)
			allowance = flt(line.allowance_amount)
			pit = flt(line.pit_amount)
			other = flt(line.other_deduction)
			for label, v in (
				(_("Lương gross"), gross),
				(_("Phụ cấp"), allowance),
				(_("Thuế TNCN"), pit),
				(_("Khấu trừ khác"), other),
				(_("Lương đóng BH"), flt(line.insurance_base)),
			):
				if v < 0:
					frappe.throw(_("Dòng {0}: {1} không được âm.").format(line.idx, label))
			if gross + allowance <= 0:
				frappe.throw(
					_("Dòng {0}: Lương gross + phụ cấp phải lớn hơn 0.").format(line.idx)
				)

			# Lương đóng BH bỏ trống / 0 → mặc định bằng lương gross (kiểu MISA)
			base = flt(line.insurance_base) or gross
			line.insurance_base = base

			# Tách từng quỹ = phần DN + phần NV (làm tròn từng phần trước khi cộng để
			# tổng quỹ = phần DN đưa vào chi phí + phần NV khấu trừ 334, khớp bút toán)
			bhxh_dn_amt = flt(base * bhxh_dn / 100.0, 2)
			bhyt_dn_amt = flt(base * bhyt_dn / 100.0, 2)
			bhtn_dn_amt = flt(base * bhtn_dn / 100.0, 2)
			bhxh_nv_amt = flt(base * bhxh_nv / 100.0, 2)
			bhyt_nv_amt = flt(base * bhyt_nv / 100.0, 2)
			bhtn_nv_amt = flt(base * bhtn_nv / 100.0, 2)

			# Cột từng quỹ (DN + NV) — dùng trực tiếp cho bút toán Có 3383/3384/3386
			line.bhxh_amount = flt(bhxh_dn_amt + bhxh_nv_amt, 2)
			line.bhyt_amount = flt(bhyt_dn_amt + bhyt_nv_amt, 2)
			line.bhtn_amount = flt(bhtn_dn_amt + bhtn_nv_amt, 2)

			# Aggregate DN / NV = tổng 3 quỹ (giữ tương thích cột cũ + expense/334)
			line.insurance_company_amount = flt(bhxh_dn_amt + bhyt_dn_amt + bhtn_dn_amt, 2)
			line.insurance_employee_amount = flt(bhxh_nv_amt + bhyt_nv_amt + bhtn_nv_amt, 2)

			# KPCĐ = lương đóng BH × tỷ lệ KPCĐ DN (round2). CHỈ cộng vào chi phí lương +
			# Có 3382 — KHÔNG vào công thức thực lĩnh (net) vì NV không đóng KPCĐ.
			line.kpcd_amount = flt(base * kpcd_dn / 100.0, 2)

			net = flt(gross + allowance - line.insurance_employee_amount - pit - other, 2)
			if net < 0:
				frappe.throw(
					_(
						"Dòng {0}: Thực lĩnh âm ({1}) — kiểm tra lại BH / TNCN / khấu trừ."
					).format(line.idx, frappe.format_value(net, {"fieldtype": "Currency"})),
					title=_("Thực lĩnh âm"),
				)
			line.net_amount = net

	def _compute_totals(self):
		self.total_gross = flt(sum(flt(l.gross_amount) for l in self.lines), 2)
		self.total_allowance = flt(sum(flt(l.allowance_amount) for l in self.lines), 2)
		self.total_insurance_company = flt(
			sum(flt(l.insurance_company_amount) for l in self.lines), 2
		)
		self.total_insurance_employee = flt(
			sum(flt(l.insurance_employee_amount) for l in self.lines), 2
		)
		self.total_kpcd = flt(sum(flt(l.kpcd_amount) for l in self.lines), 2)
		self.total_pit = flt(sum(flt(l.pit_amount) for l in self.lines), 2)
		self.total_other_deduction = flt(sum(flt(l.other_deduction) for l in self.lines), 2)
		self.total_net = flt(sum(flt(l.net_amount) for l in self.lines), 2)

	# ------------------------------------------------------------------
	# Journal Entry
	# ------------------------------------------------------------------
	def _resolve_insurance_fund_accounts(self):
		"""Resolve leaf 3383 (BHXH) / 3384 (BHYT) / 3386 (BHTN) — P2 tách quỹ.

		Trả dict {"bhxh": <acc>, "bhyt": <acc>, "bhtn": <acc>}. 3383 BẮT BUỘC (fallback
		338 leaf nếu COA đặt số khác). Nếu COA THIẾU 3384/3386 thì fallback quỹ đó về
		3383 (gộp vào BHXH) — vẫn cân, chỉ mất chi tiết quỹ. Không throw khi thiếu
		3384/3386 (chỉ ghi open_issue ở tài liệu).
		"""
		bhxh = _leaf_account(self.company, "3383", "338")
		if not bhxh:
			frappe.throw(
				_("Chưa có tài khoản 338 (3383 — BHXH) chi tiết cho công ty {0}.").format(
					self.company
				)
			)
		# 3384 / 3386 có thể chưa có trong COA → gộp về 3383 để giữ cân
		bhyt = _leaf_account(self.company, "3384") or bhxh
		bhtn = _leaf_account(self.company, "3386") or bhxh
		return {"bhxh": bhxh, "bhyt": bhyt, "bhtn": bhtn}

	def _resolve_kpcd_account(self):
		"""Resolve leaf 3382 (KPCĐ — kinh phí công đoàn); fallback 338 leaf nếu COA
		thiếu 3382. Chỉ gọi khi total_kpcd > 0. Throw tiếng Việt nếu cả 3382/338 đều
		thiếu (không thể ghi Có KPCĐ mà vẫn cân)."""
		acc = _leaf_account(self.company, "3382", "338")
		if not acc:
			frappe.throw(
				_("Chưa có tài khoản 3382 (KPCĐ) hoặc 338 chi tiết cho công ty {0}.").format(
					self.company
				)
			)
		return acc

	def _resolve_counter_accounts(self):
		"""TK đối ứng leaf theo COA TT99 — throw tiếng Việt khi thiếu TK bắt buộc."""
		liability = _leaf_account(self.company, "334")
		if not liability:
			frappe.throw(
				_("Chưa có tài khoản 334 (Phải trả người lao động) chi tiết cho công ty {0}.").format(
					self.company
				)
			)
		funds = None
		if flt(self.total_insurance_company) > 0 or flt(self.total_insurance_employee) > 0:
			# P2: tách quỹ 3383 / 3384 / 3386 (fallback 3384/3386 → 3383 nếu COA thiếu)
			funds = self._resolve_insurance_fund_accounts()
		pit = None
		if flt(self.total_pit) > 0:
			pit = _leaf_account(self.company, "3335")
			if not pit:
				frappe.throw(
					_("Chưa có tài khoản 3335 (Thuế TNCN) chi tiết cho công ty {0}.").format(
						self.company
					)
				)
		other = None
		if flt(self.total_other_deduction) > 0:
			other = _leaf_account(self.company, "3388", "1388")
			if not other:
				frappe.throw(
					_("Chưa có tài khoản 3388/1388 chi tiết cho khấu trừ khác — công ty {0}.").format(
						self.company
					)
				)
		return liability, funds, pit, other

	def _fund_credits(self, side, funds):
		"""Tổng tiền TỪNG QUỸ (bhxh/bhyt/bhtn) theo phần DN hoặc NV, sum qua các dòng.

		Tính LẠI từ base × rate quỹ với ĐÚNG cách làm tròn của _validate_and_compute_lines
		(round2 từng cấu phần trước khi cộng) — nên:
			sum(DN 3 quỹ) == total_insurance_company  và  sum(NV 3 quỹ) == total_insurance_employee
		Nhờ vậy bút toán Có 3383+3384+3386 luôn khớp Nợ chi phí (BH DN) + Nợ 334 (BH NV).

		Trả list [(fund_key, account, amount)] theo thứ tự BHXH → BHYT → BHTN.
		"""
		if side == "dn":
			rates = (
				("bhxh", flt(self.bhxh_dn_rate)),
				("bhyt", flt(self.bhyt_dn_rate)),
				("bhtn", flt(self.bhtn_dn_rate)),
			)
		else:
			rates = (
				("bhxh", flt(self.bhxh_nv_rate)),
				("bhyt", flt(self.bhyt_nv_rate)),
				("bhtn", flt(self.bhtn_nv_rate)),
			)
		out = []
		for fund_key, rate in rates:
			total = 0.0
			for line in self.lines:
				base = flt(line.insurance_base) or flt(line.gross_amount)
				total = flt(total + flt(base * rate / 100.0, 2), 2)
			out.append((fund_key, funds[fund_key], flt(total, 2)))
		return out

	def _make_journal_entry(self):
		liability, funds, pit, other = self._resolve_counter_accounts()

		# Cost center bắt buộc trên dòng GL của TK loại P&L (642) — lấy theo thứ tự:
		# trên bảng lương → mặc định Company → cost center leaf đầu tiên.
		cost_center = self.cost_center or frappe.get_cached_value(
			"Company", self.company, "cost_center"
		)
		if not cost_center:
			ccs = frappe.get_all(
				"Cost Center",
				filters={"company": self.company, "is_group": 0, "disabled": 0},
				pluck="name",
				limit=1,
			)
			cost_center = ccs[0] if ccs else None

		je = frappe.new_doc("Journal Entry")
		je.voucher_type = "Journal Entry"
		je.company = self.company
		je.posting_date = self.posting_date
		je.user_remark = _("Hạch toán bảng lương tháng {0}/{1} — chứng từ {2}").format(
			self.month, self.year, self.name
		)

		def add_row(row):
			if cost_center:
				row["cost_center"] = cost_center
			je.append("accounts", row)

		# 1) Nợ TK chi phí lương = tổng gross + phụ cấp + BH phần DN
		expense_amount = flt(
			flt(self.total_gross) + flt(self.total_allowance) + flt(self.total_insurance_company), 2
		)
		add_row(
			{
				"account": self.salary_expense_account,
				"debit_in_account_currency": expense_amount,
			}
		)

		# 2) Có 334 TỪNG NHÂN VIÊN = gross + phụ cấp (party Employee bắt buộc — Payable)
		for line in self.lines:
			add_row(
				{
					"account": liability,
					"credit_in_account_currency": flt(flt(line.gross_amount) + flt(line.allowance_amount), 2),
					"party_type": "Employee",
					"party": line.employee,
					"user_remark": _("Lương {0} ({1})").format(line.employee_name, line.employee),
				}
			)

		# 3) Có 3383/3384/3386 = BH phần DN từng quỹ (P2 tách quỹ)
		if flt(self.total_insurance_company) > 0:
			for fund_key, acc, amount in self._fund_credits(side="dn", funds=funds):
				if amount > 0:
					add_row({"account": acc, "credit_in_account_currency": amount})

		# 3b) KPCĐ (3382) — phần DN chịu, CỘNG THÊM vào chi phí lương:
		#     Nợ TK chi phí lương (cùng 642 với BH DN) total_kpcd / Có 3382 total_kpcd.
		#     Cặp bút toán tự cân (Nợ = Có = total_kpcd) → tổng chi phí lương (642) tăng
		#     thêm KPCĐ mà JE vẫn cân; KHÔNG động vào 334 / thực lĩnh NV.
		total_kpcd = flt(self.total_kpcd)
		if total_kpcd > 0:
			kpcd_acc = self._resolve_kpcd_account()
			add_row(
				{
					"account": self.salary_expense_account,
					"debit_in_account_currency": total_kpcd,
					"user_remark": _("Kinh phí công đoàn (KPCĐ) — phần DN"),
				}
			)
			add_row({"account": kpcd_acc, "credit_in_account_currency": total_kpcd})

		# 4) Nợ 334 TỪNG NHÂN VIÊN = BH NV + TNCN + khấu trừ khác (party Employee)
		for line in self.lines:
			deduction = flt(
				flt(line.insurance_employee_amount) + flt(line.pit_amount) + flt(line.other_deduction), 2
			)
			if deduction <= 0:
				continue
			add_row(
				{
					"account": liability,
					"debit_in_account_currency": deduction,
					"party_type": "Employee",
					"party": line.employee,
					"user_remark": _("Khấu trừ lương {0} ({1})").format(
						line.employee_name, line.employee
					),
				}
			)

		# 5) Có 3383/3384/3386 (BH NV từng quỹ) + Có 3335 (TNCN) + Có 3388 (khấu trừ khác)
		if flt(self.total_insurance_employee) > 0:
			for fund_key, acc, amount in self._fund_credits(side="nv", funds=funds):
				if amount > 0:
					add_row({"account": acc, "credit_in_account_currency": amount})
		if flt(self.total_pit) > 0:
			add_row(
				{
					"account": pit,
					"credit_in_account_currency": flt(self.total_pit),
				}
			)
		if flt(self.total_other_deduction) > 0:
			add_row(
				{
					"account": other,
					"credit_in_account_currency": flt(self.total_other_deduction),
				}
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

	def _cancel_settlement_entries(self):
		"""Hủy các JE thanh toán (chi lương / nộp BH / nộp TNCN) sinh qua api/payroll.py.

		Hủy bảng lương phải kéo theo mọi JE con để không còn bút toán treo tham chiếu
		bảng lương đã hủy. Đặt flag ignore_vn_books_closing như lúc tạo (thanh toán có
		thể rơi vào kỳ đã khóa sổ). Trường vn_*_je có thể trống → bỏ qua an toàn.
		"""
		for field in ("vn_salary_je", "vn_insurance_je", "vn_pit_je", "vn_kpcd_je"):
			je_name = self.get(field)
			if not je_name or not frappe.db.exists("Journal Entry", je_name):
				continue
			je = frappe.get_doc("Journal Entry", je_name)
			if je.docstatus == 1:
				je.flags.ignore_permissions = True
				je.flags.ignore_vn_books_closing = True
				je.cancel()
