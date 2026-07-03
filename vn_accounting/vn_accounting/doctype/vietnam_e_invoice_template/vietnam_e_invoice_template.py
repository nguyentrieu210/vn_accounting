# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Khởi tạo mẫu số / ký hiệu hóa đơn điện tử (Vietnam E-Invoice Template).

Mỗi bản ghi là 1 dải hóa đơn (công ty + ký hiệu mẫu số + ký hiệu hóa đơn) theo
NĐ 123/2020/NĐ-CP, NĐ 70/2025/NĐ-CP và TT 78/2021/TT-BTC:
- form_no (1-6) suy tự động từ Loại hóa đơn nếu bỏ trống;
- serial chuẩn hóa UPPERCASE, không khoảng trắng;
- (company, form_no, serial) là duy nhất — chặn khai trùng dải;
- current_number = số đã cấp gần nhất, mặc định from_number - 1 khi chưa cấp;
  việc TĂNG số khi phát hành nằm ở api/einvoice.set_einvoice_status (khóa dòng
  FOR UPDATE để không cấp trùng số).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

#: Loại hóa đơn -> ký hiệu mẫu số (1 chữ số) theo TT 78/2021/TT-BTC
FORM_NO_BY_TYPE = {
	"Hóa đơn GTGT": "1",
	"Hóa đơn bán hàng": "2",
	"Hóa đơn bán tài sản công": "3",
	"Hóa đơn bán hàng dự trữ quốc gia": "4",
	"Tem, vé, thẻ điện tử": "5",
	"Phiếu xuất kho kiêm vận chuyển nội bộ": "6",
}

#: Số hóa đơn tối đa 8 chữ số (TT 78/2021/TT-BTC)
MAX_INVOICE_NUMBER = 99999999


class VietnamEInvoiceTemplate(Document):
	def validate(self):
		self._normalize()
		self._validate_numbers()
		self._validate_unique()

	def _normalize(self):
		self.serial = (self.serial or "").strip().upper()
		if not self.serial:
			frappe.throw(_("Chưa nhập Ký hiệu hóa đơn."))
		# Suy ký hiệu mẫu số từ loại hóa đơn nếu người dùng bỏ trống
		if not self.form_no:
			self.form_no = FORM_NO_BY_TYPE.get(self.invoice_type, "1")

	def _validate_numbers(self):
		from_number = cint(self.from_number)
		if from_number < 1:
			frappe.throw(_("Số bắt đầu phải lớn hơn hoặc bằng 1."))
		if from_number > MAX_INVOICE_NUMBER:
			frappe.throw(_("Số bắt đầu tối đa 8 chữ số (99.999.999)."))
		self.from_number = from_number
		# Chưa cấp số nào -> số hiện tại = số bắt đầu - 1
		if not cint(self.current_number):
			self.current_number = from_number - 1
		if cint(self.current_number) < from_number - 1:
			self.current_number = from_number - 1

	def _validate_unique(self):
		dup = frappe.db.exists(
			"Vietnam E-Invoice Template",
			{
				"company": self.company,
				"form_no": self.form_no,
				"serial": self.serial,
				"name": ("!=", self.name),
			},
		)
		if dup:
			frappe.throw(
				_("Đã khai báo mẫu số {0} — ký hiệu {1} cho công ty {2} (bản ghi {3}).").format(
					self.form_no, self.serial, self.company, dup
				)
			)
