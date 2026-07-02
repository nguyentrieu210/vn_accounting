"""Khóa sổ kỳ kế toán kiểu rolling-date (tương đương "Ngày khóa sổ" của MISA AMIS).

Chặn tạo/sửa/hủy/xóa mọi chứng từ có ngày hạch toán <= Ngày khóa sổ của Company
(custom field `vn_closing_date` trên Company, quản lý qua DocType
"Vietnam Books Closing Setting" — không sửa tay trực tiếp trên Company).

Nguồn nghiệp vụ: 02_ERPNext_Data_Model.md + 08_Implementation_Roadmap.md (rủi ro #1).
"""

import frappe
from frappe import _
from frappe.utils import formatdate, getdate

# Thứ tự ưu tiên ngày hạch toán; "start_date" là fallback cho DocType không có
# posting_date/transaction_date (Vietnam Prepaid Expense — Ngày bắt đầu phân bổ).
DATE_FIELDS = ("posting_date", "transaction_date", "start_date")


def get_closing_date(company):
	if not company:
		return None
	try:
		return frappe.get_cached_value("Company", company, "vn_closing_date")
	except Exception:
		# Custom field chưa tồn tại (app vừa cài, chưa migrate xong) — không chặn
		return None


def validate_books_closing(doc, method=None):
	if getattr(doc, "flags", None) and doc.flags.get("ignore_vn_books_closing"):
		return

	date = None
	for fieldname in DATE_FIELDS:
		date = getattr(doc, fieldname, None)
		if date:
			break

	company = getattr(doc, "company", None)
	if not (date and company):
		return

	closing_date = get_closing_date(company)
	if closing_date and getdate(date) <= getdate(closing_date):
		frappe.throw(
			_(
				"Sổ kế toán của {0} đã khóa đến hết ngày {1}."
				" Không thể thêm/sửa/hủy/xóa chứng từ có ngày hạch toán {2}."
				" Hãy thực hiện Bỏ khóa sổ trong Vietnam Books Closing Setting trước."
			).format(company, formatdate(closing_date), formatdate(date)),
			title=_("Đã khóa sổ kỳ kế toán"),
		)
