# -*- coding: utf-8 -*-
"""Tình hình thực hiện đơn hàng — MISA mục 6 "Theo ĐƠN HÀNG: tình hình thực hiện
ĐĐH (2 mẫu chi tiết + tổng hợp)" và mục 5 "Theo ĐƠN MUA: Tình hình thực hiện đơn mua".

Một Script Report phủ cả 2 chiều qua filter ``doc_type`` (whitelist):
	Sales Order    → đơn ĐẶT hàng bán: SL đặt / đã giao (delivered_qty) / còn lại
	Purchase Order → đơn MUA hàng:    SL đặt / đã nhận (received_qty) / còn lại
kèm giá trị đơn (base_amount), đã xuất hóa đơn (billed_amt quy về đồng sổ sách),
còn lại chưa xuất HĐ và trạng thái đơn.

Filter ``detail``: 1 = chi tiết từng mặt hàng của đơn; 0 = tổng hợp mỗi đơn 1 dòng
(kèm %% đã giao/nhận + %% đã xuất HĐ của ERPNext: per_delivered/per_received, per_billed).

Ghi chú: billed_amt của ERPNext lưu theo ĐỒNG TIỀN GIAO DỊCH → nhân conversion_rate
để quy về base. Hóa đơn trả lại làm GIẢM billed_amt nên số "đã xuất HĐ" là số ròng.
v16 chặn aggregate trong frappe.get_all → dùng frappe.db.sql tham số hóa; biểu thức
cột lấy từ whitelist DOC_TYPES, KHÔNG nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

# Whitelist loại chứng từ — mọi biểu thức SQL cố định, an toàn
DOC_TYPES = {
	"Sales Order": {
		"label": "Đơn đặt hàng",
		"parent_table": "`tabSales Order`",
		"child_table": "`tabSales Order Item`",
		"party_field": "customer",
		"party_name_field": "customer_name",
		"party_label": "Khách hàng",
		"party_options": "Customer",
		"done_field": "delivered_qty",
		"done_label": "SL đã giao",
		"remain_label": "SL còn phải giao",
		"per_done_field": "per_delivered",
		"per_done_label": "% đã giao",
	},
	"Purchase Order": {
		"label": "Đơn mua hàng",
		"parent_table": "`tabPurchase Order`",
		"child_table": "`tabPurchase Order Item`",
		"party_field": "supplier",
		"party_name_field": "supplier_name",
		"party_label": "Nhà cung cấp",
		"party_options": "Supplier",
		"done_field": "received_qty",
		"done_label": "SL đã nhận",
		"remain_label": "SL còn phải nhận",
		"per_done_field": "per_received",
		"per_done_label": "% đã nhận",
	},
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("doc_type"):
		filters.doc_type = "Sales Order"
	if filters.doc_type not in DOC_TYPES:
		frappe.throw(_("Loại đơn hàng không hợp lệ: {0}").format(frappe.bold(filters.doc_type)))
	if filters.get("from_date") and filters.get("to_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns(filters):
	cfg = DOC_TYPES[filters.doc_type]
	detail = cint(filters.get("detail"))

	columns = [
		{"fieldname": "order_no", "label": _("Số đơn hàng"), "fieldtype": "Link", "options": filters.doc_type, "width": 170},
		{"fieldname": "transaction_date", "label": _("Ngày đơn"), "fieldtype": "Date", "width": 100},
		{"fieldname": "party", "label": _(cfg["party_label"]), "fieldtype": "Link", "options": cfg["party_options"], "width": 150},
		{"fieldname": "party_name", "label": _("Tên {0}").format(_(cfg["party_label"]).lower()), "fieldtype": "Data", "width": 180},
	]
	if detail:
		columns += [
			{"fieldname": "item_code", "label": _("Mặt hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
			{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 170},
		]
	columns += [
		{"fieldname": "qty", "label": _("SL đặt"), "fieldtype": "Float", "width": 90},
		{"fieldname": "done_qty", "label": _(cfg["done_label"]), "fieldtype": "Float", "width": 100},
		{"fieldname": "remain_qty", "label": _(cfg["remain_label"]), "fieldtype": "Float", "width": 110},
		{"fieldname": "amount", "label": _("Giá trị đơn"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "billed", "label": _("Đã xuất hóa đơn"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "remain_billed", "label": _("Còn lại chưa xuất HĐ"), "fieldtype": "Currency", "options": "currency", "width": 150},
	]
	if not detail:
		columns += [
			{"fieldname": "per_done", "label": _(cfg["per_done_label"]), "fieldtype": "Percent", "width": 90},
			{"fieldname": "per_billed", "label": _("% đã xuất HĐ"), "fieldtype": "Percent", "width": 100},
		]
	columns += [
		{"fieldname": "status", "label": _("Trạng thái"), "fieldtype": "Data", "width": 110},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_rows(filters):
	cfg = DOC_TYPES[filters.doc_type]
	detail = cint(filters.get("detail"))

	params = {"company": filters.company}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and o.transaction_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and o.transaction_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("party"):
		conditions += " and o.{party} = %(party)s".format(party=cfg["party_field"])
		params["party"] = filters.party

	if detail:
		select = """
			o.name as order_no, o.transaction_date, o.{party} as party, o.{party_name} as party_name,
			c.item_code, c.item_name,
			c.qty as qty, ifnull(c.{done}, 0) as done_qty,
			(c.qty - ifnull(c.{done}, 0)) as remain_qty,
			ifnull(c.base_amount, 0) as amount,
			ifnull(c.billed_amt, 0) * ifnull(o.conversion_rate, 1) as billed,
			o.status as status
		""".format(party=cfg["party_field"], party_name=cfg["party_name_field"], done=cfg["done_field"])
		tail = "order by o.transaction_date, o.name, c.idx"
	else:
		select = """
			o.name as order_no, o.transaction_date, o.{party} as party, o.{party_name} as party_name,
			sum(c.qty) as qty, sum(ifnull(c.{done}, 0)) as done_qty,
			sum(c.qty - ifnull(c.{done}, 0)) as remain_qty,
			sum(ifnull(c.base_amount, 0)) as amount,
			sum(ifnull(c.billed_amt, 0)) * ifnull(o.conversion_rate, 1) as billed,
			max(ifnull(o.{per_done}, 0)) as per_done,
			max(ifnull(o.per_billed, 0)) as per_billed,
			o.status as status
		""".format(party=cfg["party_field"], party_name=cfg["party_name_field"], done=cfg["done_field"], per_done=cfg["per_done_field"])
		tail = """group by o.name, o.transaction_date, o.{party}, o.{party_name}, o.conversion_rate, o.status
			order by o.transaction_date, o.name""".format(party=cfg["party_field"], party_name=cfg["party_name_field"])

	return frappe.db.sql(
		"""
		select {select}
		from {child} c
		inner join {parent} o on o.name = c.parent
		where o.docstatus = 1 and o.company = %(company)s
			{conditions}
		{tail}
		""".format(select=select, child=cfg["child_table"], parent=cfg["parent_table"], conditions=conditions, tail=tail),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	rows = get_rows(filters)

	data = []
	tot = {"qty": 0.0, "done_qty": 0.0, "remain_qty": 0.0, "amount": 0.0, "billed": 0.0, "remain_billed": 0.0}
	for r in rows:
		r = dict(r)
		r["remain_billed"] = flt(r.get("amount")) - flt(r.get("billed"))
		r["currency"] = currency
		data.append(r)
		for k in tot:
			tot[k] += flt(r.get(k))

	if data:
		total_row = dict(tot)
		total_row.update({"party_name": _("TỔNG CỘNG"), "currency": currency, "bold": 1})
		data.append(total_row)
	return data
