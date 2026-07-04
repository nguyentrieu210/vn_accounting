# -*- coding: utf-8 -*-
"""Lãi lỗ theo trục — REPORT ENGINE THAM SỐ HÓA TRỤC cho cụm Tổng hợp lãi lỗ.

Một Script Report phủ loạt báo cáo MISA "Lãi lỗ theo <trục>" (catalog mục 13
— Chi phí-lãi lỗ):
	axis = cost_center   → Lãi lỗ theo đơn vị (Cost Center)
	axis = statistics    → Lãi lỗ theo mã thống kê (dimension Vietnam Statistic Code)
	axis = expense_item  → Lãi lỗ theo khoản mục chi phí (dimension Vietnam Expense Item)
Kèm detail 0/1: tổng hợp (1 dòng/giá trị trục) hoặc chi tiết (liệt kê từng bút
toán GL dưới mỗi nhóm trục) — phủ cặp mẫu "TH + CT" của MISA.

Nguồn: GL Entry (is_cancelled = 0) join Account, chỉ lấy TK kết quả kinh doanh:
	Doanh thu = PHÁT SINH CÓ các TK 511/515/711 (bên Có — nên bút toán kết
	            chuyển Nợ 511/Có 911 tự bị loại, không cần lọc riêng).
	Chi phí   = PHÁT SINH NỢ các TK 6xx (gồm 632/635/641/642...) + 811 (bên Nợ
	            — kết chuyển Có 6xx/Nợ 911 cũng tự bị loại).
	Lãi lỗ    = Doanh thu − Chi phí.
GHI CHÚ đơn giản hóa: hàng bán trả lại hạch toán Nợ 511 sẽ KHÔNG trừ doanh thu
(vì chỉ cộng bên Có) — chấp nhận được với báo cáo quản trị theo trục; TK 821
(chi phí thuế TNDN) không tính vào chi phí (lãi lỗ TRƯỚC thuế TNDN). Loại thêm
voucher_type 'Period Closing Voucher' cho chắc chắn với site dùng PCV.

Trục dimension (statistics/expense_item) là CUSTOM FIELD do Accounting Dimension
tạo trên GL Entry (setup/dimensions.py) — kiểm frappe.db.has_column trước khi
query để site chưa migrate dimension báo lỗi tiếng Việt rõ ràng thay vì SQL nổ.

v16 chặn aggregate trong fields của frappe.get_all → dùng frappe.db.sql tham số
hóa; biểu thức trục lấy từ whitelist AXES — KHÔNG nội suy input vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

# Whitelist trục — key = giá trị filter `axis` (biểu thức SQL cố định, an toàn).
# `column`: custom field dimension phải kiểm has_column trước khi query.
AXES = {
	"cost_center": {
		"label": "Đơn vị",
		"key_expr": "gle.cost_center",
		"fieldtype": "Link",
		"options": "Cost Center",
		"column": None,
	},
	"statistics": {
		"label": "Mã thống kê",
		"key_expr": "gle.vietnam_statistic_code",
		"fieldtype": "Link",
		"options": "Vietnam Statistic Code",
		"column": "vietnam_statistic_code",
	},
	"expense_item": {
		"label": "Khoản mục chi phí",
		"key_expr": "gle.vietnam_expense_item",
		"fieldtype": "Link",
		"options": "Vietnam Expense Item",
		"column": "vietnam_expense_item",
	},
}

# Điều kiện tài khoản — hằng số cố định trong code, KHÔNG phải input người dùng
REVENUE_COND = "(acc.account_number like '511%%' or acc.account_number like '515%%' or acc.account_number like '711%%')"
EXPENSE_COND = "(acc.account_number like '6%%' or acc.account_number like '811%%')"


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
	column = AXES[filters.axis]["column"]
	if column and not frappe.db.has_column("GL Entry", column):
		frappe.throw(
			_(
				"Chiều phân tích {0} chưa được khởi tạo trên sổ cái (Accounting Dimension) — chạy migrate/setup dimensions trước."
			).format(frappe.bold(_(AXES[filters.axis]["label"])))
		)
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	filters.detail = cint(filters.get("detail"))


def get_columns(filters):
	axis = AXES[filters.axis]
	columns = [
		{
			"fieldname": "axis_key",
			"label": _(axis["label"]),
			"fieldtype": axis["fieldtype"],
			"options": axis["options"],
			"width": 220,
		}
	]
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
		{"fieldname": "doanh_thu", "label": _("Doanh thu"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "chi_phi", "label": _("Chi phí"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "lai_lo", "label": _("Lãi lỗ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def _conditions(filters, params):
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	return conditions


def get_summary_rows(filters):
	"""1 dòng / giá trị trục: doanh thu (Có 511/515/711) − chi phí (Nợ 6xx/811)."""
	axis = AXES[filters.axis]
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = _conditions(filters, params)
	return frappe.db.sql(
		"""
		select {key} as axis_key,
			sum(case when {rev} then gle.credit else 0 end) as doanh_thu,
			sum(case when {exp} then gle.debit else 0 end) as chi_phi
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.voucher_type != 'Period Closing Voucher'
			and gle.posting_date <= %(to_date)s
			and ({rev} or {exp})
			{conditions}
		group by {key}
		order by axis_key
		""".format(key=axis["key_expr"], rev=REVENUE_COND, exp=EXPENSE_COND, conditions=conditions),
		params,
		as_dict=1,
	)


def get_detail_rows(filters):
	"""Từng bút toán GL trên các TK kết quả — dùng cho chế độ chi tiết."""
	axis = AXES[filters.axis]
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = _conditions(filters, params)
	return frappe.db.sql(
		"""
		select {key} as axis_key, gle.posting_date, gle.voucher_type, gle.voucher_no,
			gle.account,
			case when {rev} then gle.credit else 0 end as doanh_thu,
			case when {exp} then gle.debit else 0 end as chi_phi
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.voucher_type != 'Period Closing Voucher'
			and gle.posting_date <= %(to_date)s
			and ({rev} or {exp})
			{conditions}
		order by axis_key, gle.posting_date, gle.voucher_no, gle.account
		""".format(key=axis["key_expr"], rev=REVENUE_COND, exp=EXPENSE_COND, conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	summary = get_summary_rows(filters)

	data = []
	tot_dt = tot_cp = 0.0
	details_by_axis = {}
	if filters.detail:
		for r in get_detail_rows(filters):
			details_by_axis.setdefault(r.axis_key, []).append(r)

	for r in summary:
		dt = flt(r.doanh_thu)
		cp = flt(r.chi_phi)
		data.append(
			{
				"axis_key": r.axis_key or _("(Chưa gán)"),
				"doanh_thu": dt,
				"chi_phi": cp,
				"lai_lo": dt - cp,
				"currency": currency,
				"indent": 0,
			}
		)
		tot_dt += dt
		tot_cp += cp
		if filters.detail:
			for d in details_by_axis.get(r.axis_key, []):
				ddt = flt(d.doanh_thu)
				dcp = flt(d.chi_phi)
				data.append(
					{
						"posting_date": d.posting_date,
						"voucher_type": d.voucher_type,
						"voucher_no": d.voucher_no,
						"account": d.account,
						"doanh_thu": ddt or None,
						"chi_phi": dcp or None,
						"lai_lo": ddt - dcp,
						"currency": currency,
						"indent": 1,
					}
				)

	if data:
		data.append(
			{
				"axis_key": _("TỔNG CỘNG"),
				"doanh_thu": tot_dt,
				"chi_phi": tot_cp,
				"lai_lo": tot_dt - tot_cp,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
