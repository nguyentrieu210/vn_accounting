# -*- coding: utf-8 -*-
"""Đối chiếu bảng kê thuế với sổ cái (MISA mục 11/15 — báo cáo đối chiếu).

So TỔNG THUẾ trên bảng kê hóa đơn với PHÁT SINH sổ cái trong kỳ from_date..to_date:
- Bán ra : Σ base_total_taxes_and_charges các Sales Invoice docstatus=1
  (cùng nguồn report "Bảng kê hóa đơn hàng hóa bán ra")  ⟷  PS CÓ các TK 33311%.
- Mua vào: Σ base_total_taxes_and_charges các Purchase Invoice docstatus=1
  (cùng nguồn "Bảng kê hóa đơn hàng hóa mua vào")        ⟷  PS NỢ các TK 1331%,
  CHỈ tính GL từ chứng từ Purchase Invoice (PS Nợ 1331 từ JE khác — mua bằng
  phiếu chi, điều chỉnh — nằm ở dòng ghi chú riêng để giải thích chênh lệch).
Kết cấu: Chỉ tiêu | Bảng kê | Sổ cái | Chênh lệch.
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
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 380},
		{"fieldname": "bang_ke", "label": _("Bảng kê"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "so_cai", "label": _("Sổ cái"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "chenh_lech", "label": _("Chênh lệch"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _invoice_tax_total(filters, doctype):
	row = frappe.db.sql(
		"""
		SELECT IFNULL(SUM(base_total_taxes_and_charges), 0) AS total
		FROM `tab{doctype}`
		WHERE docstatus = 1
			AND company = %(company)s
			AND posting_date BETWEEN %(from_date)s AND %(to_date)s
		""".format(doctype=doctype),  # doctype cố định nội bộ — không phải input
		{
			"company": filters.company,
			"from_date": filters.from_date,
			"to_date": filters.to_date,
		},
		as_dict=1,
	)
	return flt(row[0].total) if row else 0.0


def _gl_tax(filters, prefix, side, voucher_type=None):
	"""PS Nợ/Có GL các TK prefix% trong kỳ (prefix + side whitelist nội bộ)."""
	assert prefix in ("33311", "1331") and side in ("debit", "credit")
	params = {
		"company": filters.company,
		"from_date": filters.from_date,
		"to_date": filters.to_date,
		"prefix": prefix + "%",
	}
	vt_cond = ""
	if voucher_type:
		vt_cond = "AND gle.voucher_type = %(voucher_type)s"
		params["voucher_type"] = voucher_type
	row = frappe.db.sql(
		"""
		SELECT IFNULL(SUM(gle.{side}), 0) AS total
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date BETWEEN %(from_date)s AND %(to_date)s
			AND acc.account_number LIKE %(prefix)s
			{vt_cond}
		""".format(side=side, vt_cond=vt_cond),
		params,
		as_dict=1,
	)
	return flt(row[0].total) if row else 0.0


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	bk_ban_ra = _invoice_tax_total(filters, "Sales Invoice")
	gl_ban_ra = _gl_tax(filters, "33311", "credit", voucher_type="Sales Invoice")
	gl_ban_ra_all = _gl_tax(filters, "33311", "credit")

	bk_mua_vao = _invoice_tax_total(filters, "Purchase Invoice")
	gl_mua_vao = _gl_tax(filters, "1331", "debit", voucher_type="Purchase Invoice")
	gl_mua_vao_all = _gl_tax(filters, "1331", "debit")

	return [
		{
			"chi_tieu": _("Thuế GTGT bán ra: bảng kê hóa đơn ⟷ PS Có 33311 (từ hóa đơn bán)"),
			"bang_ke": bk_ban_ra,
			"so_cai": gl_ban_ra,
			"chenh_lech": bk_ban_ra - gl_ban_ra,
			"currency": currency,
			"bold": 1,
		},
		{
			"chi_tieu": _("— Tổng PS Có 33311 mọi chứng từ (tham chiếu)"),
			"so_cai": gl_ban_ra_all,
			"currency": currency,
		},
		{
			"chi_tieu": _("Thuế GTGT mua vào: bảng kê hóa đơn ⟷ PS Nợ 1331 (từ hóa đơn mua)"),
			"bang_ke": bk_mua_vao,
			"so_cai": gl_mua_vao,
			"chenh_lech": bk_mua_vao - gl_mua_vao,
			"currency": currency,
			"bold": 1,
		},
		{
			"chi_tieu": _("— Tổng PS Nợ 1331 mọi chứng từ (tham chiếu)"),
			"so_cai": gl_mua_vao_all,
			"currency": currency,
		},
	]
