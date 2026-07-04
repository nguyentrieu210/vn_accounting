# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Liệt kê chứng từ chi phí chung theo kỳ tính giá thành (MISA — nhóm Đối chiếu).

Chi phí SX chung là GL Entry TK 627* leaf KHÔNG gắn dimension Đối tượng THCP —
đúng định nghĩa collect_overhead của engine giá thành (api/costing.py): đây là
phần chi phí chung CHỜ PHÂN BỔ trong kỳ. Report liệt kê từng chứng từ để kế toán
đối chiếu trước khi chạy phân bổ trong Kỳ tính giá thành (đối chiếu tổng cuối
báo cáo với "Tổng CP chung 627 chưa phân bổ" trên Vietnam Costing Period).

Chọn 1 Kỳ tính giá thành → tự lấy from_date/to_date của kỳ; hoặc nhập tay kỳ.
JE phân bổ CP chung engine sinh ghi CÓ 627 (không dimension trên dòng Có) cũng
hiện ở đây với số âm Nợ−Có — tổng ròng sau phân bổ = 0 là dấu hiệu kỳ đã phân
bổ đủ. v16 chặn aggregate trong get_all → frappe.db.sql tham số hóa.
"""

import frappe
from frappe import _
from frappe.utils import flt

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	company_currency,
	leaf_account_names,
	require_dimension,
	validate_dates,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	apply_costing_period(filters)
	validate_dates(filters)
	if not filters.get("from_date"):
		frappe.throw(_("Vui lòng nhập Từ ngày hoặc chọn Kỳ tính giá thành."))
	require_dimension("GL Entry")
	return get_columns(filters), get_data(filters)


def apply_costing_period(filters):
	"""Chọn kỳ tính giá thành → dùng đúng from_date/to_date của kỳ đó."""
	if not filters.get("costing_period"):
		return
	period = frappe.db.get_value(
		"Vietnam Costing Period",
		filters.costing_period,
		["company", "from_date", "to_date"],
		as_dict=True,
	)
	if not period:
		frappe.throw(_("Không tìm thấy Kỳ tính giá thành {0}").format(frappe.bold(filters.costing_period)))
	filters.company = filters.get("company") or period.company
	filters.from_date = period.from_date
	filters.to_date = period.to_date


def get_columns(filters):
	return [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
		{"fieldname": "voucher_no", "label": _("Số chứng từ"), "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 160},
		{"fieldname": "account", "label": _("Tài khoản 627"), "fieldtype": "Link", "options": "Account", "width": 210},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 260},
		{"fieldname": "debit", "label": _("Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "credit", "label": _("Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "net", "label": _("Nợ − Có (chờ phân bổ)"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = company_currency(filters.company)
	oh_accounts = leaf_account_names(filters.company, "627")
	if not oh_accounts:
		return []

	rows = frappe.db.sql(
		f"""
		select gle.posting_date, gle.voucher_type, gle.voucher_no, gle.account,
			gle.remarks, gle.debit, gle.credit
		from `tabGL Entry` gle
		where gle.is_cancelled = 0
			and gle.company = %(company)s
			and gle.account in %(accounts)s
			and gle.posting_date between %(from_date)s and %(to_date)s
			and ifnull(gle.{COST_OBJECT_FIELD}, '') = ''
		order by gle.posting_date, gle.voucher_no
		""",
		{
			"company": filters.company,
			"accounts": oh_accounts,
			"from_date": filters.from_date,
			"to_date": filters.to_date,
		},
		as_dict=1,
	)

	data = []
	total_debit = total_credit = 0.0
	for r in rows:
		debit, credit = flt(r.debit), flt(r.credit)
		data.append(
			{
				"posting_date": r.posting_date,
				"voucher_type": r.voucher_type,
				"voucher_no": r.voucher_no,
				"account": r.account,
				"remarks": r.remarks,
				"debit": debit,
				"credit": credit,
				"net": debit - credit,
				"currency": currency,
			}
		)
		total_debit += debit
		total_credit += credit

	if data:
		data.append(
			{
				"remarks": _("TỔNG CỘNG (CP chung chưa phân bổ = Nợ − Có)"),
				"debit": total_debit,
				"credit": total_credit,
				"net": total_debit - total_credit,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
