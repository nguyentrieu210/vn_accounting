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
	def fetch_invoices(self):
		"""Đổ 2 bảng kê mua vào/bán ra từ hóa đơn đã ghi sổ trong kỳ,
		sau đó tính lại toàn bộ chỉ tiêu [23]-[43].

		Gọi từ client bằng nút "Lấy dữ liệu hóa đơn trong kỳ" (frm.call).
		"""
		if self.docstatus != 0:
			frappe.throw(_("Chỉ lấy lại dữ liệu khi tờ khai còn ở trạng thái Nháp."))
		if not self.company:
			frappe.throw(_("Chọn Công ty trước khi lấy dữ liệu."))
		self._validate_period()
		self._set_period_dates()
		self._fill_purchase_register()
		self._fill_sales_register()
		self._compute_indicators()
		return {
			"purchase_lines": len(self.purchase_register or []),
			"sales_lines": len(self.sales_register or []),
		}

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

	def _fill_purchase_register(self):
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
				},
			)

	def _fill_sales_register(self):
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
				},
			)

	# ------------------------------------------------------------------
	# Tính chỉ tiêu [23]-[43]
	# ------------------------------------------------------------------
	def _compute_indicators(self):
		# I. Mua vào: [23]/[24] tổng từ bảng kê; [25] mặc định = [24] (DRAFT)
		self.ct23 = sum(flt(d.taxable_value) for d in (self.purchase_register or []))
		self.ct24 = sum(flt(d.vat_amount) for d in (self.purchase_register or []))
		self.ct25 = flt(self.ct24)

		# II. Bán ra: nhóm theo thuế suất trên bảng kê
		ct26 = ct29 = ct30 = ct31 = ct32 = ct33 = ct32a = 0.0
		for d in self.sales_register or []:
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
			else:
				# "8", "10" và các dòng chưa phân loại: kê nhóm 10%
				# (8% giảm thuế kê chung [32]/[33] kèm phụ lục giảm thuế — DRAFT)
				ct32 += taxable
				ct33 += vat
		self.ct26 = ct26
		self.ct29 = ct29
		self.ct30 = ct30
		self.ct31 = ct31
		self.ct32 = ct32
		self.ct33 = ct33
		self.ct32a = ct32a
		self.ct27 = ct29 + ct30 + ct32 + ct32a
		self.ct28 = ct31 + ct33

		# Tổng hợp: BA ghi nhận [34]=[26]+[27]; [35]=[28]; [36]=[35]-[25]
		self.ct34 = flt(self.ct26) + flt(self.ct27)
		self.ct35 = flt(self.ct28)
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
