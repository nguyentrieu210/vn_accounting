# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Tình hình thực hiện nghĩa vụ với nhà nước — TK 333 chi tiết từng khoản.

Mỗi TK leaf 333x (thuế GTGT, TTĐB, TNDN, TNCN, tài nguyên, nhà đất, phí lệ
phí...) 1 dòng:

	Số còn phải nộp đầu kỳ  = dư Có thuần (Có - Nợ) đến hết ngày liền trước kỳ
	Số phải nộp phát sinh   = phát sinh Có trong kỳ
	Số đã nộp trong kỳ      = phát sinh Nợ trong kỳ (gồm cả khấu trừ/hoàn)
	Số còn phải nộp cuối kỳ = đầu kỳ + phải nộp - đã nộp

Số ÂM = nộp thừa / còn được khấu trừ (dư Nợ). Dòng TỔNG CỘNG cuối bảng.
Nguồn: GL Entry is_cancelled = 0, giải leaf theo account_number LIKE '333%'."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

TAX_PREFIX = "333"
TOLERANCE = 0.005


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "ma_tk", "label": _("Số hiệu TK"), "fieldtype": "Data", "width": 100},
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 320},
		{
			"fieldname": "du_dau_ky",
			"label": _("Số còn phải nộp đầu kỳ"),
			"fieldtype": "Currency",
			"width": 170,
		},
		{
			"fieldname": "phai_nop",
			"label": _("Số phải nộp phát sinh"),
			"fieldtype": "Currency",
			"width": 170,
		},
		{
			"fieldname": "da_nop",
			"label": _("Số đã nộp trong kỳ"),
			"fieldtype": "Currency",
			"width": 170,
		},
		{
			"fieldname": "du_cuoi_ky",
			"label": _("Số còn phải nộp cuối kỳ"),
			"fieldtype": "Currency",
			"width": 170,
		},
	]


def get_data(filters):
	accounts = frappe.get_all(
		"Account",
		filters={
			"company": filters.company,
			"is_group": 0,
			"account_number": ("like", TAX_PREFIX + "%"),
		},
		fields=["name", "account_number", "account_name"],
		order_by="account_number, name",
	)
	if not accounts:
		return []

	opening = _gl_sums(filters.company, before_date=filters.from_date)
	period = _gl_sums(filters.company, from_date=filters.from_date, to_date=filters.to_date)

	data = []
	total = {"du_dau_ky": 0.0, "phai_nop": 0.0, "da_nop": 0.0, "du_cuoi_ky": 0.0}
	for acc in accounts:
		o_debit, o_credit = opening.get(acc.name, (0.0, 0.0))
		p_debit, p_credit = period.get(acc.name, (0.0, 0.0))
		du_dau = flt(o_credit) - flt(o_debit)  # dư Có thuần = còn phải nộp
		phai_nop = flt(p_credit)
		da_nop = flt(p_debit)
		du_cuoi = du_dau + phai_nop - da_nop
		if all(abs(v) <= TOLERANCE for v in (du_dau, phai_nop, da_nop, du_cuoi)):
			continue
		row = {
			"ma_tk": acc.account_number,
			"chi_tieu": acc.account_name or acc.name,
			"du_dau_ky": du_dau,
			"phai_nop": phai_nop,
			"da_nop": da_nop,
			"du_cuoi_ky": du_cuoi,
		}
		data.append(row)
		for key in total:
			total[key] += row[key]

	if data:
		total_row = {"ma_tk": "", "chi_tieu": _("TỔNG CỘNG"), "bold": 1}
		total_row.update(total)
		data.append(total_row)
	return data


def _gl_sums(company, from_date=None, to_date=None, before_date=None):
	"""Tổng phát sinh Nợ/Có TK 333x theo account → {account: (debit, credit)}."""
	conditions = [
		"gle.company = %(company)s",
		"gle.is_cancelled = 0",
		"acc.account_number LIKE %(prefix)s",
	]
	params = {"company": company, "prefix": TAX_PREFIX + "%"}
	if before_date:
		conditions.append("gle.posting_date < %(before_date)s")
		params["before_date"] = before_date
	else:
		if from_date:
			conditions.append("gle.posting_date >= %(from_date)s")
			params["from_date"] = from_date
		if to_date:
			conditions.append("gle.posting_date <= %(to_date)s")
			params["to_date"] = to_date

	rows = frappe.db.sql(
		"""
		SELECT gle.account, SUM(gle.debit), SUM(gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE {conditions}
		GROUP BY gle.account
		""".format(conditions=" AND ".join(conditions)),
		params,
	)
	return {row[0]: (flt(row[1]), flt(row[2])) for row in rows}
