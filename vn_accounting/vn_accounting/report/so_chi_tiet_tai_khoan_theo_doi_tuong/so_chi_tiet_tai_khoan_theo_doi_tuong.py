# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Sổ chi tiết tài khoản theo ĐỐI TƯỢNG TẬP HỢP CHI PHÍ (+ Khoản mục chi phí).

Một report phủ 8 mẫu MISA (catalog mục 12) qua preset:
	object_type = (trống)/Công trình/Đơn hàng/Hợp đồng — 4 trục (object_type của
	Vietnam Cost Object, không có dimension riêng cho từng trục)
	group_by_kmcp = 0/1 — biến thể "(+ Khoản mục chi phí)": sắp xếp + subtotal
	theo dimension Khoản mục chi phí.

Nguồn: GL Entry MỌI tài khoản (lọc account tùy chọn) trong kỳ, CHỈ dòng đã gắn
dimension Đối tượng THCP (bản chất "sổ chi tiết TK theo đối tượng"). Cột: ngày,
chứng từ, TK, đối tượng, KMCP, diễn giải, Nợ, Có + TỔNG CỘNG.

v16 chặn aggregate trong get_all → frappe.db.sql tham số hóa; cột dimension là
hằng ASCII code-owned từ setup/dimensions.py.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	EXPENSE_ITEM_FIELD,
	company_currency,
	cost_object_names,
	has_expense_item_field,
	object_type_join_condition,
	require_dimension,
	validate_dates,
	validate_object_type,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_dates(filters)
	validate_object_type(filters)
	require_dimension("GL Entry")
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	columns = [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 130},
		{"fieldname": "voucher_no", "label": _("Số chứng từ"), "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 150},
		{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "cost_object", "label": _("Đối tượng THCP"), "fieldtype": "Link", "options": "Vietnam Cost Object", "width": 130},
		{"fieldname": "cost_object_name", "label": _("Tên đối tượng"), "fieldtype": "Data", "width": 160},
	]
	if has_expense_item_field():
		columns.append(
			{"fieldname": "expense_item", "label": _("Khoản mục CP"), "fieldtype": "Link", "options": "Vietnam Expense Item", "width": 120}
		)
	columns += [
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 220},
		{"fieldname": "debit", "label": _("Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "credit", "label": _("Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_rows(filters):
	group_by_kmcp = cint(filters.get("group_by_kmcp")) and has_expense_item_field()
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("account"):
		conditions += " and gle.account = %(account)s"
		params["account"] = filters.account
	if filters.get("cost_object"):
		conditions += f" and gle.{COST_OBJECT_FIELD} = %(cost_object)s"
		params["cost_object"] = filters.cost_object

	expense_expr = "'' as expense_item"
	if has_expense_item_field():
		expense_expr = f"ifnull(gle.{EXPENSE_ITEM_FIELD}, '') as expense_item"
		if filters.get("expense_item"):
			conditions += f" and gle.{EXPENSE_ITEM_FIELD} = %(expense_item)s"
			params["expense_item"] = filters.expense_item

	join, cond = object_type_join_condition(filters, "gle", params)
	conditions += cond

	order_by = "gle.account, gle.posting_date, gle.voucher_no"
	if group_by_kmcp:
		order_by = "expense_item, " + order_by

	return frappe.db.sql(
		f"""
		select gle.posting_date, gle.voucher_type, gle.voucher_no, gle.account,
			gle.{COST_OBJECT_FIELD} as cost_object, {expense_expr},
			gle.remarks, gle.debit, gle.credit
		from `tabGL Entry` gle
		{join}
		where gle.is_cancelled = 0
			and gle.company = %(company)s
			and gle.posting_date <= %(to_date)s
			and ifnull(gle.{COST_OBJECT_FIELD}, '') != ''
			{conditions}
		order by {order_by}
		""",
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = company_currency(filters.company)
	group_by_kmcp = cint(filters.get("group_by_kmcp")) and has_expense_item_field()
	rows = get_rows(filters)
	names = cost_object_names([r.cost_object for r in rows])

	data = []
	total_debit = total_credit = 0.0
	current_kmcp = None
	sub = {"debit": 0.0, "credit": 0.0}

	def flush_subtotal():
		if group_by_kmcp and current_kmcp is not None:
			data.append(
				{
					"remarks": _("Cộng khoản mục {0}").format(current_kmcp or _("(chưa gắn KMCP)")),
					"debit": sub["debit"],
					"credit": sub["credit"],
					"currency": currency,
					"bold": 1,
				}
			)

	for r in rows:
		kmcp = r.get("expense_item") or ""
		if group_by_kmcp and kmcp != current_kmcp:
			flush_subtotal()
			current_kmcp = kmcp
			sub = {"debit": 0.0, "credit": 0.0}
		debit, credit = flt(r.debit), flt(r.credit)
		data.append(
			{
				"posting_date": r.posting_date,
				"voucher_type": r.voucher_type,
				"voucher_no": r.voucher_no,
				"account": r.account,
				"cost_object": r.cost_object,
				"cost_object_name": names.get(r.cost_object),
				"expense_item": kmcp or None,
				"remarks": r.remarks,
				"debit": debit,
				"credit": credit,
				"currency": currency,
			}
		)
		sub["debit"] += debit
		sub["credit"] += credit
		total_debit += debit
		total_credit += credit

	flush_subtotal()
	if data:
		data.append(
			{
				"remarks": _("TỔNG CỘNG"),
				"debit": total_debit,
				"credit": total_credit,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
