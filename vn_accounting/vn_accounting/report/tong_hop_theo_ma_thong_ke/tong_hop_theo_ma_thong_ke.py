# -*- coding: utf-8 -*-
"""Báo cáo tổng hợp theo mã thống kê — PS Nợ/Có nhóm theo dimension Mã thống kê.

Tương đương MISA "BC tổng hợp theo mã thống kê" (catalog mục 13 — Sổ sách).

Mã thống kê là Accounting Dimension trên GL Entry (custom field
`vietnam_statistic_code` — setup/dimensions.py tạo, master Vietnam Statistic
Code). Chỉ tính bút toán CÓ gán mã thống kê; detail 0/1:
	detail = 0 → mỗi mã thống kê 1 dòng (PS Nợ, PS Có)
	detail = 1 → dưới mỗi mã liệt kê theo TÀI KHOẢN (mã × TK)

Kiểm frappe.db.has_column trước khi query — site chưa migrate dimension nhận
lỗi tiếng Việt rõ ràng thay vì SQL nổ "Unknown column".

v16: frappe.db.sql tham số hóa — không nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not frappe.db.has_column("GL Entry", "vietnam_statistic_code"):
		frappe.throw(
			_(
				"Chiều phân tích Mã thống kê chưa được khởi tạo trên sổ cái (Accounting Dimension) — chạy migrate/setup dimensions trước."
			)
		)
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	filters.detail = cint(filters.get("detail"))


def get_columns(filters):
	columns = [
		{
			"fieldname": "ma_thong_ke",
			"label": _("Mã thống kê"),
			"fieldtype": "Link",
			"options": "Vietnam Statistic Code",
			"width": 220,
		}
	]
	if filters.detail:
		columns.append(
			{"fieldname": "account", "label": _("Tài khoản"), "fieldtype": "Link", "options": "Account", "width": 200}
		)
	columns += [
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_rows(filters, by_account=False):
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("statistic_code"):
		conditions += " and gle.vietnam_statistic_code = %(statistic_code)s"
		params["statistic_code"] = filters.statistic_code

	group_by = "gle.vietnam_statistic_code"
	select_account = ""
	if by_account:
		group_by += ", gle.account"
		select_account = ", gle.account"

	return frappe.db.sql(
		"""
		select gle.vietnam_statistic_code as ma_thong_ke{select_account},
			sum(gle.debit) as ps_no, sum(gle.credit) as ps_co
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and ifnull(gle.vietnam_statistic_code, '') != ''
			and gle.posting_date <= %(to_date)s
			{conditions}
		group by {group_by}
		order by {group_by}
		""".format(select_account=select_account, conditions=conditions, group_by=group_by),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	summary = get_rows(filters, by_account=False)

	details_by_code = {}
	if filters.detail:
		for r in get_rows(filters, by_account=True):
			details_by_code.setdefault(r.ma_thong_ke, []).append(r)

	data = []
	tot_no = tot_co = 0.0
	for r in summary:
		ps_no = flt(r.ps_no)
		ps_co = flt(r.ps_co)
		data.append(
			{
				"ma_thong_ke": r.ma_thong_ke,
				"ps_no": ps_no,
				"ps_co": ps_co,
				"currency": currency,
				"indent": 0,
				"bold": 1 if filters.detail else 0,
			}
		)
		tot_no += ps_no
		tot_co += ps_co
		for d in details_by_code.get(r.ma_thong_ke, []):
			data.append(
				{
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
				"ma_thong_ke": _("TỔNG CỘNG"),
				"ps_no": tot_no,
				"ps_co": tot_co,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
