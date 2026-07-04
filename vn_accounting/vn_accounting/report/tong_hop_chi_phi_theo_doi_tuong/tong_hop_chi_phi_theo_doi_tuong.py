# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Tổng hợp chi phí sản xuất, kinh doanh theo ĐỐI TƯỢNG TẬP HỢP CHI PHÍ.

Một report phủ 4 mẫu MISA (catalog mục 12) qua preset object_type: theo ĐTTHCP /
Công trình / Đơn hàng / Hợp đồng (Vietnam Cost Object.object_type — cùng cách
engine costing phân loại, không có dimension riêng cho từng trục).

Mỗi dòng = 1 đối tượng, khớp số học engine giá thành (api/costing.py):
	Dở dang đầu kỳ  = lũy kế Nợ − Có 154*/631* của đối tượng trước from_date
	CP 621/622/627  = Nợ − Có TK 621*/622*/627* gắn đối tượng trong kỳ (tham khảo
	                  cơ cấu — chi phí đã kết chuyển vào 154 sẽ đồng thời nằm ở PS 154)
	PS Nợ 154       = tổng Nợ 154*/631* trong kỳ (tập hợp + CP chung phân bổ)
	Kết chuyển      = tổng Có 154*/631* trong kỳ (nghiệm thu 632 / nhập kho 155)
	Dở dang cuối kỳ = đầu kỳ + PS Nợ − Kết chuyển

1 query duy nhất: conditional aggregation theo tiền tố account_number (leaf giải
bằng LIKE — COA TT99 nhiều TK group), group by dimension; v16 chặn aggregate
trong get_all → frappe.db.sql tham số hóa; cột dimension là hằng code-owned.
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	company_currency,
	object_type_join_condition,
	require_dimension,
	validate_dates,
	validate_object_type,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_dates(filters)
	validate_object_type(filters)
	if not filters.get("from_date"):
		frappe.throw(_("Vui lòng nhập Từ ngày."))
	require_dimension("GL Entry")
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	return [
		{"fieldname": "cost_object", "label": _("Đối tượng THCP"), "fieldtype": "Link", "options": "Vietnam Cost Object", "width": 140},
		{"fieldname": "cost_object_name", "label": _("Tên đối tượng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "object_type", "label": _("Loại"), "fieldtype": "Data", "width": 100},
		{"fieldname": "opening_wip", "label": _("Dở dang đầu kỳ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "cp_621", "label": _("NVL trực tiếp (621)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "cp_622", "label": _("Nhân công TT (622)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "cp_627", "label": _("CP SX chung (627)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "ps_no", "label": _("PS Nợ 154 trong kỳ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "ket_chuyen", "label": _("Kết chuyển (Có 154)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "closing_wip", "label": _("Dở dang cuối kỳ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	params = {
		"company": filters.company,
		"from_date": filters.from_date,
		"to_date": filters.to_date,
	}
	conditions = ""
	if filters.get("cost_object"):
		conditions += f" and gle.{COST_OBJECT_FIELD} = %(cost_object)s"
		params["cost_object"] = filters.cost_object
	join, cond = object_type_join_condition(filters, "gle", params)
	conditions += cond

	# Conditional aggregation theo tiền tố số hiệu TK — biểu thức cố định trong code
	return frappe.db.sql(
		f"""
		select gle.{COST_OBJECT_FIELD} as cost_object,
			sum(case when (acc.account_number like '154%%' or acc.account_number like '631%%')
				and gle.posting_date < %(from_date)s then gle.debit - gle.credit else 0 end) as opening_wip,
			sum(case when acc.account_number like '621%%'
				and gle.posting_date >= %(from_date)s then gle.debit - gle.credit else 0 end) as cp_621,
			sum(case when acc.account_number like '622%%'
				and gle.posting_date >= %(from_date)s then gle.debit - gle.credit else 0 end) as cp_622,
			sum(case when acc.account_number like '627%%'
				and gle.posting_date >= %(from_date)s then gle.debit - gle.credit else 0 end) as cp_627,
			sum(case when (acc.account_number like '154%%' or acc.account_number like '631%%')
				and gle.posting_date >= %(from_date)s then gle.debit else 0 end) as ps_no,
			sum(case when (acc.account_number like '154%%' or acc.account_number like '631%%')
				and gle.posting_date >= %(from_date)s then gle.credit else 0 end) as ket_chuyen
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		{join}
		where gle.is_cancelled = 0
			and gle.company = %(company)s
			and gle.posting_date <= %(to_date)s
			and ifnull(gle.{COST_OBJECT_FIELD}, '') != ''
			and acc.is_group = 0
			and (acc.account_number like '154%%' or acc.account_number like '631%%'
				or acc.account_number like '621%%' or acc.account_number like '622%%'
				or acc.account_number like '627%%')
			{conditions}
		group by gle.{COST_OBJECT_FIELD}
		order by gle.{COST_OBJECT_FIELD}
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
	tot = {k: 0.0 for k in ("opening_wip", "cp_621", "cp_622", "cp_627", "ps_no", "ket_chuyen", "closing_wip")}
	for r in rows:
		opening, ps_no, ket_chuyen = flt(r.opening_wip), flt(r.ps_no), flt(r.ket_chuyen)
		closing = opening + ps_no - ket_chuyen
		meta = info.get(r.cost_object) or {}
		row = {
			"cost_object": r.cost_object,
			"cost_object_name": meta.get("object_name") or r.cost_object,
			"object_type": meta.get("object_type"),
			"opening_wip": opening,
			"cp_621": flt(r.cp_621),
			"cp_622": flt(r.cp_622),
			"cp_627": flt(r.cp_627),
			"ps_no": ps_no,
			"ket_chuyen": ket_chuyen,
			"closing_wip": closing,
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
