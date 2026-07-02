# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Khóa sổ kỳ kế toán kiểu rolling-date (tương đương "Ngày khóa sổ" của MISA AMIS).

Mỗi Company đúng 1 bản ghi (autoname theo company). Ngày khóa sổ chỉ thay đổi qua
set_closing()/unlock() — gọi từ nút trên form hoặc từ job khóa sổ tự động hàng ngày
(vn_accounting.tasks.daily -> process_auto_closing). Mọi lần khóa/bỏ khóa đều ghi
1 bản ghi Vietnam Books Closing Log phục vụ audit trail.

Cơ chế chặn chứng từ nằm ở vn_accounting.utils.closing.validate_books_closing
(hook doc_events trong hooks.py) — hook đó đọc Company.vn_closing_date, nên file này
luôn đồng bộ giá trị sang Company mỗi khi khóa/bỏ khóa.

Nguồn BA: 02_ERPNext_Data_Model.md mục 2.8; 08_Implementation_Roadmap.md rủi ro #1;
09_Open_Questions.md Nhóm 3 mục 2.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, formatdate, getdate, now_datetime, nowdate

AUTO_CLOSE_REASON = "Khóa sổ tự động theo lịch"

ACTION_CLOSE = "Khóa sổ"
ACTION_UNLOCK = "Bỏ khóa sổ"
ACTION_AUTO_CLOSE = "Khóa sổ tự động"


class VietnamBooksClosingSetting(Document):
	def validate(self):
		if cint(self.auto_close_offset_days) < 0:
			frappe.throw(_("Số ngày trễ (N) của khóa sổ tự động không được âm."))

	@frappe.whitelist()
	def set_closing(self, closing_date, reason=None, action=ACTION_CLOSE):
		"""Khóa sổ đến hết ngày `closing_date`.

		Cập nhật closing_date trên bản ghi này, đồng bộ sang Company.vn_closing_date
		và ghi 1 bản ghi Vietnam Books Closing Log.
		"""
		self.check_permission("write")

		if not closing_date:
			frappe.throw(_("Vui lòng chọn ngày khóa sổ."))
		if action not in (ACTION_CLOSE, ACTION_AUTO_CLOSE):
			action = ACTION_CLOSE

		closing_date = getdate(closing_date)
		self._apply_closing_date(closing_date)
		self._write_log(action=action, closing_date=closing_date, reason=reason)

		frappe.msgprint(
			_("Đã khóa sổ kế toán của {0} đến hết ngày {1}.").format(
				self.company, formatdate(closing_date)
			),
			alert=True,
			indicator="green",
		)
		return {"closing_date": str(closing_date)}

	@frappe.whitelist()
	def unlock(self, reason=None):
		"""Bỏ khóa sổ kỳ kế toán: xóa closing_date, đồng bộ Company, ghi Log."""
		self.check_permission("write")

		if not self.closing_date:
			frappe.throw(_("Công ty {0} hiện chưa khóa sổ — không có gì để bỏ khóa.").format(self.company))
		if not (reason or "").strip():
			frappe.throw(_("Vui lòng nhập lý do bỏ khóa sổ (bắt buộc để phục vụ audit)."))

		old_closing_date = getdate(self.closing_date)
		self._apply_closing_date(None)
		self._write_log(action=ACTION_UNLOCK, closing_date=old_closing_date, reason=reason)

		frappe.msgprint(
			_("Đã bỏ khóa sổ kế toán của {0} (trước đó khóa đến hết ngày {1}).").format(
				self.company, formatdate(old_closing_date)
			),
			alert=True,
			indicator="orange",
		)
		return {"closing_date": None}

	def _apply_closing_date(self, closing_date):
		"""Ghi closing_date vào bản ghi này và đồng bộ sang Company.vn_closing_date."""
		self.db_set("closing_date", closing_date)

		# Custom field có thể chưa tồn tại nếu site chưa chạy migrate xong — bỏ qua an toàn
		if frappe.get_meta("Company").has_field("vn_closing_date"):
			frappe.db.set_value("Company", self.company, "vn_closing_date", closing_date)
			# validate_books_closing đọc qua frappe.get_cached_value — phải xóa cache document
			frappe.clear_document_cache("Company", self.company)

	def _write_log(self, action, closing_date, reason=None):
		frappe.get_doc(
			{
				"doctype": "Vietnam Books Closing Log",
				"company": self.company,
				"action": action,
				"closing_date": closing_date,
				"reason": reason,
				"executed_by": frappe.session.user,
				"executed_at": now_datetime(),
			}
		).insert(ignore_permissions=True)


def process_auto_closing():
	"""Khóa sổ tự động hàng ngày — được gọi từ vn_accounting.tasks.daily.

	Duyệt mọi Vietnam Books Closing Setting có auto_close_enabled:
	ngày mục tiêu = hôm nay - auto_close_offset_days; nếu ngày mục tiêu lớn hơn
	closing_date hiện tại (hoặc chưa khóa sổ) thì khóa đến ngày mục tiêu.
	Chỉ dời tiến — không bao giờ tự lùi ngày khóa sổ.
	"""
	settings = frappe.get_all(
		"Vietnam Books Closing Setting",
		filters={"auto_close_enabled": 1},
		fields=["name", "company", "closing_date", "auto_close_offset_days"],
	)

	for row in settings:
		offset_days = max(cint(row.auto_close_offset_days), 0)
		target_date = add_days(getdate(nowdate()), -offset_days)

		if row.closing_date and getdate(row.closing_date) >= target_date:
			continue

		try:
			doc = frappe.get_doc("Vietnam Books Closing Setting", row.name)
			doc.set_closing(target_date, reason=AUTO_CLOSE_REASON, action=ACTION_AUTO_CLOSE)
			frappe.db.commit()
		except Exception:
			frappe.db.rollback()
			frappe.log_error(
				title="Vietnam Books Closing: khóa sổ tự động lỗi ({0})".format(row.company),
				message=frappe.get_traceback(),
			)
