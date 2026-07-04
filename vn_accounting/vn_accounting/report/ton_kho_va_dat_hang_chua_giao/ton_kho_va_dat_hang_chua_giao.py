# -*- coding: utf-8 -*-
"""Thống kê tồn kho và đơn đặt hàng chưa giao — MISA mục 6 "Theo ĐƠN HÀNG:
thống kê tồn + đặt chưa giao".

Mỗi mặt hàng 1 dòng:
	Tồn hiện tại     = sum(Bin.actual_qty) các kho thuộc company (lọc thêm 1 kho
	                   nếu chọn filter warehouse);
	SL đặt chưa giao = sum(qty − delivered_qty) trên các Đơn đặt hàng bán đã ghi
	                   sổ còn hiệu lực (loại trạng thái Closed/Completed);
	Khả dụng         = Tồn − Đặt chưa giao (âm = thiếu hàng để giao).

GHI CHÚ: mặt hàng DỊCH VỤ (is_stock_item=0) vẫn hiện nếu còn SL đặt chưa giao —
ERPNext cập nhật delivered_qty của dòng dịch vụ theo tiến độ xuất hóa đơn.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "item_code", "label": _("Mặt hàng"), "fieldtype": "Link", "options": "Item", "width": 160},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "item_group", "label": _("Nhóm hàng"), "fieldtype": "Link", "options": "Item Group", "width": 130},
		{"fieldname": "stock_uom", "label": _("ĐVT"), "fieldtype": "Link", "options": "UOM", "width": 80},
		{"fieldname": "ton_kho", "label": _("Tồn hiện tại"), "fieldtype": "Float", "width": 110},
		{"fieldname": "dat_chua_giao", "label": _("SL đặt chưa giao"), "fieldtype": "Float", "width": 130},
		{"fieldname": "kha_dung", "label": _("Khả dụng (Tồn − Chưa giao)"), "fieldtype": "Float", "width": 170},
	]


def get_data(filters):
	params = {"company": filters.company}

	# 1) Tồn hiện tại theo mặt hàng — Bin join Warehouse (company nằm trên kho)
	wh_cond = ""
	if filters.get("warehouse"):
		wh_cond = " and b.warehouse = %(warehouse)s"
		params["warehouse"] = filters.warehouse
	stock = {}
	for r in frappe.db.sql(
		"""
		select b.item_code as item_code, sum(b.actual_qty) as qty
		from `tabBin` b
		inner join `tabWarehouse` w on w.name = b.warehouse
		where w.company = %(company)s {wh_cond}
		group by b.item_code
		""".format(wh_cond=wh_cond),
		params,
		as_dict=1,
	):
		stock[r.item_code] = flt(r.qty)

	# 2) SL đặt chưa giao — SO đã ghi sổ, chưa đóng, dòng còn qty > delivered_qty
	pending = {}
	for r in frappe.db.sql(
		"""
		select soi.item_code as item_code, sum(soi.qty - ifnull(soi.delivered_qty, 0)) as qty
		from `tabSales Order Item` soi
		inner join `tabSales Order` so on so.name = soi.parent
		where so.docstatus = 1 and so.company = %(company)s
			and so.status not in ('Closed', 'Completed')
			and soi.qty > ifnull(soi.delivered_qty, 0)
		group by soi.item_code
		""",
		{"company": filters.company},
		as_dict=1,
	):
		pending[r.item_code] = flt(r.qty)

	items = sorted(set(stock) | set(pending))
	if not items:
		return []

	# 3) Danh mục hàng (tên, nhóm, ĐVT) — 1 query, lọc nhóm hàng nếu chọn
	info = {}
	item_params = {"items": tuple(items)}
	group_cond = ""
	if filters.get("item_group"):
		group_cond = " and item_group = %(item_group)s"
		item_params["item_group"] = filters.item_group
	for r in frappe.db.sql(
		"""
		select name, item_name, item_group, stock_uom
		from `tabItem` where name in %(items)s {group_cond}
		""".format(group_cond=group_cond),
		item_params,
		as_dict=1,
	):
		info[r.name] = r

	data = []
	tot = {"ton_kho": 0.0, "dat_chua_giao": 0.0, "kha_dung": 0.0}
	for item_code in items:
		if item_code not in info:
			continue  # bị loại bởi filter nhóm hàng
		ton = stock.get(item_code, 0.0)
		chua_giao = pending.get(item_code, 0.0)
		if not ton and not chua_giao:
			continue
		row = {
			"item_code": item_code,
			"item_name": info[item_code].item_name,
			"item_group": info[item_code].item_group,
			"stock_uom": info[item_code].stock_uom,
			"ton_kho": ton,
			"dat_chua_giao": chua_giao,
			"kha_dung": ton - chua_giao,
		}
		data.append(row)
		tot["ton_kho"] += ton
		tot["dat_chua_giao"] += chua_giao
		tot["kha_dung"] += ton - chua_giao

	if data:
		total_row = dict(tot)
		total_row.update({"item_name": _("TỔNG CỘNG"), "bold": 1})
		data.append(total_row)
	return data
