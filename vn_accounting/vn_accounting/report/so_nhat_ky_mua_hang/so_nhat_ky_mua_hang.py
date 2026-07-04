# -*- coding: utf-8 -*-
"""Sổ nhật ký mua hàng (S03a3-DN, Thông tư 200) — Script Report trên Purchase Invoice.

Nguồn BA: docs/MISA_Report_Catalog.md mục 5 "Mua hàng" — "Sổ nhật ký mua hàng".
Mỗi dòng = 1 Purchase Invoice docstatus = 1 trong kỳ from_date..to_date theo Company
(+ Supplier tùy chọn). GỒM hóa đơn trả lại is_return = 1 (số tiền âm tự nhiên).

Cột: Ngày | Số chứng từ | NCC | Tên NCC | TK Nợ (156/6xx — số hiệu tài khoản
expense_account của các dòng hàng, gộp distinct) | TK Có (331 — credit_to) |
Tiền hàng (base_net_total) | Thuế GTGT (base_total_taxes_and_charges, TK 1331) |
Tổng cộng (base_grand_total). Dòng tổng cuối.

Số hiệu TK lấy từ `tabAccount.account_number` (fallback tên account nếu trống).
SQL tham số hóa (v16 chặn aggregate trong fields của get_all).
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 105},
		{
			"fieldname": "name",
			"label": _("Số chứng từ"),
			"fieldtype": "Link",
			"options": "Purchase Invoice",
			"width": 160,
		},
		{
			"fieldname": "supplier",
			"label": _("Nhà cung cấp"),
			"fieldtype": "Link",
			"options": "Supplier",
			"width": 150,
		},
		{"fieldname": "supplier_name", "label": _("Tên NCC"), "fieldtype": "Data", "width": 200},
		{"fieldname": "debit_accounts", "label": _("TK Nợ"), "fieldtype": "Data", "width": 120},
		{"fieldname": "credit_account", "label": _("TK Có"), "fieldtype": "Data", "width": 100},
		{"fieldname": "net_amount", "label": _("Tiền hàng"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "vat_amount", "label": _("Thuế GTGT"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "total_amount", "label": _("Tổng cộng"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_invoices(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and pi.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("supplier"):
		conditions += " and pi.supplier = %(supplier)s"
		params["supplier"] = filters.supplier

	return frappe.db.sql(
		"""
		select
			pi.name, pi.posting_date, pi.supplier, pi.supplier_name,
			pi.base_net_total, pi.base_total_taxes_and_charges, pi.base_grand_total,
			ifnull(cacc.account_number, pi.credit_to) as credit_account,
			group_concat(distinct ifnull(dacc.account_number, pii.expense_account) separator ', ')
				as debit_accounts
		from `tabPurchase Invoice` pi
		inner join `tabPurchase Invoice Item` pii on pii.parent = pi.name
		left join `tabAccount` dacc on dacc.name = pii.expense_account
		left join `tabAccount` cacc on cacc.name = pi.credit_to
		where pi.docstatus = 1
			and pi.company = %(company)s
			and pi.posting_date <= %(to_date)s
			{conditions}
		group by pi.name, pi.posting_date, pi.supplier, pi.supplier_name,
			pi.base_net_total, pi.base_total_taxes_and_charges, pi.base_grand_total,
			cacc.account_number, pi.credit_to
		order by pi.posting_date asc, pi.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	invoices = get_invoices(filters)

	data = []
	t_net = t_vat = t_total = 0.0
	for inv in invoices:
		net = flt(inv.base_net_total)
		vat = flt(inv.base_total_taxes_and_charges)
		total = flt(inv.base_grand_total)
		t_net += net
		t_vat += vat
		t_total += total
		data.append(
			{
				"posting_date": inv.posting_date,
				"name": inv.name,
				"supplier": inv.supplier,
				"supplier_name": inv.supplier_name or inv.supplier,
				"debit_accounts": inv.debit_accounts,
				"credit_account": inv.credit_account,
				"net_amount": net,
				"vat_amount": vat,
				"total_amount": total,
				"currency": currency,
			}
		)

	data.append(
		{
			"supplier_name": _("TỔNG CỘNG"),
			"net_amount": t_net,
			"vat_amount": t_vat,
			"total_amount": t_total,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
