"""Điểm vào cho scheduler_events trong hooks.py.

Import bên trong từng hàm và bọc ImportError để app không vỡ
khi một module nghiệp vụ chưa được cài/hoàn thiện.
"""

import frappe


def daily():
	"""Khóa sổ tự động theo lịch (nếu bật trong Vietnam Books Closing Setting)."""
	try:
		from vn_accounting.vn_accounting.doctype.vietnam_books_closing_setting.vietnam_books_closing_setting import (
			process_auto_closing,
		)
	except ImportError:
		return
	try:
		process_auto_closing()
	except Exception:
		frappe.log_error(title="vn_accounting.tasks.daily", message=frappe.get_traceback())


def monthly():
	"""Nhắc/gợi ý phân bổ CCDC + chi phí trả trước hàng tháng (không tự ghi sổ)."""
	try:
		from vn_accounting.vn_accounting.doctype.vietnam_tool_allocation_entry.vietnam_tool_allocation_entry import (
			generate_monthly_allocations,
		)
	except ImportError:
		return
	try:
		generate_monthly_allocations()
	except Exception:
		frappe.log_error(title="vn_accounting.tasks.monthly", message=frappe.get_traceback())
