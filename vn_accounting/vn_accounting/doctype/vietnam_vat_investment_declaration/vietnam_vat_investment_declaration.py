# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Tờ khai thuế GTGT dự án đầu tư mẫu 02/GTGT (Thông tư 80/2021/TT-BTC).

Nguyên tắc (cùng khuôn Vietnam Tax Declaration):
- Tờ khai CHỈ là hồ sơ kê khai nhập liệu — KHÔNG sinh bút toán khi ghi sổ.
- Kê VAT đầu vào của DỰ ÁN ĐẦU TƯ đề nghị hoàn — TÁCH RIÊNG khỏi 01/GTGT
  hoạt động SXKD (dòng bảng kê 01/GTGT usage_purpose='Dự án đầu tư' kê ở đây).
- Chỉ tiêu [21]-[32] RÚT GỌN: [22]/[23] tổng từ bảng kê; [28a] lũy kế =
  [21] kỳ trước + [23]; [30] đề nghị hoàn nhập tay ≤ [28a]; [32] chuyển kỳ sau.
- Chống trùng kỳ theo company + loại kỳ + kỳ + năm (utils/tax_extra_common.py).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from vn_accounting.utils.tax_extra_common import (
	compute_vat_investment_totals,
	set_period_dates,
	validate_duplicate_period,
	validate_period_fields,
)


class VietnamVATInvestmentDeclaration(Document):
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
		"""Tổng hợp chỉ tiêu [22]/[23]/[28a]/[32] từ bảng kê + số nhập tay."""
		totals = compute_vat_investment_totals(
			[d.as_dict() for d in (self.lines or [])],
			flt(self.ct21_carried_forward),
			flt(self.ct30_refund_requested),
		)
		if flt(self.ct30_refund_requested) > flt(totals["ct28a_cumulative_vat"]):
			frappe.throw(
				_(
					"Chỉ tiêu [30] Thuế GTGT đề nghị hoàn ({0}) không được vượt quá [28a] lũy kế chưa hoàn ({1})."
				).format(
					frappe.format_value(self.ct30_refund_requested, {"fieldtype": "Currency"}),
					frappe.format_value(totals["ct28a_cumulative_vat"], {"fieldtype": "Currency"}),
				)
			)
		self.ct22_total_taxable = totals["ct22_total_taxable"]
		self.ct23_total_vat = totals["ct23_total_vat"]
		self.ct28a_cumulative_vat = totals["ct28a_cumulative_vat"]
		self.ct32_carry_forward = totals["ct32_carry_forward"]
