# -*- coding: utf-8 -*-
"""Tổng hợp lãi lỗ theo đơn hàng — MISA mục 6 "Theo ĐƠN HÀNG: TH lãi lỗ theo đơn".

Bản CHI TIẾT theo hóa đơn đã có (Lai Lo Theo Hoa Don Ban Hang — LL-HD); report này
GROUP THEO SALES ORDER, cùng logic engine lãi lỗ:
	Doanh thu = sum(Sales Invoice Item.base_net_amount) của các dòng hóa đơn đã ghi
	            sổ có gắn sales_order (trả hàng is_return âm tự làm giảm);
	Giá vốn   = GL TK 632 của từng Sales Invoice, PHÂN BỔ về mỗi đơn hàng theo tỷ
	            trọng doanh thu của đơn trong hóa đơn (base_net_amount đơn /
	            base_net_total hóa đơn) — hóa đơn gộp nhiều đơn vẫn chia đúng.
	Lãi gộp   = Doanh thu − Giá vốn.

GHI CHÚ đơn giản hóa:
- Dòng hóa đơn KHÔNG gắn đơn hàng (bán lẻ trực tiếp) bị loại — báo cáo là "theo
  đơn hàng"; lãi lỗ tổng thể xem LL-HD.
- 632 lấy theo voucher Sales Invoice (gồm cả giá vốn ghi khi update_stock); giá vốn
  ghi từ Delivery Note tách riêng không gắn về hóa đơn nên không phân bổ được.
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
		{"fieldname": "sales_order", "label": _("Đơn đặt hàng"), "fieldtype": "Link", "options": "Sales Order", "width": 170},
		{"fieldname": "order_date", "label": _("Ngày đơn"), "fieldtype": "Date", "width": 100},
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 150},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "revenue", "label": _("Doanh thu thuần"), "fieldtype": "Currency", "options": "currency", "width": 145},
		{"fieldname": "cogs", "label": _("Giá vốn (632)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "profit", "label": _("Lãi gộp"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "margin", "label": _("Tỷ suất %"), "fieldtype": "Percent", "width": 90},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _si_conditions(filters, params):
	conditions = ""
	if filters.get("from_date"):
		conditions += " and si.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and si.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	return conditions


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	params = {"company": filters.company}
	conditions = _si_conditions(filters, params)

	# Doanh thu theo cặp (hóa đơn, đơn hàng) + tổng net hóa đơn để phân bổ 632
	rev_rows = frappe.db.sql(
		"""
		select sii.sales_order as sales_order, si.name as invoice,
			sum(sii.base_net_amount) as revenue,
			max(ifnull(si.base_net_total, 0)) as si_net
		from `tabSales Invoice Item` sii
		inner join `tabSales Invoice` si on si.name = sii.parent
		where si.docstatus = 1 and si.company = %(company)s
			and ifnull(sii.sales_order, '') != ''
			{conditions}
		group by sii.sales_order, si.name
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	if not rev_rows:
		return []

	# Giá vốn 632 theo từng hóa đơn liên quan (GL Entry đã ghi sổ)
	invoices = tuple({r.invoice for r in rev_rows})
	cogs_by_invoice = {}
	for r in frappe.db.sql(
		"""
		select gl.voucher_no as invoice,
			sum(case when acc.account_number like '632%%' then gl.debit - gl.credit else 0 end) as cogs
		from `tabGL Entry` gl
		inner join `tabAccount` acc on acc.name = gl.account
		where gl.voucher_type = 'Sales Invoice' and gl.voucher_no in %(invoices)s
			and gl.is_cancelled = 0 and gl.company = %(company)s
		group by gl.voucher_no
		""",
		{"invoices": invoices, "company": filters.company},
		as_dict=1,
	):
		cogs_by_invoice[r.invoice] = flt(r.cogs)

	# Gom về từng đơn hàng — 632 phân bổ theo tỷ trọng doanh thu đơn trong hóa đơn
	agg = {}
	for r in rev_rows:
		rev = flt(r.revenue)
		si_net = flt(r.si_net)
		cogs = cogs_by_invoice.get(r.invoice, 0.0) * (rev / si_net if si_net else 0.0)
		row = agg.setdefault(r.sales_order, {"revenue": 0.0, "cogs": 0.0})
		row["revenue"] += rev
		row["cogs"] += cogs

	# Thông tin đơn hàng (ngày, khách) — 1 query
	so_info = {}
	for r in frappe.db.sql(
		"""
		select name, transaction_date, customer, customer_name
		from `tabSales Order` where name in %(names)s
		""",
		{"names": tuple(agg.keys())},
		as_dict=1,
	):
		so_info[r.name] = r

	data = []
	t_rev = t_cogs = 0.0
	for so_name in sorted(agg.keys(), key=lambda n: (getdate(so_info[n].transaction_date) if so_info.get(n) else getdate("1900-01-01"), n)):
		vals = agg[so_name]
		info = so_info.get(so_name) or frappe._dict()
		rev, cogs = flt(vals["revenue"]), flt(vals["cogs"])
		profit = rev - cogs
		t_rev += rev
		t_cogs += cogs
		data.append(
			{
				"sales_order": so_name,
				"order_date": info.get("transaction_date"),
				"customer": info.get("customer"),
				"customer_name": info.get("customer_name"),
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
				"customer_name": _("TỔNG CỘNG"),
				"revenue": t_rev,
				"cogs": t_cogs,
				"profit": total_profit,
				"margin": (total_profit / t_rev * 100) if t_rev else 0.0,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
