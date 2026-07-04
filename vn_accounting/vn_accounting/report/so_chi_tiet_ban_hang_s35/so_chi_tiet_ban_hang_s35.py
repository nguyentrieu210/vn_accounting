# -*- coding: utf-8 -*-
"""Sổ chi tiết bán hàng S35-DN (biến thể đầy đủ) — MISA_Report_Catalog.md mục 6 "S35-DN".

Từng DÒNG HÀNG Sales Invoice trong kỳ, kèm GIÁ VỐN + LÃI GỘP:
	Ngày | Số HĐ | Khách hàng | Mã hàng | Tên hàng | ĐVT | SL | Đơn giá |
	Doanh thu | Giá vốn | Lãi gộp.
Khác bản rút gọn "So Chi Tiet Ban Hang" (S02-DN≈): bản này JOIN sổ kho để lấy
giá vốn 632 theo từng dòng hàng.

GIÁ VỐN từng dòng lấy từ Stock Ledger Entry (chính nguồn sinh bút toán Nợ 632):
	- SI update_stock = 1  → SLE voucher_type 'Sales Invoice', voucher_detail_no
	  = name dòng SI Item;
	- SI lập từ Phiếu xuất  → SLE voucher_type 'Delivery Note', voucher_detail_no
	  = sii.dn_detail (dòng Delivery Note Item gốc).
	giá vốn = −sum(stock_value_difference) (xuất kho SVD âm → giá vốn dương;
	hàng TRẢ LẠI nhập ngược SVD dương → giá vốn âm, tự làm giảm).
	- Dòng không có SLE (dịch vụ / non-stock / DN chưa lập): fallback
	  incoming_rate × stock_qty của chính dòng SI (field chuẩn ERPNext);
	  dịch vụ thuần không có cả 2 → giá vốn 0. GHI CHÚ: fallback là số ERPNext
	  chép sẵn trên dòng, có thể lệch với 632 nếu định giá lại sau.
Doanh thu dùng base_amount (đồng tiền sổ sách, sau chiết khấu dòng); hóa đơn
trả lại (is_return = 1) mang số âm tự làm giảm doanh thu/lãi gộp.

v16 chặn aggregate trong fields của frappe.get_all → gộp SLE bằng frappe.db.sql
tham số hóa (voucher_detail_no IN danh sách dòng); không nội suy input vào SQL.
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
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "invoice", "label": _("Số hóa đơn"), "fieldtype": "Link", "options": "Sales Invoice", "width": 160},
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 150},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 130},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "uom", "label": _("ĐVT"), "fieldtype": "Data", "width": 70},
		{"fieldname": "qty", "label": _("Số lượng"), "fieldtype": "Float", "width": 90},
		{"fieldname": "rate", "label": _("Đơn giá"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "doanh_thu", "label": _("Doanh thu"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "gia_von", "label": _("Giá vốn"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "lai_gop", "label": _("Lãi gộp"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_invoice_lines(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and si.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("customer"):
		conditions += " and si.customer = %(customer)s"
		params["customer"] = filters.customer
	if filters.get("item_code"):
		conditions += " and sii.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	return frappe.db.sql(
		"""
		select si.name as invoice, si.posting_date, si.customer, si.customer_name,
			si.update_stock, si.is_return,
			sii.name as line_name, sii.item_code, sii.item_name, sii.uom,
			sii.qty, sii.rate, sii.base_amount,
			ifnull(sii.dn_detail, '') as dn_detail,
			ifnull(sii.incoming_rate, 0) as incoming_rate,
			ifnull(sii.stock_qty, sii.qty) as stock_qty
		from `tabSales Invoice Item` sii
		inner join `tabSales Invoice` si on si.name = sii.parent
		where si.docstatus = 1
			and si.company = %(company)s
			and si.posting_date <= %(to_date)s
			{conditions}
		order by si.posting_date asc, si.name asc, sii.idx asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_cogs_map(lines):
	"""{(voucher_type, voucher_detail_no): giá vốn} từ SLE — 1 query/loại chứng từ."""
	si_details = [l.line_name for l in lines if l.update_stock]
	dn_details = [l.dn_detail for l in lines if l.dn_detail]
	cogs = {}
	for voucher_type, details in (("Sales Invoice", si_details), ("Delivery Note", dn_details)):
		if not details:
			continue
		rows = frappe.db.sql(
			"""
			select voucher_detail_no, -sum(stock_value_difference) as gia_von
			from `tabStock Ledger Entry`
			where is_cancelled = 0
				and voucher_type = %(voucher_type)s
				and voucher_detail_no in %(details)s
			group by voucher_detail_no
			""",
			{"voucher_type": voucher_type, "details": tuple(details)},
			as_dict=1,
		)
		for r in rows:
			cogs[(voucher_type, r.voucher_detail_no)] = flt(r.gia_von)
	return cogs


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	lines = get_invoice_lines(filters)
	cogs_map = get_cogs_map(lines)

	data = []
	tot = {"qty": 0.0, "doanh_thu": 0.0, "gia_von": 0.0, "lai_gop": 0.0}
	for l in lines:
		gia_von = None
		if l.update_stock:
			gia_von = cogs_map.get(("Sales Invoice", l.line_name))
		elif l.dn_detail:
			gia_von = cogs_map.get(("Delivery Note", l.dn_detail))
		if gia_von is None:
			# fallback: số ERPNext chép sẵn trên dòng (dịch vụ thuần = 0)
			gia_von = flt(l.incoming_rate) * flt(l.stock_qty)
		doanh_thu = flt(l.base_amount)
		lai_gop = doanh_thu - gia_von
		data.append(
			{
				"posting_date": l.posting_date,
				"invoice": l.invoice,
				"customer": l.customer,
				"customer_name": l.customer_name,
				"item_code": l.item_code,
				"item_name": l.item_name,
				"uom": l.uom,
				"qty": flt(l.qty),
				"rate": flt(l.rate),
				"doanh_thu": doanh_thu,
				"gia_von": gia_von,
				"lai_gop": lai_gop,
				"currency": currency,
			}
		)
		tot["qty"] += flt(l.qty)
		tot["doanh_thu"] += doanh_thu
		tot["gia_von"] += gia_von
		tot["lai_gop"] += lai_gop

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"qty": tot["qty"],
				"doanh_thu": tot["doanh_thu"],
				"gia_von": tot["gia_von"],
				"lai_gop": tot["lai_gop"],
				"currency": currency,
				"bold": 1,
			}
		)
	return data
