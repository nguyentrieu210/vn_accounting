# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Lãi lỗ theo CÔNG TRÌNH (đối tượng tập hợp chi phí loại "Công trình").

Phủ các mẫu MISA "lãi lỗ công trình (ngang/dọc/TH)" — 3 entry cùng report:
	layout=ngang            → mỗi DÒNG 1 công trình: Doanh thu | Chi phí | Lãi lỗ
	layout=ngang + detail=1 → thêm dòng chi tiết theo TÀI KHOẢN dưới mỗi công trình
	layout=doc              → mỗi CỘT 1 công trình, 3 dòng chỉ tiêu DT/CP/Lãi lỗ

Trục công trình = dimension Đối tượng THCP (Vietnam Cost Object) lọc
object_type="Công trình" — app không có dimension công trình riêng (cùng cách
engine costing phân loại phương pháp "Công trình"). Đổi filter object_type dùng
được cho Đơn hàng/Hợp đồng.

Số liệu từ GL Entry gắn dimension trong kỳ, phân loại theo root_type của TK:
	Doanh thu = Có − Nợ các TK root_type=Income (511/515/711…)
	Chi phí   = Nợ − Có các TK root_type=Expense (632/635/641/642/811… — chi phí
	            treo 154 là Asset nên KHÔNG tính; chỉ phần đã kết chuyển 632 vào lãi lỗ)
	Lãi lỗ    = Doanh thu − Chi phí

layout=doc giới hạn 30 công trình đầu (nhiều hơn → dùng layout ngang).
v16 chặn aggregate trong get_all → frappe.db.sql tham số hóa; cột dimension là
hằng ASCII code-owned.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	company_currency,
	cost_object_names,
	require_dimension,
	validate_dates,
	validate_object_type,
)

LAYOUTS = ("ngang", "doc")
MAX_DOC_COLUMNS = 30


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_dates(filters)
	if not filters.get("object_type"):
		filters.object_type = "Công trình"
	validate_object_type(filters)
	if filters.get("layout") not in LAYOUTS:
		filters.layout = "ngang"
	require_dimension("GL Entry")

	rows = get_rows(filters)
	summary = summarize(rows)
	if filters.layout == "doc":
		return get_columns_doc(filters, summary), get_data_doc(filters, summary)
	return get_columns_ngang(filters), get_data_ngang(filters, rows, summary)


def get_rows(filters):
	"""(cost_object, account, root_type, doanh_thu, chi_phi) từ GL trong kỳ."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("cost_object"):
		conditions += f" and gle.{COST_OBJECT_FIELD} = %(cost_object)s"
		params["cost_object"] = filters.cost_object
	params["object_type"] = filters.object_type

	return frappe.db.sql(
		f"""
		select gle.{COST_OBJECT_FIELD} as cost_object, gle.account, acc.root_type,
			sum(case when acc.root_type = 'Income' then gle.credit - gle.debit else 0 end) as doanh_thu,
			sum(case when acc.root_type = 'Expense' then gle.debit - gle.credit else 0 end) as chi_phi
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		inner join `tabVietnam Cost Object` vco on vco.name = gle.{COST_OBJECT_FIELD}
		where gle.is_cancelled = 0
			and gle.company = %(company)s
			and gle.posting_date <= %(to_date)s
			and ifnull(gle.{COST_OBJECT_FIELD}, '') != ''
			and vco.object_type = %(object_type)s
			and acc.root_type in ('Income', 'Expense')
			{conditions}
		group by gle.{COST_OBJECT_FIELD}, gle.account, acc.root_type
		order by gle.{COST_OBJECT_FIELD}, acc.root_type desc, gle.account
		""",
		params,
		as_dict=1,
	)


def summarize(rows):
	"""{cost_object: {"doanh_thu", "chi_phi", "lai_lo"}} giữ thứ tự xuất hiện."""
	summary = {}
	for r in rows:
		agg = summary.setdefault(r.cost_object, {"doanh_thu": 0.0, "chi_phi": 0.0})
		agg["doanh_thu"] += flt(r.doanh_thu)
		agg["chi_phi"] += flt(r.chi_phi)
	for agg in summary.values():
		agg["lai_lo"] = agg["doanh_thu"] - agg["chi_phi"]
	return summary


# ---------------------------------------------------------------- layout ngang
def get_columns_ngang(filters):
	return [
		{"fieldname": "cost_object", "label": _("Công trình / Đối tượng"), "fieldtype": "Link", "options": "Vietnam Cost Object", "width": 150},
		{"fieldname": "cost_object_name", "label": _("Tên"), "fieldtype": "Data", "width": 220},
		{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "doanh_thu", "label": _("Doanh thu"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "chi_phi", "label": _("Chi phí"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "lai_lo", "label": _("Lãi lỗ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data_ngang(filters, rows, summary):
	currency = company_currency(filters.company)
	names = cost_object_names(summary.keys())
	detail = cint(filters.get("detail"))

	by_object = {}
	if detail:
		for r in rows:
			by_object.setdefault(r.cost_object, []).append(r)

	data = []
	tot = {"doanh_thu": 0.0, "chi_phi": 0.0, "lai_lo": 0.0}
	for cost_object in summary:
		agg = summary[cost_object]
		data.append(
			{
				"cost_object": cost_object,
				"cost_object_name": names.get(cost_object) or cost_object,
				"doanh_thu": agg["doanh_thu"],
				"chi_phi": agg["chi_phi"],
				"lai_lo": agg["lai_lo"],
				"currency": currency,
				"bold": 1 if detail else 0,
			}
		)
		for k in tot:
			tot[k] += agg[k]
		if detail:
			for r in by_object.get(cost_object, []):
				data.append(
					{
						"account": r.account,
						"doanh_thu": flt(r.doanh_thu),
						"chi_phi": flt(r.chi_phi),
						"currency": currency,
						"indent": 1,
					}
				)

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


# ------------------------------------------------------------------ layout dọc
def get_columns_doc(filters, summary):
	names = cost_object_names(summary.keys())
	columns = [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 200},
	]
	for i, cost_object in enumerate(list(summary.keys())[:MAX_DOC_COLUMNS]):
		columns.append(
			{
				"fieldname": f"obj_{i}",
				"label": names.get(cost_object) or cost_object,
				"fieldtype": "Currency",
				"options": "currency",
				"width": 160,
			}
		)
	columns.append(
		{"fieldname": "total", "label": _("TỔNG CỘNG"), "fieldtype": "Currency", "options": "currency", "width": 160}
	)
	columns.append(
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1}
	)
	return columns


def get_data_doc(filters, summary):
	currency = company_currency(filters.company)
	objects = list(summary.keys())[:MAX_DOC_COLUMNS]
	if not objects:
		return []
	data = []
	for key, label in (
		("doanh_thu", _("Doanh thu")),
		("chi_phi", _("Chi phí")),
		("lai_lo", _("Lãi lỗ")),
	):
		row = {"chi_tieu": label, "currency": currency, "bold": 1 if key == "lai_lo" else 0}
		total = 0.0
		for i, cost_object in enumerate(objects):
			value = flt(summary[cost_object][key])
			row[f"obj_{i}"] = value
			total += value
		# tổng cột tính trên MỌI đối tượng (kể cả phần vượt 30 cột hiển thị)
		row["total"] = sum(flt(summary[c][key]) for c in summary)
		data.append(row)
	return data
