# -*- coding: utf-8 -*-
"""Tổng hợp xuất kho theo lệnh sản xuất — MISA mục 7 "TH xuất kho theo lệnh SX".

Gộp vật tư XUẤT KHO (dòng có s_warehouse, không phải thành phẩm is_finished_item=0)
của các Stock Entry gắn work_order, theo (lệnh SX × vật tư). Chọn dòng chảy qua
whitelist `flow`:
	consumption (mặc định) — purpose Manufacture + Material Consumption for Manufacture
	                         (vật tư TIÊU HAO thật cho lệnh SX)
	transfer               — Material Transfer for Manufacture (xuất kho NVL → kho SX dở dang)
	all                    — cả hai (LƯU Ý: lệnh dùng cả 2 bước sẽ đếm trùng — chỉ dùng
	                         để soát chênh giữa xuất chuyển và tiêu hao)
Site chưa có phiếu SX nào → report chạy đúng, trả rỗng.
Lọc: company + from_date/to_date + tùy chọn work_order.
"""

import frappe
from frappe import _
from frappe.utils import flt

# whitelist flow → tuple purpose cố định, không nội suy input vào SQL
FLOWS = {
	"consumption": ("Manufacture", "Material Consumption for Manufacture"),
	"transfer": ("Material Transfer for Manufacture",),
	"all": ("Manufacture", "Material Consumption for Manufacture", "Material Transfer for Manufacture"),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("flow"):
		filters.flow = "consumption"
	if filters.flow not in FLOWS:
		frappe.throw(_("Dòng xuất không hợp lệ: {0}").format(frappe.bold(filters.flow)))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "work_order", "label": _("Lệnh sản xuất"), "fieldtype": "Link", "options": "Work Order", "width": 170},
		{"fieldname": "production_item", "label": _("Thành phẩm"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_code", "label": _("Vật tư xuất"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên vật tư"), "fieldtype": "Data", "width": 180},
		{"fieldname": "stock_uom", "label": _("ĐVT"), "fieldtype": "Data", "width": 70},
		{"fieldname": "qty", "label": _("SL xuất"), "fieldtype": "Float", "width": 100},
		{"fieldname": "amount", "label": _("Giá trị xuất"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	purposes = FLOWS[filters.flow]

	params = {"company": filters.company, "purposes": purposes}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and se.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and se.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("work_order"):
		conditions += " and se.work_order = %(work_order)s"
		params["work_order"] = filters.work_order

	rows = frappe.db.sql(
		"""
		select se.work_order, wo.production_item,
			sed.item_code, max(sed.item_name) as item_name, sed.stock_uom,
			sum(sed.transfer_qty) as qty,
			sum(ifnull(sed.basic_amount, 0)) as amount
		from `tabStock Entry Detail` sed
		inner join `tabStock Entry` se on se.name = sed.parent
		left join `tabWork Order` wo on wo.name = se.work_order
		where se.docstatus = 1
			and se.company = %(company)s
			and se.purpose in %(purposes)s
			and ifnull(se.work_order, '') != ''
			and ifnull(sed.s_warehouse, '') != ''
			and ifnull(sed.is_finished_item, 0) = 0
			{conditions}
		group by se.work_order, wo.production_item, sed.item_code, sed.stock_uom
		order by se.work_order, sed.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	tot_amount = 0.0
	last_wo = None
	for r in rows:
		row = {
			"work_order": r.work_order if r.work_order != last_wo else None,
			"production_item": r.production_item if r.work_order != last_wo else None,
			"item_code": r.item_code,
			"item_name": r.item_name,
			"stock_uom": r.stock_uom,
			"qty": flt(r.qty),
			"amount": flt(r.amount),
			"currency": currency,
		}
		last_wo = r.work_order
		data.append(row)
		tot_amount += flt(r.amount)

	if data:
		data.append(
			{
				"item_name": _("TỔNG CỘNG"),
				"amount": tot_amount,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
