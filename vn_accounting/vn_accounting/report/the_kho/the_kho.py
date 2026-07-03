# -*- coding: utf-8 -*-
"""Thẻ kho (S12-DN, Thông tư 200/TT99) — thẻ theo dõi SỐ LƯỢNG nhập/xuất/tồn của
MỘT vật tư trong MỘT kho (thẻ của thủ kho). Script Report trên Stock Ledger Entry.

Khác Sổ chi tiết vật tư hàng hóa (S10-DN, có cả giá trị): Thẻ kho chỉ theo dõi SỐ
LƯỢNG. Chọn bắt buộc Mã hàng + Kho. Tồn lũy kế chạy dồn từ tồn đầu kỳ.
Nguồn: Stock Ledger Entry (is_cancelled = 0) filter item_code + warehouse.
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
	if not filters.get("item_code"):
		frappe.throw(_("Vui lòng chọn Mã hàng"))
	if not filters.get("warehouse"):
		frappe.throw(_("Vui lòng chọn Kho"))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 170,
		},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 150},
		{"fieldname": "in_qty", "label": _("Số lượng nhập"), "fieldtype": "Float", "width": 130},
		{"fieldname": "out_qty", "label": _("Số lượng xuất"), "fieldtype": "Float", "width": 130},
		{"fieldname": "bal_qty", "label": _("Tồn"), "fieldtype": "Float", "width": 130},
	]


def get_opening(filters):
	"""Tồn đầu kỳ (số lượng) = lũy kế actual_qty trước from_date."""
	if not filters.get("from_date"):
		return 0.0
	rows = frappe.db.sql(
		"""
		select ifnull(sum(sle.actual_qty), 0) as qty
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.item_code = %(item_code)s
			and sle.warehouse = %(warehouse)s
			and sle.is_cancelled = 0
			and sle.posting_date < %(from_date)s
		""",
		{
			"company": filters.company,
			"item_code": filters.item_code,
			"warehouse": filters.warehouse,
			"from_date": filters.from_date,
		},
		as_dict=1,
	)
	return flt(rows[0].qty) if rows else 0.0


def get_entries(filters):
	params = {
		"company": filters.company,
		"item_code": filters.item_code,
		"warehouse": filters.warehouse,
	}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and sle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and sle.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	return frappe.db.sql(
		"""
		select sle.posting_date, sle.voucher_type, sle.voucher_no,
			ifnull(sle.actual_qty, 0) as actual_qty
		from `tabStock Ledger Entry` sle
		where sle.company = %(company)s
			and sle.item_code = %(item_code)s
			and sle.warehouse = %(warehouse)s
			and sle.is_cancelled = 0
			{conditions}
		order by sle.posting_date asc, sle.posting_time asc, sle.creation asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	open_qty = get_opening(filters)
	entries = get_entries(filters)

	data = [{"voucher_type": _("Tồn đầu kỳ"), "bal_qty": open_qty, "bold": 1}]

	bal_qty = open_qty
	t_in_qty = t_out_qty = 0.0
	for sle in entries:
		qty = flt(sle.actual_qty)
		in_qty = qty if qty > 0 else 0.0
		out_qty = -qty if qty < 0 else 0.0
		bal_qty += qty
		t_in_qty += in_qty
		t_out_qty += out_qty
		data.append(
			{
				"posting_date": sle.posting_date,
				"voucher_type": sle.voucher_type,
				"voucher_no": sle.voucher_no,
				"in_qty": in_qty or None,
				"out_qty": out_qty or None,
				"bal_qty": bal_qty,
			}
		)

	data.append(
		{
			"voucher_type": _("Cộng phát sinh — Tồn cuối kỳ"),
			"in_qty": t_in_qty,
			"out_qty": t_out_qty,
			"bal_qty": bal_qty,
			"bold": 1,
		}
	)
	return data
