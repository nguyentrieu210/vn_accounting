# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Tổng hợp nhập, xuất kho theo ĐỐI TƯỢNG TẬP HỢP CHI PHÍ.

Một report phủ 4 mẫu MISA (catalog mục 12) qua preset object_type: theo ĐTTHCP /
Công trình / Đơn hàng / Hợp đồng (Vietnam Cost Object.object_type).

Nguồn: `tabStock Entry Detail` join `tabStock Entry` (docstatus=1) trong kỳ, dòng
CÓ gắn dimension Đối tượng THCP (ưu tiên dimension dòng, fallback dimension phiếu).
Group theo (đối tượng, mặt hàng): SL/giá trị NHẬP = dòng có kho đích; SL/giá trị
XUẤT = dòng có kho nguồn (dòng chuyển kho nội bộ tính cả 2 vế — giá trị nhập =
giá trị xuất nên không lệch tổng chênh lệch). Giá trị = amount (fallback
basic_amount). v16 chặn aggregate trong get_all → frappe.db.sql tham số hóa.
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	company_currency,
	require_dimension,
	validate_dates,
	validate_object_type,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_dates(filters)
	validate_object_type(filters)
	require_dimension("Stock Entry", "Stock Entry Detail")
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	return [
		{"fieldname": "cost_object", "label": _("Đối tượng THCP"), "fieldtype": "Link", "options": "Vietnam Cost Object", "width": 140},
		{"fieldname": "cost_object_name", "label": _("Tên đối tượng"), "fieldtype": "Data", "width": 190},
		{"fieldname": "object_type", "label": _("Loại"), "fieldtype": "Data", "width": 100},
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "sl_nhap", "label": _("SL nhập"), "fieldtype": "Float", "width": 100},
		{"fieldname": "gt_nhap", "label": _("Giá trị nhập"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "sl_xuat", "label": _("SL xuất"), "fieldtype": "Float", "width": 100},
		{"fieldname": "gt_xuat", "label": _("Giá trị xuất"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	dim = f"ifnull(nullif(sed.{COST_OBJECT_FIELD}, ''), ifnull(se.{COST_OBJECT_FIELD}, ''))"
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and se.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("cost_object"):
		conditions += f" and {dim} = %(cost_object)s"
		params["cost_object"] = filters.cost_object
	join = ""
	if filters.get("object_type"):
		join = f"left join `tabVietnam Cost Object` vco on vco.name = {dim}"
		conditions += " and vco.object_type = %(object_type)s"
		params["object_type"] = filters.object_type

	return frappe.db.sql(
		f"""
		select {dim} as cost_object, sed.item_code, max(sed.item_name) as item_name,
			sum(case when ifnull(sed.t_warehouse, '') != '' then sed.qty else 0 end) as sl_nhap,
			sum(case when ifnull(sed.t_warehouse, '') != ''
				then ifnull(nullif(sed.amount, 0), sed.basic_amount) else 0 end) as gt_nhap,
			sum(case when ifnull(sed.s_warehouse, '') != '' then sed.qty else 0 end) as sl_xuat,
			sum(case when ifnull(sed.s_warehouse, '') != ''
				then ifnull(nullif(sed.amount, 0), sed.basic_amount) else 0 end) as gt_xuat
		from `tabStock Entry Detail` sed
		inner join `tabStock Entry` se on se.name = sed.parent
		{join}
		where se.docstatus = 1
			and se.company = %(company)s
			and se.posting_date <= %(to_date)s
			and {dim} != ''
			{conditions}
		group by {dim}, sed.item_code
		order by {dim}, sed.item_code
		""",
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = company_currency(filters.company)
	rows = get_rows(filters)
	codes = [r.cost_object for r in rows]
	info = {
		r["name"]: r
		for r in frappe.get_all(
			"Vietnam Cost Object",
			filters={"name": ("in", codes)},
			fields=["name", "object_name", "object_type"],
		)
	} if codes else {}

	data = []
	tot = {"sl_nhap": 0.0, "gt_nhap": 0.0, "sl_xuat": 0.0, "gt_xuat": 0.0}
	for r in rows:
		meta = info.get(r.cost_object) or {}
		row = {
			"cost_object": r.cost_object,
			"cost_object_name": meta.get("object_name") or r.cost_object,
			"object_type": meta.get("object_type"),
			"item_code": r.item_code,
			"item_name": r.item_name,
			"sl_nhap": flt(r.sl_nhap),
			"gt_nhap": flt(r.gt_nhap),
			"sl_xuat": flt(r.sl_xuat),
			"gt_xuat": flt(r.gt_xuat),
			"currency": currency,
		}
		data.append(row)
		for k in tot:
			tot[k] += row[k]

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"currency": currency,
				"bold": 1,
				**tot,
			}
		)
	return data
