# -*- coding: utf-8 -*-
"""Đối chiếu nhập xuất kho giữa chi nhánh — MISA mục 7 "NXK giữa chi nhánh".

Tổng NHẬP - XUẤT - TỒN theo TỪNG COMPANY (chi nhánh/công ty con) trên cùng site,
1 dòng / 1 company: Tồn đầu (SL/GT) | Nhập (SL/GT) | Xuất (SL/GT) | Tồn cuối (SL/GT)
+ dòng TỔNG CỘNG toàn hệ thống. Dùng soát chéo luân chuyển hàng giữa các chi nhánh
(bán nội bộ: xuất chi nhánh A phải khớp nhập chi nhánh B về giá trị).
Nguồn: Stock Ledger Entry (is_cancelled = 0) gộp theo company — KHÔNG lọc company
(bản chất multi-company); tùy chọn item_code.
GHI CHÚ: SL cộng gộp nhiều item — cột GT là số đối chiếu chính.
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
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "company", "label": _("Chi nhánh / Công ty"), "fieldtype": "Link", "options": "Company", "width": 220},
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
	if filters.get("item_code"):
		conditions += " and sle.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	return conditions


def get_opening(filters):
	if not filters.get("from_date"):
		return {}
	params = {"from_date": filters.from_date}
	conditions = _extra_conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select sle.company,
			ifnull(sum(sle.actual_qty), 0) as qty,
			ifnull(sum(sle.stock_value_difference), 0) as val
		from `tabStock Ledger Entry` sle
		where sle.is_cancelled = 0
			and sle.posting_date < %(from_date)s
			{conditions}
		group by sle.company
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.company: (flt(r.qty), flt(r.val)) for r in rows}


def get_movement(filters):
	params = {}
	conditions = _extra_conditions(filters, params)
	if filters.get("from_date"):
		conditions += " and sle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and sle.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	rows = frappe.db.sql(
		"""
		select sle.company,
			sum(if(sle.actual_qty > 0, sle.actual_qty, 0)) as in_qty,
			sum(if(sle.actual_qty > 0, sle.stock_value_difference, 0)) as in_val,
			sum(if(sle.actual_qty < 0, -sle.actual_qty, 0)) as out_qty,
			sum(if(sle.actual_qty < 0, -sle.stock_value_difference, 0)) as out_val
		from `tabStock Ledger Entry` sle
		where sle.is_cancelled = 0
			{conditions}
		group by sle.company
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {
		r.company: (flt(r.in_qty), flt(r.in_val), flt(r.out_qty), flt(r.out_val)) for r in rows
	}


def get_data(filters):
	openings = get_opening(filters)
	movements = get_movement(filters)
	companies = set(openings) | set(movements)

	currencies = {}
	for c in companies:
		currencies[c] = frappe.get_cached_value("Company", c, "default_currency")

	data = []
	tot = {f: 0.0 for f in FIELDS}
	for company in sorted(companies):
		open_qty, open_val = openings.get(company, (0.0, 0.0))
		in_qty, in_val, out_qty, out_val = movements.get(company, (0.0, 0.0, 0.0, 0.0))
		close_qty = open_qty + in_qty - out_qty
		close_val = open_val + in_val - out_val
		if not any([open_qty, open_val, in_qty, in_val, out_qty, out_val]):
			continue
		vals = {
			"open_qty": open_qty, "open_val": open_val,
			"in_qty": in_qty, "in_val": in_val,
			"out_qty": out_qty, "out_val": out_val,
			"close_qty": close_qty, "close_val": close_val,
		}
		row = {"company": company, "currency": currencies.get(company)}
		row.update(vals)
		data.append(row)
		for f in FIELDS:
			tot[f] += vals[f]

	if data:
		total_row = {"company": _("TỔNG CỘNG"), "currency": data[0]["currency"], "bold": 1}
		total_row.update(tot)
		data.append(total_row)
	return data
