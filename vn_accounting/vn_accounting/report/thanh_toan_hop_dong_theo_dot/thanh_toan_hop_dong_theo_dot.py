# -*- coding: utf-8 -*-
"""Thanh toán hợp đồng theo đợt — MISA mục 6 "Theo HỢP ĐỒNG: thanh toán theo đợt".

Nguồn: **Payment Schedule** (lịch thanh toán từng đợt) của các Sales Order đã ghi
sổ có dòng gắn hợp đồng khung (Sales Order Item.blanket_order → Blanket Order).
Mỗi dòng = 1 đợt thu của 1 đơn thuộc hợp đồng:
	Phải thu = base_payment_amount (fallback payment_amount × conversion_rate);
	Đã thu   = base_paid_amount (fallback paid_amount × conversion_rate);
	Còn lại  = Phải thu − Đã thu.

GHI CHÚ giới hạn dữ liệu ERPNext:
- "Đã thu" theo đợt chỉ được ERPNext cập nhật khi THU TIỀN TRƯỚC gắn trực tiếp
  Sales Order (Payment Entry against Sales Order). Tiền thu qua HÓA ĐƠN không
  gắn ngược về đợt của đơn — xem tổng đã thu/còn phải thu theo hợp đồng ở report
  "Cong No Theo Hop Dong".
- Đơn không lập lịch thanh toán (payment_schedule rỗng) sẽ không có dòng.
- Đơn có dòng thuộc NHIỀU hợp đồng: mỗi đợt hiện lặp lại dưới từng hợp đồng
  (lịch thanh toán là của cả đơn, không tách theo dòng).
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
		{"fieldname": "contract", "label": _("Hợp đồng"), "fieldtype": "Link", "options": "Blanket Order", "width": 150},
		{"fieldname": "sales_order", "label": _("Đơn đặt hàng"), "fieldtype": "Link", "options": "Sales Order", "width": 160},
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 140},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 170},
		{"fieldname": "payment_term", "label": _("Đợt thanh toán"), "fieldtype": "Data", "width": 140},
		{"fieldname": "due_date", "label": _("Hạn thu"), "fieldtype": "Date", "width": 100},
		{"fieldname": "invoice_portion", "label": _("Tỷ lệ %"), "fieldtype": "Percent", "width": 80},
		{"fieldname": "phai_thu", "label": _("Phải thu"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "da_thu", "label": _("Đã thu (ứng theo đơn)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "con_lai", "label": _("Còn phải thu"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	params = {"company": filters.company}
	conditions = ""
	if filters.get("blanket_order"):
		conditions += " and bomap.blanket_order = %(blanket_order)s"
		params["blanket_order"] = filters.blanket_order
	if filters.get("from_date"):
		conditions += " and ps.due_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and ps.due_date <= %(to_date)s"
		params["to_date"] = filters.to_date

	rows = frappe.db.sql(
		"""
		select bomap.blanket_order as contract, so.name as sales_order,
			so.customer as customer, so.customer_name as customer_name,
			ps.payment_term as payment_term, ps.due_date as due_date,
			ifnull(ps.invoice_portion, 0) as invoice_portion,
			ifnull(nullif(ps.base_payment_amount, 0),
				ifnull(ps.payment_amount, 0) * ifnull(so.conversion_rate, 1)) as phai_thu,
			case when ifnull(ps.base_paid_amount, 0) != 0 then ps.base_paid_amount
				else ifnull(ps.paid_amount, 0) * ifnull(so.conversion_rate, 1) end as da_thu
		from `tabPayment Schedule` ps
		inner join `tabSales Order` so
			on so.name = ps.parent and ps.parenttype = 'Sales Order'
		inner join (
			select distinct parent, blanket_order
			from `tabSales Order Item`
			where ifnull(blanket_order, '') != ''
		) bomap on bomap.parent = so.name
		where so.docstatus = 1 and so.company = %(company)s
			{conditions}
		order by bomap.blanket_order, so.name, ps.due_date, ps.idx
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	t_phai_thu = t_da_thu = 0.0
	for r in rows:
		row = dict(r)
		row["con_lai"] = flt(r.phai_thu) - flt(r.da_thu)
		row["currency"] = currency
		data.append(row)
		t_phai_thu += flt(r.phai_thu)
		t_da_thu += flt(r.da_thu)

	if data:
		data.append(
			{
				"customer_name": _("TỔNG CỘNG"),
				"phai_thu": t_phai_thu,
				"da_thu": t_da_thu,
				"con_lai": t_phai_thu - t_da_thu,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
