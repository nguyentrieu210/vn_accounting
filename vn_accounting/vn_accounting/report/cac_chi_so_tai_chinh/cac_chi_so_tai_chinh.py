# -*- coding: utf-8 -*-
"""Các chỉ số tài chính — bảng chỉ số phân tích (Script Report).

Nguồn BA: 05_Report_Specification.md mục C13 "Các chỉ số tài chính cơ bản".
Cột: Nhóm/Tên chỉ số | ĐVT | Kỳ trước | Kỳ này | +/- | Tiêu chuẩn (tham chiếu).

Các số dư/phát sinh tính từ GL Entry (is_cancelled = 0) qua fs_engine:
- Cân đối (balance): số dư đến hết ngày → Tổng tài sản, Nợ phải trả, VCSH,
  TS ngắn hạn, Nợ ngắn hạn, Nợ dài hạn, Hàng tồn kho.
- Phát sinh (period): Doanh thu thuần, LN sau thuế (dùng cho ROA/ROE/ROS).

Nhóm TK theo prefix account_number (chế độ TT99/TT200 — loại 1/2 tài sản,
loại 3 nợ phải trả, loại 4 vốn chủ). DRAFT — cần kế toán trưởng xác nhận
cách gom nhóm TK cho từng chỉ số (đặc biệt ngắn/dài hạn theo TK chi tiết).
"""

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, getdate

from vn_accounting.vn_accounting.report import fs_engine

PCT = "%"
LAN = "Lần"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))

	to_date = getdate(filters.get("to_date") or frappe.utils.nowdate())
	from_date = getdate(filters.get("from_date")) if filters.get("from_date") else None

	cur = _snapshot(filters.company, from_date, to_date)

	# Kỳ trước: nếu có from_date → khoảng liền trước cùng độ dài; nếu không →
	# so sánh với số dư đầu (trước from_date) không xác định được → bỏ trống.
	prev = None
	if from_date:
		period_days = date_diff(to_date, from_date)
		prev_to = add_days(from_date, -1)
		prev_from = add_days(prev_to, -period_days)
		prev = _snapshot(filters.company, prev_from, prev_to)

	return get_columns(), get_data(cur, prev)


def get_columns():
	return [
		{"fieldname": "indicator", "label": _("Chỉ số"), "fieldtype": "Data", "width": 360},
		{"fieldname": "uom", "label": _("ĐVT"), "fieldtype": "Data", "width": 70},
		{"fieldname": "prev", "label": _("Kỳ trước"), "fieldtype": "Float", "precision": 2, "width": 120},
		{"fieldname": "cur", "label": _("Kỳ này"), "fieldtype": "Float", "precision": 2, "width": 120},
		{"fieldname": "delta", "label": _("+/-"), "fieldtype": "Float", "precision": 2, "width": 110},
		{"fieldname": "benchmark", "label": _("Tiêu chuẩn"), "fieldtype": "Data", "width": 180},
	]


def _snapshot(company, from_date, to_date):
	"""Gom các số tổng hợp cần cho chỉ số của 1 kỳ (đến hết to_date)."""
	balance_rows = fs_engine.get_balance_rows(company, to_date)
	# period rows để tính doanh thu/lợi nhuận trong kỳ (nếu có from_date)
	if from_date:
		period_rows = fs_engine.get_period_rows(company, from_date, to_date)
	else:
		period_rows = []

	def bal_net(*prefixes):
		"""Dư thuần (Nợ - Có) theo prefix, giữ dấu gốc."""
		total = 0.0
		for acc, balance in balance_rows:
			acc = str(acc or "")
			if any(acc.startswith(p) for p in prefixes):
				total += flt(balance)
		return total

	# Tài sản (loại 1 + 2) dư Nợ → lấy Nợ - Có (dương)
	total_assets = bal_net("1", "2")
	current_assets = bal_net("1")  # TK loại 1 = tài sản ngắn hạn
	inventory = bal_net("15")  # 151-158 hàng tồn kho
	# Nợ phải trả (loại 3) mang bản chất dư Có → Có - Nợ = -(Nợ - Có)
	total_liabilities = -bal_net("3")
	current_liabilities = -bal_net("33", "31", "32")  # phải trả ngắn hạn phổ biến
	long_term_liabilities = -bal_net("34")  # 341 vay/nợ thuê tài chính dài hạn...
	# Vốn chủ sở hữu (loại 4) dư Có
	equity = -bal_net("4")

	# Doanh thu thuần ≈ phát sinh Có TK 511 - Có TK 521 (giảm trừ) trong kỳ;
	# LN sau thuế ≈ phát sinh dư TK 421 tăng trong kỳ (Có - Nợ). Đơn giản hóa:
	net_revenue = 0.0
	profit_after_tax = 0.0
	for row in period_rows:
		acc, debit, credit = str(row[0] or ""), flt(row[1]), flt(row[2])
		if acc.startswith("511"):
			net_revenue += credit - debit
		elif acc.startswith("521"):
			net_revenue -= debit - credit
		if acc.startswith("421"):
			profit_after_tax += credit - debit

	return {
		"total_assets": total_assets,
		"current_assets": current_assets,
		"inventory": inventory,
		"total_liabilities": total_liabilities,
		"current_liabilities": current_liabilities,
		"long_term_liabilities": long_term_liabilities,
		"equity": equity,
		"net_revenue": net_revenue,
		"profit_after_tax": profit_after_tax,
	}


def _div(a, b):
	a = flt(a)
	b = flt(b)
	return a / b if b else None


def _ratios(s):
	"""Tính toàn bộ chỉ số từ 1 snapshot. Trả dict {key: value}."""
	if s is None:
		return {}
	ta = s["total_assets"]
	eq = s["equity"]
	cl = s["current_liabilities"]
	return {
		"he_so_no": _mul100(_div(s["total_liabilities"], ta)),
		"he_so_von_tu_co": _mul100(_div(eq, ta)),
		"he_so_no_vcsh": _mul100(_div(s["total_liabilities"], eq)),
		"he_so_no_dh_ts": _mul100(_div(s["long_term_liabilities"], ta)),
		"thanh_toan_hien_hanh": _div(s["current_assets"], cl),
		"thanh_toan_nhanh": _div(s["current_assets"] - s["inventory"], cl),
		"roa": _mul100(_div(s["profit_after_tax"], ta)),
		"roe": _mul100(_div(s["profit_after_tax"], eq)),
		"ros": _mul100(_div(s["profit_after_tax"], s["net_revenue"])),
	}


def _mul100(value):
	return flt(value) * 100 if value is not None else None


# Định nghĩa hàng hiển thị: (key, tên, ĐVT, tiêu chuẩn tham chiếu)
INDICATOR_ROWS = [
	("_group", _("A. Cơ cấu tài chính và cơ cấu tài sản"), "", ""),
	("he_so_no", _("Hệ số nợ"), PCT, _("20 ≤ H ≤ 60")),
	("he_so_von_tu_co", _("Hệ số vốn tự có (tự tài trợ)"), PCT, _("H ≥ 40")),
	("he_so_no_vcsh", _("Hệ số nợ trên vốn chủ sở hữu"), PCT, _("100 ≤ H ≤ 200")),
	("he_so_no_dh_ts", _("Hệ số nợ dài hạn trên tổng tài sản"), PCT, _("H ≤ 50")),
	("_group", _("B. Khả năng thanh toán"), "", ""),
	("thanh_toan_hien_hanh", _("Hệ số khả năng thanh toán hiện hành"), LAN, _("H ≥ 1")),
	("thanh_toan_nhanh", _("Hệ số khả năng thanh toán nhanh"), LAN, _("H ≥ 0,5")),
	("_group", _("C. Khả năng sinh lời"), "", ""),
	("roa", _("Tỷ suất sinh lời trên tài sản (ROA)"), PCT, _("Càng cao càng tốt")),
	("roe", _("Tỷ suất sinh lời trên vốn chủ (ROE)"), PCT, _("Càng cao càng tốt")),
	("ros", _("Tỷ suất sinh lời trên doanh thu (ROS)"), PCT, _("Càng cao càng tốt")),
]


def get_data(cur, prev):
	cur_r = _ratios(cur)
	prev_r = _ratios(prev)
	data = []
	for key, name, uom, benchmark in INDICATOR_ROWS:
		if key == "_group":
			data.append({"indicator": name, "bold": 1})
			continue
		c = cur_r.get(key)
		p = prev_r.get(key)
		delta = (flt(c) - flt(p)) if (c is not None and p is not None) else None
		data.append(
			{
				"indicator": "    " + name,
				"uom": uom,
				"prev": p,
				"cur": c,
				"delta": delta,
				"benchmark": benchmark,
			}
		)
	return data
