# -*- coding: utf-8 -*-
"""Đối chiếu hóa đơn với bảng kê mua vào (MISA mục 11/15 — "đối chiếu HĐ bảng kê
mua vào vs chứng từ").

2 chiều trong kỳ from_date..to_date:
(1) Mỗi Purchase Invoice docstatus=1 → tìm trong BẢNG KÊ MUA VÀO các tờ khai
    thuế GTGT (Vietnam Tax Declaration declaration_type='01/GTGT', docstatus<2,
    child purchase_register invoice_ref = PI). Trạng thái: "Khớp" (thuế bằng
    nhau) / "Lệch tiền thuế" / "Chưa vào bảng kê".
(2) Dòng bảng kê trỏ invoice_ref KHÔNG còn là PI đã ghi sổ trong kỳ → liệt kê
    cuối "Trong bảng kê nhưng không có chứng từ" (hóa đơn đã hủy/sửa).
Thuế chứng từ = base_total_taxes_and_charges; thuế bảng kê = Σ vat_amount các
dòng (dòng exclude=1 bỏ qua). Dòng TỔNG CỘNG cuối.
"""

import frappe
from frappe import _
from frappe.utils import flt

TOL = 1.0  # dung sai so khớp tiền thuế (đồng)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "chung_tu", "label": _("Chứng từ"), "fieldtype": "Link", "options": "Purchase Invoice", "width": 160},
		{"fieldname": "ngay", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "so_hoa_don", "label": _("Số hóa đơn"), "fieldtype": "Data", "width": 110},
		{"fieldname": "ncc", "label": _("Nhà cung cấp"), "fieldtype": "Data", "width": 200},
		{"fieldname": "thue_chung_tu", "label": _("Thuế theo chứng từ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "to_khai", "label": _("Tờ khai"), "fieldtype": "Link", "options": "Vietnam Tax Declaration", "width": 160},
		{"fieldname": "thue_bang_ke", "label": _("Thuế theo bảng kê"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "chenh_lech", "label": _("Chênh lệch"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "trang_thai", "label": _("Trạng thái"), "fieldtype": "Data", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _register_lines(filters):
	"""Dòng bảng kê mua vào các tờ khai 01/GTGT giao kỳ lọc: {invoice_ref: {...}}
	+ list dòng không khớp invoice_ref."""
	return frappe.db.sql(
		"""
		SELECT l.invoice_ref, l.einvoice_number, l.party_name,
			SUM(l.vat_amount) AS vat_amount,
			MAX(d.name) AS to_khai
		FROM `tabVietnam VAT Purchase Register Line` l
		INNER JOIN `tabVietnam Tax Declaration` d
			ON d.name = l.parent AND l.parenttype = 'Vietnam Tax Declaration'
		WHERE d.docstatus < 2
			AND d.company = %(company)s
			AND d.declaration_type = '01/GTGT'
			AND IFNULL(l.exclude, 0) = 0
			AND d.from_date <= %(to_date)s
			AND d.to_date >= %(from_date)s
		GROUP BY l.invoice_ref, l.einvoice_number, l.party_name
		""",
		{
			"company": filters.company,
			"from_date": filters.from_date,
			"to_date": filters.to_date,
		},
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	fields = ["name", "posting_date", "supplier", "supplier_name", "base_total_taxes_and_charges"]
	has_einvoice = frappe.db.has_column("Purchase Invoice", "vn_einvoice_number")
	if has_einvoice:
		fields.append("vn_einvoice_number")
	invoices = frappe.get_all(
		"Purchase Invoice",
		filters={
			"docstatus": 1,
			"company": filters.company,
			"posting_date": ["between", [filters.from_date, filters.to_date]],
		},
		fields=fields,
		order_by="posting_date asc, name asc",
	)

	reg_by_invoice = {}
	for r in _register_lines(filters):
		if r.invoice_ref:
			agg = reg_by_invoice.setdefault(
				r.invoice_ref, {"vat_amount": 0.0, "to_khai": r.to_khai}
			)
			agg["vat_amount"] += flt(r.vat_amount)

	data = []
	t_ct = t_bk = 0.0
	matched_refs = set()
	for inv in invoices:
		thue_ct = flt(inv.base_total_taxes_and_charges)
		reg = reg_by_invoice.get(inv.name)
		thue_bk = flt(reg["vat_amount"]) if reg else 0.0
		if reg:
			matched_refs.add(inv.name)
			status = _("Khớp") if abs(thue_ct - thue_bk) <= TOL else _("Lệch tiền thuế")
		else:
			status = _("Chưa vào bảng kê")
		t_ct += thue_ct
		t_bk += thue_bk
		data.append(
			{
				"chung_tu": inv.name,
				"ngay": inv.posting_date,
				"so_hoa_don": inv.get("vn_einvoice_number"),
				"ncc": inv.supplier_name or inv.supplier,
				"thue_chung_tu": thue_ct,
				"to_khai": reg["to_khai"] if reg else None,
				"thue_bang_ke": thue_bk if reg else None,
				"chenh_lech": thue_ct - thue_bk if reg else None,
				"trang_thai": status,
				"currency": currency,
			}
		)

	# Chiều (2): dòng bảng kê không có chứng từ tương ứng trong kỳ
	for ref, agg in reg_by_invoice.items():
		if ref in matched_refs:
			continue
		vat = flt(agg["vat_amount"])
		t_bk += vat
		data.append(
			{
				"chung_tu": ref,
				"to_khai": agg["to_khai"],
				"thue_bang_ke": vat,
				"trang_thai": _("Trong bảng kê, không có chứng từ trong kỳ"),
				"currency": currency,
			}
		)

	if data:
		data.append(
			{
				"ncc": _("TỔNG CỘNG"),
				"thue_chung_tu": t_ct,
				"thue_bang_ke": t_bk,
				"chenh_lech": t_ct - t_bk,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
