# -*- coding: utf-8 -*-
"""Tồn kho trên nhiều kho (bảng chéo) — MISA mục 7 "tồn trên nhiều kho (bảng chéo)".

Bảng CHÉO item × warehouse: mỗi kho có SLE là 1 CỘT ĐỘNG (SL tồn cuối kỳ),
cột cuối = tổng tồn mọi kho. Tồn cuối = lũy kế actual_qty đến hết to_date.
Nguồn: Stock Ledger Entry (is_cancelled = 0), lọc company + to_date +
tùy chọn item_group / item_code.

Cột kho là fieldname máy sinh (wh_0, wh_1, ...) — label là tên kho thật;
KHÔNG nội suy tên kho vào SQL (chỉ group by cột cố định).
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	rows = get_rows(filters)
	warehouses = sorted({r.warehouse for r in rows})
	return get_columns(warehouses), get_data(filters, rows, warehouses)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()


def get_columns(warehouses):
	columns = [
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "uom", "label": _("ĐVT"), "fieldtype": "Data", "width": 70},
	]
	for idx, wh in enumerate(warehouses):
		columns.append(
			{"fieldname": "wh_%d" % idx, "label": wh, "fieldtype": "Float", "width": 120}
		)
	columns.append({"fieldname": "total_qty", "label": _("Tổng tồn"), "fieldtype": "Float", "width": 110})
	return columns


def get_rows(filters):
	"""Tồn cuối kỳ theo (item, warehouse) = lũy kế đến hết to_date."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("item_code"):
		conditions += " and sle.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	if filters.get("item_group"):
		conditions += " and it.item_group = %(item_group)s"
		params["item_group"] = filters.item_group
	return frappe.db.sql(
		"""
		select sle.item_code, sle.warehouse,
			ifnull(sum(sle.actual_qty), 0) as qty
		from `tabStock Ledger Entry` sle
		inner join `tabItem` it on it.name = sle.item_code
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.posting_date <= %(to_date)s
			{conditions}
		group by sle.item_code, sle.warehouse
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_item_meta(items):
	if not items:
		return {}
	rows = frappe.get_all(
		"Item",
		filters={"name": ["in", list(items)]},
		fields=["name", "item_name", "stock_uom"],
	)
	return {r["name"]: (r.get("item_name") or r["name"], r.get("stock_uom") or "") for r in rows}


def get_data(filters, rows, warehouses):
	wh_index = {wh: "wh_%d" % idx for idx, wh in enumerate(warehouses)}
	per_item = {}
	for r in rows:
		per_item.setdefault(r.item_code, {})[r.warehouse] = flt(r.qty)

	meta = get_item_meta(set(per_item))
	data = []
	tot = {f: 0.0 for f in wh_index.values()}
	tot_all = 0.0
	for item in sorted(per_item):
		qtys = per_item[item]
		total_qty = sum(qtys.values())
		# bỏ dòng đã hết tồn ở MỌI kho
		if not any(flt(q) for q in qtys.values()):
			continue
		item_name, uom = meta.get(item, (item, ""))
		row = {"item_code": item, "item_name": item_name, "uom": uom, "total_qty": total_qty}
		for wh, qty in qtys.items():
			fieldname = wh_index[wh]
			row[fieldname] = qty or None
			tot[fieldname] += qty
		data.append(row)
		tot_all += total_qty

	if data:
		total_row = {"item_name": _("TỔNG CỘNG"), "total_qty": tot_all, "bold": 1}
		total_row.update(tot)
		data.append(total_row)
	return data
