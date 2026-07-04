# -*- coding: utf-8 -*-
"""Tiến độ sản xuất — MISA mục 7 "tiến độ SX".

Mỗi dòng = 1 Work Order (docstatus = 1): SL kế hoạch | vật tư đã chuyển vào SX |
SL đã hoàn thành (produced_qty — cập nhật từ Stock Entry purpose Manufacture) |
% hoàn thành | trạng thái | ngày kế hoạch. Site chưa có lệnh SX → trả rỗng.
Lọc: company + from_date/to_date (khoảng planned_start_date) + tùy chọn status.
"""

import frappe
from frappe import _
from frappe.utils import flt

# whitelist trạng thái Work Order (khớp options doctype v16)
STATUSES = (
	"Not Started",
	"In Process",
	"Completed",
	"Stopped",
	"Closed",
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("status") and filters.status not in STATUSES:
		frappe.throw(_("Trạng thái không hợp lệ: {0}").format(frappe.bold(filters.status)))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "work_order", "label": _("Lệnh sản xuất"), "fieldtype": "Link", "options": "Work Order", "width": 170},
		{"fieldname": "production_item", "label": _("Thành phẩm"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên thành phẩm"), "fieldtype": "Data", "width": 180},
		{"fieldname": "status", "label": _("Trạng thái"), "fieldtype": "Data", "width": 110},
		{"fieldname": "qty", "label": _("SL kế hoạch"), "fieldtype": "Float", "width": 100},
		{"fieldname": "transferred_qty", "label": _("VT đã chuyển SX"), "fieldtype": "Float", "width": 120},
		{"fieldname": "produced_qty", "label": _("SL hoàn thành"), "fieldtype": "Float", "width": 110},
		{"fieldname": "pending_qty", "label": _("SL còn lại"), "fieldtype": "Float", "width": 100},
		{"fieldname": "percent_complete", "label": _("% hoàn thành"), "fieldtype": "Percent", "width": 110},
		{"fieldname": "planned_start_date", "label": _("KH bắt đầu"), "fieldtype": "Date", "width": 100},
		{"fieldname": "planned_end_date", "label": _("KH kết thúc"), "fieldtype": "Date", "width": 100},
	]


def get_data(filters):
	params = {"company": filters.company}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and wo.planned_start_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and wo.planned_start_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("status"):
		conditions += " and wo.status = %(status)s"
		params["status"] = filters.status

	rows = frappe.db.sql(
		"""
		select wo.name as work_order, wo.production_item, wo.item_name, wo.status,
			wo.qty, wo.material_transferred_for_manufacturing as transferred_qty,
			wo.produced_qty, wo.planned_start_date, wo.planned_end_date
		from `tabWork Order` wo
		where wo.docstatus = 1
			and wo.company = %(company)s
			{conditions}
		order by wo.planned_start_date, wo.name
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	tot = {"qty": 0.0, "transferred_qty": 0.0, "produced_qty": 0.0, "pending_qty": 0.0}
	for r in rows:
		qty = flt(r.qty)
		produced = flt(r.produced_qty)
		row = {
			"work_order": r.work_order,
			"production_item": r.production_item,
			"item_name": r.item_name,
			"status": r.status,
			"qty": qty,
			"transferred_qty": flt(r.transferred_qty),
			"produced_qty": produced,
			"pending_qty": qty - produced,
			"percent_complete": produced / qty * 100 if qty else 0.0,
			"planned_start_date": r.planned_start_date,
			"planned_end_date": r.planned_end_date,
		}
		data.append(row)
		for f in tot:
			tot[f] += row[f]

	if data:
		total_row = {"item_name": _("TỔNG CỘNG"), "bold": 1}
		total_row.update(tot)
		total_row["percent_complete"] = (
			tot["produced_qty"] / tot["qty"] * 100 if tot["qty"] else 0.0
		)
		data.append(total_row)
	return data
