# -*- coding: utf-8 -*-
"""So sánh bán hàng theo thời gian — SL + doanh số theo KỲ × trục × mặt hàng.

Phủ cụm báo cáo MISA (docs/MISA_Report_Catalog.md mục 6 — Theo KH-mặt hàng):
	axis = customer      → So sánh SL - doanh số bán theo thời gian (KH × mặt hàng)
	axis = sales_person  → So sánh SL - doanh số bán theo thời gian (NV × mặt hàng)
	axis = item          → Phân tích doanh thu sản phẩm theo thời gian
                           (chỉ mặt hàng, không trục phụ)

Chia kỳ (Tháng | Quý | Năm) trong Python — dùng lại build_periods của report
Phan Tich Theo Thoi Gian; mỗi kỳ 2 cột: Số lượng (sum qty) + Doanh số
(sum base_amount — doanh thu thuần theo đồng tiền sổ sách, hóa đơn trả lại
is_return qty/amount âm tự làm giảm).

Trục sales_person: join bảng con `tabSales Team` (parenttype = 'Sales Invoice'),
nhân theo allocated_percentage (mặc định 100 nếu bỏ trống); hóa đơn không gán
sales team bị bỏ qua (inner join) — giống engine Tong Hop Ban Hang Theo Truc.

v16 chặn aggregate trong fields của frappe.get_all → dùng frappe.db.sql tham
số hóa; biểu thức trục lấy từ whitelist AXES — KHÔNG nội suy input vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.phan_tich_theo_thoi_gian.phan_tich_theo_thoi_gian import (
	GRANULARITIES,
	build_periods,
	period_key_for,
)

# Whitelist trục chính — biểu thức SQL cố định, an toàn
AXES = {
	"customer": {
		"label": "Khách hàng",
		"name_label": "Tên khách hàng",
		"key_expr": "si.customer",
		"name_expr": "si.customer_name",
		"fieldtype": "Link",
		"options": "Customer",
		"with_item": True,
	},
	"sales_person": {
		"label": "Nhân viên bán hàng",
		"name_label": None,
		"key_expr": "st.sales_person",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Sales Person",
		"with_item": True,
	},
	"item": {
		"label": "Mặt hàng",
		"name_label": "Tên hàng",
		"key_expr": "sii.item_code",
		"name_expr": "sii.item_name",
		"fieldtype": "Link",
		"options": "Item",
		"with_item": False,
	},
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	periods = build_periods(filters.from_date, filters.to_date, filters.granularity)
	return get_columns(filters, periods), get_data(filters, periods)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if not filters.get("granularity"):
		filters.granularity = "Tháng"
	if filters.granularity not in GRANULARITIES:
		frappe.throw(_("Độ chia kỳ không hợp lệ: {0}").format(frappe.bold(filters.granularity)))
	if not filters.get("axis"):
		filters.axis = "customer"
	if filters.axis not in AXES:
		frappe.throw(_("Trục so sánh không hợp lệ: {0}").format(frappe.bold(filters.axis)))


def get_columns(filters, periods):
	axis = AXES[filters.axis]
	columns = [
		{
			"fieldname": "axis_key",
			"label": _(axis["label"]),
			"fieldtype": axis["fieldtype"],
			"options": axis["options"],
			"width": 170,
		}
	]
	if axis["name_expr"]:
		columns.append(
			{"fieldname": "axis_name", "label": _(axis["name_label"]), "fieldtype": "Data", "width": 190}
		)
	if axis["with_item"]:
		columns += [
			{"fieldname": "item_code", "label": _("Mặt hàng"), "fieldtype": "Link", "options": "Item", "width": 150},
			{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 190},
		]
	for p in periods:
		columns += [
			{
				"fieldname": p["key"] + "_qty",
				"label": "{0} - SL".format(p["label"]),
				"fieldtype": "Float",
				"width": 100,
			},
			{
				"fieldname": p["key"] + "_amt",
				"label": "{0} - Doanh số".format(p["label"]),
				"fieldtype": "Currency",
				"width": 140,
			},
		]
	return columns


def get_rows(filters, periods):
	"""Query SL/doanh số theo (trục, mặt hàng, ngày) — bucket kỳ trong Python."""
	axis = AXES[filters.axis]

	joins = ["inner join `tabSales Invoice` si on si.name = sii.parent"]
	weight = "1"
	if filters.axis == "sales_person":
		joins.append(
			"inner join `tabSales Team` st on st.parent = si.name and st.parenttype = 'Sales Invoice'"
		)
		weight = "(ifnull(nullif(st.allocated_percentage, 0), 100) / 100)"

	select_parts = ["{key} as axis_key".format(key=axis["key_expr"])]
	group_by = [axis["key_expr"]]
	if axis["name_expr"]:
		select_parts.append("max({name}) as axis_name".format(name=axis["name_expr"]))
	if axis["with_item"]:
		select_parts += ["sii.item_code as item_code", "max(sii.item_name) as item_name"]
		group_by.append("sii.item_code")
	select_parts += [
		"si.posting_date as posting_date",
		"sum(sii.qty * {w}) as qty".format(w=weight),
		"sum(sii.base_amount * {w}) as amount".format(w=weight),
	]
	group_by.append("si.posting_date")

	return frappe.db.sql(
		"""
		select {select_parts}
		from `tabSales Invoice Item` sii
		{joins}
		where si.docstatus = 1
			and si.company = %(company)s
			and si.posting_date >= %(from_date)s
			and si.posting_date <= %(to_date)s
		group by {group_by}
		""".format(
			select_parts=", ".join(select_parts),
			joins="\n\t\t".join(joins),
			group_by=", ".join(group_by),
		),
		{
			"company": filters.company,
			"from_date": periods[0]["from_date"],
			"to_date": periods[-1]["to_date"],
		},
		as_dict=1,
	)


def get_data(filters, periods):
	axis = AXES[filters.axis]
	rows = get_rows(filters, periods)

	grouped = {}
	for r in rows:
		pkey = period_key_for(periods, r.posting_date)
		if not pkey:
			continue
		group_key = (r.axis_key, r.get("item_code"))
		entry = grouped.setdefault(
			group_key,
			{
				"axis_key": r.axis_key,
				"axis_name": r.get("axis_name"),
				"item_code": r.get("item_code"),
				"item_name": r.get("item_name"),
			},
		)
		entry[pkey + "_qty"] = flt(entry.get(pkey + "_qty")) + flt(r.qty)
		entry[pkey + "_amt"] = flt(entry.get(pkey + "_amt")) + flt(r.amount)

	data = []
	totals = {}
	for p in periods:
		totals[p["key"] + "_qty"] = 0.0
		totals[p["key"] + "_amt"] = 0.0
	for group_key in sorted(grouped, key=lambda k: (str(k[0] or ""), str(k[1] or ""))):
		row = grouped[group_key]
		for p in periods:
			row.setdefault(p["key"] + "_qty", 0.0)
			row.setdefault(p["key"] + "_amt", 0.0)
			totals[p["key"] + "_qty"] += row[p["key"] + "_qty"]
			totals[p["key"] + "_amt"] += row[p["key"] + "_amt"]
		data.append(row)

	if data:
		total_row = {"bold": 1}
		total_row.update(totals)
		# nhãn tổng vào cột tên (Data) nếu có, không thì vào cột trục
		if axis["name_expr"]:
			total_row["axis_name"] = _("TỔNG CỘNG")
		elif axis["with_item"]:
			total_row["item_name"] = _("TỔNG CỘNG")
		else:
			total_row["axis_key"] = _("TỔNG CỘNG")
		data.append(total_row)
	return data
