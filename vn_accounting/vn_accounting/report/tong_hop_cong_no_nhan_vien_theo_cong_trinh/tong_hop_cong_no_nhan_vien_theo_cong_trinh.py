# -*- coding: utf-8 -*-
"""Tổng hợp công nợ nhân viên theo công trình — MISA mục Công trình
"công nợ NV theo công trình (TH)".

Công nợ NHÂN VIÊN = TK 141 "Tạm ứng" theo dõi party_type = 'Employee'
(setup/coa_party_types.py gắn 141 account_type Receivable — xem api/advance.py).
Dimension CÔNG TRÌNH = field chuẩn `project` trên GL Entry (cùng quy ước engine
Cong No Phai Thu Theo Truc axis=project); bút toán không gán công trình gom vào
nhóm "(Chưa gán)".

Mỗi (Công trình × Nhân viên) 1 dòng: Dư đầu kỳ | PS Nợ (tạm ứng) | PS Có (quyết
toán/thu hồi) | Dư cuối kỳ. Kết thúc bằng dòng TỔNG CỘNG.

TK 141 giải leaf theo account_number LIKE '141%' (COA TT99 nhiều TK group).
Nguồn GL Entry (is_cancelled = 0); v16 → frappe.db.sql tham số hóa.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

NO_PROJECT = "(Chưa gán)"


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
		{"fieldname": "project", "label": _("Công trình"), "fieldtype": "Data", "width": 180},
		{"fieldname": "employee", "label": _("Nhân viên"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Tên nhân viên"), "fieldtype": "Data", "width": 180},
		{"fieldname": "opening", "label": _("Dư đầu kỳ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "debit", "label": _("PS Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "credit", "label": _("PS Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "closing", "label": _("Dư cuối kỳ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_advance_accounts(company):
	"""TK 141 leaf của company — giải theo account_number LIKE (COA TT99)."""
	return frappe.get_all(
		"Account",
		filters={"company": company, "is_group": 0, "account_number": ("like", "141%")},
		pluck="name",
		order_by="account_number, name",
	)


def get_rows(filters, accounts):
	if not accounts:
		return []
	params = {
		"company": filters.company,
		"accounts": tuple(accounts),
		"to_date": filters.to_date,
		"from_date": filters.get("from_date") or "1900-01-01",
	}
	conditions = ""
	if filters.get("project"):
		conditions += " and gle.project = %(project)s"
		params["project"] = filters.project
	if filters.get("employee"):
		conditions += " and gle.party = %(employee)s"
		params["employee"] = filters.employee
	return frappe.db.sql(
		"""
		select ifnull(nullif(gle.project, ''), '') as project,
			gle.party as employee,
			sum(if(gle.posting_date < %(from_date)s, gle.debit - gle.credit, 0)) as opening,
			sum(if(gle.posting_date >= %(from_date)s, gle.debit, 0)) as debit,
			sum(if(gle.posting_date >= %(from_date)s, gle.credit, 0)) as credit
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.account in %(accounts)s
			and gle.party_type = 'Employee'
			and gle.posting_date <= %(to_date)s
			{conditions}
		group by ifnull(nullif(gle.project, ''), ''), gle.party
		order by project, employee
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	rows = get_rows(filters, get_advance_accounts(filters.company))

	# tên nhân viên tra 1 lượt
	employees = sorted({r.employee for r in rows if r.employee})
	names = {}
	if employees:
		names = dict(
			frappe.db.sql(
				"select name, employee_name from `tabEmployee` where name in %(employees)s",
				{"employees": tuple(employees)},
			)
		)

	data = []
	tot = {"opening": 0.0, "debit": 0.0, "credit": 0.0, "closing": 0.0}
	for r in rows:
		opening = flt(r.opening)
		debit = flt(r.debit)
		credit = flt(r.credit)
		closing = opening + debit - credit
		if not (opening or debit or credit):
			continue
		data.append(
			{
				"project": r.project or NO_PROJECT,
				"employee": r.employee,
				"employee_name": names.get(r.employee),
				"opening": opening,
				"debit": debit,
				"credit": credit,
				"closing": closing,
				"currency": currency,
			}
		)
		tot["opening"] += opening
		tot["debit"] += debit
		tot["credit"] += credit
		tot["closing"] += closing

	if data:
		data.append(
			{
				"employee_name": _("TỔNG CỘNG"),
				"opening": tot["opening"],
				"debit": tot["debit"],
				"credit": tot["credit"],
				"closing": tot["closing"],
				"currency": currency,
				"bold": 1,
			}
		)
	return data
