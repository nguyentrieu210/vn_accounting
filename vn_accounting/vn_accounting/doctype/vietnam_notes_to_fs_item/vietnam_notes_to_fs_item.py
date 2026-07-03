# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Dòng nội dung Bản thuyết minh BCTC (child của Vietnam Notes To FS).

Không có logic riêng — chỉ lưu số thuyết minh, tiêu đề và nội dung nhập tay
theo mẫu B09-DN. Render qua Print Format "Ban Thuyet Minh BCTC B09".
"""

from frappe.model.document import Document


class VietnamNotesToFSItem(Document):
	pass
