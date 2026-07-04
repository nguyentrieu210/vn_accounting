# -*- coding: utf-8 -*-
"""Tình hình thực hiện hợp đồng — MISA mục 6 "tình hình thực hiện HĐ bán" +
mục 5 "tình hình thực hiện HĐ mua".

Hợp đồng khung của app = DocType chuẩn ERPNext **Blanket Order** (xem
api/contract.py). Một Script Report phủ 2 chiều qua filter ``bo_type`` (whitelist):
	Selling    → hợp đồng bán:  cam kết vs Sales Order (ordered_qty) vs Sales Invoice
	Purchasing → hợp đồng mua:  cam kết vs Purchase Order vs Purchase Invoice

Mỗi dòng = 1 mặt hàng của hợp đồng:
	SL cam kết / đơn giá / giá trị cam kết  — từ Blanket Order Item (qty, rate);
	SL đã đặt (ordered_qty)                 — ERPNext tự cộng dồn khi ghi sổ SO/PO
	                                          có dòng gắn blanket_order;
	SL còn lại                              = cam kết − đã đặt;
	SL/giá trị đã xuất HĐ                   — Sales/Purchase Invoice Item đã ghi sổ
	                                          nối về dòng đơn (so_detail/po_detail)
	                                          có blanket_order = hợp đồng
	                                          (base_net_amount, trả lại âm tự trừ).

GHI CHÚ: giá trị cam kết = qty × rate của Blanket Order (hợp đồng khung không có
thuế); "đã xuất HĐ" khớp theo DÒNG đơn hàng nên hóa đơn gộp nhiều đơn vẫn đúng.
"""

import frappe
from frappe import _
from frappe.utils import flt

# Whitelist chiều hợp đồng — biểu thức SQL cố định, an toàn
BO_TYPES = {
	"Selling": {
		"label": "Hợp đồng bán",
		"party_expr": "bo.customer",
		"party_name_expr": "ifnull(nullif(bo.customer_name, ''), p.customer_name)",
		"party_join": "left join `tabCustomer` p on p.name = bo.customer",
		"party_label": "Khách hàng",
		"party_options": "Customer",
		"inv_sql": """
			select oi.blanket_order as contract, oi.item_code as item_code,
				sum(ii.qty) as inv_qty, sum(ii.base_net_amount) as inv_amount
			from `tabSales Invoice Item` ii
			inner join `tabSales Invoice` inv on inv.name = ii.parent
			inner join `tabSales Order Item` oi on oi.name = ii.so_detail
			where inv.docstatus = 1 and inv.company = %(company)s
				and ifnull(oi.blanket_order, '') != ''
			group by oi.blanket_order, oi.item_code
		""",
	},
	"Purchasing": {
		"label": "Hợp đồng mua",
		"party_expr": "bo.supplier",
		"party_name_expr": "ifnull(nullif(bo.supplier_name, ''), p.supplier_name)",
		"party_join": "left join `tabSupplier` p on p.name = bo.supplier",
		"party_label": "Nhà cung cấp",
		"party_options": "Supplier",
		"inv_sql": """
			select oi.blanket_order as contract, oi.item_code as item_code,
				sum(ii.qty) as inv_qty, sum(ii.base_net_amount) as inv_amount
			from `tabPurchase Invoice Item` ii
			inner join `tabPurchase Invoice` inv on inv.name = ii.parent
			inner join `tabPurchase Order Item` oi on oi.name = ii.po_detail
			where inv.docstatus = 1 and inv.company = %(company)s
				and ifnull(oi.blanket_order, '') != ''
			group by oi.blanket_order, oi.item_code
		""",
	},
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("bo_type"):
		filters.bo_type = "Selling"
	if filters.bo_type not in BO_TYPES:
		frappe.throw(_("Loại hợp đồng không hợp lệ: {0}").format(frappe.bold(filters.bo_type)))


def get_columns(filters):
	cfg = BO_TYPES[filters.bo_type]
	return [
		{"fieldname": "contract", "label": _("Hợp đồng"), "fieldtype": "Link", "options": "Blanket Order", "width": 160},
		{"fieldname": "party", "label": _(cfg["party_label"]), "fieldtype": "Link", "options": cfg["party_options"], "width": 140},
		{"fieldname": "party_name", "label": _("Tên {0}").format(_(cfg["party_label"]).lower()), "fieldtype": "Data", "width": 170},
		{"fieldname": "from_date", "label": _("Hiệu lực từ"), "fieldtype": "Date", "width": 95},
		{"fieldname": "to_date", "label": _("Đến"), "fieldtype": "Date", "width": 95},
		{"fieldname": "item_code", "label": _("Mặt hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 160},
		{"fieldname": "qty", "label": _("SL cam kết"), "fieldtype": "Float", "width": 100},
		{"fieldname": "rate", "label": _("Đơn giá"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "committed_amount", "label": _("Giá trị cam kết"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "ordered_qty", "label": _("SL đã đặt"), "fieldtype": "Float", "width": 95},
		{"fieldname": "remain_qty", "label": _("SL còn lại"), "fieldtype": "Float", "width": 95},
		{"fieldname": "inv_qty", "label": _("SL đã xuất HĐ"), "fieldtype": "Float", "width": 110},
		{"fieldname": "inv_amount", "label": _("Giá trị đã xuất HĐ"), "fieldtype": "Currency", "options": "currency", "width": 145},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	cfg = BO_TYPES[filters.bo_type]
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	params = {"company": filters.company, "bo_type": filters.bo_type}
	conditions = ""
	if filters.get("blanket_order"):
		conditions += " and bo.name = %(blanket_order)s"
		params["blanket_order"] = filters.blanket_order

	rows = frappe.db.sql(
		"""
		select bo.name as contract, {party} as party, {party_name} as party_name,
			bo.from_date as from_date, bo.to_date as to_date,
			boi.item_code as item_code, boi.item_name as item_name,
			boi.qty as qty, boi.rate as rate,
			(boi.qty * ifnull(boi.rate, 0)) as committed_amount,
			ifnull(boi.ordered_qty, 0) as ordered_qty
		from `tabBlanket Order Item` boi
		inner join `tabBlanket Order` bo on bo.name = boi.parent
		{party_join}
		where bo.docstatus = 1 and bo.company = %(company)s
			and bo.blanket_order_type = %(bo_type)s
			{conditions}
		order by bo.from_date, bo.name, boi.idx
		""".format(
			party=cfg["party_expr"],
			party_name=cfg["party_name_expr"],
			party_join=cfg["party_join"],
			conditions=conditions,
		),
		params,
		as_dict=1,
	)
	if not rows:
		return []

	# Đã xuất hóa đơn theo (hợp đồng, mặt hàng) — nối qua dòng SO/PO gắn blanket_order
	invoiced = {}
	for r in frappe.db.sql(cfg["inv_sql"], {"company": filters.company}, as_dict=1):
		invoiced[(r.contract, r.item_code)] = (flt(r.inv_qty), flt(r.inv_amount))

	data = []
	tot = {"qty": 0.0, "committed_amount": 0.0, "ordered_qty": 0.0, "remain_qty": 0.0, "inv_qty": 0.0, "inv_amount": 0.0}
	for r in rows:
		inv_qty, inv_amount = invoiced.get((r.contract, r.item_code), (0.0, 0.0))
		row = dict(r)
		row["remain_qty"] = flt(r.qty) - flt(r.ordered_qty)
		row["inv_qty"] = inv_qty
		row["inv_amount"] = inv_amount
		row["currency"] = currency
		data.append(row)
		for k in tot:
			tot[k] += flt(row.get(k))

	total_row = dict(tot)
	total_row.update({"party_name": _("TỔNG CỘNG"), "currency": currency, "bold": 1})
	data.append(total_row)
	return data
