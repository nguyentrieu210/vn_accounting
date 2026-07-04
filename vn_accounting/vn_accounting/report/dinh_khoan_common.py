# -*- coding: utf-8 -*-
"""dinh_khoan_common.py — engine tách CẶP ĐỊNH KHOẢN (TK Nợ ↔ TK Có) từ GL Entry.

Dùng chung cho cụm report Tổng hợp (catalog mục 13):
	- Phat Sinh Theo Cap Dinh Khoan  — BC phát sinh theo cặp định khoản
	- Bang Tong Hop Chung Tu Goc Cung Loai — TH chứng từ gốc cùng loại (Nợ/Có)

GL Entry của ERPNext KHÔNG lưu "TK đối ứng" dạng account tin cậy: cột `against`
là chuỗi gộp (tên party hoặc danh sách TK cách dấu phẩy tùy voucher) nên KHÔNG
GROUP trực tiếp được. Engine dựng lại cặp định khoản theo TỪNG CHỨNG TỪ:
	1. Net Nợ/Có từng tài khoản trong mỗi voucher (sum debit − sum credit).
	2. Tổng Nợ = tổng Có (GL luôn cân) → PHÂN BỔ số Nợ của từng TK cho các TK
	   dư Có theo tỉ trọng: pair(N_i, C_j) = no_i × co_j / tổng_có.
Chứng từ 1 Nợ - 1 Có (đại đa số) cho cặp đúng tuyệt đối; bút toán phức hợp
nhiều Nợ - nhiều Có thì số tiền cặp là số PHÂN BỔ (MISA cũng chấp nhận phân bổ
với "BC phát sinh theo cặp định khoản").

v16 chặn aggregate trong fields của frappe.get_all → dùng frappe.db.sql tham số
hóa; KHÔNG nội suy input người dùng vào SQL.
"""

import frappe
from frappe.utils import flt

# ngưỡng bỏ qua chênh lệch làm tròn (đồng)
_EPS = 0.005


def voucher_account_nets(filters):
	"""Net Nợ/Có từng TK theo từng chứng từ trong kỳ.

	filters: company (bắt buộc), from_date, to_date, voucher_type (tùy chọn —
	giá trị tham số hóa, lọc "chứng từ gốc cùng loại").

	Trả list dict {voucher_type, voucher_no, account, net} (net > 0 = dư Nợ).
	"""
	params = {"company": filters.get("company")}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.get("from_date")
	if filters.get("to_date"):
		conditions += " and gle.posting_date <= %(to_date)s"
		params["to_date"] = filters.get("to_date")
	if filters.get("voucher_type"):
		conditions += " and gle.voucher_type = %(voucher_type)s"
		params["voucher_type"] = filters.get("voucher_type")

	return frappe.db.sql(
		"""
		select gle.voucher_type, gle.voucher_no, gle.account,
			sum(gle.debit) - sum(gle.credit) as net
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			{conditions}
		group by gle.voucher_type, gle.voucher_no, gle.account
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def compute_pairs(filters):
	"""Cặp định khoản (TK Nợ, TK Có) → {"amount": tổng tiền, "vouchers": set chứng từ}.

	Phân bổ tỉ lệ trong từng voucher như docstring module. Voucher lệch (tổng
	Nợ ≠ tổng Có do làm tròn/exchange gain đã net sạch) phân bổ theo tổng Có
	thực có — phần lệch nhỏ hơn _EPS bị bỏ qua.
	"""
	rows = voucher_account_nets(filters)

	by_voucher = {}
	for r in rows:
		by_voucher.setdefault((r.voucher_type, r.voucher_no), []).append(r)

	pairs = {}
	for voucher, accounts in by_voucher.items():
		debits = [(r.account, flt(r.net)) for r in accounts if flt(r.net) > _EPS]
		credits = [(r.account, -flt(r.net)) for r in accounts if flt(r.net) < -_EPS]
		total_credit = sum(c for _, c in credits)
		if total_credit <= _EPS or not debits:
			continue
		for dr_acc, dr_amt in debits:
			for cr_acc, cr_amt in credits:
				amount = dr_amt * cr_amt / total_credit
				if amount <= _EPS:
					continue
				key = (dr_acc, cr_acc)
				entry = pairs.setdefault(key, {"amount": 0.0, "vouchers": set()})
				entry["amount"] += amount
				entry["vouchers"].add(voucher)
	return pairs


def account_names(accounts):
	"""Map {account: account_name} (kèm số hiệu nếu có) cho danh sách TK."""
	if not accounts:
		return {}
	rows = frappe.get_all(
		"Account",
		filters={"name": ["in", list(accounts)]},
		fields=["name", "account_name"],
	)
	return {r["name"]: r.get("account_name") or r["name"] for r in rows}
