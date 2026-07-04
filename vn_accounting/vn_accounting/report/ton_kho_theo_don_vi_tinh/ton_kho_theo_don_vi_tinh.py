# -*- coding: utf-8 -*-
"""Tồn kho theo đơn vị tính — MISA mục 7 "tồn theo nhiều ĐVT" (mức CƠ BẢN).

Tồn cuối kỳ theo item, hiển thị THEO TỪNG ĐVT khai báo trong Item (bảng con
`uoms` — UOM Conversion Detail): mỗi item × mỗi ĐVT là 1 dòng, gồm hệ số quy đổi
và SL quy đổi = SL tồn (stock_uom) / conversion_factor. Dòng ĐVT chính
(stock_uom, hệ số 1) luôn có mặt.
Nguồn: Stock Ledger Entry (is_cancelled = 0) lũy kế đến to_date; lọc company +
to_date + tùy chọn warehouse + item_code.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()


def get_columns():
	return [
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "stock_uom", "label": _("ĐVT chính"), "fieldtype": "Data", "width": 90},
		{"fieldname": "stock_qty", "label": _("SL tồn (ĐVT chính)"), "fieldtype": "Float", "width": 130},
		{"fieldname": "uom", "label": _("ĐVT quy đổi"), "fieldtype": "Link", "options": "UOM", "width": 110},
		{"fieldname": "conversion_factor", "label": _("Hệ số quy đổi"), "fieldtype": "Float", "width": 110},
		{"fieldname": "uom_qty", "label": _("SL theo ĐVT quy đổi"), "fieldtype": "Float", "width": 140},
	]


def get_balance(filters):
	"""Tồn cuối theo item = lũy kế actual_qty đến hết to_date."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("warehouse"):
		conditions += " and sle.warehouse = %(warehouse)s"
		params["warehouse"] = filters.warehouse
	if filters.get("item_code"):
		conditions += " and sle.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	rows = frappe.db.sql(
		"""
		select sle.item_code, ifnull(sum(sle.actual_qty), 0) as qty
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.posting_date <= %(to_date)s
			{conditions}
		group by sle.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.item_code: flt(r.qty) for r in rows if flt(r.qty)}


def get_uoms(items):
	"""ĐVT quy đổi khai báo trong Item (bảng con uoms). {item: [(uom, factor), ...]}"""
	if not items:
		return {}
	rows = frappe.db.sql(
		"""
		select ucd.parent, ucd.uom, ucd.conversion_factor
		from `tabUOM Conversion Detail` ucd
		where ucd.parenttype = 'Item' and ucd.parent in %(items)s
		order by ucd.parent, ucd.idx
		""",
		{"items": tuple(items)},
		as_dict=1,
	)
	out = {}
	for r in rows:
		out.setdefault(r.parent, []).append((r.uom, flt(r.conversion_factor)))
	return out


def get_item_meta(items):
	if not items:
		return {}
	rows = frappe.get_all(
		"Item",
		filters={"name": ["in", list(items)]},
		fields=["name", "item_name", "stock_uom"],
	)
	return {r["name"]: (r.get("item_name") or r["name"], r.get("stock_uom") or "") for r in rows}


def get_data(filters):
	balances = get_balance(filters)
	meta = get_item_meta(set(balances))
	uoms = get_uoms(set(balances))

	data = []
	for item in sorted(balances):
		stock_qty = balances[item]
		item_name, stock_uom = meta.get(item, (item, ""))
		# dòng ĐVT chính luôn hiện; các ĐVT quy đổi khác lấy từ bảng con
		conversions = [(stock_uom, 1.0)]
		for uom, factor in uoms.get(item, []):
			if uom != stock_uom and flt(factor):
				conversions.append((uom, flt(factor)))
		first = True
		for uom, factor in conversions:
			data.append(
				{
					"item_code": item if first else None,
					"item_name": item_name if first else None,
					"stock_uom": stock_uom if first else None,
					"stock_qty": stock_qty if first else None,
					"uom": uom,
					"conversion_factor": factor,
					"uom_qty": stock_qty / factor if factor else None,
				}
			)
			first = False
	return data
