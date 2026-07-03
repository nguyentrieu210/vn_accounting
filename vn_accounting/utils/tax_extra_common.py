# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Helper dùng chung cho nhóm tờ khai thuế MỞ RỘNG (đợt D):

- 01/TTĐB  — Vietnam Excise Tax Declaration (thuế tiêu thụ đặc biệt)
- 01/TAIN  — Vietnam Resource Tax Declaration (thuế tài nguyên)
- 02/GTGT  — Vietnam VAT Investment Declaration (GTGT dự án đầu tư)
- 03/GTGT  — Vietnam VAT Direct Declaration (GTGT trực tiếp trên doanh thu)

Gồm 2 phần:
1. Kỳ tính thuế + chống trùng kỳ — cần frappe (chạy trong bench), cùng quy tắc
   với Vietnam Tax Declaration (doctype/vietnam_tax_declaration): trùng khi cùng
   company + loại kỳ + kỳ + năm + (Lần đầu / Bổ sung lần thứ), bỏ tờ khai đã hủy.
2. Công thức tự tính từng mẫu — python THUẦN (không đụng frappe) để unit test
   không cần site, cùng pattern tax_formulas.py của 01/GTGT.
"""

try:
	import frappe
	from frappe import _
	from frappe.utils import cint, flt, get_last_day
except ImportError:  # cho phép unit test python thuần, không cần bench/site
	frappe = None

	def _(msg):
		return msg

	def cint(v):
		try:
			return int(float(v or 0))
		except Exception:
			return 0

	def flt(v):
		try:
			return float(v or 0)
		except Exception:
			return 0.0

	get_last_day = None

import datetime


# ---------------------------------------------------------------------------
# Kỳ tính thuế + chống trùng kỳ (cần frappe)
# ---------------------------------------------------------------------------

def validate_period_fields(doc):
	"""Kiểm tra năm/kỳ hợp lệ — cùng biên với Vietnam Tax Declaration."""
	year = cint(doc.fiscal_year_number)
	period = cint(doc.period_number)
	if year < 2000 or year > 2100:
		frappe.throw(_("Năm kỳ tính thuế không hợp lệ: {0}").format(doc.fiscal_year_number))
	if doc.period_type == "Quý":
		if period < 1 or period > 4:
			frappe.throw(_("Kỳ tính thuế theo Quý phải từ 1 đến 4."))
	else:
		if period < 1 or period > 12:
			frappe.throw(_("Kỳ tính thuế theo Tháng phải từ 1 đến 12."))


def set_period_dates(doc):
	"""Tự tính Từ ngày / Đến ngày từ loại kỳ + năm + số kỳ."""
	year = cint(doc.fiscal_year_number)
	period = cint(doc.period_number)
	if doc.period_type == "Quý":
		start_month = (period - 1) * 3 + 1
		end_month = period * 3
	else:
		start_month = end_month = period
	doc.from_date = datetime.date(year, start_month, 1)
	doc.to_date = get_last_day(datetime.date(year, end_month, 1))


def validate_duplicate_period(doc):
	"""Chống lập trùng tờ khai cùng company + loại kỳ + kỳ + năm.

	Tờ khai bổ sung ([03] Bổ sung lần thứ N) của cùng kỳ vẫn hợp lệ — chỉ chặn
	khi trùng cả (Lần đầu / Bổ sung lần thứ). Bỏ qua tờ khai đã hủy (docstatus=2).
	Cùng quy tắc _validate_duplicate_period của Vietnam Tax Declaration.
	"""
	if not doc.company:
		return
	others = frappe.get_all(
		doc.doctype,
		filters={
			"company": doc.company,
			"period_type": doc.period_type,
			"period_number": cint(doc.period_number),
			"fiscal_year_number": cint(doc.fiscal_year_number),
			"docstatus": ["<", 2],
			"name": ["!=", doc.name or ""],
		},
		fields=["name", "is_first_time", "amendment_no"],
	)
	duplicates = [
		o.name
		for o in others
		if cint(o.is_first_time) == cint(doc.get("is_first_time"))
		and cint(o.amendment_no) == cint(doc.get("amendment_no"))
	]
	if duplicates:
		frappe.throw(
			_(
				"Đã tồn tại tờ khai {0} cho cùng kỳ tính thuế ({1} {2} năm {3}) của công ty {4}."
				" Nếu khai bổ sung, bỏ chọn [02] Lần đầu và ghi [03] Bổ sung lần thứ."
			).format(
				frappe.bold(", ".join(duplicates)),
				doc.period_type,
				cint(doc.period_number),
				cint(doc.fiscal_year_number),
				doc.company,
			),
			title=_("Trùng kỳ khai thuế"),
		)


# ---------------------------------------------------------------------------
# Công thức tự tính — python thuần (mỗi hàm nhận list dict + số nhập tay)
# ---------------------------------------------------------------------------

def compute_excise_line(line):
	"""Một dòng 01/TTĐB. Trả về dict các giá trị tự tính.

	- revenue_excl_vat (doanh thu chưa có thuế GTGT): nếu có sản lượng × đơn giá
	  thì tự tính, ngược lại giữ số nhập tay.
	- Giá tính thuế TTĐB = doanh thu chưa VAT / (1 + thuế suất TTĐB) — vì giá bán
	  chưa VAT đã BAO GỒM thuế TTĐB (Luật Thuế TTĐB, giá tính thuế là giá chưa TTĐB).
	- Tiền thuế TTĐB = giá tính thuế × thuế suất.
	"""
	qty = flt(line.get("quantity"))
	price = flt(line.get("unit_price_excl_vat"))
	revenue = qty * price if (qty and price) else flt(line.get("revenue_excl_vat"))
	rate = flt(line.get("excise_rate"))
	taxable = revenue / (1.0 + rate / 100.0) if rate > -100.0 else 0.0
	amount = taxable * rate / 100.0
	return {"revenue_excl_vat": revenue, "taxable_value": taxable, "excise_amount": amount}


def compute_excise_totals(lines, deductible):
	"""Tổng hợp header 01/TTĐB từ các dòng đã tính + TTĐB được khấu trừ (nhập tay)."""
	total_revenue = sum(flt(d.get("revenue_excl_vat")) for d in lines)
	total_taxable = sum(flt(d.get("taxable_value")) for d in lines)
	total_tax = sum(flt(d.get("excise_amount")) for d in lines)
	return {
		"total_revenue_excl_vat": total_revenue,
		"total_taxable_value": total_taxable,
		"total_excise_tax": total_tax,
		"excise_payable": total_tax - flt(deductible),
	}


def compute_resource_line(line):
	"""Một dòng 01/TAIN: thuế phát sinh = sản lượng × giá tính thuế đơn vị × thuế suất."""
	amount = (
		flt(line.get("quantity"))
		* flt(line.get("unit_price"))
		* flt(line.get("tax_rate"))
		/ 100.0
	)
	return {"tax_amount": amount}


def compute_resource_totals(lines, exemption):
	"""Tổng hợp header 01/TAIN: tổng thuế phát sinh − miễn giảm (nhập tay) = phải nộp."""
	total = sum(flt(d.get("tax_amount")) for d in lines)
	return {"total_resource_tax": total, "resource_tax_payable": total - flt(exemption)}


def compute_vat_investment_totals(lines, carried_forward, refund_requested):
	"""Tổng hợp 02/GTGT (dự án đầu tư) — chỉ tiêu [21]-[30] rút gọn.

	- [22]/[23]: tổng giá trị chưa thuế / VAT đầu vào từ bảng kê hóa đơn.
	- [28a] lũy kế VAT đầu vào chưa hoàn = [21] kỳ trước chuyển sang + [23].
	- [30] VAT đề nghị hoàn (nhập tay, không vượt lũy kế).
	- [32] VAT chuyển kỳ sau = lũy kế − đề nghị hoàn.
	"""
	total_taxable = sum(flt(d.get("taxable_value")) for d in lines)
	total_vat = sum(flt(d.get("vat_amount")) for d in lines)
	cumulative = flt(carried_forward) + total_vat
	return {
		"ct22_total_taxable": total_taxable,
		"ct23_total_vat": total_vat,
		"ct28a_cumulative_vat": cumulative,
		"ct32_carry_forward": cumulative - flt(refund_requested),
	}


#: Nhóm ngành nghề tính GTGT TRỰC TIẾP trên doanh thu (mẫu 03/GTGT TT80/2021) →
#: tỷ lệ % thuế GTGT trên doanh thu theo Điều 13 Thông tư 219/2013/TT-BTC.
DIRECT_VAT_GROUPS = {
	"Phân phối, cung cấp hàng hóa (1%)": 1.0,
	"Dịch vụ, xây dựng không bao thầu nguyên vật liệu (5%)": 5.0,
	"Sản xuất, vận tải, dịch vụ có gắn với hàng hóa, xây dựng có bao thầu nguyên vật liệu (3%)": 3.0,
	"Hoạt động kinh doanh khác (2%)": 2.0,
}


def compute_vat_direct_line(line):
	"""Một dòng 03/GTGT: thuế = doanh thu × tỷ lệ % theo nhóm ngành nghề."""
	rate = DIRECT_VAT_GROUPS.get((line.get("business_group") or "").strip(), 0.0)
	revenue = flt(line.get("revenue"))
	return {"tax_rate": rate, "tax_amount": revenue * rate / 100.0}


def compute_vat_direct_totals(lines):
	"""Tổng hợp header 03/GTGT: tổng doanh thu + tổng thuế GTGT phải nộp."""
	return {
		"total_revenue": sum(flt(d.get("revenue")) for d in lines),
		"total_direct_vat": sum(flt(d.get("tax_amount")) for d in lines),
	}
