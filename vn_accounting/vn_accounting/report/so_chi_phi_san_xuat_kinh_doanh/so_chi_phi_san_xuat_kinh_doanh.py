# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Sổ chi phí sản xuất, kinh doanh (S36-DN) — theo ĐỐI TƯỢNG TẬP HỢP CHI PHÍ.

Một report phủ 4 mẫu MISA (catalog mục 12) qua preset object_type:
	(trống)                → S36-DN theo Đối tượng THCP (mọi loại)
	object_type=Công trình → S36-DN theo Công trình
	object_type=Đơn hàng   → S36-DN theo Đơn hàng
	object_type=Hợp đồng   → S36-DN theo Hợp đồng
(Trục công trình/đơn hàng/hợp đồng KHÔNG phải dimension riêng — là
Vietnam Cost Object.object_type, cùng cách engine costing phân loại.)

Nguồn: GL Entry các TK chi phí SXKD leaf (154/631/621/622/623/627/641/642 —
giải leaf theo account_number LIKE vì COA TT99 nhiều TK group) trong kỳ,
kèm dimension Đối tượng THCP + Khoản mục chi phí (nếu đã cài).
Lọc: company, kỳ, TK (tùy chọn), đối tượng THCP (tùy chọn), loại đối tượng,
KMCP (tùy chọn), nhóm theo TK (subtotal từng TK).

Không lọc đối tượng → hiện CẢ dòng chưa gắn đối tượng (cột trống) để kế toán
soát chứng từ quên gắn dimension. v16 chặn aggregate trong get_all → dùng
frappe.db.sql tham số hóa; cột dimension là hằng ASCII code-owned.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	EXPENSE_ITEM_FIELD,
	company_currency,
	has_expense_item_field,
	leaf_account_names,
	object_type_join_condition,
	require_dimension,
	validate_dates,
	validate_object_type,
)

#: Tiền tố TK chi phí SXKD của S36-DN (TT200/TT99): dở dang + giá thành + CP theo
#: khoản mục + bán hàng + QLDN.
COST_PREFIXES = ("154", "631", "621", "622", "623", "627", "641", "642")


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
		{"fieldname": "cost_object_name", "label": _("Tên đối tượng"), "fieldtype": "Data", "width": 170},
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
	accounts = leaf_account_names(filters.company, *COST_PREFIXES)
	if not accounts:
		return []

	params = {
		"company": filters.company,
		"accounts": accounts,
		"to_date": filters.to_date,
	}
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
		expense_expr = f"gle.{EXPENSE_ITEM_FIELD} as expense_item"
		if filters.get("expense_item"):
			conditions += f" and gle.{EXPENSE_ITEM_FIELD} = %(expense_item)s"
			params["expense_item"] = filters.expense_item

	join, cond = object_type_join_condition(filters, "gle", params)
	if cond:
		# lọc theo loại đối tượng → chỉ dòng ĐÃ gắn đối tượng đúng loại
		conditions += f" and ifnull(gle.{COST_OBJECT_FIELD}, '') != ''" + cond

	return frappe.db.sql(
		f"""
		select gle.posting_date, gle.voucher_type, gle.voucher_no, gle.account,
			gle.{COST_OBJECT_FIELD} as cost_object, {expense_expr},
			gle.remarks, gle.debit, gle.credit
		from `tabGL Entry` gle
		{join}
		where gle.is_cancelled = 0
			and gle.company = %(company)s
			and gle.account in %(accounts)s
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by gle.account, gle.posting_date, gle.voucher_no
		""",
		params,
		as_dict=1,
	)


def get_data(filters):
	from vn_accounting.vn_accounting.report.costing_common import cost_object_names

	currency = company_currency(filters.company)
	rows = get_rows(filters)
	names = cost_object_names([r.cost_object for r in rows])

	data = []
	total_debit = total_credit = 0.0
	group_by_account = cint(filters.get("group_by_account"))
	sub = {"debit": 0.0, "credit": 0.0}
	current_account = None

	def flush_subtotal():
		if current_account is not None and group_by_account:
			data.append(
				{
					"account": current_account,
					"remarks": _("Cộng tài khoản"),
					"debit": sub["debit"],
					"credit": sub["credit"],
					"currency": currency,
					"bold": 1,
				}
			)

	for r in rows:
		if group_by_account and r.account != current_account:
			flush_subtotal()
			current_account = r.account
			sub = {"debit": 0.0, "credit": 0.0}
		elif current_account is None:
			current_account = r.account
		debit, credit = flt(r.debit), flt(r.credit)
		data.append(
			{
				"posting_date": r.posting_date,
				"voucher_type": r.voucher_type,
				"voucher_no": r.voucher_no,
				"account": r.account,
				"cost_object": r.cost_object,
				"cost_object_name": names.get(r.cost_object),
				"expense_item": r.get("expense_item"),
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
