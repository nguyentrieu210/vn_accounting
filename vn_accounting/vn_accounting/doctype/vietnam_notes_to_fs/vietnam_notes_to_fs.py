# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Bản thuyết minh báo cáo tài chính (Mẫu B09-DN).

Lưu nội dung thuyết minh BCTC theo công ty + năm tài chính. Chủ yếu NHẬP TAY
theo mẫu TT200/2014 hoặc TT99/2025; mỗi mục là một dòng trong bảng notes.
Không sinh bút toán — chỉ là chứng từ trình bày, render qua Print Format
"Ban Thuyet Minh BCTC B09".
"""

import frappe
from frappe import _
from frappe.model.document import Document


class VietnamNotesToFS(Document):
	def validate(self):
		self._set_title()

	def before_submit(self):
		self.status = "Da ghi nhan"

	def on_cancel(self):
		self.status = "Da huy"

	def _set_title(self):
		"""Tự sinh tiêu đề: Bản thuyết minh BCTC năm <năm> — <công ty>."""
		company_name = frappe.db.get_value("Company", self.company, "company_name") or self.company
		year = (self.fiscal_year or "").strip()
		self.title = _("Bản thuyết minh BCTC năm {0} — {1}").format(year, company_name)
