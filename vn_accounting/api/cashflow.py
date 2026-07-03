# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Dự báo dòng tiền — tab "Dự báo dòng tiền" phân hệ Tiền mặt (CA) + Tiền gửi (BA),
nhân bản nghiệp vụ MISA AMIS (docs/MISA_Tab_Structure_Audit.md mục 1 + 2).

Nguyên tắc số liệu (100% server, không mock):
- Số dư hiện tại = lũy kế Nợ − Có mọi GL Entry chưa hủy (is_cancelled=0,
  posting_date <= hôm nay) trên các TK chi tiết (is_group=0) 111* (tiền mặt)
  và 112* (tiền gửi) của company — cùng pattern _prefix_net_asof của api/dashboard.py.
- Dòng TIỀN VÀO dự kiến = Sales Invoice đã ghi sổ (docstatus=1) còn
  outstanding_amount > 0, nhóm theo due_date (thiếu due_date → posting_date).
- Dòng TIỀN RA dự kiến = Purchase Invoice đã ghi sổ còn outstanding_amount > 0,
  nhóm theo due_date.
- Chia bucket TUẦN từ hôm nay đến +days (mặc định 90 ≈ 13 tuần):
  + hóa đơn QUÁ HẠN (due_date < hôm nay) gộp vào bucket đầu "Quá hạn";
  + hóa đơn có hạn thanh toán SAU chân trời dự báo gộp vào bucket cuối
    "Ngoài kỳ dự báo" (không giấu số liệu — tổng các bucket luôn = tổng outstanding).
- closing từng bucket = lũy kế từ opening_total (giả định thu/chi đúng hạn 100%).

Guard require_accounting_read(company) ở dòng đầu endpoint; SQL tham số hóa.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

from vn_accounting.api.guards import require_accounting_read


def _prefix_balance(company, prefix, as_of):
	"""Tổng dư thuần (Nợ − Có) đến hết ``as_of`` của các TK chi tiết có
	account_number bắt đầu bằng ``prefix`` — GL Entry chưa hủy của company."""
	rows = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(gle.debit - gle.credit), 0)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
		  AND gle.is_cancelled = 0
		  AND gle.posting_date <= %(as_of)s
		  AND acc.is_group = 0
		  AND IFNULL(acc.account_number, '') LIKE %(pattern)s
		""",
		{"company": company, "as_of": str(as_of), "pattern": f"{prefix}%"},
	)
	return flt(rows[0][0]) if rows else 0.0


def _outstanding_by_due(company, doctype):
	"""Tổng outstanding_amount hóa đơn đã ghi sổ nhóm theo hạn thanh toán.

	``doctype`` là hằng nội bộ ("Sales Invoice" / "Purchase Invoice") — KHÔNG
	nhận từ request nên format tên bảng an toàn; mọi giá trị lọc đều tham số hóa.
	Trả list {due, amount}; due = due_date, thiếu thì rơi về posting_date.
	"""
	return frappe.db.sql(
		f"""
		SELECT COALESCE(due_date, posting_date) AS due,
		       SUM(outstanding_amount) AS amount
		FROM `tab{doctype}`
		WHERE company = %(company)s
		  AND docstatus = 1
		  AND outstanding_amount > 0.005
		GROUP BY COALESCE(due_date, posting_date)
		""",
		{"company": company},
		as_dict=True,
	)


@frappe.whitelist()
def forecast(company, days=90):
	"""Dự báo dòng tiền company trong ``days`` ngày tới, bucket theo TUẦN.

	Returns:
		{
			as_of:         hôm nay (ISO),
			days:          số ngày dự báo thực dùng (7..365, mặc định 90),
			opening_cash:  số dư tiền mặt hiện tại (TK 111*),
			opening_bank:  số dư tiền gửi hiện tại (TK 112*),
			opening_total: opening_cash + opening_bank,
			buckets: [
				{label, from_date, to_date, inflow, outflow, net, closing}
				# bucket đầu "Quá hạn" (from_date=None), ~days/7 bucket tuần,
				# bucket cuối "Ngoài kỳ dự báo" (to_date=None);
				# closing lũy kế từ opening_total.
			],
		}
	"""
	require_accounting_read(company)

	days = cint(days) or 90
	days = max(7, min(days, 365))
	today = getdate(nowdate())

	opening_cash = round(_prefix_balance(company, "111", today), 2)
	opening_bank = round(_prefix_balance(company, "112", today), 2)
	opening_total = round(opening_cash + opening_bank, 2)

	# 90 ngày → 13 tuần; tuần đầu bắt đầu từ hôm nay.
	n_weeks = (days + 6) // 7
	horizon_end = add_days(today, n_weeks * 7 - 1)

	def _dm(d):
		return f"{d.day:02d}/{d.month:02d}"

	buckets = [
		{
			"label": _("Quá hạn"),
			"from_date": None,
			"to_date": str(add_days(today, -1)),
			"inflow": 0.0,
			"outflow": 0.0,
		}
	]
	for i in range(n_weeks):
		f = add_days(today, i * 7)
		t = add_days(today, i * 7 + 6)
		buckets.append(
			{
				"label": f"{_dm(f)} – {_dm(t)}",
				"from_date": str(f),
				"to_date": str(t),
				"inflow": 0.0,
				"outflow": 0.0,
			}
		)
	buckets.append(
		{
			"label": _("Ngoài kỳ dự báo"),
			"from_date": str(add_days(horizon_end, 1)),
			"to_date": None,
			"inflow": 0.0,
			"outflow": 0.0,
		}
	)

	def _bucket_index(due):
		due = getdate(due)
		if due < today:
			return 0  # Quá hạn
		if due > horizon_end:
			return len(buckets) - 1  # Ngoài kỳ dự báo
		return 1 + (due - today).days // 7

	for row in _outstanding_by_due(company, "Sales Invoice"):
		buckets[_bucket_index(row.due)]["inflow"] += flt(row.amount)
	for row in _outstanding_by_due(company, "Purchase Invoice"):
		buckets[_bucket_index(row.due)]["outflow"] += flt(row.amount)

	closing = opening_total
	for b in buckets:
		b["inflow"] = round(flt(b["inflow"]), 2)
		b["outflow"] = round(flt(b["outflow"]), 2)
		b["net"] = round(b["inflow"] - b["outflow"], 2)
		closing = round(closing + b["net"], 2)
		b["closing"] = closing

	return {
		"as_of": str(today),
		"days": days,
		"opening_cash": opening_cash,
		"opening_bank": opening_bank,
		"opening_total": opening_total,
		"buckets": buckets,
	}
