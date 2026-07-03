# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API phân hệ TÍNH GIÁ XUẤT KHO (Vietnam Periodic Valuation) — kỳ tính giá xuất
kho bình quân gia quyền CUỐI KỲ (nhân bản MISA "Tính giá xuất kho").

Việc TÍNH lại giá BQGQ + dựng dòng nằm ở controller (method collect() gọi qua
run_doc_method / callMethod). Module này chỉ cung cấp 2 endpoint phụ trợ cho FE:
- get_pv_defaults(company): leaf 632 gợi ý + gợi ý Từ/Đến ngày (đầu → cuối tháng).
- list_periodic_valuations(company): danh sách Vietnam Periodic Valuation cho tab.

Mọi endpoint guard require_accounting_read; đọc bằng frappe.get_all server-side.
"""

import frappe
from frappe.utils import cint, flt, get_first_day, get_last_day, nowdate

from vn_accounting.api.guards import require_accounting_read
from vn_accounting.vn_accounting.doctype.vietnam_periodic_valuation.vietnam_periodic_valuation import (
	get_default_cogs_account,
)


@frappe.whitelist()
def get_pv_defaults(company):
	"""Danh mục để FE dựng modal Kỳ tính giá xuất kho.

	Returns:
		{
			cogs_accounts:        [{name, account_number, account_name}],   # 632 leaf
			default_cogs_account: <name|None>,
			default_from_date:    <đầu tháng hiện tại>,
			default_to_date:      <cuối tháng hiện tại>,
		}
	"""
	require_accounting_read(company)

	cogs_accounts = frappe.db.sql(
		"""
		SELECT name, account_number, account_name
		FROM `tabAccount`
		WHERE company = %s AND is_group = 0 AND disabled = 0
		  AND account_number LIKE '632%%'
		ORDER BY account_number, name
		""",
		(company,),
		as_dict=True,
	)

	today = nowdate()
	return {
		"cogs_accounts": cogs_accounts,
		"default_cogs_account": get_default_cogs_account(company),
		"default_from_date": str(get_first_day(today)),
		"default_to_date": str(get_last_day(today)),
	}


@frappe.whitelist()
def list_periodic_valuations(company=None, limit=50):
	"""Danh sách Vietnam Periodic Valuation gần đây cho tab "Tính giá xuất kho".

	company bỏ trống → không lọc (user permission trên Company vẫn chặn từ guard khi
	truyền company). Trả {docs: [{name, from_date, to_date, posting_date, line_count,
	total_bqgq_cogs, total_booked_cogs, total_diff, status, journal_entry, docstatus}]}
	sắp posting_date giảm dần.
	"""
	require_accounting_read(company) if company else require_accounting_read()
	limit = min(max(cint(limit) or 50, 1), 500)
	base = {"company": company} if company else {}

	docs = frappe.get_all(
		"Vietnam Periodic Valuation",
		filters={**base, "docstatus": ("<", 2)},
		fields=[
			"name",
			"company",
			"from_date",
			"to_date",
			"posting_date",
			"total_bqgq_cogs",
			"total_booked_cogs",
			"total_diff",
			"status",
			"journal_entry",
			"docstatus",
		],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)

	line_counts = {}
	names = [d["name"] for d in docs]
	if names:
		for row in frappe.get_all(
			"Vietnam Periodic Valuation Line",
			filters={"parenttype": "Vietnam Periodic Valuation", "parent": ("in", names)},
			fields=["parent"],
			limit_page_length=0,
		):
			line_counts[row["parent"]] = line_counts.get(row["parent"], 0) + 1

	for d in docs:
		d["line_count"] = line_counts.get(d["name"], 0)
		d["total_bqgq_cogs"] = flt(d.get("total_bqgq_cogs"))
		d["total_booked_cogs"] = flt(d.get("total_booked_cogs"))
		d["total_diff"] = flt(d.get("total_diff"))
	return {"docs": docs}
