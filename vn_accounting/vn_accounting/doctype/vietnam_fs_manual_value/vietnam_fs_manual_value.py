# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Giá trị nhập tay cho chỉ tiêu BCTC (formula_type = 'Nhập tay').

Mỗi bản ghi lưu 1 giá trị (amount) cho 1 chỉ tiêu 'Nhập tay' của 1 loại báo cáo
(B01-DN/B02-DN/B03-DN) tại 1 kỳ (fiscal_year = năm của ngày cuối kỳ báo cáo) của
1 công ty. fs_engine.evaluate_lines đọc bản ghi khớp
(company, statement_type, fiscal_year, line_code) và trả về amount; nếu không có
bản ghi thì trả 0.0 (giữ nguyên hành vi cũ).

Khóa tự sinh (autoname) = {company}-{statement_type}-{fiscal_year}-{line_code}
đảm bảo mỗi tổ hợp chỉ có 1 giá trị; nhập lại cùng khóa sẽ báo trùng tên
(kế toán sửa bản ghi cũ thay vì tạo trùng). DRAFT — cần kế toán trưởng xác nhận.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class VietnamFSManualValue(Document):
	def validate(self):
		# Chuẩn hóa các thành phần khóa để khớp ổn định với fs_engine.
		if self.line_code:
			self.line_code = self.line_code.strip()
		if self.fiscal_year:
			self.fiscal_year = str(self.fiscal_year).strip()
		if not self.line_code:
			frappe.throw(_("Mã số chỉ tiêu (line_code) không được để trống."))
		if not self.fiscal_year:
			frappe.throw(_("Kỳ (fiscal_year) không được để trống."))
