# -*- coding: utf-8 -*-
"""Chi phí theo trục — REPORT ENGINE THAM SỐ HÓA TRỤC cho cụm Tổng hợp chi phí.

Phủ loạt báo cáo MISA (catalog mục 13 — Chi phí-lãi lỗ):
	axis = cost_center   → Chi phí theo đơn vị
	axis = expense_item  → Chi phí theo khoản mục chi phí (KMCP)
	axis = both          → Chi phí theo đơn vị VÀ khoản mục chi phí (kết hợp)
Kèm detail 0/1 (TH / chi tiết từng bút toán GL) — phủ cặp mẫu TH+CT.

Nguồn: GL Entry (is_cancelled = 0) join Account, TK chi phí 6xx/8xx (632/635/
641/642/811/821...). Cột đo:
	PS Nợ    = sum(debit)  — chi phí phát sinh
	PS Có    = sum(credit) — ghi giảm chi phí (LOẠI bút toán kết chuyển
	           Period Closing Voucher để PS Có không bị phồng bởi kết chuyển
	           911 cuối kỳ; kết chuyển bằng Journal Entry tay thì vẫn tính —
	           ghi chú nghiệp vụ chấp nhận)
	Chi phí  = PS Nợ − PS Có

Trục expense_item là custom field dimension trên GL Entry (setup/dimensions.py)
→ kiểm has_column trước, lỗi tiếng Việt rõ ràng khi site chưa migrate dimension.

v16: toàn bộ tổng hợp dùng frappe.db.sql tham số hóa; biểu thức trục lấy từ
whitelist AXES — KHÔNG nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

# Từng chiều đơn (biểu thức SQL cố định)
DIMS = {
	"cost_center": {
		"label": "Đơn vị",
		"key_expr": "gle.cost_center",
		"fieldtype": "Link",
		"options": "Cost Center",
		"column": None,
	},
	"expense_item": {
		"label": "Khoản mục chi phí",
		"key_expr": "gle.vietnam_expense_item",
		"fieldtype": "Link",
		"options": "Vietnam Expense Item",
		"column": "vietnam_expense_item",
	},
}

# Whitelist trục — axis → danh sách chiều (both = kết hợp 2 chiều)
AXES = {
	"cost_center": ["cost_center"],
	"expense_item": ["expense_item"],
	"both": ["cost_center", "expense_item"],
}

# TK chi phí — hằng số trong code, không phải input người dùng
EXPENSE_COND = "(acc.account_number like '6%%' or acc.account_number like '8%%')"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("axis"):
		filters.axis = "cost_center"
	if filters.axis not in AXES:
		frappe.throw(_("Trục tổng hợp không hợp lệ: {0}").format(frappe.bold(filters.axis)))
	for dim_key in AXES[filters.axis]:
		column = DIMS[dim_key]["column"]
		if column and not frappe.db.has_column("GL Entry", column):
			frappe.throw(
				_(
					"Chiều phân tích {0} chưa được khởi tạo trên sổ cái (Accounting Dimension) — chạy migrate/setup dimensions trước."
				).format(frappe.bold(_(DIMS[dim_key]["label"])))
			)
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	filters.detail = cint(filters.get("detail"))


def get_columns(filters):
	columns = []
	for i, dim_key in enumerate(AXES[filters.axis]):
		dim = DIMS[dim_key]
		columns.append(
			{
				"fieldname": "axis_key" if i == 0 else "axis2_key",
				"label": _(dim["label"]),
				"fieldtype": dim["fieldtype"],
				"options": dim["options"],
				"width": 200,
			}
		)
	if filters.detail:
		columns += [
			{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
			{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
			{
				"fieldname": "voucher_no",
				"label": _("Số chứng từ"),
				"fieldtype": "Dynamic Link",
				"options": "voucher_type",
				"width": 160,
			},
			{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 170},
		]
	columns += [
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "ps_co", "label": _("Phát sinh Có (ghi giảm)"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "chi_phi", "label": _("Chi phí thuần"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def _axis_select(filters):
	"""(select_keys, group_by, order_by) theo whitelist trục."""
	dims = AXES[filters.axis]
	select_parts, group_by = [], []
	for i, dim_key in enumerate(dims):
		alias = "axis_key" if i == 0 else "axis2_key"
		expr = DIMS[dim_key]["key_expr"]
		select_parts.append("{expr} as {alias}".format(expr=expr, alias=alias))
		group_by.append(expr)
	return select_parts, group_by


def _conditions(filters, params):
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	return conditions


def get_summary_rows(filters):
	select_parts, group_by = _axis_select(filters)
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = _conditions(filters, params)
	return frappe.db.sql(
		"""
		select {select_parts},
			sum(gle.debit) as ps_no,
			sum(gle.credit) as ps_co
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.voucher_type != 'Period Closing Voucher'
			and gle.posting_date <= %(to_date)s
			and {exp}
			{conditions}
		group by {group_by}
		order by {group_by}
		""".format(
			select_parts=", ".join(select_parts),
			exp=EXPENSE_COND,
			conditions=conditions,
			group_by=", ".join(group_by),
		),
		params,
		as_dict=1,
	)


def get_detail_rows(filters):
	select_parts, group_by = _axis_select(filters)
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = _conditions(filters, params)
	return frappe.db.sql(
		"""
		select {select_parts}, gle.posting_date, gle.voucher_type, gle.voucher_no,
			gle.account, gle.debit as ps_no, gle.credit as ps_co
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.voucher_type != 'Period Closing Voucher'
			and gle.posting_date <= %(to_date)s
			and {exp}
			{conditions}
		order by {group_by}, gle.posting_date, gle.voucher_no
		""".format(
			select_parts=", ".join(select_parts),
			exp=EXPENSE_COND,
			conditions=conditions,
			group_by=", ".join(group_by),
		),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	has_second = len(AXES[filters.axis]) > 1
	summary = get_summary_rows(filters)

	details_by_key = {}
	if filters.detail:
		for r in get_detail_rows(filters):
			details_by_key.setdefault((r.axis_key, r.get("axis2_key")), []).append(r)

	data = []
	tot_no = tot_co = 0.0
	for r in summary:
		ps_no = flt(r.ps_no)
		ps_co = flt(r.ps_co)
		row = {
			"axis_key": r.axis_key or _("(Chưa gán)"),
			"ps_no": ps_no,
			"ps_co": ps_co,
			"chi_phi": ps_no - ps_co,
			"currency": currency,
			"indent": 0,
		}
		if has_second:
			row["axis2_key"] = r.get("axis2_key") or _("(Chưa gán)")
		data.append(row)
		tot_no += ps_no
		tot_co += ps_co
		if filters.detail:
			for d in details_by_key.get((r.axis_key, r.get("axis2_key")), []):
				dno = flt(d.ps_no)
				dco = flt(d.ps_co)
				data.append(
					{
						"posting_date": d.posting_date,
						"voucher_type": d.voucher_type,
						"voucher_no": d.voucher_no,
						"account": d.account,
						"ps_no": dno or None,
						"ps_co": dco or None,
						"chi_phi": dno - dco,
						"currency": currency,
						"indent": 1,
					}
				)

	if data:
		data.append(
			{
				"axis_key": _("TỔNG CỘNG"),
				"ps_no": tot_no,
				"ps_co": tot_co,
				"chi_phi": tot_no - tot_co,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
