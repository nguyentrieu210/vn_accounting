# -*- coding: utf-8 -*-
"""Công nợ nhân viên theo hợp đồng — GL party Employee nhóm theo NV × hợp đồng.

Tương đương MISA "Công nợ NV theo hợp đồng (TH+CT)" (catalog mục 13 — Công nợ).
detail 0/1 phủ cặp mẫu TH + CT:
	detail = 0 → mỗi (nhân viên × hợp đồng) 1 dòng: dư đầu / PS Nợ / PS Có / dư cuối
	detail = 1 → thêm từng bút toán GL (indent 1) dưới mỗi nhóm

Trục "hợp đồng": theo quy ước chung của app (cụm giá thành — costing_common.py),
hợp đồng KHÔNG phải dimension riêng mà là Accounting Dimension "Vietnam Cost
Object" với object_type = 'Hợp đồng' (Blanket Order không sinh bút toán GL nên
không link trực tiếp được). Bút toán gắn cost object loại khác hoặc không gắn
→ gom nhóm "(Chưa gán hợp đồng)".

Nguồn: GL Entry (is_cancelled = 0) có party_type = 'Employee' — phủ mọi TK công
nợ nhân viên (141 tạm ứng, 334 phải trả NLĐ...). Số dư quy ước Nợ − Có.

fieldname dimension lấy TỪ setup/dimensions.py (hằng ASCII code-owned) — không
hardcode, không nội suy input người dùng vào SQL; các giá trị lọc tham số hóa.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from vn_accounting.setup.dimensions import DIMENSIONS

#: fieldname dimension "Đối tượng tập hợp chi phí" trên GL Entry (trục hợp đồng)
COST_OBJECT_FIELD = next(
	fieldname for doctype, _label, fieldname in DIMENSIONS if doctype == "Vietnam Cost Object"
)

CONTRACT_TYPE = "Hợp đồng"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not frappe.db.has_column("GL Entry", COST_OBJECT_FIELD):
		frappe.throw(
			_(
				"Chiều phân tích Đối tượng tập hợp chi phí chưa được khởi tạo trên sổ cái (Accounting Dimension) — chạy migrate/setup dimensions trước."
			)
		)
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	filters.detail = cint(filters.get("detail"))


def get_columns(filters):
	columns = [
		{"fieldname": "employee", "label": _("Mã nhân viên"), "fieldtype": "Link", "options": "Employee", "width": 140},
		{"fieldname": "employee_name", "label": _("Tên nhân viên"), "fieldtype": "Data", "width": 200},
		{
			"fieldname": "hop_dong",
			"label": _("Hợp đồng"),
			"fieldtype": "Link",
			"options": "Vietnam Cost Object",
			"width": 180,
		},
	]
	if filters.detail:
		columns += [
			{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
			{
				"fieldname": "voucher_no",
				"label": _("Số chứng từ"),
				"fieldtype": "Dynamic Link",
				"options": "voucher_type",
				"width": 160,
			},
			{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
			{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 160},
		]
	columns += [
		{"fieldname": "du_dau", "label": _("Dư đầu kỳ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "du_cuoi", "label": _("Dư cuối kỳ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


# biểu thức trục hợp đồng — cost object phải đúng loại 'Hợp đồng', khác → NULL
_CONTRACT_EXPR = "case when vco.object_type = %(contract_type)s then gle.{field} else null end"


def _base(filters, params):
	"""(join, conditions) chung cho query dư đầu + phát sinh."""
	params["contract_type"] = CONTRACT_TYPE
	join = (
		"left join `tabVietnam Cost Object` vco on vco.name = gle.{field}".format(
			field=COST_OBJECT_FIELD
		)
	)
	conditions = " and gle.party_type = 'Employee' and ifnull(gle.party, '') != ''"
	if filters.get("employee"):
		conditions += " and gle.party = %(employee)s"
		params["employee"] = filters.employee
	return join, conditions


def get_openings(filters):
	"""{(employee, hợp đồng|''): dư đầu Nợ − Có trước from_date}."""
	if not filters.get("from_date"):
		return {}
	params = {"company": filters.company, "from_date": filters.from_date}
	join, conditions = _base(filters, params)
	contract = _CONTRACT_EXPR.format(field=COST_OBJECT_FIELD)
	rows = frappe.db.sql(
		"""
		select gle.party, {contract} as hop_dong,
			sum(gle.debit) - sum(gle.credit) as balance
		from `tabGL Entry` gle
		{join}
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.posting_date < %(from_date)s
			{conditions}
		group by gle.party, hop_dong
		""".format(contract=contract, join=join, conditions=conditions),
		params,
		as_dict=1,
	)
	return {(r.party, r.hop_dong or ""): flt(r.balance) for r in rows}


def _period_conditions(filters, params):
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	return conditions


def get_period_rows(filters):
	"""Tổng PS Nợ/Có trong kỳ theo (nhân viên, hợp đồng)."""
	params = {"company": filters.company, "to_date": filters.to_date}
	join, conditions = _base(filters, params)
	conditions += _period_conditions(filters, params)
	contract = _CONTRACT_EXPR.format(field=COST_OBJECT_FIELD)
	return frappe.db.sql(
		"""
		select gle.party, {contract} as hop_dong,
			sum(gle.debit) as ps_no, sum(gle.credit) as ps_co
		from `tabGL Entry` gle
		{join}
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.posting_date <= %(to_date)s
			{conditions}
		group by gle.party, hop_dong
		""".format(contract=contract, join=join, conditions=conditions),
		params,
		as_dict=1,
	)


def get_detail_rows(filters):
	params = {"company": filters.company, "to_date": filters.to_date}
	join, conditions = _base(filters, params)
	conditions += _period_conditions(filters, params)
	contract = _CONTRACT_EXPR.format(field=COST_OBJECT_FIELD)
	return frappe.db.sql(
		"""
		select gle.party, {contract} as hop_dong, gle.posting_date,
			gle.voucher_type, gle.voucher_no, gle.account,
			gle.debit as ps_no, gle.credit as ps_co
		from `tabGL Entry` gle
		{join}
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by gle.party, hop_dong, gle.posting_date, gle.voucher_no
		""".format(contract=contract, join=join, conditions=conditions),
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
	openings = get_openings(filters)
	period = {(r.party, r.hop_dong or ""): r for r in get_period_rows(filters)}

	keys = sorted(set(openings) | set(period))
	names = get_employee_names({k[0] for k in keys})

	details_by_key = {}
	if filters.detail:
		for r in get_detail_rows(filters):
			details_by_key.setdefault((r.party, r.hop_dong or ""), []).append(r)

	data = []
	tot_open = tot_no = tot_co = 0.0
	for key in keys:
		employee, hop_dong = key
		opening = flt(openings.get(key, 0.0))
		p = period.get(key)
		ps_no = flt(p.ps_no) if p else 0.0
		ps_co = flt(p.ps_co) if p else 0.0
		if not opening and not ps_no and not ps_co:
			continue
		data.append(
			{
				"employee": employee,
				"employee_name": names.get(employee, employee),
				"hop_dong": hop_dong or _("(Chưa gán hợp đồng)"),
				"du_dau": opening,
				"ps_no": ps_no,
				"ps_co": ps_co,
				"du_cuoi": opening + ps_no - ps_co,
				"currency": currency,
				"indent": 0,
				"bold": 1 if filters.detail else 0,
			}
		)
		tot_open += opening
		tot_no += ps_no
		tot_co += ps_co
		if filters.detail:
			for d in details_by_key.get(key, []):
				data.append(
					{
						"posting_date": d.posting_date,
						"voucher_type": d.voucher_type,
						"voucher_no": d.voucher_no,
						"account": d.account,
						"ps_no": flt(d.ps_no) or None,
						"ps_co": flt(d.ps_co) or None,
						"currency": currency,
						"indent": 1,
					}
				)

	if data:
		data.append(
			{
				"employee_name": _("TỔNG CỘNG"),
				"du_dau": tot_open,
				"ps_no": tot_no,
				"ps_co": tot_co,
				"du_cuoi": tot_open + tot_no - tot_co,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
