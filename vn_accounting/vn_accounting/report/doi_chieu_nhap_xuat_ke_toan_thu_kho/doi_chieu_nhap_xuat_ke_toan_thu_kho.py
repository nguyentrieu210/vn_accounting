# -*- coding: utf-8 -*-
"""Đối chiếu nhập xuất giữa kế toán và thủ kho — MISA mục 7 "NX giữa kế toán và thủ kho".

Đối chiếu CHÉO theo item trong kỳ:
- KẾ TOÁN: Stock Ledger Entry (sổ kế toán kho) phát sinh từ Stock Entry
  (voucher_type = 'Stock Entry') — SL nhập = sum(actual_qty > 0), SL xuất = sum(-actual_qty < 0).
- THỦ KHO: bảng con Stock Entry Detail của các phiếu kho docstatus = 1 —
  SL nhập = sum(transfer_qty của dòng có t_warehouse), SL xuất = sum(transfer_qty
  của dòng có s_warehouse). transfer_qty là SL quy về stock_uom nên so được với SLE.
Lệch nhập / lệch xuất = kế toán − thủ kho; hệ thống bình thường MỌI dòng lệch = 0
(SLE sinh máy từ phiếu) — lệch ≠ 0 chỉ ra SLE mồ côi/hủy lệch hoặc chỉnh tay.
GHI CHÚ: chỉ đối chiếu chứng từ Stock Entry (phiếu kho thủ kho lập); nhập xuất qua
Purchase Receipt / Delivery Note không thuộc phạm vi phiếu thủ kho ở đây.
Lọc: company + from_date/to_date + tùy chọn warehouse + item_code.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "item_code", "label": _("Mã hàng"), "fieldtype": "Link", "options": "Item", "width": 140},
		{"fieldname": "item_name", "label": _("Tên hàng"), "fieldtype": "Data", "width": 200},
		{"fieldname": "uom", "label": _("ĐVT"), "fieldtype": "Data", "width": 70},
		{"fieldname": "sle_in", "label": _("Nhập KT (SLE)"), "fieldtype": "Float", "width": 110},
		{"fieldname": "se_in", "label": _("Nhập thủ kho (phiếu)"), "fieldtype": "Float", "width": 140},
		{"fieldname": "diff_in", "label": _("Lệch nhập"), "fieldtype": "Float", "width": 100},
		{"fieldname": "sle_out", "label": _("Xuất KT (SLE)"), "fieldtype": "Float", "width": 110},
		{"fieldname": "se_out", "label": _("Xuất thủ kho (phiếu)"), "fieldtype": "Float", "width": 140},
		{"fieldname": "diff_out", "label": _("Lệch xuất"), "fieldtype": "Float", "width": 100},
	]


def _date_conditions(filters, params, alias, field="posting_date"):
	conditions = ""
	if filters.get("from_date"):
		conditions += " and {a}.{f} >= %(from_date)s".format(a=alias, f=field)
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and {a}.{f} <= %(to_date)s".format(a=alias, f=field)
		params["to_date"] = filters.to_date
	return conditions


def get_sle_side(filters):
	"""Kế toán: SLE phát sinh từ Stock Entry, gộp theo item."""
	params = {"company": filters.company}
	conditions = _date_conditions(filters, params, "sle")
	if filters.get("warehouse"):
		conditions += " and sle.warehouse = %(warehouse)s"
		params["warehouse"] = filters.warehouse
	if filters.get("item_code"):
		conditions += " and sle.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	rows = frappe.db.sql(
		"""
		select sle.item_code,
			sum(if(sle.actual_qty > 0, sle.actual_qty, 0)) as in_qty,
			sum(if(sle.actual_qty < 0, -sle.actual_qty, 0)) as out_qty
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.is_cancelled = 0
			and sle.voucher_type = 'Stock Entry'
			{conditions}
		group by sle.item_code
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.item_code: (flt(r.in_qty), flt(r.out_qty)) for r in rows}


def get_se_side(filters):
	"""Thủ kho: dòng phiếu Stock Entry (docstatus=1), gộp theo item.
	Dòng chuyển kho (có cả s_warehouse lẫn t_warehouse) tính vào CẢ nhập lẫn xuất
	— khớp với 2 dòng SLE (âm + dương) mà phiếu sinh ra."""
	params = {"company": filters.company}
	conditions = _date_conditions(filters, params, "se")
	if filters.get("item_code"):
		conditions += " and sed.item_code = %(item_code)s"
		params["item_code"] = filters.item_code
	in_wh = out_wh = ""
	if filters.get("warehouse"):
		params["warehouse"] = filters.warehouse
		in_wh = " and sed.t_warehouse = %(warehouse)s"
		out_wh = " and sed.s_warehouse = %(warehouse)s"
	rows = frappe.db.sql(
		"""
		select sed.item_code,
			sum(if(sed.t_warehouse is not null and sed.t_warehouse != '' {in_wh}, sed.transfer_qty, 0)) as in_qty,
			sum(if(sed.s_warehouse is not null and sed.s_warehouse != '' {out_wh}, sed.transfer_qty, 0)) as out_qty
		from `tabStock Entry Detail` sed
		inner join `tabStock Entry` se on se.name = sed.parent
		where se.docstatus = 1
			and se.company = %(company)s
			{conditions}
		group by sed.item_code
		""".format(conditions=conditions, in_wh=in_wh, out_wh=out_wh),
		params,
		as_dict=1,
	)
	return {r.item_code: (flt(r.in_qty), flt(r.out_qty)) for r in rows}


def get_item_meta(items):
	if not items:
		return {}
	rows = frappe.get_all(
		"Item",
		filters={"name": ["in", list(items)]},
		fields=["name", "item_name", "stock_uom"],
	)
	return {r["name"]: (r.get("item_name") or r["name"], r.get("stock_uom") or "") for r in rows}


def get_data(filters):
	sle_side = get_sle_side(filters)
	se_side = get_se_side(filters)
	items = set(sle_side) | set(se_side)
	meta = get_item_meta(items)

	data = []
	tot = {"sle_in": 0.0, "se_in": 0.0, "diff_in": 0.0, "sle_out": 0.0, "se_out": 0.0, "diff_out": 0.0}
	for item in sorted(items):
		sle_in, sle_out = sle_side.get(item, (0.0, 0.0))
		se_in, se_out = se_side.get(item, (0.0, 0.0))
		if not any([sle_in, sle_out, se_in, se_out]):
			continue
		item_name, uom = meta.get(item, (item, ""))
		row = {
			"item_code": item,
			"item_name": item_name,
			"uom": uom,
			"sle_in": sle_in,
			"se_in": se_in,
			"diff_in": sle_in - se_in,
			"sle_out": sle_out,
			"se_out": se_out,
			"diff_out": sle_out - se_out,
		}
		data.append(row)
		for f in tot:
			tot[f] += row[f]

	if data:
		total_row = {"item_name": _("TỔNG CỘNG"), "bold": 1}
		total_row.update(tot)
		data.append(total_row)
	return data
