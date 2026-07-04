# -*- coding: utf-8 -*-
"""Đối chiếu lắp ráp / tháo dỡ — MISA mục 7 "đối chiếu lắp ráp/tháo dỡ".

Mỗi phiếu Stock Entry purpose = 'Repack' (lắp ráp/đóng gói lại) hoặc 'Disassemble'
(tháo dỡ): so GIÁ TRỊ XUẤT (linh kiện đưa vào — total_outgoing_value) với GIÁ TRỊ
NHẬP (thành phẩm nhận về — total_incoming_value). Lệch = nhập − xuất; bình thường
lệch = chi phí bổ sung phân bổ (total_additional_costs); lệch ≠ chi phí bổ sung
là bất thường định giá.
Lọc: company + from_date/to_date + tùy chọn purpose.
"""

import frappe
from frappe import _
from frappe.utils import flt

# whitelist purpose — không nội suy input vào SQL
PURPOSES = {
	"Repack": ("Repack",),
	"Disassemble": ("Disassemble",),
	"": ("Repack", "Disassemble"),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("purpose") and filters.purpose not in PURPOSES:
		frappe.throw(_("Loại phiếu không hợp lệ: {0}").format(frappe.bold(filters.purpose)))
	if filters.get("from_date") and filters.get("to_date") and filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "voucher_no", "label": _("Số phiếu"), "fieldtype": "Link", "options": "Stock Entry", "width": 170},
		{"fieldname": "purpose", "label": _("Loại"), "fieldtype": "Data", "width": 110},
		{"fieldname": "out_val", "label": _("GT xuất (vật tư vào)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "in_val", "label": _("GT nhập (thành phẩm)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "add_cost", "label": _("Chi phí bổ sung"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "diff", "label": _("Lệch (nhập - xuất)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "abnormal", "label": _("Lệch ≠ CP bổ sung"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	purposes = PURPOSES[filters.get("purpose") or ""]

	params = {"company": filters.company, "purposes": purposes}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and se.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and se.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date

	rows = frappe.db.sql(
		"""
		select se.posting_date, se.name as voucher_no, se.purpose,
			ifnull(se.total_outgoing_value, 0) as out_val,
			ifnull(se.total_incoming_value, 0) as in_val,
			ifnull(se.total_additional_costs, 0) as add_cost
		from `tabStock Entry` se
		where se.docstatus = 1
			and se.company = %(company)s
			and se.purpose in %(purposes)s
			{conditions}
		order by se.posting_date, se.name
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	tot = {"out_val": 0.0, "in_val": 0.0, "add_cost": 0.0, "diff": 0.0, "abnormal": 0.0}
	for r in rows:
		diff = flt(r.in_val) - flt(r.out_val)
		abnormal = diff - flt(r.add_cost)
		row = {
			"posting_date": r.posting_date,
			"voucher_no": r.voucher_no,
			"purpose": r.purpose,
			"out_val": flt(r.out_val),
			"in_val": flt(r.in_val),
			"add_cost": flt(r.add_cost),
			"diff": diff,
			"abnormal": abnormal,
			"currency": currency,
		}
		data.append(row)
		for f in tot:
			tot[f] += row[f]

	if data:
		total_row = {"purpose": _("TỔNG CỘNG"), "currency": currency, "bold": 1}
		total_row.update(tot)
		data.append(total_row)
	return data
