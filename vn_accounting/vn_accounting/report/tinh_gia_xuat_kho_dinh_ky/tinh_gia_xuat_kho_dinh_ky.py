# -*- coding: utf-8 -*-
"""Bảng tính giá xuất kho định kỳ — Bình quân gia quyền CẢ KỲ (cuối kỳ).

MISA "Tính giá xuất kho". ERPNext ghi giá vốn theo bình quân DI ĐỘNG (moving
average) tại từng lần xuất. Kế toán VN thường dùng bình quân gia quyền CẢ KỲ:

    Đơn giá BQGQ = (Giá trị tồn đầu kỳ + Giá trị nhập trong kỳ)
                   / (SL tồn đầu kỳ + SL nhập trong kỳ)

Báo cáo này TÍNH lại đơn giá BQGQ cả kỳ cho mỗi (Mã hàng, Kho), suy ra giá trị
xuất theo BQGQ và SO SÁNH với giá vốn ĐÃ GHI trên sổ (tổng -stock_value_difference
của các dòng xuất) để thấy chênh lệch.

⚠️ CHỈ HIỂN THỊ — read-only. KHÔNG repost, KHÔNG sửa Stock Ledger Entry / valuation.
Nguồn: Stock Ledger Entry (is_cancelled = 0), gộp theo (item_code, warehouse).
Khuôn Script Report giống the_kho / tong_hop_ton_kho.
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
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "warehouse", "label": _("Kho"), "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"fieldname": "open_qty", "label": _("SL tồn đầu"), "fieldtype": "Float", "width": 100},
		{"fieldname": "open_val", "label": _("GT tồn đầu"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "in_qty", "label": _("SL nhập kỳ"), "fieldtype": "Float", "width": 100},
		{"fieldname": "in_val", "label": _("GT nhập kỳ"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "avg_rate", "label": _("Đơn giá BQGQ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "out_qty", "label": _("SL xuất kỳ"), "fieldtype": "Float", "width": 100},
		{"fieldname": "out_val_bqgq", "label": _("Giá trị xuất BQGQ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "out_val_booked", "label": _("Giá vốn đã ghi"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "diff", "label": _("Chênh lệch"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _warehouse_condition(filters, params):
	if filters.get("warehouse"):
		params["warehouse"] = filters.warehouse
		return " and sle.warehouse = %(warehouse)s"
	return ""


def get_opening(filters):
	"""Tồn đầu kỳ theo (item, warehouse) = lũy kế trước from_date.
	Trả dict {(item, warehouse): (qty, val)}."""
	params = {"company": filters.company, "from_date": filters.from_date}
	conditions = _warehouse_condition(filters, params)
	rows = frappe.db.sql(
		"""
		select sle.item_code, sle.warehouse,
			ifnull(sum(sle.actual_qty), 0) as qty,
			ifnull(sum(sle.stock_value_difference), 0) as val
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.posting_date < %(from_date)s
			{conditions}
		group by sle.item_code, sle.warehouse
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {(r.item_code, r.warehouse): (flt(r.qty), flt(r.val)) for r in rows}


def get_movement(filters):
	"""Nhập/Xuất trong kỳ theo (item, warehouse).
	Trả dict {(item, warehouse): (in_qty, in_val, out_qty, out_val_booked)}.

	- in_val   = tổng stock_value_difference dòng nhập (actual_qty > 0).
	- out_val_booked = tổng -stock_value_difference dòng xuất (actual_qty < 0),
	  tức GIÁ VỐN ĐÃ GHI trên sổ (theo bình quân di động của ERPNext)."""
	params = {
		"company": filters.company,
		"from_date": filters.from_date,
		"to_date": filters.to_date,
	}
	conditions = _warehouse_condition(filters, params)
	rows = frappe.db.sql(
		"""
		select sle.item_code, sle.warehouse,
			sum(if(sle.actual_qty > 0, sle.actual_qty, 0)) as in_qty,
			sum(if(sle.actual_qty > 0, sle.stock_value_difference, 0)) as in_val,
			sum(if(sle.actual_qty < 0, -sle.actual_qty, 0)) as out_qty,
			sum(if(sle.actual_qty < 0, -sle.stock_value_difference, 0)) as out_val_booked
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.posting_date >= %(from_date)s
			and sle.posting_date <= %(to_date)s
			{conditions}
		group by sle.item_code, sle.warehouse
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {
		(r.item_code, r.warehouse): (
			flt(r.in_qty),
			flt(r.in_val),
			flt(r.out_qty),
			flt(r.out_val_booked),
		)
		for r in rows
	}


def get_item_meta(items):
	if not items:
		return {}
	rows = frappe.get_all(
		"Item",
		filters={"name": ["in", list(items)]},
		fields=["name", "item_name"],
	)
	return {r["name"]: (r.get("item_name") or r["name"]) for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = get_opening(filters)
	movements = get_movement(filters)

	keys = set(openings) | set(movements)
	item_codes = {k[0] for k in keys}
	meta = get_item_meta(item_codes)

	data = []
	tot = {
		"open_qty": 0.0, "open_val": 0.0, "in_qty": 0.0, "in_val": 0.0,
		"out_qty": 0.0, "out_val_bqgq": 0.0, "out_val_booked": 0.0, "diff": 0.0,
	}
	for item_code, warehouse in sorted(keys):
		open_qty, open_val = openings.get((item_code, warehouse), (0.0, 0.0))
		in_qty, in_val, out_qty, out_val_booked = movements.get(
			(item_code, warehouse), (0.0, 0.0, 0.0, 0.0)
		)

		# Đơn giá bình quân gia quyền CẢ KỲ.
		avail_qty = open_qty + in_qty
		avail_val = open_val + in_val
		avg_rate = flt(avail_val / avail_qty) if avail_qty else 0.0

		# Giá trị xuất theo BQGQ.
		out_val_bqgq = flt(out_qty) * avg_rate
		diff = out_val_bqgq - out_val_booked

		# Bỏ dòng hoàn toàn trống.
		if not any([open_qty, open_val, in_qty, in_val, out_qty, out_val_booked]):
			continue

		item_name = meta.get(item_code, item_code)
		data.append(
			{
				"item_code": item_code,
				"item_name": item_name,
				"warehouse": warehouse,
				"open_qty": open_qty or None,
				"open_val": open_val or None,
				"in_qty": in_qty or None,
				"in_val": in_val or None,
				"avg_rate": avg_rate or None,
				"out_qty": out_qty or None,
				"out_val_bqgq": out_val_bqgq or None,
				"out_val_booked": out_val_booked or None,
				"diff": diff or None,
				"currency": currency,
			}
		)
		tot["open_qty"] += open_qty
		tot["open_val"] += open_val
		tot["in_qty"] += in_qty
		tot["in_val"] += in_val
		tot["out_qty"] += out_qty
		tot["out_val_bqgq"] += out_val_bqgq
		tot["out_val_booked"] += out_val_booked
		tot["diff"] += diff

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"open_qty": tot["open_qty"],
				"open_val": tot["open_val"],
				"in_qty": tot["in_qty"],
				"in_val": tot["in_val"],
				"out_qty": tot["out_qty"],
				"out_val_bqgq": tot["out_val_bqgq"],
				"out_val_booked": tot["out_val_booked"],
				"diff": tot["diff"],
				"currency": currency,
				"bold": 1,
			}
		)
	return data
