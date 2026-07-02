# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Nhật ký khóa sổ / bỏ khóa sổ kỳ kế toán — audit trail, chỉ ghi thêm (append-only).

Bản ghi được sinh tự động từ Vietnam Books Closing Setting (set_closing/unlock/
process_auto_closing). Quyền write/delete chỉ dành cho System Manager (xử lý sự cố);
các role nghiệp vụ chỉ đọc/tạo.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class VietnamBooksClosingLog(Document):
	def before_insert(self):
		if not self.executed_by:
			self.executed_by = frappe.session.user
		if not self.executed_at:
			self.executed_at = now_datetime()
