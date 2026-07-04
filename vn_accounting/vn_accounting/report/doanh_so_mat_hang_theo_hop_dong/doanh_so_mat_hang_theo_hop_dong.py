# -*- coding: utf-8 -*-
"""Doanh số mặt hàng theo hợp đồng — MISA mục 6 "Theo HỢP ĐỒNG: doanh số mặt
hàng theo HĐ".

Chuỗi chứng từ: Blanket Order (Selling) → Sales Order (dòng có blanket_order) →
Sales Invoice (dòng nối về đơn qua so_detail). Nhóm theo (hợp đồng × mặt hàng):
	SL xuất HĐ  = sum(Sales Invoice Item.qty) — trả lại âm tự làm giảm;
	Doanh số    = sum(base_net_amount) — doanh thu thuần đồng sổ sách.

Chỉ tính hóa đơn ĐÃ GHI SỔ trong kỳ (posting_date). Dòng hóa đơn không thuộc
hợp đồng nào (không có so_detail hoặc đơn không gắn blanket_order) bị loại.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("from_date") and filters.get("to_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "contract", "label": _("Hợp đồng"), "fieldtype": "Link", "options": "Blanket Order", "width": 160},
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 150},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "item_code", "label": _("Mặt hàng"), "fieldtype": "Link", "options": "Item", "width": 150},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "qty", "label": _("SL xuất HĐ"), "fieldtype": "Float", "width": 100},
		{"fieldname": "doanh_so", "label": _("Doanh số (thuần)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	params = {"company": filters.company}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and si.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and si.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("blanket_order"):
		conditions += " and soi.blanket_order = %(blanket_order)s"
		params["blanket_order"] = filters.blanket_order

	rows = frappe.db.sql(
		"""
		select soi.blanket_order as contract,
			bo.customer as customer,
			ifnull(nullif(bo.customer_name, ''), c.customer_name) as customer_name,
			sii.item_code as item_code, max(sii.item_name) as item_name,
			sum(sii.qty) as qty, sum(sii.base_net_amount) as doanh_so
		from `tabSales Invoice Item` sii
		inner join `tabSales Invoice` si on si.name = sii.parent
		inner join `tabSales Order Item` soi on soi.name = sii.so_detail
		inner join `tabBlanket Order` bo on bo.name = soi.blanket_order
		left join `tabCustomer` c on c.name = bo.customer
		where si.docstatus = 1 and si.company = %(company)s
			and ifnull(soi.blanket_order, '') != ''
			{conditions}
		group by soi.blanket_order, bo.customer, customer_name, sii.item_code
		order by soi.blanket_order, sii.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	t_qty = t_amount = 0.0
	for r in rows:
		row = dict(r)
		row["currency"] = currency
		data.append(row)
		t_qty += flt(r.qty)
		t_amount += flt(r.doanh_so)

	if data:
		data.append(
			{
				"customer_name": _("TỔNG CỘNG"),
				"qty": t_qty,
				"doanh_so": t_amount,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
