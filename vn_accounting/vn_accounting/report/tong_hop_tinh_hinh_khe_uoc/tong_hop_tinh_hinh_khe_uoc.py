# -*- coding: utf-8 -*-
"""Tổng hợp tình hình khế ước vay (MISA mục 4 — Tiền gửi/Khế ước).

Mỗi Vietnam Loan Contract (docstatus=1) 1 dòng: đối tượng, ngày vay, số tiền,
lãi suất, ĐÃ TRẢ GỐC (Σ principal_amount các kỳ paid=1), CÒN NỢ GỐC, LÃI ĐÃ TRẢ
(Σ interest_amount các kỳ paid=1), kỳ đã trả/tổng kỳ, trạng thái.

Filter loan_type ("Đi vay"/"Cho vay") — 2 entry catalog preset (BC khế ước đi
vay / cho vay). Số kỳ đã trả lấy theo cờ line.paid (trạng thái hiện hành).
Dòng TỔNG CỘNG cuối.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

LOAN_TYPES = ("Đi vay", "Cho vay")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("loan_type") and filters.loan_type not in LOAN_TYPES:
		frappe.throw(_("Loại khế ước không hợp lệ: {0}").format(frappe.bold(filters.loan_type)))


def get_columns():
	return [
		{"fieldname": "khe_uoc", "label": _("Khế ước"), "fieldtype": "Link", "options": "Vietnam Loan Contract", "width": 150},
		{"fieldname": "loai", "label": _("Loại"), "fieldtype": "Data", "width": 80},
		{"fieldname": "doi_tuong", "label": _("Đối tượng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "ngay_vay", "label": _("Ngày vay"), "fieldtype": "Date", "width": 100},
		{"fieldname": "so_tien", "label": _("Số tiền vay"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "lai_suat", "label": _("Lãi suất (%/năm)"), "fieldtype": "Percent", "width": 110},
		{"fieldname": "da_tra_goc", "label": _("Đã trả gốc"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "con_no_goc", "label": _("Còn nợ gốc"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "lai_da_tra", "label": _("Lãi đã trả"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "ky_da_tra", "label": _("Kỳ đã trả/tổng"), "fieldtype": "Data", "width": 100},
		{"fieldname": "trang_thai", "label": _("Trạng thái"), "fieldtype": "Data", "width": 110},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _paid_sums(loan_names):
	"""{loan: {da_tra_goc, lai_da_tra, ky_da_tra, tong_ky}} từ child repayment lines."""
	if not loan_names:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT parent,
			COUNT(name) AS tong_ky,
			SUM(CASE WHEN paid = 1 THEN 1 ELSE 0 END) AS ky_da_tra,
			IFNULL(SUM(CASE WHEN paid = 1 THEN principal_amount ELSE 0 END), 0) AS da_tra_goc,
			IFNULL(SUM(CASE WHEN paid = 1 THEN interest_amount ELSE 0 END), 0) AS lai_da_tra
		FROM `tabVietnam Loan Repayment Line`
		WHERE parenttype = 'Vietnam Loan Contract' AND parent IN %(parents)s
		GROUP BY parent
		""",
		{"parents": tuple(loan_names)},
		as_dict=1,
	)
	return {r.parent: r for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	loan_filters = {"company": filters.company, "docstatus": 1}
	if filters.get("loan_type"):
		loan_filters["loan_type"] = filters.loan_type
	loans = frappe.get_all(
		"Vietnam Loan Contract",
		filters=loan_filters,
		fields=[
			"name", "loan_type", "party_type", "party_name", "amount",
			"interest_rate", "start_date", "months", "status",
		],
		order_by="start_date asc, name asc",
	)
	sums = _paid_sums([l.name for l in loans])

	data = []
	t_tien = t_goc = t_no = t_lai = 0.0
	for loan in loans:
		s = sums.get(loan.name) or frappe._dict()
		so_tien = flt(loan.amount)
		da_tra_goc = flt(s.get("da_tra_goc"))
		con_no = so_tien - da_tra_goc
		lai_da_tra = flt(s.get("lai_da_tra"))
		t_tien += so_tien
		t_goc += da_tra_goc
		t_no += con_no
		t_lai += lai_da_tra
		data.append(
			{
				"khe_uoc": loan.name,
				"loai": loan.loan_type,
				"doi_tuong": loan.party_name,
				"ngay_vay": loan.start_date,
				"so_tien": so_tien,
				"lai_suat": flt(loan.interest_rate),
				"da_tra_goc": da_tra_goc,
				"con_no_goc": con_no,
				"lai_da_tra": lai_da_tra,
				"ky_da_tra": "%d/%d" % (cint(s.get("ky_da_tra")), cint(s.get("tong_ky"))),
				"trang_thai": loan.status,
				"currency": currency,
			}
		)

	if data:
		data.append(
			{
				"doi_tuong": _("TỔNG CỘNG"),
				"so_tien": t_tien,
				"da_tra_goc": t_goc,
				"con_no_goc": t_no,
				"lai_da_tra": t_lai,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
