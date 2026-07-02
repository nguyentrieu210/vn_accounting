"""Tiện ích nghiệp vụ Mua hàng / Bán hàng — gọi qua doc_events.

Hook cần khai báo trong hooks.py (xem hooksNeeded của module buy_sell_stock):

	doc_events["Purchase Invoice"]["validate"] += [
		"vn_accounting.utils.buy_sell.warn_duplicate_purchase_einvoice"
	]
"""

import frappe
from frappe import _


def warn_duplicate_purchase_einvoice(doc, method=None):
	"""Cảnh báo MỀM khi khai trùng hóa đơn đầu vào: cùng nhà cung cấp +
	số hóa đơn + ký hiệu (nếu có ký hiệu) trên Purchase Invoice khác chưa hủy.

	Chỉ frappe.msgprint (indicator cam), KHÔNG chặn lưu — người dùng tự
	quyết định (theo hành vi cảnh báo của MISA AMIS). An toàn khi custom
	field chưa được cài (doc.get trả None thì bỏ qua).
	"""
	if not (doc.get("supplier") and doc.get("vn_einvoice_number")):
		return

	filters = {
		"supplier": doc.supplier,
		"vn_einvoice_number": doc.vn_einvoice_number,
		"docstatus": ["<", 2],
		"name": ["!=", doc.name or ""],
	}
	if doc.get("vn_einvoice_serial"):
		filters["vn_einvoice_serial"] = doc.vn_einvoice_serial

	try:
		duplicates = frappe.get_all("Purchase Invoice", filters=filters, pluck="name", limit=5)
	except Exception:
		# Custom field chưa tồn tại trên site (app cài từng phần) — bỏ qua cảnh báo
		return

	if duplicates:
		frappe.msgprint(
			_(
				"Hóa đơn đầu vào có thể bị TRÙNG: nhà cung cấp {0}, số hóa đơn {1}, ký hiệu {2} "
				"đã được khai trên chứng từ: {3}. Vui lòng kiểm tra lại trước khi ghi sổ."
			).format(
				frappe.bold(doc.supplier),
				frappe.bold(doc.vn_einvoice_number),
				frappe.bold(doc.get("vn_einvoice_serial") or "-"),
				", ".join(frappe.bold(name) for name in duplicates),
			),
			title=_("Cảnh báo trùng hóa đơn đầu vào"),
			indicator="orange",
		)
