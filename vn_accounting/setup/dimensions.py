"""Chiều phân tích kế toán (Accounting Dimension) đặc thù VN.

Theo 02_ERPNext_Data_Model.md: Khoản mục chi phí, Đối tượng tập hợp chi phí,
Mã thống kê là 3 dimension trên các DocType master riêng (module masters tạo);
"Công trình" dùng Project chuẩn của ERPNext, không cần dimension riêng.

Chỉ tạo dimension khi DocType master đã tồn tại — an toàn khi cài từng phần.

QUAN TRỌNG: fieldname phải truyền TƯỜNG MINH bằng ASCII. Bản cũ để trống nên
AccountingDimension.set_fieldname_and_label scrub label tiếng Việt thành
fieldname non-ASCII (vd "khoản_mục_chi_phí") — custom field trên Budget không
được tạo đúng, budget_controller (ERPNext v16) SELECT cột đó trên tabBudget và
nổ "Unknown column" khi submit MỌI chứng từ có GL Entry. _repair_broken_dimension
dọn các dimension hỏng kiểu đó rồi tạo lại.
"""

import frappe

# (document_type, label, fieldname ASCII)
DIMENSIONS = [
	("Vietnam Expense Item", "Khoản mục chi phí", "vietnam_expense_item"),
	("Vietnam Cost Object", "Đối tượng tập hợp chi phí", "vietnam_cost_object"),
	("Vietnam Statistic Code", "Mã thống kê", "vietnam_statistic_code"),
]


def create_accounting_dimensions():
	for doctype, label, fieldname in DIMENSIONS:
		if not frappe.db.exists("DocType", doctype):
			continue
		_repair_broken_dimension(doctype)
		if frappe.db.exists("Accounting Dimension", {"document_type": doctype}):
			continue
		try:
			dimension = frappe.get_doc(
				{
					"doctype": "Accounting Dimension",
					"document_type": doctype,
					"label": label,
					"fieldname": fieldname,
				}
			).insert(ignore_permissions=True)
			# on_update chỉ ENQUEUE việc tạo custom field (queue long) — gọi
			# đồng bộ luôn cho chắc chắn; hàm check tồn tại nên job nền chạy
			# sau cũng không tạo trùng.
			from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
				make_dimension_in_accounting_doctypes,
			)

			make_dimension_in_accounting_doctypes(doc=dimension)
		except Exception:
			frappe.log_error(
				title=f"vn_accounting: create dimension {doctype}",
				message=frappe.get_traceback(),
			)


def _repair_broken_dimension(doctype):
	"""Xóa Accounting Dimension bản cũ có fieldname non-ASCII (scrub từ label VN).

	Gọi delete_accounting_dimension ĐỒNG BỘ để gỡ hết Custom Field/Property
	Setter liên quan (on_trash chỉ enqueue — chạy nền sẽ race với việc tạo lại),
	rồi xóa doc với ignore_on_trash để không enqueue lần nữa.
	"""
	row = frappe.db.get_value(
		"Accounting Dimension",
		{"document_type": doctype},
		["name", "fieldname"],
		as_dict=True,
	)
	if not row or not row.fieldname or row.fieldname.isascii():
		return
	try:
		from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
			delete_accounting_dimension,
		)

		dimension = frappe.get_doc("Accounting Dimension", row.name)
		try:
			delete_accounting_dimension(doc=dimension)
		except frappe.DoesNotExistError:
			# Property Setter Budget-budget_against-options chưa từng được tạo
			# (job nền tạo field cho Budget đã fail) — custom field đã xóa xong
			# trước bước đó nên bỏ qua được.
			frappe.clear_last_message()
		frappe.delete_doc(
			"Accounting Dimension",
			row.name,
			force=1,
			ignore_permissions=True,
			ignore_on_trash=True,
		)
		frappe.clear_cache()
	except Exception:
		frappe.log_error(
			title=f"vn_accounting: repair dimension {doctype}",
			message=frappe.get_traceback(),
		)
