# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Hóa đơn điện tử — chuyển trạng thái HĐĐT CÓ KIỂM SOÁT.

Trạng thái HĐĐT (vn_einvoice_status) trên Sales Invoice là Select allow_on_submit
nên mặc định ai cũng đặt bất kỳ giá trị nào (kể cả nhảy cóc 'Chưa phát hành' →
'Đã hủy') qua desk. Endpoint này ép chỉ cho phép các chuyển trạng thái HỢP LỆ theo
vòng đời hóa đơn, ghi log timeline, để dùng từ SPA thay cho việc set thẳng field.

Vòng đời hợp lệ:
  Chưa phát hành ──phat_hanh──▶ Đã phát hành
  Đã phát hành   ──dieu_chinh─▶ Đã điều chỉnh
  Đã phát hành   ──thay_the───▶ Đã thay thế
  Đã phát hành   ──huy────────▶ Đã hủy

Lưu ý: đây là trạng thái theo dõi NỘI BỘ, không thay cho phát hành pháp lý (ký số,
cấp mã CQT) — việc đó cần nền tảng HĐĐT được cấp phép.
"""

import frappe
from frappe import _

from vn_accounting.api.guards import require_accounting_read

# action -> (các trạng thái nguồn hợp lệ, trạng thái đích)
_TRANSITIONS = {
	"phat_hanh": (("Chưa phát hành", ""), "Đã phát hành"),
	"dieu_chinh": (("Đã phát hành",), "Đã điều chỉnh"),
	"thay_the": (("Đã phát hành",), "Đã thay thế"),
	"huy": (("Đã phát hành",), "Đã hủy"),
}

_ACTION_LABEL = {
	"phat_hanh": "phát hành",
	"dieu_chinh": "điều chỉnh",
	"thay_the": "thay thế",
	"huy": "hủy",
}


@frappe.whitelist()
def set_einvoice_status(invoice, action, doctype="Sales Invoice"):
	"""Chuyển trạng thái HĐĐT của 1 chứng từ theo action hợp lệ.

	Args:
		invoice: tên Sales Invoice.
		action: 'phat_hanh' | 'dieu_chinh' | 'thay_the' | 'huy'.
		doctype: mặc định 'Sales Invoice'.

	Trả {name, old_status, new_status}. Throw nếu action không hợp lệ hoặc chuyển
	trạng thái không được phép từ trạng thái hiện tại.
	"""
	if doctype != "Sales Invoice":
		frappe.throw(_("Chỉ hỗ trợ chuyển trạng thái HĐĐT cho Sales Invoice."))
	if action not in _TRANSITIONS:
		frappe.throw(_("Hành động không hợp lệ: {0}").format(action))

	company = frappe.db.get_value(doctype, invoice, "company")
	if not company:
		frappe.throw(_("Không tìm thấy chứng từ {0}.").format(invoice))
	require_accounting_read(company)

	sources, target = _TRANSITIONS[action]
	old_status = frappe.db.get_value(doctype, invoice, "vn_einvoice_status") or ""

	if old_status == target:
		frappe.throw(_("Hóa đơn {0} đã ở trạng thái '{1}'.").format(invoice, target))
	if old_status not in sources:
		frappe.throw(
			_("Không thể {0} hóa đơn đang ở trạng thái '{1}'. Chỉ {0} được từ: {2}.").format(
				_ACTION_LABEL[action], old_status or _("(trống)"), ", ".join(s or _("(trống)") for s in sources)
			)
		)

	# Riêng 'phat_hanh' yêu cầu chứng từ đã ghi sổ (docstatus = 1)
	if action == "phat_hanh":
		docstatus = frappe.db.get_value(doctype, invoice, "docstatus")
		if docstatus != 1:
			frappe.throw(_("Phải ghi sổ hóa đơn {0} trước khi phát hành.").format(invoice))

	doc = frappe.get_doc(doctype, invoice)
	doc.db_set("vn_einvoice_status", target, update_modified=True)
	doc.add_comment(
		"Info",
		_("Chuyển trạng thái HĐĐT: {0} → {1} ({2})").format(
			old_status or _("(trống)"), target, _ACTION_LABEL[action]
		),
	)
	return {"name": invoice, "old_status": old_status, "new_status": target}
