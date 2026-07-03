# -*- coding: utf-8 -*-
"""Tổng hợp tồn kho (Nhập - Xuất - Tồn) — 1 dòng / 1 Item.

Nguồn BA: 05_Report_Specification.md mục H1 "Báo cáo tổng hợp tồn kho".
Cột: Mã hàng | Tên hàng | ĐVT | Tồn đầu (SL/GT) | Nhập (SL/GT) | Xuất (SL/GT) | Tồn cuối (SL/GT).
Nguồn: Stock Ledger Entry (is_cancelled = 0), gộp theo item_code; lọc company +
from_date/to_date + tùy chọn warehouse + item.
"""

import frappe
from frappe import _
from frappe.utils import flt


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
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 220},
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
	"""Tồn đầu kỳ theo item = lũy kế trước from_date. Trả dict {item: (qty, val)}."""
	if not filters.get("from_date"):
		return {}
	params = {"company": filters.company, "from_date": filters.from_date}
	conditions = _extra_conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select sle.item_code,
			ifnull(sum(sle.actual_qty), 0) as qty,
			ifnull(sum(sle.stock_value_difference), 0) as val
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.posting_date < %(from_date)s
			{conditions}
		group by sle.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.item_code: (flt(r.qty), flt(r.val)) for r in rows}


def get_movement(filters):
	"""Nhập/Xuất trong kỳ theo item. Trả dict {item: (in_qty, in_val, out_qty, out_val)}."""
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
		select sle.item_code,
			sum(if(sle.actual_qty > 0, sle.actual_qty, 0)) as in_qty,
			sum(if(sle.actual_qty > 0, sle.stock_value_difference, 0)) as in_val,
			sum(if(sle.actual_qty < 0, -sle.actual_qty, 0)) as out_qty,
			sum(if(sle.actual_qty < 0, -sle.stock_value_difference, 0)) as out_val
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			{conditions}
		group by sle.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {
		r.item_code: (flt(r.in_qty), flt(r.in_val), flt(r.out_qty), flt(r.out_val)) for r in rows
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

	items = set(openings) | set(movements)
	meta = get_item_meta(items)

	data = []
	tot = {"open_qty": 0.0, "open_val": 0.0, "in_qty": 0.0, "in_val": 0.0, "out_qty": 0.0, "out_val": 0.0, "close_qty": 0.0, "close_val": 0.0}
	for item in sorted(items):
		open_qty, open_val = openings.get(item, (0.0, 0.0))
		in_qty, in_val, out_qty, out_val = movements.get(item, (0.0, 0.0, 0.0, 0.0))
		close_qty = open_qty + in_qty - out_qty
		close_val = open_val + in_val - out_val
		if not any([open_qty, open_val, in_qty, in_val, out_qty, out_val]):
			continue
		item_name, uom = meta.get(item, (item, ""))
		data.append(
			{
				"item_code": item,
				"item_name": item_name,
				"uom": uom,
				"open_qty": open_qty or None,
				"open_val": open_val or None,
				"in_qty": in_qty or None,
				"in_val": in_val or None,
				"out_qty": out_qty or None,
				"out_val": out_val or None,
				"close_qty": close_qty or None,
				"close_val": close_val or None,
				"currency": currency,
			}
		)
		tot["open_qty"] += open_qty
		tot["open_val"] += open_val
		tot["in_qty"] += in_qty
		tot["in_val"] += in_val
		tot["out_qty"] += out_qty
		tot["out_val"] += out_val
		tot["close_qty"] += close_qty
		tot["close_val"] += close_val

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"open_qty": tot["open_qty"],
				"open_val": tot["open_val"],
				"in_qty": tot["in_qty"],
				"in_val": tot["in_val"],
				"out_qty": tot["out_qty"],
				"out_val": tot["out_val"],
				"close_qty": tot["close_qty"],
				"close_val": tot["close_val"],
				"currency": currency,
				"bold": 1,
			}
		)
	return data
