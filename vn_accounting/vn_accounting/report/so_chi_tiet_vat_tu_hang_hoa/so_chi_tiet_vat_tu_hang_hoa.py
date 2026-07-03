# -*- coding: utf-8 -*-
"""Sổ chi tiết vật tư hàng hóa (S10-DN, Thông tư 200) — Script Report trên Stock Ledger Entry.

Nguồn BA: 05_Report_Specification.md mục H5 "Sổ chi tiết vật tư hàng hóa".
Cột: Ngày | Số chứng từ | Diễn giải | Nhập (SL/Giá trị) | Xuất (SL/Giá trị) | Tồn (SL/Giá trị),
theo từng Item (bắt buộc chọn Item). Tồn lũy kế chạy dồn từ tồn đầu kỳ.
Nguồn: Stock Ledger Entry (is_cancelled = 0) filter item_code (+ warehouse tùy chọn).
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
	if not filters.get("item_code"):
		frappe.throw(_("Vui lòng chọn Mã hàng"))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 130},
		{"fieldname": "warehouse", "label": _("Kho"), "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"fieldname": "in_qty", "label": _("SL nhập"), "fieldtype": "Float", "width": 100},
		{"fieldname": "in_val", "label": _("Giá trị nhập"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "out_qty", "label": _("SL xuất"), "fieldtype": "Float", "width": 100},
		{"fieldname": "out_val", "label": _("Giá trị xuất"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "bal_qty", "label": _("SL tồn"), "fieldtype": "Float", "width": 100},
		{"fieldname": "bal_val", "label": _("Giá trị tồn"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _warehouse_condition(filters, params):
	if filters.get("warehouse"):
		params["warehouse"] = filters.warehouse
		return " and sle.warehouse = %(warehouse)s"
	return ""


def get_opening(filters):
	"""Tồn đầu kỳ (SL, giá trị) = lũy kế trước from_date."""
	if not filters.get("from_date"):
		return 0.0, 0.0
	params = {"company": filters.company, "item_code": filters.item_code, "from_date": filters.from_date}
	wh = _warehouse_condition(filters, params)
	rows = frappe.db.sql(
		"""
		select ifnull(sum(sle.actual_qty), 0) as qty, ifnull(sum(sle.stock_value_difference), 0) as val
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.item_code = %(item_code)s
			and sle.is_cancelled = 0
			and sle.posting_date < %(from_date)s
			{wh}
		""".format(wh=wh),
		params,
		as_dict=1,
	)
	if rows:
		return flt(rows[0].qty), flt(rows[0].val)
	return 0.0, 0.0


def get_entries(filters):
	params = {"company": filters.company, "item_code": filters.item_code}
	conditions = _warehouse_condition(filters, params)
	if filters.get("from_date"):
		conditions += " and sle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and sle.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	return frappe.db.sql(
		"""
		select sle.posting_date, sle.voucher_type, sle.voucher_no, sle.warehouse,
			ifnull(sle.actual_qty, 0) as actual_qty,
			ifnull(sle.stock_value_difference, 0) as stock_value_difference
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.item_code = %(item_code)s
			and sle.is_cancelled = 0
			{conditions}
		order by sle.posting_date asc, sle.posting_time asc, sle.creation asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	open_qty, open_val = get_opening(filters)
	entries = get_entries(filters)

	data = [
		{
			"voucher_type": _("Số dư đầu kỳ"),
			"bal_qty": open_qty,
			"bal_val": open_val,
			"currency": currency,
			"bold": 1,
		}
	]

	bal_qty = open_qty
	bal_val = open_val
	t_in_qty = t_in_val = t_out_qty = t_out_val = 0.0
	for sle in entries:
		qty = flt(sle.actual_qty)
		val = flt(sle.stock_value_difference)
		in_qty = qty if qty > 0 else 0.0
		in_val = val if qty > 0 else 0.0
		out_qty = -qty if qty < 0 else 0.0
		out_val = -val if qty < 0 else 0.0
		bal_qty += qty
		bal_val += val
		t_in_qty += in_qty
		t_in_val += in_val
		t_out_qty += out_qty
		t_out_val += out_val
		data.append(
			{
				"posting_date": sle.posting_date,
				"voucher_type": sle.voucher_type,
				"voucher_no": sle.voucher_no,
				"warehouse": sle.warehouse,
				"in_qty": in_qty or None,
				"in_val": in_val or None,
				"out_qty": out_qty or None,
				"out_val": out_val or None,
				"bal_qty": bal_qty,
				"bal_val": bal_val,
				"currency": currency,
			}
		)

	data.append(
		{
			"voucher_type": _("Cộng phát sinh trong kỳ — Tồn cuối kỳ"),
			"in_qty": t_in_qty,
			"in_val": t_in_val,
			"out_qty": t_out_qty,
			"out_val": t_out_val,
			"bal_qty": bal_qty,
			"bal_val": bal_val,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
