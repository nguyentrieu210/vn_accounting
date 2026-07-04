# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Bảng tính giá thành — đọc KẾT QUẢ engine giá thành (Vietnam Costing Period).

Khác nhóm sổ/thẻ đọc GL, bảng này đọc thẳng doctype Vietnam Costing Period
(docstatus=1 — kỳ đã ghi sổ) + child Vietnam Costing Period Line: mỗi dòng =
1 đối tượng THCP trong 1 kỳ với đúng số engine đã tính & hạch toán:
	Dở dang đầu kỳ | CP tập hợp trong kỳ | CP chung 627 phân bổ | Tổng chi phí
	| Giá thành kết chuyển (nghiệm thu 632 / nhập kho 155) | Dở dang còn lại
	| SL nhập kho | Giá thành đơn vị | Chế độ kết chuyển.

Lọc: company, kỳ (giao thoa from_date/to_date của kỳ tính giá thành với khoảng
lọc), 1 kỳ cụ thể, đối tượng, loại đối tượng, phương pháp tính giá thành.
frappe.db.sql tham số hóa (v16 chặn aggregate trong get_all).
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.costing_common import (
	company_currency,
	validate_dates,
	validate_object_type,
)

#: khớp options costing_method của Vietnam Costing Period
COSTING_METHODS = ("Giản đơn", "Hệ số, tỷ lệ", "Đơn hàng", "Công trình")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_dates(filters)
	validate_object_type(filters)
	method = (filters.get("costing_method") or "").strip()
	if method and method not in COSTING_METHODS:
		frappe.throw(_("Phương pháp tính giá thành không hợp lệ: {0}").format(frappe.bold(method)))
	filters.costing_method = method or None
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	return [
		{"fieldname": "costing_period", "label": _("Kỳ tính giá thành"), "fieldtype": "Link", "options": "Vietnam Costing Period", "width": 150},
		{"fieldname": "from_date", "label": _("Từ ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "to_date", "label": _("Đến ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "cost_object", "label": _("Đối tượng THCP"), "fieldtype": "Link", "options": "Vietnam Cost Object", "width": 130},
		{"fieldname": "cost_object_name", "label": _("Tên đối tượng"), "fieldtype": "Data", "width": 170},
		{"fieldname": "opening_wip", "label": _("Dở dang đầu kỳ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "period_cost", "label": _("CP tập hợp trong kỳ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "cp_chung", "label": _("CP chung phân bổ"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "tong_chi_phi", "label": _("Tổng chi phí"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "gia_thanh", "label": _("Giá thành kết chuyển"), "fieldtype": "Currency", "options": "currency", "width": 145},
		{"fieldname": "dd_con_lai", "label": _("Dở dang còn lại"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "so_luong", "label": _("SL nhập kho"), "fieldtype": "Float", "width": 95},
		{"fieldname": "unit_cost", "label": _("Giá thành đơn vị"), "fieldtype": "Currency", "options": "currency", "width": 125},
		{"fieldname": "che_do", "label": _("Chế độ kết chuyển"), "fieldtype": "Data", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		# kỳ tính giá thành GIAO khoảng lọc: p.to_date >= from lọc và p.from_date <= to lọc
		conditions += " and p.to_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("costing_period"):
		conditions += " and p.name = %(costing_period)s"
		params["costing_period"] = filters.costing_period
	if filters.get("costing_method"):
		conditions += " and ifnull(nullif(p.costing_method, ''), 'Giản đơn') = %(costing_method)s"
		params["costing_method"] = filters.costing_method
	if filters.get("cost_object"):
		conditions += " and l.cost_object = %(cost_object)s"
		params["cost_object"] = filters.cost_object
	join = ""
	if filters.get("object_type"):
		join = "left join `tabVietnam Cost Object` vco on vco.name = l.cost_object"
		conditions += " and vco.object_type = %(object_type)s"
		params["object_type"] = filters.object_type

	return frappe.db.sql(
		f"""
		select p.name as costing_period, p.from_date, p.to_date,
			l.cost_object, l.cost_object_name, l.opening_wip, l.period_cost,
			l.cp_chung_phan_bo, l.acceptance_value, l.so_luong_nhap, l.unit_cost,
			l.che_do_ket_chuyen
		from `tabVietnam Costing Period Line` l
		inner join `tabVietnam Costing Period` p on p.name = l.parent
		{join}
		where p.docstatus = 1
			and p.company = %(company)s
			and p.from_date <= %(to_date)s
			{conditions}
		order by p.from_date, p.name, l.idx
		""",
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = company_currency(filters.company)
	rows = get_rows(filters)

	data = []
	tot = {k: 0.0 for k in ("opening_wip", "period_cost", "cp_chung", "tong_chi_phi", "gia_thanh", "dd_con_lai")}
	for r in rows:
		opening = flt(r.opening_wip)
		period_cost = flt(r.period_cost)
		cp_chung = flt(r.cp_chung_phan_bo)
		tong = opening + period_cost + cp_chung
		gia_thanh = flt(r.acceptance_value)
		row = {
			"costing_period": r.costing_period,
			"from_date": r.from_date,
			"to_date": r.to_date,
			"cost_object": r.cost_object,
			"cost_object_name": r.cost_object_name or r.cost_object,
			"opening_wip": opening,
			"period_cost": period_cost,
			"cp_chung": cp_chung,
			"tong_chi_phi": tong,
			"gia_thanh": gia_thanh,
			"dd_con_lai": tong - gia_thanh,
			"so_luong": flt(r.so_luong_nhap),
			"unit_cost": flt(r.unit_cost),
			"che_do": r.che_do_ket_chuyen,
			"currency": currency,
		}
		data.append(row)
		for k in tot:
			tot[k] += row[k]

	if data:
		data.append(
			{
				"cost_object_name": _("TỔNG CỘNG"),
				"currency": currency,
				"bold": 1,
				**tot,
			}
		)
	return data
