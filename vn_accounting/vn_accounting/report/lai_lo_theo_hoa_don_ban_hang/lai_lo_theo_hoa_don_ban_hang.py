# -*- coding: utf-8 -*-
"""Báo cáo lãi lỗ theo hóa đơn bán hàng (chi tiết lãi lỗ theo đơn hàng — MISA).

App lấy Sales Invoice làm đơn vị bán hàng (không có Sales Order tách riêng), nên lãi
lỗ tính theo TỪNG HÓA ĐƠN: Doanh thu (GL TK 511) − Giá vốn (GL TK 632) = Lãi gộp.
Lấy trực tiếp từ GL Entry (đã ghi sổ, docstatus không hủy) nhóm theo voucher Sales
Invoice — bao gồm cả trường hợp giá vốn ghi từ Delivery Note nếu cùng voucher.

Nguồn: 05_Report_Specification — báo cáo lãi lỗ; matrix MISA (P0).
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "invoice", "label": _("Số hóa đơn"), "fieldtype": "Link", "options": "Sales Invoice", "width": 170},
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 200},
		{"fieldname": "revenue", "label": _("Doanh thu (511)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "cogs", "label": _("Giá vốn (632)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "profit", "label": _("Lãi gộp"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "margin", "label": _("Tỷ suất %"), "fieldtype": "Percent", "width": 90},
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

	# Doanh thu (511) và giá vốn (632) theo từng Sales Invoice từ GL Entry đã ghi sổ.
	# Revenue = Có − Nợ trên TK 511; COGS = Nợ − Có trên TK 632.
	rows = frappe.db.sql(
		"""
		select si.name as invoice, si.posting_date as posting_date, si.customer as customer,
			ifnull(sum(case when acc.account_number like '511%%' then gl.credit - gl.debit else 0 end), 0) as revenue,
			ifnull(sum(case when acc.account_number like '632%%' then gl.debit - gl.credit else 0 end), 0) as cogs
		from `tabSales Invoice` si
		inner join `tabGL Entry` gl
			on gl.voucher_type = 'Sales Invoice' and gl.voucher_no = si.name and gl.is_cancelled = 0
		inner join `tabAccount` acc on acc.name = gl.account
		where si.docstatus = 1 and si.company = %(company)s
			{conditions}
		group by si.name, si.posting_date, si.customer
		having revenue != 0 or cogs != 0
		order by si.posting_date asc, si.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	t_rev = t_cogs = 0.0
	for r in rows:
		rev = flt(r.revenue)
		cogs = flt(r.cogs)
		profit = rev - cogs
		t_rev += rev
		t_cogs += cogs
		data.append(
			{
				"invoice": r.invoice,
				"posting_date": r.posting_date,
				"customer": r.customer,
				"revenue": rev,
				"cogs": cogs,
				"profit": profit,
				"margin": (profit / rev * 100) if rev else 0.0,
				"currency": currency,
			}
		)

	if data:
		total_profit = t_rev - t_cogs
		data.append(
			{
				"invoice": _("Tổng cộng"),
				"revenue": t_rev,
				"cogs": t_cogs,
				"profit": total_profit,
				"margin": (total_profit / t_rev * 100) if t_rev else 0.0,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
