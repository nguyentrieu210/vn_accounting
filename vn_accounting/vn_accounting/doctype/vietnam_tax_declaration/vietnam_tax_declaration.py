# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Tờ khai thuế GTGT mẫu 01/GTGT (Thông tư 80/2021/TT-BTC) + 2 bảng kê phụ lục.

Nguyên tắc (BA 02 mục 2.2 + _raw/thue-luong-ngansach.md):
- Tờ khai CHỈ là hồ sơ kê khai — KHÔNG sinh bút toán khi ghi sổ (submit);
  số liệu thuế đã được hạch toán ở chứng từ mua/bán hàng trước đó.
- Bảng kê mua vào/bán ra đổ từ Purchase Invoice / Sales Invoice đã ghi sổ trong kỳ.
- Chỉ tiêu [23]-[43] tự tính theo công thức Bộ Tài chính
  (BA ghi nhận: [34]=[26]+[27]; [36]=[35]-[25]; [40]=[40a]-[40b];
  phần còn lại theo mẫu 01/GTGT TT80/2021 — DRAFT, cần kế toán trưởng xác nhận).
"""

import datetime

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, get_last_day

from vn_accounting.vn_accounting.doctype.vietnam_tax_declaration.tax_formulas import (
	compute_ct25,
	compute_tncn,
	compute_tndn,
)

# Custom field HĐĐT trên Sales/Purchase Invoice do module khác (fields_buy_sell)
# tạo — luôn kiểm tra cột tồn tại bằng frappe.db.has_column trước khi query.
# Mỗi khóa liệt kê các tên cột ứng viên theo thứ tự ưu tiên.
EINVOICE_COLUMN_CANDIDATES = {
	"form_no": ("vn_einvoice_form_no", "vn_invoice_template_no"),
	"serial": ("vn_einvoice_serial", "vn_invoice_symbol"),
	"number": ("vn_einvoice_number", "vn_invoice_number"),
	"date": ("vn_einvoice_date", "vn_invoice_date"),
}


class VietnamTaxDeclaration(Document):
	def validate(self):
		self._validate_period()
		self._set_period_dates()
		if self.declaration_type == "03/TNDN":
			self._compute_tndn_indicators()
		elif self.declaration_type == "05/QTT-TNCN":
			self._compute_tncn_indicators()
		else:
			self._compute_indicators()
		self.status = "Đã nộp" if self.docstatus == 1 else "Nháp"

	def on_submit(self):
		# Tờ khai chỉ là hồ sơ kê khai — tuyệt đối KHÔNG sinh bút toán ở đây.
		self.db_set("status", "Đã nộp")

	def on_cancel(self):
		self.db_set("status", "Nháp")

	# ------------------------------------------------------------------
	# Kỳ tính thuế
	# ------------------------------------------------------------------
	def _validate_period(self):
		year = cint(self.fiscal_year_number)
		period = cint(self.period_number)
		if year < 2000 or year > 2100:
			frappe.throw(_("Năm kỳ tính thuế không hợp lệ: {0}").format(self.fiscal_year_number))
		if self.period_type == "Quý":
			if period < 1 or period > 4:
				frappe.throw(_("Kỳ tính thuế theo Quý phải từ 1 đến 4."))
		else:
			if period < 1 or period > 12:
				frappe.throw(_("Kỳ tính thuế theo Tháng phải từ 1 đến 12."))
		self._validate_duplicate_period()

	def _validate_duplicate_period(self):
		"""Chống lập trùng tờ khai cùng company + loại kỳ + kỳ + năm.

		Tờ khai bổ sung ([03] Bổ sung lần thứ N) của cùng kỳ vẫn hợp lệ — chỉ chặn
		khi trùng cả (Lần đầu / Bổ sung lần thứ). Bỏ qua tờ khai đã hủy (docstatus=2).
		DRAFT — BA ghi CHƯA ĐỦ DỮ LIỆU, cần kế toán trưởng xác nhận quy tắc.
		"""
		if not self.company:
			return
		others = frappe.get_all(
			"Vietnam Tax Declaration",
			filters={
				"company": self.company,
				"period_type": self.period_type,
				"period_number": cint(self.period_number),
				"fiscal_year_number": cint(self.fiscal_year_number),
				"docstatus": ["<", 2],
				"name": ["!=", self.name or ""],
			},
			fields=["name", "is_first_time", "amendment_no"],
		)
		duplicates = [
			o.name
			for o in others
			if cint(o.is_first_time) == cint(self.get("is_first_time"))
			and cint(o.amendment_no) == cint(self.get("amendment_no"))
		]
		if duplicates:
			frappe.throw(
				_(
					"Đã tồn tại tờ khai {0} cho cùng kỳ tính thuế ({1} {2} năm {3}) của công ty {4}."
					" Nếu khai bổ sung, bỏ chọn [02] Lần đầu và ghi [03] Bổ sung lần thứ."
				).format(
					frappe.bold(", ".join(duplicates)),
					self.period_type,
					cint(self.period_number),
					cint(self.fiscal_year_number),
					self.company,
				),
				title=_("Trùng kỳ khai thuế"),
			)

	def _set_period_dates(self):
		"""Tự tính Từ ngày / Đến ngày từ loại kỳ + năm + số kỳ."""
		year = cint(self.fiscal_year_number)
		period = cint(self.period_number)
		if self.period_type == "Quý":
			start_month = (period - 1) * 3 + 1
			end_month = period * 3
		else:
			start_month = end_month = period
		self.from_date = datetime.date(year, start_month, 1)
		self.to_date = get_last_day(datetime.date(year, end_month, 1))

	# ------------------------------------------------------------------
	# Đổ bảng kê từ hóa đơn
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def fetch_invoices(self, exclude_invoices=None):
		"""Đổ 2 bảng kê mua vào/bán ra từ hóa đơn đã ghi sổ trong kỳ,
		sau đó tính lại toàn bộ chỉ tiêu [23]-[43].

		exclude_invoices: (tùy chọn) danh sách tên hóa đơn (Purchase/Sales Invoice)
		cần LOẠI khỏi bảng kê — cơ chế "chọn chứng từ thủ công". Dòng bị loại VẪN
		được đổ vào bảng kê nhưng đánh cờ exclude=1 (giữ để tra soát, không cộng tổng).
		Ngoài ra, cờ exclude / usage_purpose người dùng đã đặt ở lần trước cũng được
		BẢO TOÀN theo invoice_ref khi lấy lại dữ liệu.

		Gọi từ client bằng nút "Lấy dữ liệu hóa đơn trong kỳ" (frm.call).
		"""
		if self.docstatus != 0:
			frappe.throw(_("Chỉ lấy lại dữ liệu khi tờ khai còn ở trạng thái Nháp."))
		if not self.company:
			frappe.throw(_("Chọn Công ty trước khi lấy dữ liệu."))
		self._validate_period()
		self._set_period_dates()
		excluded = _normalize_exclude(exclude_invoices)
		self._fill_purchase_register(excluded)
		self._fill_sales_register(excluded)
		self._compute_indicators()
		return {
			"purchase_lines": len(self.purchase_register or []),
			"sales_lines": len(self.sales_register or []),
			"excluded": sorted(excluded),
		}

	def _preserved_line_flags(self, table):
		"""Bảo toàn cờ người dùng (exclude, usage_purpose, note) theo invoice_ref
		từ bảng kê hiện tại — để lấy lại dữ liệu không xóa lựa chọn thủ công."""
		out = {}
		for d in (self.get(table) or []):
			ref = d.get("invoice_ref")
			if not ref:
				continue
			out[ref] = {
				"exclude": cint(d.get("exclude")),
				"usage_purpose": d.get("usage_purpose"),
				"note": d.get("note"),
			}
		return out

	def _period_invoices(self, doctype, extra_fields):
		"""Lấy hóa đơn docstatus=1 của company trong kỳ (query builder tham số hóa)."""
		cols = _existing_einvoice_columns(doctype)
		fields = list(extra_fields) + [c for c in cols.values() if c]
		invoices = frappe.get_all(
			doctype,
			filters={
				"docstatus": 1,
				"company": self.company,
				"posting_date": ["between", [self.from_date, self.to_date]],
			},
			fields=fields,
			order_by="posting_date asc, name asc",
		)
		return invoices, cols

	def _fill_purchase_register(self, excluded=None):
		excluded = excluded or set()
		preserved = self._preserved_line_flags("purchase_register")
		invoices, cols = self._period_invoices(
			"Purchase Invoice",
			[
				"name",
				"supplier",
				"supplier_name",
				"posting_date",
				"bill_date",
				"bill_no",
				"is_opening",
				"base_net_total",
				"base_total_taxes_and_charges",
			],
		)
		tax_ids = _party_tax_ids("Supplier", [inv.supplier for inv in invoices if inv.supplier])
		self.set("purchase_register", [])
		for inv in invoices:
			if inv.get("is_opening") == "Yes":
				continue
			taxable = flt(inv.base_net_total)
			vat = flt(inv.base_total_taxes_and_charges)
			flags = preserved.get(inv.name, {})
			self.append(
				"purchase_register",
				{
					"invoice_ref": inv.name,
					"einvoice_form_no": _col_value(inv, cols, "form_no"),
					"einvoice_serial": _col_value(inv, cols, "serial"),
					"einvoice_number": _col_value(inv, cols, "number") or inv.bill_no,
					"invoice_date": _col_value(inv, cols, "date") or inv.bill_date or inv.posting_date,
					"party_name": inv.supplier_name or inv.supplier,
					"party_tax_id": tax_ids.get(inv.supplier),
					"taxable_value": taxable,
					"vat_rate": _classify_vat_rate(taxable, vat),
					"vat_amount": vat,
					# Mục đích sử dụng: giữ giá trị người dùng đã đặt, mặc định SXKD chịu thuế.
					"usage_purpose": flags.get("usage_purpose") or "SXKD chịu thuế",
					# exclude: hợp nhất tham số exclude_invoices + cờ đã đặt trước đó.
					"exclude": 1 if (inv.name in excluded or flags.get("exclude")) else 0,
					"note": flags.get("note"),
				},
			)

	def _fill_sales_register(self, excluded=None):
		excluded = excluded or set()
		preserved = self._preserved_line_flags("sales_register")
		invoices, cols = self._period_invoices(
			"Sales Invoice",
			[
				"name",
				"customer",
				"customer_name",
				"posting_date",
				"is_opening",
				"base_net_total",
				"base_total_taxes_and_charges",
			],
		)
		tax_ids = _party_tax_ids("Customer", [inv.customer for inv in invoices if inv.customer])
		self.set("sales_register", [])
		for inv in invoices:
			if inv.get("is_opening") == "Yes":
				continue
			taxable = flt(inv.base_net_total)
			vat = flt(inv.base_total_taxes_and_charges)
			flags = preserved.get(inv.name, {})
			self.append(
				"sales_register",
				{
					"invoice_ref": inv.name,
					"einvoice_form_no": _col_value(inv, cols, "form_no"),
					"einvoice_serial": _col_value(inv, cols, "serial"),
					"einvoice_number": _col_value(inv, cols, "number") or inv.name,
					"invoice_date": _col_value(inv, cols, "date") or inv.posting_date,
					"party_name": inv.customer_name or inv.customer,
					"party_tax_id": tax_ids.get(inv.customer),
					"taxable_value": taxable,
					"vat_rate": _classify_vat_rate(taxable, vat),
					"vat_amount": vat,
					"exclude": 1 if (inv.name in excluded or flags.get("exclude")) else 0,
					"note": flags.get("note"),
				},
			)

	# ------------------------------------------------------------------
	# 03/TNDN, 05/QTT-TNCN — kéo số liệu từ Sổ Cái (GL) theo declaration_type
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def fetch_data(self):
		"""Kéo số liệu từ sổ kế toán (GL Entry) theo loại tờ khai rồi tính chỉ tiêu.

		- 01/GTGT: đổ bảng kê hóa đơn (dùng fetch_invoices).
		- 03/TNDN: doanh thu 511/515/711 vs chi phí 632/635/641/642/811 trong kỳ.
		- 05/QTT-TNCN: thu nhập TK 334, thuế đã khấu trừ TK 3335 (nếu có, không thì 0).

		Tờ khai CHỈ là hồ sơ kê khai — KHÔNG sinh bút toán.
		Gọi từ client bằng nút "Lấy dữ liệu từ sổ kế toán" (frm.call).
		"""
		if self.docstatus != 0:
			frappe.throw(_("Chỉ lấy lại dữ liệu khi tờ khai còn ở trạng thái Nháp."))
		if not self.company:
			frappe.throw(_("Chọn Công ty trước khi lấy dữ liệu."))
		self._validate_period()
		self._set_period_dates()

		if self.declaration_type == "01/GTGT":
			return self.fetch_invoices()
		if self.declaration_type == "03/TNDN":
			self._fetch_tndn_from_gl()
			self._compute_tndn_indicators()
			return {"declaration_type": self.declaration_type}
		if self.declaration_type == "05/QTT-TNCN":
			self._fetch_tncn_from_gl()
			self._compute_tncn_indicators()
			return {"declaration_type": self.declaration_type}
		frappe.throw(_("Loại tờ khai chưa hỗ trợ lấy dữ liệu tự động: {0}").format(self.declaration_type))

	def _gl_net_by_prefixes(self, prefixes, mode):
		"""Tổng phát sinh trong kỳ cho nhóm tài khoản theo tiền tố account_number.

		mode="debit": SUM(debit - credit) (dùng cho chi phí, giá vốn).
		mode="credit": SUM(credit - debit) (dùng cho doanh thu, thu nhập, khấu trừ).
		SQL tham số hóa; loại bút toán đã hủy (is_cancelled=0).
		Trả về 0.0 nếu không có tài khoản khớp hoặc chưa phát sinh.
		"""
		if not prefixes:
			return 0.0
		params = {
			"company": self.company,
			"from_date": self.from_date,
			"to_date": self.to_date,
		}
		like_clauses = []
		for i, prefix in enumerate(prefixes):
			key = "pat_%d" % i
			params[key] = "%s%%" % prefix
			like_clauses.append("acc.account_number LIKE %%(%s)s" % key)
		amount_expr = (
			"SUM(gle.credit - gle.debit)"
			if mode == "credit"
			else "SUM(gle.debit - gle.credit)"
		)
		rows = frappe.db.sql(
			"""
			SELECT {amount_expr}
			FROM `tabGL Entry` gle
			INNER JOIN `tabAccount` acc ON acc.name = gle.account
			WHERE gle.company = %(company)s
				AND gle.is_cancelled = 0
				AND gle.posting_date >= %(from_date)s
				AND gle.posting_date <= %(to_date)s
				AND ({like_or})
			""".format(amount_expr=amount_expr, like_or=" OR ".join(like_clauses)),
			params,
		)
		return flt(rows[0][0]) if rows and rows[0] and rows[0][0] is not None else 0.0

	def _fetch_tndn_from_gl(self):
		"""Đổ doanh thu/chi phí 03/TNDN từ GL. Điều chỉnh tăng/giảm, miễn giảm,
		lỗ chuyển, tạm nộp giữ nguyên (nhập tay). KHÔNG sinh bút toán."""
		self.tndn_revenue_sales = self._gl_net_by_prefixes(["511"], "credit")
		self.tndn_revenue_financial = self._gl_net_by_prefixes(["515"], "credit")
		self.tndn_revenue_other = self._gl_net_by_prefixes(["711"], "credit")
		self.tndn_cogs = self._gl_net_by_prefixes(["632"], "debit")
		self.tndn_expense_financial = self._gl_net_by_prefixes(["635"], "debit")
		self.tndn_expense_selling = self._gl_net_by_prefixes(["641"], "debit")
		self.tndn_expense_admin = self._gl_net_by_prefixes(["642"], "debit")
		self.tndn_expense_other = self._gl_net_by_prefixes(["811"], "debit")

	def _fetch_tncn_from_gl(self):
		"""Đổ thu nhập (TK 334) và thuế đã khấu trừ (TK 3335) từ GL cho 05/QTT-TNCN.

		BA CHƯA ĐỦ DỮ LIỆU: TK 334 gồm nhiều khoản ngoài thu nhập chịu thuế TNCN;
		lấy phát sinh Có 334 làm ước lượng thô — DRAFT, kế toán trưởng đối chiếu lại.
		Không có phát sinh -> để 0."""
		self.tncn_total_income = self._gl_net_by_prefixes(["334"], "credit")
		self.tncn_total_tax_withheld = self._gl_net_by_prefixes(["3335"], "credit")

	def _compute_tndn_indicators(self):
		"""Tính chỉ tiêu 03/TNDN qua tax_formulas.compute_tndn (logic thuần python)."""
		result = compute_tndn(
			{
				"revenue_sales": flt(self.tndn_revenue_sales),
				"revenue_financial": flt(self.tndn_revenue_financial),
				"revenue_other": flt(self.tndn_revenue_other),
				"cogs": flt(self.tndn_cogs),
				"expense_financial": flt(self.tndn_expense_financial),
				"expense_selling": flt(self.tndn_expense_selling),
				"expense_admin": flt(self.tndn_expense_admin),
				"expense_other": flt(self.tndn_expense_other),
				"adjust_increase": flt(self.tndn_adjust_increase),
				"adjust_decrease": flt(self.tndn_adjust_decrease),
				"loss_carried": flt(self.tndn_loss_carried),
				"tax_rate": flt(self.tndn_tax_rate),
				"tax_incentive": flt(self.tndn_tax_incentive),
				"tax_paid_abroad": flt(self.tndn_tax_paid_abroad),
				"tax_provisional": flt(self.tndn_tax_provisional),
			}
		)
		self.tndn_total_revenue = result["tndn_total_revenue"]
		self.tndn_total_expense = result["tndn_total_expense"]
		self.tndn_a1 = result["a1"]
		self.tndn_b_total = result["b_total"]
		self.tndn_c1 = result["c1"]
		self.tndn_loss_carried = result["loss_carried"]
		self.tndn_c3 = result["c3"]
		self.tndn_tax_rate = result["tax_rate"]
		self.tndn_tax_before_incentive = result["c3"] * result["tax_rate"] / 100.0
		self.tndn_c4 = result["c4"]
		self.tndn_c17_payable = result["c17_payable"]
		self.tndn_c17_overpaid = result["c17_overpaid"]

	def _compute_tncn_indicators(self):
		"""Tính chỉ tiêu 05/QTT-TNCN qua tax_formulas.compute_tncn."""
		result = compute_tncn(
			{
				"total_individuals": cint(self.tncn_total_individuals),
				"total_income": flt(self.tncn_total_income),
				"total_tax_withheld": flt(self.tncn_total_tax_withheld),
				"tax_declared_paid": flt(self.tncn_tax_declared_paid),
			}
		)
		self.tncn_total_individuals = result["tncn_total_individuals"]
		self.tncn_total_income = result["tncn_total_income"]
		self.tncn_total_tax_withheld = result["tncn_total_tax_withheld"]
		self.tncn_still_payable = result["tncn_still_payable"]
		self.tncn_overpaid = result["tncn_overpaid"]

	# ------------------------------------------------------------------
	# Tính chỉ tiêu [23]-[43]
	# ------------------------------------------------------------------
	def _compute_indicators(self):
		# Chỉ tính tổng trên các dòng KHÔNG bị đánh cờ exclude (chọn chứng từ thủ công).
		purchase_active = [d for d in (self.purchase_register or []) if not cint(d.get("exclude"))]
		sales_active = [d for d in (self.sales_register or []) if not cint(d.get("exclude"))]

		# I. Mua vào: [23]/[24] tổng từ bảng kê (bỏ dòng exclude)
		self.ct23 = sum(flt(d.taxable_value) for d in purchase_active)
		self.ct24 = sum(flt(d.vat_amount) for d in purchase_active)

		# II. Bán ra: nhóm theo thuế suất trên bảng kê
		# Thuế suất 8% (giảm thuế theo Nghị quyết) TÁCH riêng (ct32_8/ct33_8), KHÔNG
		# gộp vào [32]/[33] (nhóm 10%) — đúng bản chất phụ lục giảm thuế GTGT; nhưng
		# vẫn cộng vào tổng doanh thu/thuế chịu thuế [27]/[28] để [34]/[35]/[36] đúng.
		ct26 = ct29 = ct30 = ct31 = ct32 = ct33 = ct32a = 0.0
		ct32_8 = ct33_8 = 0.0
		for d in sales_active:
			rate = (d.vat_rate or "").strip()
			taxable = flt(d.taxable_value)
			vat = flt(d.vat_amount)
			if rate == "KCT":
				ct26 += taxable
			elif rate == "0":
				ct29 += taxable
			elif rate == "5":
				ct30 += taxable
				ct31 += vat
			elif rate == "KKT":
				ct32a += taxable
			elif rate == "8":
				# Doanh thu/thuế 8% giảm theo Nghị quyết — nhóm riêng cho phụ lục
				ct32_8 += taxable
				ct33_8 += vat
			else:
				# "10" và các dòng chưa phân loại: nhóm 10%
				ct32 += taxable
				ct33 += vat
		self.ct26 = ct26
		self.ct29 = ct29
		self.ct30 = ct30
		self.ct31 = ct31
		self.ct32 = ct32
		self.ct33 = ct33
		self.ct32_8 = ct32_8
		self.ct33_8 = ct33_8
		self.ct32a = ct32a
		self.ct27 = ct29 + ct30 + ct32 + ct32_8 + ct32a
		self.ct28 = ct31 + ct33 + ct33_8

		# Tổng hợp: BA ghi nhận [34]=[26]+[27]; [35]=[28]; [36]=[35]-[25]
		self.ct34 = flt(self.ct26) + flt(self.ct27)
		self.ct35 = flt(self.ct28)

		# [25] Thuế GTGT mua vào ĐƯỢC KHẤU TRỪ — theo mục đích sử dụng + tỷ lệ phân bổ.
		# Cần [27] (doanh thu chịu thuế) và [34] (tổng doanh thu) nên tính SAU phần bán ra.
		if cint(self.get("ct25_manual_enabled")):
			# Nhập tay override: dùng giá trị người dùng khai (không vượt quá [24]).
			self.ct25 = min(flt(self.get("ct25_manual")), flt(self.ct24))
		else:
			ct25_res = compute_ct25(
				purchase_active,
				taxable_revenue=flt(self.ct27),
				total_revenue=flt(self.ct34),
				fallback_ct24=flt(self.ct24),
			)
			self.ct25 = flt(ct25_res["ct25"])
		self.ct36 = flt(self.ct35) - flt(self.ct25)

		# VI. Nghĩa vụ thuế — công thức mẫu 01/GTGT TT80/2021 (DRAFT):
		# base = [36]-[22]+[37]-[38]-[39a]; [40a]=max(base,0); [41]=max(-base,0)
		base = (
			flt(self.ct36)
			- flt(self.ct22)
			+ flt(self.ct37)
			- flt(self.ct38)
			- flt(self.ct39a)
		)
		self.ct40a = max(base, 0.0)
		self.ct41 = max(-base, 0.0)

		if flt(self.ct40b) > flt(self.ct40a):
			frappe.throw(
				_("Chỉ tiêu [40b] ({0}) không được vượt quá [40a] ({1}).").format(
					frappe.format_value(self.ct40b, {"fieldtype": "Currency"}),
					frappe.format_value(self.ct40a, {"fieldtype": "Currency"}),
				)
			)
		self.ct40 = flt(self.ct40a) - flt(self.ct40b)

		if flt(self.ct42) > flt(self.ct41):
			frappe.throw(
				_("Chỉ tiêu [42] Thuế GTGT đề nghị hoàn ({0}) không được vượt quá [41] ({1}).").format(
					frappe.format_value(self.ct42, {"fieldtype": "Currency"}),
					frappe.format_value(self.ct41, {"fieldtype": "Currency"}),
				)
			)
		self.ct43 = flt(self.ct41) - flt(self.ct42)


# ----------------------------------------------------------------------
# Helper module-level
# ----------------------------------------------------------------------
def _normalize_exclude(exclude_invoices):
	"""Chuẩn hóa tham số exclude_invoices về set tên hóa đơn.

	Chấp nhận: None, list, hoặc chuỗi JSON (khi gọi qua whitelist từ client).
	"""
	if not exclude_invoices:
		return set()
	if isinstance(exclude_invoices, str):
		try:
			exclude_invoices = frappe.parse_json(exclude_invoices)
		except Exception:
			exclude_invoices = [exclude_invoices]
	if isinstance(exclude_invoices, dict):
		exclude_invoices = list(exclude_invoices.keys())
	return {str(x) for x in exclude_invoices if x}


def _existing_einvoice_columns(doctype):
	"""Trả về {khóa: tên cột tồn tại đầu tiên hoặc None} — an toàn khi module
	tạo custom field HĐĐT chưa được cài trên site."""
	out = {}
	for key, candidates in EINVOICE_COLUMN_CANDIDATES.items():
		out[key] = None
		for col in candidates:
			if frappe.db.has_column(doctype, col):
				out[key] = col
				break
	return out


def _col_value(row, cols, key):
	"""Đọc giá trị cột HĐĐT tùy chọn từ 1 dòng kết quả query."""
	col = cols.get(key)
	return row.get(col) if col else None


def _party_tax_ids(party_doctype, names):
	"""Map tên Supplier/Customer -> mã số thuế (field tax_id chuẩn ERPNext)."""
	names = list({n for n in names if n})
	if not names:
		return {}
	rows = frappe.get_all(
		party_doctype,
		filters={"name": ["in", names]},
		fields=["name", "tax_id"],
	)
	return {r.name: r.tax_id for r in rows}


def _classify_vat_rate(taxable, vat):
	"""Suy ra nhóm thuế suất từ tỷ lệ thuế/giá trị của hóa đơn.

	vat = 0 -> "KCT" (người dùng tự chuyển sang "0" với hàng xuất khẩu 0%
	hoặc "KKT" nếu không tính thuế). Ngược lại chọn mức gần nhất trong 5/8/10.
	DRAFT — cần kế toán trưởng xác nhận cách phân loại.
	"""
	if not flt(vat):
		return "KCT"
	if not flt(taxable):
		return "10"
	pct = abs(flt(vat) / flt(taxable) * 100.0)
	return min(("5", "8", "10"), key=lambda r: abs(pct - float(r)))
