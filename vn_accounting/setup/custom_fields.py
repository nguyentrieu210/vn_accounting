"""Bộ gộp Custom Field toàn app.

Mỗi module nghiệp vụ khai báo field trong 1 file setup/fields_*.py riêng,
export hàm get_custom_fields() trả về dict theo định dạng của
frappe.custom.doctype.custom_field.custom_field.create_custom_fields:
    {"Doctype Name": [{"fieldname": ..., "fieldtype": ..., "label": ..., "insert_after": ...}, ...]}

File nào chưa tồn tại thì bỏ qua (app cài được từng phần).
"""

import importlib

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

FIELD_MODULES = [
	"vn_accounting.setup.fields_core",
	"vn_accounting.setup.fields_cash_bank",
	"vn_accounting.setup.fields_buy_sell",
	"vn_accounting.setup.fields_stock",
	"vn_accounting.setup.fields_asset",
	"vn_accounting.setup.fields_provision",
	"vn_accounting.setup.fields_parties",
	"vn_accounting.setup.fields_einvoice_adjust",
]


def create_all_custom_fields():
	for modpath in FIELD_MODULES:
		try:
			mod = importlib.import_module(modpath)
		except ImportError:
			continue
		fields = mod.get_custom_fields() or {}
		# Bỏ qua field trỏ tới DocType chưa tồn tại trên site
		fields = {dt: rows for dt, rows in fields.items() if frappe.db.exists("DocType", dt)}
		if fields:
			create_custom_fields(fields, ignore_validate=True)
