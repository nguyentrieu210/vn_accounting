# -*- coding: utf-8 -*-
"""Nhập xuất tồn trên nhiều kho — MISA mục 7 "NXT trên nhiều kho".

NXT từng kho × từng item: KHO làm NHÓM DÒNG (dòng header đậm cộng theo kho),
dưới là các item của kho đó. Cột: Tồn đầu (SL/GT) | Nhập (SL/GT) | Xuất (SL/GT)
| Tồn cuối (SL/GT). Nguồn: Stock Ledger Entry (is_cancelled = 0), gộp theo
(warehouse, item_code); lọc company + from_date/to_date + tùy chọn warehouse + item.
"""

import frappe
from frappe import _
from frappe.utils import flt


FIELDS = ["open_qty", "open_val", "in_qty", "in_val", "out_qty", "out_val", "close_qty", "close_val"]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "warehouse", "label": _("Kho"), "fieldtype": "Data", "width": 200},
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "uom", "label": _("ĐVT"), "fieldtype": "Data", "width": 70},
		{"fieldname": "open_qty", "label": _("SL tồn đầu"), "fieldtype": "Float", "width": 100},
		{"fieldname": "open_val", "label": _("GT tồn đầu"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "in_qty", "label": _("SL nhập"), "fieldtype": "Float", "width": 100},
		{"fieldname": "in_val", "label": _("GT nhập"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "out_qty", "label": _("SL xuất"), "fieldtype": "Float", "width": 100},
		{"fieldname": "out_val", "label": _("GT xuất"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "close_qty", "label": _("SL tồn cuối"), "fieldtype": "Float", "width": 100},
		{"fieldname": "close_val", "label": _("GT tồn cuối"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _extra_conditions(filters, params):
	conditions = ""
	if filters.get("warehouse"):
		conditions += " and sle.warehouse = %(warehouse)s"
		params["warehouse"] = filters.warehouse
	if filters.get("item_code"):
		conditions += " and sle.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	return conditions


def get_opening(filters):
	"""Tồn đầu theo (warehouse, item) = lũy kế trước from_date."""
	if not filters.get("from_date"):
		return {}
	params = {"company": filters.company, "from_date": filters.from_date}
	conditions = _extra_conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select sle.warehouse, sle.item_code,
			ifnull(sum(sle.actual_qty), 0) as qty,
			ifnull(sum(sle.stock_value_difference), 0) as val
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.posting_date < %(from_date)s
			{conditions}
		group by sle.warehouse, sle.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {(r.warehouse, r.item_code): (flt(r.qty), flt(r.val)) for r in rows}


def get_movement(filters):
	"""Nhập/Xuất trong kỳ theo (warehouse, item)."""
	params = {"company": filters.company}
	conditions = _extra_conditions(filters, params)
	if filters.get("from_date"):
		conditions += " and sle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and sle.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	rows = frappe.db.sql(
		"""
		select sle.warehouse, sle.item_code,
			sum(if(sle.actual_qty > 0, sle.actual_qty, 0)) as in_qty,
			sum(if(sle.actual_qty > 0, sle.stock_value_difference, 0)) as in_val,
			sum(if(sle.actual_qty < 0, -sle.actual_qty, 0)) as out_qty,
			sum(if(sle.actual_qty < 0, -sle.stock_value_difference, 0)) as out_val
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			{conditions}
		group by sle.warehouse, sle.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {
		(r.warehouse, r.item_code): (flt(r.in_qty), flt(r.in_val), flt(r.out_qty), flt(r.out_val))
		for r in rows
	}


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
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = get_opening(filters)
	movements = get_movement(filters)

	keys = set(openings) | set(movements)
	meta = get_item_meta({item for (_wh, item) in keys})

	# gom theo kho
	per_wh = {}
	for wh, item in keys:
		per_wh.setdefault(wh, []).append(item)

	data = []
	grand = {f: 0.0 for f in FIELDS}
	for wh in sorted(per_wh):
		wh_rows = []
		wh_tot = {f: 0.0 for f in FIELDS}
		for item in sorted(per_wh[wh]):
			open_qty, open_val = openings.get((wh, item), (0.0, 0.0))
			in_qty, in_val, out_qty, out_val = movements.get((wh, item), (0.0, 0.0, 0.0, 0.0))
			close_qty = open_qty + in_qty - out_qty
			close_val = open_val + in_val - out_val
			if not any([open_qty, open_val, in_qty, in_val, out_qty, out_val]):
				continue
			item_name, uom = meta.get(item, (item, ""))
			vals = {
				"open_qty": open_qty, "open_val": open_val,
				"in_qty": in_qty, "in_val": in_val,
				"out_qty": out_qty, "out_val": out_val,
				"close_qty": close_qty, "close_val": close_val,
			}
			row = {
				"item_code": item,
				"item_name": item_name,
				"uom": uom,
				"currency": currency,
				"indent": 1,
			}
			row.update({f: (vals[f] or None) for f in FIELDS})
			wh_rows.append(row)
			for f in FIELDS:
				wh_tot[f] += vals[f]
		if not wh_rows:
			continue
		header = {"warehouse": wh, "currency": currency, "bold": 1, "indent": 0}
		header.update(wh_tot)
		data.append(header)
		data.extend(wh_rows)
		for f in FIELDS:
			grand[f] += wh_tot[f]

	if data:
		total_row = {"warehouse": _("TỔNG CỘNG"), "currency": currency, "bold": 1}
		total_row.update(grand)
		data.append(total_row)
	return data
