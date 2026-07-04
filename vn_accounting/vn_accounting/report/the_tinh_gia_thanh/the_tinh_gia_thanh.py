# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Thẻ tính giá thành sản phẩm, dịch vụ (S37-DN) — cho 1 ĐỐI TƯỢNG TẬP HỢP CHI PHÍ.

Khớp engine giá thành của app (api/costing.py — chi phí treo TK 154* gắn dimension
Đối tượng THCP, kết chuyển Có 154 → Nợ 632/155 khi nghiệm thu/nhập kho):

	CP dở dang đầu kỳ    = lũy kế Nợ − Có 154* của đối tượng TRƯỚC from_date
	CP phát sinh trong kỳ = tổng NỢ 154* của đối tượng trong kỳ (tập hợp + phân bổ)
	Giá thành kết chuyển  = tổng CÓ 154* của đối tượng trong kỳ (nghiệm thu 632 /
	                        nhập kho 155 — đúng bằng dòng kết chuyển engine sinh)
	CP dở dang cuối kỳ    = đầu kỳ + phát sinh − kết chuyển

2 biến thể cột (filter view — 2 entry FE chỉ khác preset):
	view=yeu_to    : phát sinh chia theo YẾU TỐ chi phí — suy từ TK ĐỐI ỨNG trong
	                 cột `against` của GL Entry (621/152/611→NVL trực tiếp,
	                 622/334→Nhân công trực tiếp, 627→CP SX chung, còn lại→Khác).
	                 GHI CHÚ đơn giản hóa: `against` là chuỗi TK đối ứng ERPNext tự
	                 ghi — chứng từ nhiều dòng đối ứng lấy theo TK khớp ĐẦU TIÊN.
	view=khoan_muc : phát sinh chia theo KHOẢN MỤC CHI PHÍ (dimension Vietnam
	                 Expense Item trên dòng Nợ 154); chưa gắn KMCP → "Chưa phân loại".

Đọc GL bằng frappe.get_all field thường rồi cộng python-side (v16 chặn aggregate).
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from vn_accounting.vn_accounting.report.costing_common import (
	COST_OBJECT_FIELD,
	EXPENSE_ITEM_FIELD,
	company_currency,
	has_expense_item_field,
	leaf_account_names,
	require_dimension,
	validate_dates,
)

VIEWS = ("yeu_to", "khoan_muc")

#: (nhãn yếu tố, tuple tiền tố account_number TK đối ứng) — thứ tự ưu tiên khớp
ELEMENT_BUCKETS = [
	(_("Chi phí nguyên vật liệu trực tiếp"), ("621", "152", "611")),
	(_("Chi phí nhân công trực tiếp"), ("622", "334")),
	(_("Chi phí sản xuất chung"), ("627",)),
]
ELEMENT_OTHER = _("Chi phí khác")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_dates(filters)
	if not filters.get("cost_object"):
		frappe.throw(_("Vui lòng chọn Đối tượng tập hợp chi phí (thẻ tính giá thành lập cho từng đối tượng)."))
	if not filters.get("from_date"):
		frappe.throw(_("Vui lòng nhập Từ ngày."))
	if filters.get("view") not in VIEWS:
		filters.view = "yeu_to"
	require_dimension("GL Entry")
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 380},
		{"fieldname": "amount", "label": _("Số tiền"), "fieldtype": "Currency", "options": "currency", "width": 180},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _classify_element(against):
	"""Yếu tố chi phí từ chuỗi TK đối ứng của GL Entry (tên TK bắt đầu bằng số hiệu)."""
	segments = [s.strip() for s in (against or "").split(",") if s.strip()]
	for label, prefixes in ELEMENT_BUCKETS:
		for seg in segments:
			if seg.startswith(prefixes):
				return label
	return ELEMENT_OTHER


def get_data(filters):
	currency = company_currency(filters.company)
	wip_accounts = leaf_account_names(filters.company, "154", "631")
	if not wip_accounts:
		frappe.throw(_("Công ty chưa có tài khoản 154/631 chi tiết — áp bộ COA TT99 trước."))

	fields = [COST_OBJECT_FIELD, "posting_date", "debit", "credit", "against"]
	use_kmcp = filters.view == "khoan_muc" and has_expense_item_field()
	if has_expense_item_field():
		fields.append(EXPENSE_ITEM_FIELD)
	entries = frappe.get_all(
		"GL Entry",
		filters={
			"company": filters.company,
			"is_cancelled": 0,
			"account": ("in", wip_accounts),
			"posting_date": ("<=", getdate(filters.to_date)),
			COST_OBJECT_FIELD: filters.cost_object,
		},
		fields=fields,
		limit_page_length=0,
	)

	from_date = getdate(filters.from_date)
	opening = 0.0
	period_debit = 0.0
	period_credit = 0.0  # giá thành kết chuyển (Có 154 → 632/155)
	buckets = {}
	for e in entries:
		debit, credit = flt(e.get("debit")), flt(e.get("credit"))
		if getdate(e.get("posting_date")) < from_date:
			opening += debit - credit
			continue
		period_debit += debit
		period_credit += credit
		if debit:
			if use_kmcp:
				key = (e.get(EXPENSE_ITEM_FIELD) or "").strip() or _("Chưa phân loại KMCP")
			else:
				key = _classify_element(e.get("against"))
			buckets[key] = buckets.get(key, 0.0) + debit

	closing = opening + period_debit - period_credit

	data = [
		{"chi_tieu": _("1. Chi phí SXKD dở dang đầu kỳ"), "amount": opening, "currency": currency, "bold": 1},
		{"chi_tieu": _("2. Chi phí SXKD phát sinh trong kỳ"), "amount": period_debit, "currency": currency, "bold": 1},
	]
	if filters.view == "yeu_to":
		order = [label for label, _p in ELEMENT_BUCKETS] + [ELEMENT_OTHER]
		keys = [k for k in order if k in buckets] + sorted(k for k in buckets if k not in order)
	else:
		keys = sorted(buckets.keys())
	for key in keys:
		data.append({"chi_tieu": "    - " + key, "amount": buckets[key], "currency": currency})
	data += [
		{"chi_tieu": _("3. Giá thành SP, DV hoàn thành kết chuyển trong kỳ"), "amount": period_credit, "currency": currency, "bold": 1},
		{"chi_tieu": _("4. Chi phí SXKD dở dang cuối kỳ (1 + 2 − 3)"), "amount": closing, "currency": currency, "bold": 1},
	]
	return data
