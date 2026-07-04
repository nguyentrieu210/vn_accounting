# -*- coding: utf-8 -*-
"""Sổ theo dõi bảo hành — MISA_Report_Catalog.md mục 6 (Theo KH-mặt hàng):
"Sổ theo dõi bảo hành".

Nguồn: `tabSales Invoice Item` join `tabSales Invoice` (docstatus = 1, không lấy
hóa đơn trả lại is_return) join `tabItem` — CHỈ lấy dòng hàng mà Item có
warranty_period (field CHUẨN ERPNext trên Item, kiểu Data, đơn vị NGÀY).

	Hạn bảo hành = posting_date + warranty_period ngày (DATE_ADD interval day)

warranty_period là Data → cast(... as unsigned) trong SQL; giá trị rỗng hoặc
không phải số cast về 0 và bị loại (item không có bảo hành thì bỏ qua — đúng
yêu cầu catalog). Trạng thái "Còn hạn/Hết hạn" tính ở Python so với to_date
(ngày xem sổ) để kế toán lọc nhanh bằng mắt.

v16 chặn aggregate/SQL-function trong fields của frappe.get_all → dùng
frappe.db.sql tham số hóa; không nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày bán"), "fieldtype": "Date", "width": 100},
		{"fieldname": "voucher_no", "label": _("Số hóa đơn"), "fieldtype": "Link", "options": "Sales Invoice", "width": 160},
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 140},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "item_code", "label": _("Mặt hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "qty", "label": _("Số lượng"), "fieldtype": "Float", "width": 90},
		{"fieldname": "warranty_days", "label": _("Thời hạn BH (ngày)"), "fieldtype": "Int", "width": 130},
		{"fieldname": "warranty_expiry", "label": _("Hạn bảo hành"), "fieldtype": "Date", "width": 110},
		{"fieldname": "status", "label": _("Trạng thái"), "fieldtype": "Data", "width": 100},
	]


def get_rows(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and si.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("customer"):
		conditions += " and si.customer = %(customer)s"
		params["customer"] = filters.customer

	return frappe.db.sql(
		"""
		select si.posting_date,
			si.name as voucher_no,
			si.customer,
			si.customer_name,
			sii.item_code,
			sii.item_name,
			sii.qty,
			cast(it.warranty_period as unsigned) as warranty_days,
			date_add(si.posting_date, interval cast(it.warranty_period as unsigned) day) as warranty_expiry
		from `tabSales Invoice Item` sii
		inner join `tabSales Invoice` si on si.name = sii.parent
		inner join `tabItem` it on it.name = sii.item_code
		where si.docstatus = 1
			and si.is_return = 0
			and si.company = %(company)s
			and si.posting_date <= %(to_date)s
			and cast(ifnull(it.warranty_period, '') as unsigned) > 0
			{conditions}
		order by si.posting_date, si.name, sii.idx
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	as_of = getdate(filters.to_date)
	rows = get_rows(filters)

	data = []
	tot_qty = 0.0
	for r in rows:
		expiry = getdate(r.warranty_expiry)
		data.append(
			{
				"posting_date": r.posting_date,
				"voucher_no": r.voucher_no,
				"customer": r.customer,
				"customer_name": r.customer_name,
				"item_code": r.item_code,
				"item_name": r.item_name,
				"qty": flt(r.qty),
				"warranty_days": r.warranty_days,
				"warranty_expiry": r.warranty_expiry,
				"status": _("Còn hạn") if expiry >= as_of else _("Hết hạn"),
			}
		)
		tot_qty += flt(r.qty)

	if data:
		data.append({"item_name": _("TỔNG CỘNG"), "qty": tot_qty, "bold": 1})
	return data
