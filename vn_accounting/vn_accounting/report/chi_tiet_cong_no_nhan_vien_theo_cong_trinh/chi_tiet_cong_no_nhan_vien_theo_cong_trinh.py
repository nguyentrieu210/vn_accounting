# -*- coding: utf-8 -*-
"""Chi tiết công nợ nhân viên theo công trình — MISA mục Công trình
"công nợ NV theo công trình (CT)".

Bản CHI TIẾT của Tong Hop Cong No Nhan Vien Theo Cong Trinh: liệt kê TỪNG CHỨNG TỪ
TK 141 (party_type = 'Employee') trong kỳ, nhóm theo (Công trình × Nhân viên):
	dòng "Dư đầu kỳ" (bold) → từng chứng từ (Ngày | Chứng từ | Diễn giải | Nợ | Có
	| Dư lũy kế) → dòng "Cộng PS — dư cuối" (bold) khép nhóm.

Dimension công trình = field chuẩn `project` trên GL Entry (cùng quy ước engine
Cong No Phai Thu Theo Truc axis=project); bút toán không gán công trình gom nhóm
"(Chưa gán)". TK 141 giải leaf theo account_number LIKE '141%' (COA TT99).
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
		{"fieldname": "project", "label": _("Công trình"), "fieldtype": "Data", "width": 160},
		{"fieldname": "employee", "label": _("Nhân viên"), "fieldtype": "Link", "options": "Employee", "width": 130},
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 120},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 240},
		{"fieldname": "debit", "label": _("PS Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "credit", "label": _("PS Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "balance", "label": _("Dư lũy kế"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_advance_accounts(company):
	return frappe.get_all(
		"Account",
		filters={"company": company, "is_group": 0, "account_number": ("like", "141%")},
		pluck="name",
		order_by="account_number, name",
	)


def _common_conditions(filters, params):
	conditions = ""
	if filters.get("project"):
		conditions += " and gle.project = %(project)s"
		params["project"] = filters.project
	if filters.get("employee"):
		conditions += " and gle.party = %(employee)s"
		params["employee"] = filters.employee
	return conditions


def get_openings(filters, accounts):
	"""{(project, employee): dư đầu kỳ} — lũy kế trước from_date."""
	if not accounts or not filters.get("from_date"):
		return {}
	params = {
		"company": filters.company,
		"accounts": tuple(accounts),
		"from_date": filters.from_date,
	}
	conditions = _common_conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select ifnull(nullif(gle.project, ''), '') as project, gle.party as employee,
			sum(gle.debit - gle.credit) as opening
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.account in %(accounts)s
			and gle.party_type = 'Employee'
			and gle.posting_date < %(from_date)s
			{conditions}
		group by ifnull(nullif(gle.project, ''), ''), gle.party
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {(r.project, r.employee): flt(r.opening) for r in rows}


def get_entries(filters, accounts):
	if not accounts:
		return []
	params = {
		"company": filters.company,
		"accounts": tuple(accounts),
		"to_date": filters.to_date,
		"from_date": filters.get("from_date") or "1900-01-01",
	}
	conditions = _common_conditions(filters, params)
	return frappe.db.sql(
		"""
		select ifnull(nullif(gle.project, ''), '') as project, gle.party as employee,
			gle.posting_date, gle.voucher_type, gle.voucher_no, gle.remarks,
			ifnull(gle.debit, 0) as debit, ifnull(gle.credit, 0) as credit
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.account in %(accounts)s
			and gle.party_type = 'Employee'
			and gle.posting_date >= %(from_date)s
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by project, employee, gle.posting_date asc, gle.creation asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	accounts = get_advance_accounts(filters.company)
	openings = get_openings(filters, accounts)
	entries = get_entries(filters, accounts)

	# gom entries theo nhóm (project, employee) — SQL đã sort sẵn
	groups = {}
	order = []
	for e in entries:
		key = (e.project, e.employee)
		if key not in groups:
			groups[key] = []
			order.append(key)
		groups[key].append(e)
	# nhóm có dư đầu nhưng không phát sinh trong kỳ vẫn hiện (dư đầu = dư cuối)
	for key in sorted(openings.keys()):
		if key not in groups and flt(openings[key]):
			groups[key] = []
			order.append(key)

	data = []
	for key in order:
		project, employee = key
		project_label = project or NO_PROJECT
		opening = flt(openings.get(key, 0.0))
		data.append(
			{
				"project": project_label,
				"employee": employee,
				"remarks": _("Dư đầu kỳ"),
				"balance": opening,
				"currency": currency,
				"bold": 1,
			}
		)
		balance = opening
		total_debit = total_credit = 0.0
		for e in groups[key]:
			debit = flt(e.debit)
			credit = flt(e.credit)
			balance += debit - credit
			total_debit += debit
			total_credit += credit
			data.append(
				{
					"project": project_label,
					"employee": employee,
					"posting_date": e.posting_date,
					"voucher_type": e.voucher_type,
					"voucher_no": e.voucher_no,
					"remarks": e.remarks,
					"debit": debit or None,
					"credit": credit or None,
					"balance": balance,
					"currency": currency,
				}
			)
		data.append(
			{
				"project": project_label,
				"employee": employee,
				"remarks": _("Cộng phát sinh — dư cuối kỳ"),
				"debit": total_debit,
				"credit": total_credit,
				"balance": balance,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
