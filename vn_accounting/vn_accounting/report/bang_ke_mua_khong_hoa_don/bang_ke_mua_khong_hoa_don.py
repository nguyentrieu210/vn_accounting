# -*- coding: utf-8 -*-
"""Bảng kê thu mua hàng hóa, dịch vụ mua vào không có hóa đơn — mẫu 02/TNDN
(MISA mục 11 "02/TNDN bảng kê thu mua không hóa đơn").

Purchase Invoice docstatus=1 trong kỳ KHÔNG có số hóa đơn điện tử
(vn_einvoice_number trống — custom field, kiểm tra cột tồn tại bằng
frappe.db.has_column trước khi lọc; site chưa migrate field thì liệt kê toàn bộ
kèm ghi chú). Cột: Chứng từ | Ngày | NCC | MST | Địa chỉ? → giữ gọn:
Chứng từ | Ngày | Tên NCC | MST | Giá trị hàng (chưa thuế) | Tổng thanh toán.
Dòng TỔNG CỘNG cuối.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "chung_tu", "label": _("Chứng từ"), "fieldtype": "Link", "options": "Purchase Invoice", "width": 160},
		{"fieldname": "ngay", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "ncc", "label": _("Nhà cung cấp"), "fieldtype": "Data", "width": 240},
		{"fieldname": "mst", "label": _("Mã số thuế"), "fieldtype": "Data", "width": 130},
		{"fieldname": "gia_tri_hang", "label": _("Giá trị hàng (chưa thuế)"), "fieldtype": "Currency", "options": "currency", "width": 170},
		{"fieldname": "tong_thanh_toan", "label": _("Tổng thanh toán"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	inv_filters = {
		"docstatus": 1,
		"company": filters.company,
		"posting_date": ["between", [filters.from_date, filters.to_date]],
	}
	has_einvoice = frappe.db.has_column("Purchase Invoice", "vn_einvoice_number")
	if has_einvoice:
		inv_filters["vn_einvoice_number"] = ["in", ["", None]]

	fields = ["name", "posting_date", "supplier", "supplier_name", "base_net_total", "base_grand_total"]
	if frappe.db.has_column("Purchase Invoice", "tax_id"):
		fields.append("tax_id")

	invoices = frappe.get_all(
		"Purchase Invoice",
		filters=inv_filters,
		fields=fields,
		order_by="posting_date asc, name asc",
	)

	# MST fallback từ danh mục Supplier
	suppliers = list({inv.supplier for inv in invoices if inv.supplier})
	supplier_tax = {}
	if suppliers:
		for r in frappe.get_all(
			"Supplier", filters={"name": ("in", suppliers)}, fields=["name", "tax_id"]
		):
			supplier_tax[r.name] = r.tax_id

	data = []
	t_net = t_grand = 0.0
	for inv in invoices:
		net = flt(inv.base_net_total)
		grand = flt(inv.base_grand_total)
		t_net += net
		t_grand += grand
		data.append(
			{
				"chung_tu": inv.name,
				"ngay": inv.posting_date,
				"ncc": inv.supplier_name or inv.supplier,
				"mst": inv.get("tax_id") or supplier_tax.get(inv.supplier),
				"gia_tri_hang": net,
				"tong_thanh_toan": grand,
				"currency": currency,
			}
		)

	if data:
		data.append(
			{
				"ncc": _("TỔNG CỘNG"),
				"gia_tri_hang": t_net,
				"tong_thanh_toan": t_grand,
				"currency": currency,
				"bold": 1,
			}
		)
	if not has_einvoice:
		data.append(
			{
				"ncc": _("Ghi chú: site chưa có field vn_einvoice_number — liệt kê TOÀN BỘ hóa đơn mua trong kỳ."),
				"currency": currency,
			}
		)
	return data
