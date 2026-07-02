# Copyright (c) 2026, Trieu Nguyen and contributors
# License: MIT. See license.txt

"""Ghi tăng công cụ dụng cụ (GTCC — TK 242).

Chứng từ ghi tăng KHÔNG tự sinh bút toán (theo khảo sát MISA: giá trị CCDC đã
được treo vào TK 242 tại chứng từ mua hàng/chứng từ nghiệp vụ khác). Việc phân
bổ vào chi phí hàng kỳ do chứng từ "Vietnam Tool Allocation Entry" thực hiện
(Nợ TK chi phí / Có TK chờ phân bổ) và cộng dồn ngược về allocated_value ở đây.

Nguồn BA: 02_ERPNext_Data_Model.md mục 2.5; 04 mục 2.6; _raw/tscd-ccdc mục CCDC.
DRAFT — cần kế toán trưởng xác nhận.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

STATUS_IN_USE = "Đang sử dụng"
STATUS_FULLY_ALLOCATED = "Đã phân bổ hết"
STATUS_WRITTEN_OFF = "Đã ghi giảm"


class VietnamToolandSupplies(Document):
	def validate(self):
		self.total_value = flt(self.quantity) * flt(self.rate)
		if cint(self.allocation_periods) <= 0:
			frappe.throw(_("Số kỳ phân bổ phải lớn hơn 0."), title=_("Số kỳ phân bổ không hợp lệ"))
		if flt(self.total_value) <= 0:
			frappe.throw(_("Thành tiền (Số lượng × Đơn giá) phải lớn hơn 0."))

		self.allocated_value = flt(self.allocated_value)
		if self.allocated_value > flt(self.total_value) + 0.005:
			frappe.throw(_("Giá trị đã phân bổ không được vượt quá Thành tiền."))
		self.remaining_value = flt(self.total_value) - flt(self.allocated_value)

		if not self.status:
			self.status = STATUS_IN_USE

	def before_cancel(self):
		if flt(self.allocated_value) > 0.005:
			frappe.throw(
				_(
					"CCDC {0} đã được phân bổ {1}. Hãy hủy các chứng từ Phân bổ CCDC"
					" (Vietnam Tool Allocation Entry) liên quan trước khi hủy ghi tăng."
				).format(self.name, frappe.format_value(self.allocated_value, {"fieldtype": "Currency"})),
				title=_("Không thể hủy ghi tăng"),
			)

	def apply_allocation(self, delta):
		"""Cộng/trừ giá trị đã phân bổ — gọi từ Vietnam Tool Allocation Entry.

		delta > 0 khi ghi sổ phân bổ, delta < 0 khi hủy phân bổ.
		Dùng db_set vì chứng từ đã submit (các field allow_on_submit).
		"""
		allocated = flt(self.allocated_value) + flt(delta)
		total = flt(self.total_value)
		if allocated > total + 0.005:
			frappe.throw(
				_("Phân bổ vượt quá giá trị còn lại của CCDC {0}.").format(self.name),
				title=_("Phân bổ vượt giá trị"),
			)
		allocated = max(allocated, 0.0)
		remaining = flt(total - allocated)

		if self.status == STATUS_WRITTEN_OFF:
			status = self.status
		else:
			status = STATUS_FULLY_ALLOCATED if remaining <= 0.005 else STATUS_IN_USE

		self.db_set(
			{
				"allocated_value": allocated,
				"remaining_value": remaining,
				"status": status,
			}
		)
