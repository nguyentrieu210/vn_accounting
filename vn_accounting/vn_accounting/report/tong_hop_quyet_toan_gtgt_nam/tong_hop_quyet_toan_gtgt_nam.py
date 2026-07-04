# -*- coding: utf-8 -*-
"""Tổng hợp quyết toán thuế GTGT năm (MISA mục 11 — "TH quyết toán thuế GTGT năm").

12 dòng tháng của NĂM (filter year, fallback năm của to_date) từ SỔ CÁI:
	Đầu ra phát sinh   = Σ CÓ các TK 33311% trong tháng
	Đầu vào phát sinh  = Σ NỢ các TK 1331% trong tháng
	Khấu trừ trong kỳ  = Σ NỢ 33311 trên các chứng từ CÓ đối ứng Có 1331
	                     (bút toán khấu trừ Nợ 33311 / Có 1331 của khóa sổ VAT)
	Nộp/giảm khác      = Σ NỢ 33311 còn lại (nộp NSNN, điều chỉnh)
	Còn phải nộp cuối kỳ = dư CÓ 33311 lũy kế đến cuối tháng (gồm dư đầu năm)
Dòng "Cộng cả năm" cuối. GL Entry is_cancelled = 0; account_number LIKE cố định
(33311/1331 — không nội suy input người dùng vào SQL).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not cint(filters.get("year")):
		if filters.get("to_date"):
			filters.year = cint(str(getdate(filters.to_date))[:4])
		else:
			filters.year = cint(nowdate()[:4])
	filters.year = cint(filters.year)
	if not (1900 <= filters.year <= 2200):
		frappe.throw(_("Năm không hợp lệ"))


def get_columns():
	return [
		{"fieldname": "thang", "label": _("Tháng"), "fieldtype": "Data", "width": 110},
		{"fieldname": "dau_ra", "label": _("GTGT đầu ra phát sinh"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "dau_vao", "label": _("GTGT đầu vào phát sinh"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "khau_tru", "label": _("Khấu trừ trong kỳ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "da_nop", "label": _("Nộp/giảm khác"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "con_phai_nop", "label": _("Còn phải nộp cuối kỳ"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _monthly(filters):
	"""Số liệu GL theo tháng: đầu ra (Có 33311), Nợ 33311, khấu trừ, đầu vào (Nợ 1331)."""
	params = {
		"company": filters.company,
		"year_start": "%04d-01-01" % filters.year,
		"year_end": "%04d-12-31" % filters.year,
	}
	out_rows = frappe.db.sql(
		"""
		SELECT MONTH(gle.posting_date) AS month,
			IFNULL(SUM(gle.credit), 0) AS credit_33311,
			IFNULL(SUM(gle.debit), 0) AS debit_33311,
			IFNULL(SUM(CASE WHEN EXISTS (
				SELECT 1
				FROM `tabGL Entry` g2
				INNER JOIN `tabAccount` a2 ON a2.name = g2.account
				WHERE g2.voucher_type = gle.voucher_type
					AND g2.voucher_no = gle.voucher_no
					AND g2.is_cancelled = 0
					AND g2.credit > 0
					AND a2.account_number LIKE '1331%%'
			) THEN gle.debit ELSE 0 END), 0) AS khau_tru
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date BETWEEN %(year_start)s AND %(year_end)s
			AND acc.account_number LIKE '33311%%'
		GROUP BY MONTH(gle.posting_date)
		""",
		params,
		as_dict=1,
	)
	in_rows = frappe.db.sql(
		"""
		SELECT MONTH(gle.posting_date) AS month, IFNULL(SUM(gle.debit), 0) AS debit_1331
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date BETWEEN %(year_start)s AND %(year_end)s
			AND acc.account_number LIKE '1331%%'
		GROUP BY MONTH(gle.posting_date)
		""",
		params,
		as_dict=1,
	)
	by_month = {}
	for r in out_rows:
		by_month.setdefault(cint(r.month), {}).update(
			{
				"dau_ra": flt(r.credit_33311),
				"no_33311": flt(r.debit_33311),
				"khau_tru": flt(r.khau_tru),
			}
		)
	for r in in_rows:
		by_month.setdefault(cint(r.month), {})["dau_vao"] = flt(r.debit_1331)
	return by_month


def _opening_33311(filters):
	"""Dư CÓ 33311 đầu năm (Σ credit − debit trước 01/01)."""
	row = frappe.db.sql(
		"""
		SELECT IFNULL(SUM(gle.credit - gle.debit), 0) AS balance
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date < %(year_start)s
			AND acc.account_number LIKE '33311%%'
		""",
		{"company": filters.company, "year_start": "%04d-01-01" % filters.year},
		as_dict=1,
	)
	return flt(row[0].balance) if row else 0.0


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	by_month = _monthly(filters)
	balance = _opening_33311(filters)

	data = [
		{
			"thang": _("Dư đầu năm"),
			"con_phai_nop": balance,
			"currency": currency,
			"bold": 1,
		}
	]
	tot = {"dau_ra": 0.0, "dau_vao": 0.0, "khau_tru": 0.0, "da_nop": 0.0}
	for m in range(1, 13):
		v = by_month.get(m) or {}
		dau_ra = flt(v.get("dau_ra"))
		dau_vao = flt(v.get("dau_vao"))
		khau_tru = flt(v.get("khau_tru"))
		da_nop = flt(v.get("no_33311")) - khau_tru
		balance += dau_ra - flt(v.get("no_33311"))
		data.append(
			{
				"thang": _("Tháng {0}").format(m),
				"dau_ra": dau_ra,
				"dau_vao": dau_vao,
				"khau_tru": khau_tru,
				"da_nop": da_nop,
				"con_phai_nop": balance,
				"currency": currency,
			}
		)
		tot["dau_ra"] += dau_ra
		tot["dau_vao"] += dau_vao
		tot["khau_tru"] += khau_tru
		tot["da_nop"] += da_nop

	data.append(
		{
			"thang": _("Cộng cả năm"),
			"dau_ra": tot["dau_ra"],
			"dau_vao": tot["dau_vao"],
			"khau_tru": tot["khau_tru"],
			"da_nop": tot["da_nop"],
			"con_phai_nop": balance,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
