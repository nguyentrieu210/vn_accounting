# -*- coding: utf-8 -*-
"""Bảng kê hóa đơn hàng hóa, dịch vụ bán ra (mẫu quản trị) — Script Report trên Sales Invoice.

Nguồn BA: 05_Report_Specification.md mục K2 "Bảng kê hóa đơn, chứng từ HHDV bán ra".
Cột: STT | Ngày HĐ | Số HĐ (mẫu số/ký hiệu/số) | Tên KH | MST KH | Doanh thu chưa thuế | Thuế GTGT.
Nguồn: Sales Invoice docstatus = 1 trong kỳ + custom field vn_einvoice_* (kiểm tra cột tồn tại).
"""

import frappe
from frappe import _
from frappe.utils import flt

# Custom field HĐĐT trên Sales/Purchase Invoice (module fields_buy_sell) — luôn
# kiểm tra frappe.db.has_column trước khi query để app cài từng phần không lỗi.
EINVOICE_COLUMNS = {
	"form_no": "vn_einvoice_form_no",
	"serial": "vn_einvoice_serial",
	"number": "vn_einvoice_number",
	"date": "vn_einvoice_date",
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters, "Sales Invoice", "customer", "customer_name")


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "invoice_ref", "label": _("Chứng từ"), "fieldtype": "Link", "options": "Sales Invoice", "width": 150},
		{"fieldname": "invoice_date", "label": _("Ngày hóa đơn"), "fieldtype": "Date", "width": 105},
		{"fieldname": "form_no", "label": _("Mẫu số"), "fieldtype": "Data", "width": 80},
		{"fieldname": "serial", "label": _("Ký hiệu"), "fieldtype": "Data", "width": 90},
		{"fieldname": "number", "label": _("Số hóa đơn"), "fieldtype": "Data", "width": 110},
		{"fieldname": "party_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 220},
		{"fieldname": "tax_id", "label": _("Mã số thuế"), "fieldtype": "Data", "width": 130},
		{"fieldname": "taxable", "label": _("Doanh thu chưa thuế"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "vat", "label": _("Thuế GTGT"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _existing_einvoice_columns(doctype):
	return {key: col for key, col in EINVOICE_COLUMNS.items() if frappe.db.has_column(doctype, col)}


def _party_tax_ids(party_doctype, names):
	names = list({n for n in names if n})
	if not names:
		return {}
	rows = frappe.get_all(party_doctype, filters={"name": ["in", names]}, fields=["name", "tax_id"])
	return {r.name: r.tax_id for r in rows}


def get_data(filters, doctype, party_field, party_name_field):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	cols = _existing_einvoice_columns(doctype)

	has_tax_id = frappe.db.has_column(doctype, "tax_id")
	fields = [
		"name",
		party_field,
		party_name_field,
		"posting_date",
		"base_net_total",
		"base_total_taxes_and_charges",
	] + (["tax_id"] if has_tax_id else []) + list(cols.values())

	inv_filters = {
		"docstatus": 1,
		"company": filters.company,
		"posting_date": ["between", [filters.from_date, filters.to_date]],
	}
	if filters.get("party"):
		inv_filters[party_field] = filters.party

	invoices = frappe.get_all(
		doctype, filters=inv_filters, fields=fields, order_by="posting_date asc, name asc"
	)

	party_doctype = "Customer" if doctype == "Sales Invoice" else "Supplier"
	party_tax = _party_tax_ids(party_doctype, [inv.get(party_field) for inv in invoices])

	data = []
	t_taxable = t_vat = 0.0
	for inv in invoices:
		taxable = flt(inv.base_net_total)
		vat = flt(inv.base_total_taxes_and_charges)
		tax_id = inv.get("tax_id") or party_tax.get(inv.get(party_field))
		einv_date = inv.get(cols["date"]) if cols.get("date") else None
		data.append(
			{
				"invoice_ref": inv.name,
				"invoice_date": einv_date or inv.posting_date,
				"form_no": inv.get(cols["form_no"]) if cols.get("form_no") else None,
				"serial": inv.get(cols["serial"]) if cols.get("serial") else None,
				"number": (inv.get(cols["number"]) if cols.get("number") else None) or inv.name,
				"party_name": inv.get(party_name_field) or inv.get(party_field),
				"tax_id": tax_id,
				"taxable": taxable,
				"vat": vat,
				"currency": currency,
			}
		)
		t_taxable += taxable
		t_vat += vat

	if data:
		data.append(
			{
				"party_name": _("TỔNG CỘNG"),
				"taxable": t_taxable,
				"vat": t_vat,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
