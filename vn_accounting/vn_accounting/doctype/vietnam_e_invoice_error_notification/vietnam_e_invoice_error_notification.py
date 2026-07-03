# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Thông báo hóa đơn điện tử có sai sót — Mẫu 04/SS-HĐĐT.

Validate nghiệp vụ:
- Phải có ít nhất 1 dòng hóa đơn sai sót; không kê trùng 1 hóa đơn 2 lần;
- Hóa đơn phải tồn tại và thuộc đúng công ty của thông báo;
- Tự kéo mẫu số/ký hiệu/số HĐ/ngày/mã CQT từ hóa đơn nếu dòng bỏ trống
  (đề phòng client REST không chạy fetch_from như desk).

Lưu ý tích hợp: hình thức "Hủy" ở đây là NỘI DUNG thông báo với CQT — việc đổi
trạng thái HĐĐT của hóa đơn ("Đã phát hành" → "Đã hủy") vẫn đi qua
api/einvoice.set_einvoice_status(action="huy") để giữ 1 vòng đời duy nhất.
"""

import frappe
from frappe import _
from frappe.model.document import Document

# Field trên Sales Invoice -> field dòng thông báo (tự kéo khi dòng bỏ trống)
_FETCH_MAP = {
	"vn_einvoice_form_no": "form_no",
	"vn_einvoice_serial": "serial",
	"vn_einvoice_number": "invoice_number",
	"vn_einvoice_date": "invoice_date",
	"vn_einvoice_lookup_code": "cqt_code",
}


class VietnamEInvoiceErrorNotification(Document):
	def validate(self):
		self._validate_lines()

	def _validate_lines(self):
		if not self.invoices:
			frappe.throw(_("Thông báo 04/SS-HĐĐT phải có ít nhất 1 hóa đơn sai sót."))

		seen = set()
		for row in self.invoices:
			if not row.invoice:
				frappe.throw(_("Dòng {0}: chưa chọn hóa đơn.").format(row.idx))
			if row.invoice in seen:
				frappe.throw(
					_("Dòng {0}: hóa đơn {1} bị kê trùng trong thông báo.").format(row.idx, row.invoice)
				)
			seen.add(row.invoice)

			inv = frappe.db.get_value(
				"Sales Invoice",
				row.invoice,
				["company", *list(_FETCH_MAP)],
				as_dict=True,
			)
			if not inv:
				frappe.throw(_("Dòng {0}: không tìm thấy hóa đơn {1}.").format(row.idx, row.invoice))
			if inv.company != self.company:
				frappe.throw(
					_("Dòng {0}: hóa đơn {1} thuộc công ty {2}, không thuộc {3}.").format(
						row.idx, row.invoice, inv.company, self.company
					)
				)
			# Kéo thông tin HĐĐT từ hóa đơn nếu dòng bỏ trống
			for src, dst in _FETCH_MAP.items():
				if not row.get(dst) and inv.get(src):
					row.set(dst, inv.get(src))
			if not (row.ly_do or "").strip():
				frappe.throw(_("Dòng {0}: chưa nhập lý do sai sót.").format(row.idx))
