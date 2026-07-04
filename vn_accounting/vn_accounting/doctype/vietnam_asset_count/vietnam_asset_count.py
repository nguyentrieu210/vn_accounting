# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Biên bản kiểm kê tài sản cố định (Vietnam Asset Count).

Đối chiếu hiện vật với Sổ tài sản (Asset docstatus=1) tại ngày kiểm kê: từng dòng
tài sản đánh dấu physical_found (có mặt) / bỏ tích (thiếu) kèm ghi chú. Ghi sổ
(submit) chỉ CHỐT BIÊN BẢN — KHÔNG sinh bút toán; chênh lệch thừa/thiếu xử lý
bằng nghiệp vụ Ghi tăng / Ghi giảm tài sản riêng (đúng trình tự kế toán TSCĐ).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class VietnamAssetCount(Document):
	def validate(self):
		self._validate_lines()
		self._compute_totals()

	def _validate_lines(self):
		if not self.lines:
			frappe.throw(_("Biên bản kiểm kê phải có ít nhất một dòng tài sản."))
		seen = set()
		for d in self.lines:
			if not d.asset:
				frappe.throw(_("Dòng {0}: chưa chọn tài sản.").format(d.idx))
			if d.asset in seen:
				frappe.throw(_("Tài sản {0} bị lặp trong biên bản (dòng {1}).").format(d.asset, d.idx))
			seen.add(d.asset)

			info = frappe.db.get_value(
				"Asset", d.asset, ["company", "asset_name", "status", "docstatus"], as_dict=True
			)
			if not info:
				frappe.throw(_("Không tìm thấy tài sản {0} (dòng {1}).").format(d.asset, d.idx))
			if info.company != self.company:
				frappe.throw(
					_("Tài sản {0} không thuộc công ty {1} (dòng {2}).").format(
						d.asset, self.company, d.idx
					)
				)
			if cint(info.docstatus) != 1:
				frappe.throw(
					_("Tài sản {0} chưa ghi sổ (docstatus={1}) — chỉ kiểm kê tài sản đã ghi sổ.").format(
						d.asset, info.docstatus
					)
				)
			# Chốt tên + trạng thái THEO SỔ tại thời điểm lập biên bản
			if not d.asset_name:
				d.asset_name = info.asset_name
			if not d.book_status:
				d.book_status = info.status

	def _compute_totals(self):
		total = len(self.lines or [])
		found = sum(1 for d in (self.lines or []) if cint(d.physical_found))
		self.total_assets = total
		self.found_count = found
		self.missing_count = total - found
