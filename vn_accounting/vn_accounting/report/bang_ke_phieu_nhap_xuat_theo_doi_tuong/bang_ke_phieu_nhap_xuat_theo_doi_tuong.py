# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Bảng kê phiếu nhập, phiếu xuất kho theo ĐỐI TƯỢNG TẬP HỢP CHI PHÍ.

Một report phủ 4 mẫu MISA (catalog mục 12) qua preset object_type: theo ĐTTHCP /
Công trình / Đơn hàng / Hợp đồng (object_type của Vietnam Cost Object — không có
dimension riêng cho từng trục).

Nguồn: `tabStock Entry Detail` join `tabStock Entry` (docstatus=1) trong kỳ, dòng
CÓ gắn dimension Đối tượng THCP (ưu tiên dimension trên DÒNG, fallback dimension
trên PHIẾU — Accounting Dimension của ERPNext tạo field ở cả 2 cấp).
Loại dòng: có kho đích = Nhập, có kho nguồn = Xuất, có cả hai = Chuyển kho
(direction filter: nhap → mọi dòng có kho đích; xuat → mọi dòng có kho nguồn).
Giá trị = amount của dòng (giá trị điều chuyển gồm chi phí phân bổ, fallback
basic_amount). v16 chặn aggregate trong get_all → frappe.db.sql tham số hóa;
cột dimension là hằng ASCII code-owned.
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	company_currency,
	cost_object_names,
	require_dimension,
	validate_dates,
	validate_object_type,
)

DIRECTIONS = ("", "nhap", "xuat")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_dates(filters)
	validate_object_type(filters)
	if (filters.get("direction") or "") not in DIRECTIONS:
		frappe.throw(_("Chiều nhập/xuất không hợp lệ: {0}").format(frappe.bold(filters.direction)))
	require_dimension("Stock Entry", "Stock Entry Detail")
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	return [
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "stock_entry", "label": _("Số phiếu"), "fieldtype": "Link", "options": "Stock Entry", "width": 150},
		{"fieldname": "loai", "label": _("Loại"), "fieldtype": "Data", "width": 90},
		{"fieldname": "purpose", "label": _("Nghiệp vụ"), "fieldtype": "Data", "width": 140},
		{"fieldname": "cost_object", "label": _("Đối tượng THCP"), "fieldtype": "Link", "options": "Vietnam Cost Object", "width": 130},
		{"fieldname": "cost_object_name", "label": _("Tên đối tượng"), "fieldtype": "Data", "width": 160},
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 130},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 170},
		{"fieldname": "s_warehouse", "label": _("Kho xuất"), "fieldtype": "Link", "options": "Warehouse", "width": 130},
		{"fieldname": "t_warehouse", "label": _("Kho nhập"), "fieldtype": "Link", "options": "Warehouse", "width": 130},
		{"fieldname": "qty", "label": _("Số lượng"), "fieldtype": "Float", "width": 100},
		{"fieldname": "amount", "label": _("Giá trị"), "fieldtype": "Currency", "options": "currency", "width": 140},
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
	if filters.get("direction") == "nhap":
		conditions += " and ifnull(sed.t_warehouse, '') != ''"
	elif filters.get("direction") == "xuat":
		conditions += " and ifnull(sed.s_warehouse, '') != ''"
	join = ""
	if filters.get("object_type"):
		join = f"left join `tabVietnam Cost Object` vco on vco.name = {dim}"
		conditions += " and vco.object_type = %(object_type)s"
		params["object_type"] = filters.object_type

	return frappe.db.sql(
		f"""
		select se.posting_date, se.name as stock_entry, se.purpose,
			{dim} as cost_object,
			sed.item_code, sed.item_name, sed.s_warehouse, sed.t_warehouse,
			sed.qty, ifnull(nullif(sed.amount, 0), sed.basic_amount) as amount
		from `tabStock Entry Detail` sed
		inner join `tabStock Entry` se on se.name = sed.parent
		{join}
		where se.docstatus = 1
			and se.company = %(company)s
			and se.posting_date <= %(to_date)s
			and {dim} != ''
			{conditions}
		order by se.posting_date, se.name, sed.idx
		""",
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = company_currency(filters.company)
	rows = get_rows(filters)
	names = cost_object_names([r.cost_object for r in rows])

	data = []
	total_amount = 0.0
	for r in rows:
		if r.t_warehouse and r.s_warehouse:
			loai = _("Chuyển kho")
		elif r.t_warehouse:
			loai = _("Nhập")
		else:
			loai = _("Xuất")
		amount = flt(r.amount)
		data.append(
			{
				"posting_date": r.posting_date,
				"stock_entry": r.stock_entry,
				"loai": loai,
				"purpose": r.purpose,
				"cost_object": r.cost_object,
				"cost_object_name": names.get(r.cost_object),
				"item_code": r.item_code,
				"item_name": r.item_name,
				"s_warehouse": r.s_warehouse,
				"t_warehouse": r.t_warehouse,
				"qty": flt(r.qty),
				"amount": amount,
				"currency": currency,
			}
		)
		total_amount += amount

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"amount": total_amount,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
