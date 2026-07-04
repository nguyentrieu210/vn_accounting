# -*- coding: utf-8 -*-
"""Sổ nhật ký bán hàng (S03a4-DN, Thông tư 200) — Script Report trên Sales Invoice.

Nhật ký bán hàng thời gian thực: mỗi dòng = 1 Sales Invoice đã ghi sổ (docstatus = 1)
trong kỳ, gồm cả hóa đơn TRẢ LẠI (is_return = 1, số tiền âm tự giảm doanh thu).
Cột: Ngày | Số chứng từ | Khách hàng | Diễn giải | TK Nợ (131...) | TK Có (511...) |
Tiền hàng | Thuế GTGT | Tổng cộng. Dòng tổng cộng cuối.

TK Nợ lấy từ debit_to của hóa đơn (TK phải thu 131); TK Có gộp distinct
income_account của các dòng hàng (511...). Số tiền theo base currency:
base_net_total / base_total_taxes_and_charges / base_grand_total.
Theo khuôn so_nhat_ky_thu_tien (S03a1-DN).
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
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Link",
			"options": "Sales Invoice",
			"width": 160,
		},
		{
			"fieldname": "customer",
			"label": _("Khách hàng"),
			"fieldtype": "Link",
			"options": "Customer",
			"width": 160,
		},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 240},
		{"fieldname": "debit_account", "label": _("TK Nợ"), "fieldtype": "Data", "width": 140},
		{"fieldname": "credit_account", "label": _("TK Có"), "fieldtype": "Data", "width": 140},
		{"fieldname": "tien_hang", "label": _("Tiền hàng"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "thue", "label": _("Thuế GTGT"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "tong_cong", "label": _("Tổng cộng"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_invoices(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and si.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("customer"):
		conditions += " and si.customer = %(customer)s"
		params["customer"] = filters.customer

	return frappe.db.sql(
		"""
		select
			si.name, si.posting_date, si.customer, si.customer_name, si.remarks,
			si.is_return, si.debit_to,
			si.base_net_total, si.base_total_taxes_and_charges, si.base_grand_total,
			(
				select group_concat(distinct sii.income_account separator ', ')
				from `tabSales Invoice Item` sii
				where sii.parent = si.name
			) as income_accounts
		from `tabSales Invoice` si
		where si.docstatus = 1
			and si.company = %(company)s
			and si.posting_date <= %(to_date)s
			{conditions}
		order by si.posting_date asc, si.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def _remarks(inv):
	if inv.remarks and inv.remarks != "No Remarks":
		return inv.remarks
	label = _("Trả lại hàng bán") if inv.is_return else _("Bán hàng cho")
	return "{0} {1}".format(label, inv.customer_name or inv.customer)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	invoices = get_invoices(filters)

	data = []
	tot = {"tien_hang": 0.0, "thue": 0.0, "tong_cong": 0.0}
	for inv in invoices:
		tien_hang = flt(inv.base_net_total)
		thue = flt(inv.base_total_taxes_and_charges)
		tong = flt(inv.base_grand_total)
		data.append(
			{
				"posting_date": inv.posting_date,
				"voucher_no": inv.name,
				"customer": inv.customer,
				"remarks": _remarks(inv),
				"debit_account": inv.debit_to,
				"credit_account": inv.income_accounts,
				"tien_hang": tien_hang,
				"thue": thue,
				"tong_cong": tong,
				"currency": currency,
			}
		)
		tot["tien_hang"] += tien_hang
		tot["thue"] += thue
		tot["tong_cong"] += tong

	if data:
		data.append(
			{
				"remarks": _("TỔNG CỘNG"),
				"tien_hang": tot["tien_hang"],
				"thue": tot["thue"],
				"tong_cong": tot["tong_cong"],
				"currency": currency,
				"bold": 1,
			}
		)
	return data
