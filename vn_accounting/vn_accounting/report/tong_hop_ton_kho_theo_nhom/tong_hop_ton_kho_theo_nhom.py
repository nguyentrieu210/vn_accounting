# -*- coding: utf-8 -*-
"""Tổng hợp tồn kho theo nhóm vật tư hàng hóa — MISA mục 7 "tồn theo nhóm VTHH".

1 dòng / 1 Item Group: Tồn đầu (SL/GT) | Nhập (SL/GT) | Xuất (SL/GT) | Tồn cuối (SL/GT).
Nguồn: Stock Ledger Entry (is_cancelled = 0) join Item lấy item_group; lọc company +
from_date/to_date + tùy chọn warehouse + item_group.
GHI CHÚ: SL cộng gộp nhiều item (có thể khác ĐVT) — cột SL mang tính tham khảo,
GT (giá trị) là số đối chiếu chính.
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
		{"fieldname": "item_group", "label": _("Nhóm VTHH"), "fieldtype": "Link", "options": "Item Group", "width": 200},
		{"fieldname": "open_qty", "label": _("SL tồn đầu"), "fieldtype": "Float", "width": 100},
		{"fieldname": "open_val", "label": _("GT tồn đầu"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "in_qty", "label": _("SL nhập"), "fieldtype": "Float", "width": 100},
		{"fieldname": "in_val", "label": _("GT nhập"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "out_qty", "label": _("SL xuất"), "fieldtype": "Float", "width": 100},
		{"fieldname": "out_val", "label": _("GT xuất"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "close_qty", "label": _("SL tồn cuối"), "fieldtype": "Float", "width": 100},
		{"fieldname": "close_val", "label": _("GT tồn cuối"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _extra_conditions(filters, params):
	conditions = ""
	if filters.get("warehouse"):
		conditions += " and sle.warehouse = %(warehouse)s"
		params["warehouse"] = filters.warehouse
	if filters.get("item_group"):
		conditions += " and it.item_group = %(item_group)s"
		params["item_group"] = filters.item_group
	return conditions


def get_opening(filters):
	if not filters.get("from_date"):
		return {}
	params = {"company": filters.company, "from_date": filters.from_date}
	conditions = _extra_conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select it.item_group,
			ifnull(sum(sle.actual_qty), 0) as qty,
			ifnull(sum(sle.stock_value_difference), 0) as val
		from `tabStock Ledger Entry` sle
		inner join `tabItem` it on it.name = sle.item_code
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.posting_date < %(from_date)s
			{conditions}
		group by it.item_group
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.item_group: (flt(r.qty), flt(r.val)) for r in rows}


def get_movement(filters):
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
		select it.item_group,
			sum(if(sle.actual_qty > 0, sle.actual_qty, 0)) as in_qty,
			sum(if(sle.actual_qty > 0, sle.stock_value_difference, 0)) as in_val,
			sum(if(sle.actual_qty < 0, -sle.actual_qty, 0)) as out_qty,
			sum(if(sle.actual_qty < 0, -sle.stock_value_difference, 0)) as out_val
		from `tabStock Ledger Entry` sle
		inner join `tabItem` it on it.name = sle.item_code
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			{conditions}
		group by it.item_group
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {
		r.item_group: (flt(r.in_qty), flt(r.in_val), flt(r.out_qty), flt(r.out_val)) for r in rows
	}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = get_opening(filters)
	movements = get_movement(filters)

	groups = set(openings) | set(movements)
	data = []
	tot = {"open_qty": 0.0, "open_val": 0.0, "in_qty": 0.0, "in_val": 0.0, "out_qty": 0.0, "out_val": 0.0, "close_qty": 0.0, "close_val": 0.0}
	for group in sorted(groups):
		open_qty, open_val = openings.get(group, (0.0, 0.0))
		in_qty, in_val, out_qty, out_val = movements.get(group, (0.0, 0.0, 0.0, 0.0))
		close_qty = open_qty + in_qty - out_qty
		close_val = open_val + in_val - out_val
		if not any([open_qty, open_val, in_qty, in_val, out_qty, out_val]):
			continue
		data.append(
			{
				"item_group": group,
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
		total_row = {"item_group": _("TỔNG CỘNG"), "currency": currency, "bold": 1}
		total_row.update(tot)
		data.append(total_row)
	return data
