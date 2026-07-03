# -*- coding: utf-8 -*-
"""Bảng kê hóa đơn hàng hóa, dịch vụ mua vào (mẫu quản trị) — Script Report trên Purchase Invoice.

Nguồn BA: 05_Report_Specification.md mục K1 "Bảng kê hóa đơn, chứng từ HHDV mua vào".
Cột: Ngày HĐ | Số HĐ (mẫu số/ký hiệu/số) | Tên NCC | MST NCC | Giá trị chưa thuế | Thuế GTGT.
Nguồn: Purchase Invoice docstatus = 1 trong kỳ + custom field vn_einvoice_* (kiểm tra cột tồn tại).
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.bang_ke_hoa_don_hang_hoa_ban_ra.bang_ke_hoa_don_hang_hoa_ban_ra import (
	get_data,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters, "Purchase Invoice", "supplier", "supplier_name")


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "invoice_ref", "label": _("Chứng từ"), "fieldtype": "Link", "options": "Purchase Invoice", "width": 150},
		{"fieldname": "invoice_date", "label": _("Ngày hóa đơn"), "fieldtype": "Date", "width": 105},
		{"fieldname": "form_no", "label": _("Mẫu số"), "fieldtype": "Data", "width": 80},
		{"fieldname": "serial", "label": _("Ký hiệu"), "fieldtype": "Data", "width": 90},
		{"fieldname": "number", "label": _("Số hóa đơn"), "fieldtype": "Data", "width": 110},
		{"fieldname": "party_name", "label": _("Tên nhà cung cấp"), "fieldtype": "Data", "width": 220},
		{"fieldname": "tax_id", "label": _("Mã số thuế"), "fieldtype": "Data", "width": 130},
		{"fieldname": "taxable", "label": _("Giá trị chưa thuế"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "vat", "label": _("Thuế GTGT"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
