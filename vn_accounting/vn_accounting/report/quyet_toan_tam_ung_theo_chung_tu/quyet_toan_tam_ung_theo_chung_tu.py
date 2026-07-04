# -*- coding: utf-8 -*-
"""Tình hình quyết toán tạm ứng nhân viên theo chứng từ — GL 141 party Employee.

Tương đương MISA "Tình hình quyết toán tạm ứng NV theo chứng từ" (catalog mục
13 — Công nợ). Khác report "Tinh Hinh Tam Ung Nhan Vien" (S-TU — tổng theo NV),
report này liệt kê THEO TỪNG CHỨNG TỪ: mỗi dòng 1 chứng từ với số tạm ứng
(PS Nợ 141) / số hoàn-quyết toán (PS Có 141), nhóm dưới từng nhân viên kèm
dòng cộng (tổng tạm ứng, tổng quyết toán, còn lại).

Nguồn: GL Entry (is_cancelled = 0), account_number like '141%', party_type =
'Employee' — cùng điều kiện với report S-TU để 2 sổ khớp số. TK 141 dư Nợ:
còn lại = Nợ − Có (dương = tạm ứng chưa quyết toán xong).

v16 chặn aggregate trong fields của frappe.get_all → frappe.db.sql tham số hóa.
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
		{"fieldname": "employee", "label": _("Mã nhân viên"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Tên nhân viên"), "fieldtype": "Data", "width": 200},
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "tam_ung", "label": _("Tạm ứng (Nợ 141)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "quyet_toan", "label": _("Hoàn/quyết toán (Có 141)"), "fieldtype": "Currency", "options": "currency", "width": 170},
		{"fieldname": "con_lai", "label": _("Còn lại"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_rows(filters):
	"""Mỗi dòng 1 chứng từ / nhân viên: tổng Nợ, tổng Có TK 141 của chứng từ đó."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("employee"):
		conditions += " and gle.party = %(employee)s"
		params["employee"] = filters.employee

	return frappe.db.sql(
		"""
		select gle.party, min(gle.posting_date) as posting_date,
			gle.voucher_type, gle.voucher_no,
			sum(gle.debit) as tam_ung, sum(gle.credit) as quyet_toan
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.party_type = 'Employee'
			and ifnull(gle.party, '') != ''
			and ifnull(acc.account_number, '') like '141%%'
			and gle.posting_date <= %(to_date)s
			{conditions}
		group by gle.party, gle.voucher_type, gle.voucher_no
		order by gle.party, posting_date, gle.voucher_no
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_employee_names(parties):
	if not parties:
		return {}
	rows = frappe.get_all(
		"Employee",
		filters={"name": ["in", list(parties)]},
		fields=["name", "employee_name"],
	)
	return {r["name"]: r.get("employee_name") or r["name"] for r in rows}


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	rows = get_rows(filters)
	names = get_employee_names({r.party for r in rows})

	# gom theo nhân viên (query đã order theo party)
	groups = {}
	order = []
	for r in rows:
		if r.party not in groups:
			groups[r.party] = []
			order.append(r.party)
		groups[r.party].append(r)

	data = []
	tot_no = tot_co = 0.0
	for party in order:
		lines = groups[party]
		g_no = g_co = 0.0
		for i, r in enumerate(lines):
			tam_ung = flt(r.tam_ung)
			quyet_toan = flt(r.quyet_toan)
			g_no += tam_ung
			g_co += quyet_toan
			data.append(
				{
					"employee": party if i == 0 else None,
					"employee_name": names.get(party, party) if i == 0 else None,
					"posting_date": r.posting_date,
					"voucher_type": r.voucher_type,
					"voucher_no": r.voucher_no,
					"tam_ung": tam_ung or None,
					"quyet_toan": quyet_toan or None,
					"con_lai": tam_ung - quyet_toan,
					"currency": currency,
					"indent": 1,
				}
			)
		data.append(
			{
				"employee_name": _("Cộng {0}").format(names.get(party, party)),
				"tam_ung": g_no,
				"quyet_toan": g_co,
				"con_lai": g_no - g_co,
				"currency": currency,
				"bold": 1,
			}
		)
		tot_no += g_no
		tot_co += g_co

	if data:
		data.append(
			{
				"employee_name": _("TỔNG CỘNG"),
				"tam_ung": tot_no,
				"quyet_toan": tot_co,
				"con_lai": tot_no - tot_co,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
