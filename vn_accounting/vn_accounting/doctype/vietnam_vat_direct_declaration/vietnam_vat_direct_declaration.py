# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Tờ khai thuế GTGT mẫu 03/GTGT — phương pháp TRỰC TIẾP trên doanh thu
(Thông tư 80/2021/TT-BTC; tỷ lệ % theo Điều 13 Thông tư 219/2013/TT-BTC).

Nguyên tắc (cùng khuôn Vietnam Tax Declaration):
- Tờ khai CHỈ là hồ sơ kê khai nhập liệu — KHÔNG sinh bút toán khi ghi sổ.
- Mỗi dòng: nhóm ngành nghề → tỷ lệ % cố định (1%/5%/3%/2%);
  thuế GTGT phải nộp = doanh thu × tỷ lệ %.
- Header tổng doanh thu + tổng thuế.
- Chống trùng kỳ theo company + loại kỳ + kỳ + năm (utils/tax_extra_common.py).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from vn_accounting.utils.tax_extra_common import (
	DIRECT_VAT_GROUPS,
	compute_vat_direct_line,
	compute_vat_direct_totals,
	set_period_dates,
	validate_duplicate_period,
	validate_period_fields,
)


class VietnamVATDirectDeclaration(Document):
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
		"""Gán tỷ lệ % theo nhóm ngành nghề, tính thuế từng dòng rồi tổng hợp header."""
		for d in self.lines or []:
			group = (d.business_group or "").strip()
			if group and group not in DIRECT_VAT_GROUPS:
				frappe.throw(
					_("Nhóm ngành nghề không hợp lệ: {0}").format(group)
				)
			res = compute_vat_direct_line({"business_group": group, "revenue": d.revenue})
			d.tax_rate = res["tax_rate"]
			d.tax_amount = res["tax_amount"]

		totals = compute_vat_direct_totals([d.as_dict() for d in (self.lines or [])])
		self.total_revenue = totals["total_revenue"]
		self.total_direct_vat = totals["total_direct_vat"]
