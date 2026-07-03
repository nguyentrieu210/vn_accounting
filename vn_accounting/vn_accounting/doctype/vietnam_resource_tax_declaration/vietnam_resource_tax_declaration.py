# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Tờ khai thuế tài nguyên mẫu 01/TAIN (Thông tư 80/2021/TT-BTC).

Nguyên tắc (cùng khuôn Vietnam Tax Declaration):
- Tờ khai CHỈ là hồ sơ kê khai nhập liệu — KHÔNG sinh bút toán khi ghi sổ.
- Mỗi dòng: thuế phát sinh = sản lượng tính thuế × giá tính thuế đơn vị × thuế suất.
- Header tổng phát sinh; miễn giảm nhập tay → thuế phải nộp.
- Chống trùng kỳ theo company + loại kỳ + kỳ + năm (utils/tax_extra_common.py).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from vn_accounting.utils.tax_extra_common import (
	compute_resource_line,
	compute_resource_totals,
	set_period_dates,
	validate_duplicate_period,
	validate_period_fields,
)


class VietnamResourceTaxDeclaration(Document):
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
		"""Tính thuế phát sinh từng dòng rồi tổng hợp header."""
		for d in self.lines or []:
			d.tax_amount = compute_resource_line(
				{"quantity": d.quantity, "unit_price": d.unit_price, "tax_rate": d.tax_rate}
			)["tax_amount"]

		totals = compute_resource_totals(
			[d.as_dict() for d in (self.lines or [])], flt(self.resource_tax_exemption)
		)
		if flt(self.resource_tax_exemption) > flt(totals["total_resource_tax"]):
			frappe.throw(
				_(
					"Thuế tài nguyên được miễn, giảm ({0}) không được vượt quá thuế phát sinh trong kỳ ({1})."
				).format(
					frappe.format_value(self.resource_tax_exemption, {"fieldtype": "Currency"}),
					frappe.format_value(totals["total_resource_tax"], {"fieldtype": "Currency"}),
				)
			)
		self.total_resource_tax = totals["total_resource_tax"]
		self.resource_tax_payable = totals["resource_tax_payable"]
