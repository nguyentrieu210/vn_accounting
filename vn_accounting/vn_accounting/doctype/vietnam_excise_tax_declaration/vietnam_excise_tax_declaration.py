# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Tờ khai thuế tiêu thụ đặc biệt mẫu 01/TTĐB (Thông tư 80/2021/TT-BTC).

Nguyên tắc (cùng khuôn Vietnam Tax Declaration):
- Tờ khai CHỈ là hồ sơ kê khai nhập liệu — KHÔNG sinh bút toán khi ghi sổ.
- Mỗi dòng: giá tính thuế TTĐB = doanh thu chưa VAT / (1 + thuế suất TTĐB);
  tiền thuế = giá tính thuế × thuế suất (Luật Thuế TTĐB — giá tính thuế là
  giá CHƯA có thuế TTĐB, giá bán chưa VAT đã bao gồm TTĐB).
- Header tổng hợp từ dòng; TTĐB được khấu trừ nhập tay → thuế phải nộp.
- Chống trùng kỳ theo company + loại kỳ + kỳ + năm (utils/tax_extra_common.py).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from vn_accounting.utils.tax_extra_common import (
	compute_excise_line,
	compute_excise_totals,
	set_period_dates,
	validate_duplicate_period,
	validate_period_fields,
)


class VietnamExciseTaxDeclaration(Document):
	def validate(self):
		validate_period_fields(self)
		validate_duplicate_period(self)
		set_period_dates(self)
		self._compute()
		self.status = "Đã nộp" if self.docstatus == 1 else "Nháp"

	def on_submit(self):
		# Tờ khai chỉ là hồ sơ kê khai — tuyệt đối KHÔNG sinh bút toán ở đây.
		self.db_set("status", "Đã nộp")

	def on_cancel(self):
		self.db_set("status", "Nháp")

	def _compute(self):
		"""Tính từng dòng rồi tổng hợp header (logic thuần trong tax_extra_common)."""
		for d in self.lines or []:
			res = compute_excise_line(
				{
					"quantity": d.quantity,
					"unit_price_excl_vat": d.unit_price_excl_vat,
					"revenue_excl_vat": d.revenue_excl_vat,
					"excise_rate": d.excise_rate,
				}
			)
			d.revenue_excl_vat = res["revenue_excl_vat"]
			d.taxable_value = res["taxable_value"]
			d.excise_amount = res["excise_amount"]

		totals = compute_excise_totals(
			[d.as_dict() for d in (self.lines or [])], flt(self.excise_deductible)
		)
		if flt(self.excise_deductible) > flt(totals["total_excise_tax"]):
			frappe.throw(
				_(
					"Thuế TTĐB được khấu trừ ({0}) không được vượt quá thuế TTĐB phát sinh trong kỳ ({1})."
				).format(
					frappe.format_value(self.excise_deductible, {"fieldtype": "Currency"}),
					frappe.format_value(totals["total_excise_tax"], {"fieldtype": "Currency"}),
				)
			)
		self.total_revenue_excl_vat = totals["total_revenue_excl_vat"]
		self.total_taxable_value = totals["total_taxable_value"]
		self.total_excise_tax = totals["total_excise_tax"]
		self.excise_payable = totals["excise_payable"]
