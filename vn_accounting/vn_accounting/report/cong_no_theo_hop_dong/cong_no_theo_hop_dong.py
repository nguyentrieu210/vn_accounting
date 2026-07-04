# -*- coding: utf-8 -*-
"""Công nợ theo hợp đồng — MISA mục 6 "công nợ phải thu theo HĐ" + "TH phải
thu-phải trả theo HĐ" và mục 5 "TH/CT công nợ theo HĐ mua".

Một Script Report phủ 3 chế độ qua filter ``side`` (whitelist):
	receivable → CHI TIẾT phải thu: từng Sales Invoice còn nợ thuộc HĐ bán
	             (chuỗi SO Item.blanket_order → SI Item.so_detail);
	payable    → CHI TIẾT phải trả: từng Purchase Invoice còn nợ thuộc HĐ mua
	             (chuỗi PO Item.blanket_order → PI Item.po_detail);
	both       → TỔNG HỢP 2 CHIỀU: mỗi hợp đồng 1 dòng — tổng phải thu, tổng
	             phải trả, ròng (thu − trả).

Số liệu: giá trị hóa đơn = base_grand_total; còn nợ = outstanding_amount của
hóa đơn (số HIỆN TẠI của ERPNext). Hóa đơn gộp nhiều hợp đồng/dòng ngoài HĐ →
PHÂN BỔ theo tỷ trọng base_net_amount phần hợp đồng / base_net_total hóa đơn.

GHI CHÚ: outstanding_amount là số dư hiện tại (không phải tại ngày) — filter
from/to chỉ giới hạn NGÀY HẠCH TOÁN hóa đơn đưa vào; app kế toán VN nên
outstanding tính theo đồng sổ sách (VND).
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate

# Whitelist chế độ — SQL cố định, an toàn
SIDES = ("receivable", "payable", "both")

RECEIVABLE_SQL = """
	select oi.blanket_order as contract, inv.name as invoice,
		max(inv.posting_date) as posting_date, max(inv.due_date) as due_date,
		max(inv.customer) as party, max(inv.customer_name) as party_name,
		sum(ii.base_net_amount) as chain_amount,
		max(ifnull(inv.base_net_total, 0)) as inv_net,
		max(ifnull(inv.base_grand_total, 0)) as grand_total,
		max(ifnull(inv.outstanding_amount, 0)) as outstanding
	from `tabSales Invoice Item` ii
	inner join `tabSales Invoice` inv on inv.name = ii.parent
	inner join `tabSales Order Item` oi on oi.name = ii.so_detail
	where inv.docstatus = 1 and inv.company = %(company)s
		and ifnull(oi.blanket_order, '') != '' {conditions}
	group by oi.blanket_order, inv.name
	order by oi.blanket_order, posting_date, inv.name
"""

PAYABLE_SQL = """
	select oi.blanket_order as contract, inv.name as invoice,
		max(inv.posting_date) as posting_date, max(inv.due_date) as due_date,
		max(inv.supplier) as party, max(inv.supplier_name) as party_name,
		sum(ii.base_net_amount) as chain_amount,
		max(ifnull(inv.base_net_total, 0)) as inv_net,
		max(ifnull(inv.base_grand_total, 0)) as grand_total,
		max(ifnull(inv.outstanding_amount, 0)) as outstanding
	from `tabPurchase Invoice Item` ii
	inner join `tabPurchase Invoice` inv on inv.name = ii.parent
	inner join `tabPurchase Order Item` oi on oi.name = ii.po_detail
	where inv.docstatus = 1 and inv.company = %(company)s
		and ifnull(oi.blanket_order, '') != '' {conditions}
	group by oi.blanket_order, inv.name
	order by oi.blanket_order, posting_date, inv.name
"""


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("side"):
		filters.side = "receivable"
	if filters.side not in SIDES:
		frappe.throw(_("Chế độ công nợ không hợp lệ: {0}").format(frappe.bold(filters.side)))
	if filters.get("from_date") and filters.get("to_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns(filters):
	if filters.side == "both":
		return [
			{"fieldname": "contract", "label": _("Hợp đồng"), "fieldtype": "Link", "options": "Blanket Order", "width": 170},
			{"fieldname": "party_name", "label": _("Đối tượng (KH/NCC)"), "fieldtype": "Data", "width": 200},
			{"fieldname": "phai_thu", "label": _("Còn phải thu"), "fieldtype": "Currency", "options": "currency", "width": 150},
			{"fieldname": "phai_tra", "label": _("Còn phải trả"), "fieldtype": "Currency", "options": "currency", "width": 150},
			{"fieldname": "rong", "label": _("Ròng (thu − trả)"), "fieldtype": "Currency", "options": "currency", "width": 150},
			{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
		]

	is_receivable = filters.side == "receivable"
	invoice_doctype = "Sales Invoice" if is_receivable else "Purchase Invoice"
	party_label = _("Khách hàng") if is_receivable else _("Nhà cung cấp")
	party_options = "Customer" if is_receivable else "Supplier"
	paid_label = _("Đã thu") if is_receivable else _("Đã trả")
	out_label = _("Còn phải thu") if is_receivable else _("Còn phải trả")
	return [
		{"fieldname": "contract", "label": _("Hợp đồng"), "fieldtype": "Link", "options": "Blanket Order", "width": 150},
		{"fieldname": "invoice", "label": _("Số hóa đơn"), "fieldtype": "Link", "options": invoice_doctype, "width": 170},
		{"fieldname": "posting_date", "label": _("Ngày HĐ"), "fieldtype": "Date", "width": 100},
		{"fieldname": "due_date", "label": _("Hạn thanh toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "party", "label": party_label, "fieldtype": "Link", "options": party_options, "width": 140},
		{"fieldname": "party_name", "label": _("Tên {0}").format(party_label.lower()), "fieldtype": "Data", "width": 170},
		{"fieldname": "gia_tri", "label": _("Giá trị (phần HĐ)"), "fieldtype": "Currency", "options": "currency", "width": 145},
		{"fieldname": "da_tt", "label": paid_label, "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "con_lai", "label": out_label, "fieldtype": "Currency", "options": "currency", "width": 145},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _fetch(filters, sql):
	params = {"company": filters.company}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and inv.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and inv.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("blanket_order"):
		conditions += " and oi.blanket_order = %(blanket_order)s"
		params["blanket_order"] = filters.blanket_order
	return frappe.db.sql(sql.format(conditions=conditions), params, as_dict=1)


def _alloc(r):
	"""Phân bổ giá trị/còn nợ hóa đơn về phần thuộc hợp đồng theo tỷ trọng net."""
	inv_net = flt(r.inv_net)
	w = (flt(r.chain_amount) / inv_net) if inv_net else 0.0
	gia_tri = flt(r.grand_total) * w
	con_lai = flt(r.outstanding) * w
	return gia_tri, con_lai


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	if filters.side == "both":
		agg = {}
		for sql, key in ((RECEIVABLE_SQL, "phai_thu"), (PAYABLE_SQL, "phai_tra")):
			for r in _fetch(filters, sql):
				_gia_tri, con_lai = _alloc(r)
				row = agg.setdefault(
					r.contract, {"contract": r.contract, "party_name": r.party_name, "phai_thu": 0.0, "phai_tra": 0.0}
				)
				row[key] += con_lai
		data = []
		t_thu = t_tra = 0.0
		for contract in sorted(agg.keys()):
			row = agg[contract]
			row["rong"] = row["phai_thu"] - row["phai_tra"]
			row["currency"] = currency
			data.append(row)
			t_thu += row["phai_thu"]
			t_tra += row["phai_tra"]
		if data:
			data.append(
				{
					"party_name": _("TỔNG CỘNG"),
					"phai_thu": t_thu,
					"phai_tra": t_tra,
					"rong": t_thu - t_tra,
					"currency": currency,
					"bold": 1,
				}
			)
		return data

	sql = RECEIVABLE_SQL if filters.side == "receivable" else PAYABLE_SQL
	data = []
	t_gia_tri = t_con_lai = 0.0
	for r in _fetch(filters, sql):
		gia_tri, con_lai = _alloc(r)
		data.append(
			{
				"contract": r.contract,
				"invoice": r.invoice,
				"posting_date": r.posting_date,
				"due_date": r.due_date,
				"party": r.party,
				"party_name": r.party_name,
				"gia_tri": gia_tri,
				"da_tt": gia_tri - con_lai,
				"con_lai": con_lai,
				"currency": currency,
			}
		)
		t_gia_tri += gia_tri
		t_con_lai += con_lai

	if data:
		data.append(
			{
				"party_name": _("TỔNG CỘNG"),
				"gia_tri": t_gia_tri,
				"da_tt": t_gia_tri - t_con_lai,
				"con_lai": t_con_lai,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
