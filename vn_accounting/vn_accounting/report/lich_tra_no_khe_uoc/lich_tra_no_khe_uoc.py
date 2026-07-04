# -*- coding: utf-8 -*-
"""Tổng hợp lịch trả nợ khế ước vay (MISA mục 4 — "TH lịch trả nợ khế ước vay").

Toàn bộ kỳ trả nợ (Vietnam Loan Repayment Line) của các khế ước docstatus=1,
sắp theo NGÀY ĐẾN HẠN: khế ước, loại, đối tượng, kỳ, ngày đến hạn, gốc, lãi,
tổng, trạng thái (Đã trả / Chưa trả / QUÁ HẠN nếu chưa trả và đến hạn trước
hôm nay), chứng từ trả. Filters: company, loan_type, from/to áp lên due_date,
only_unpaid (mặc định 0 — hiện cả kỳ đã trả). Dòng TỔNG CỘNG cuối (kèm tổng
phần CHƯA trả).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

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
		{"fieldname": "doi_tuong", "label": _("Đối tượng"), "fieldtype": "Data", "width": 170},
		{"fieldname": "ky", "label": _("Kỳ"), "fieldtype": "Int", "width": 50},
		{"fieldname": "den_han", "label": _("Ngày đến hạn"), "fieldtype": "Date", "width": 110},
		{"fieldname": "goc", "label": _("Gốc"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "lai", "label": _("Lãi"), "fieldtype": "Currency", "options": "currency", "width": 120},
		{"fieldname": "tong", "label": _("Tổng phải trả"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "trang_thai", "label": _("Trạng thái"), "fieldtype": "Data", "width": 100},
		{"fieldname": "chung_tu", "label": _("Chứng từ trả"), "fieldtype": "Link", "options": "Journal Entry", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	params = {"company": filters.company}
	conditions = ""
	if filters.get("loan_type"):
		conditions += " AND c.loan_type = %(loan_type)s"
		params["loan_type"] = filters.loan_type
	if filters.get("loan"):
		conditions += " AND c.name = %(loan)s"
		params["loan"] = filters.loan
	if filters.get("from_date"):
		conditions += " AND l.due_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " AND l.due_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if cint(filters.get("only_unpaid")):
		conditions += " AND IFNULL(l.paid, 0) = 0"
	return frappe.db.sql(
		"""
		SELECT c.name AS khe_uoc, c.loan_type, c.party_name,
			l.ky, l.due_date, l.principal_amount, l.interest_amount,
			l.paid, l.journal_entry
		FROM `tabVietnam Loan Repayment Line` l
		INNER JOIN `tabVietnam Loan Contract` c
			ON c.name = l.parent AND l.parenttype = 'Vietnam Loan Contract'
		WHERE c.docstatus = 1
			AND c.company = %(company)s
			{conditions}
		ORDER BY l.due_date, c.name, l.ky
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	today = getdate(nowdate())
	rows = get_rows(filters)

	data = []
	t_goc = t_lai = t_tong = 0.0
	u_tong = 0.0
	for r in rows:
		goc = flt(r.principal_amount)
		lai = flt(r.interest_amount)
		tong = goc + lai
		if cint(r.paid):
			status = _("Đã trả")
		elif r.due_date and getdate(r.due_date) < today:
			status = _("QUÁ HẠN")
		else:
			status = _("Chưa trả")
		t_goc += goc
		t_lai += lai
		t_tong += tong
		if not cint(r.paid):
			u_tong += tong
		data.append(
			{
				"khe_uoc": r.khe_uoc,
				"loai": r.loan_type,
				"doi_tuong": r.party_name,
				"ky": cint(r.ky),
				"den_han": r.due_date,
				"goc": goc,
				"lai": lai,
				"tong": tong,
				"trang_thai": status,
				"chung_tu": r.journal_entry,
				"currency": currency,
			}
		)

	if data:
		data.append(
			{
				"doi_tuong": _("TỔNG CỘNG"),
				"goc": t_goc,
				"lai": t_lai,
				"tong": t_tong,
				"currency": currency,
				"bold": 1,
			}
		)
		data.append(
			{
				"doi_tuong": _("Trong đó CHƯA trả"),
				"tong": u_tong,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
