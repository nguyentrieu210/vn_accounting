# -*- coding: utf-8 -*-
"""Bảng kê chứng từ theo khế ước vay (MISA mục 4 — "Bảng kê CT theo khế ước").

Chứng từ gắn khế ước qua field journal_entry THẬT (không parse user_remark):
- JE NHẬN VỐN/GIẢI NGÂN: Vietnam Loan Contract.journal_entry (controller on_submit);
- JE TRẢ/THU TỪNG KỲ: Vietnam Loan Repayment Line.journal_entry (api/loans.repay).

Mỗi khế ước: dòng header đậm + các chứng từ (ngày, số CT, loại nghiệp vụ, diễn
giải JE, gốc, lãi, tổng tiền) + cộng khế ước. TỔNG CỘNG cuối. Filters: company,
loan (1 khế ước), loan_type ("Đi vay"/"Cho vay" — 2 entry preset), from/to áp
lên posting_date của JE (JE nhận vốn nằm ngoài kỳ sẽ ẩn nhưng khế ước vẫn hiện
nếu có CT trong kỳ).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

LOAN_TYPES = ("Đi vay", "Cho vay")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("loan_type") and filters.loan_type not in LOAN_TYPES:
		frappe.throw(_("Loại khế ước không hợp lệ: {0}").format(frappe.bold(filters.loan_type)))


def get_columns():
	return [
		{"fieldname": "khe_uoc", "label": _("Khế ước / Ngày CT"), "fieldtype": "Data", "width": 170},
		{"fieldname": "chung_tu", "label": _("Chứng từ"), "fieldtype": "Link", "options": "Journal Entry", "width": 150},
		{"fieldname": "nghiep_vu", "label": _("Nghiệp vụ"), "fieldtype": "Data", "width": 130},
		{"fieldname": "dien_giai", "label": _("Diễn giải"), "fieldtype": "Data", "width": 320},
		{"fieldname": "goc", "label": _("Gốc"), "fieldtype": "Currency", "options": "currency", "width": 135},
		{"fieldname": "lai", "label": _("Lãi"), "fieldtype": "Currency", "options": "currency", "width": 125},
		{"fieldname": "tong", "label": _("Tổng tiền"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _je_info(je_names):
	"""{je: {posting_date, user_remark}} — chỉ JE đã ghi sổ (docstatus=1)."""
	if not je_names:
		return {}
	rows = frappe.get_all(
		"Journal Entry",
		filters={"name": ("in", list(je_names)), "docstatus": 1},
		fields=["name", "posting_date", "user_remark"],
	)
	return {r.name: r for r in rows}


def _in_period(filters, posting_date):
	if not posting_date:
		return False
	d = getdate(posting_date)
	if filters.get("from_date") and d < getdate(filters.from_date):
		return False
	if filters.get("to_date") and d > getdate(filters.to_date):
		return False
	return True


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	loan_filters = {"company": filters.company, "docstatus": 1}
	if filters.get("loan"):
		loan_filters["name"] = filters.loan
	if filters.get("loan_type"):
		loan_filters["loan_type"] = filters.loan_type
	loans = frappe.get_all(
		"Vietnam Loan Contract",
		filters=loan_filters,
		fields=["name", "loan_type", "party_name", "amount", "start_date", "journal_entry"],
		order_by="start_date asc, name asc",
	)
	if not loans:
		return []

	lines = frappe.get_all(
		"Vietnam Loan Repayment Line",
		filters={
			"parenttype": "Vietnam Loan Contract",
			"parent": ("in", [l.name for l in loans]),
			"paid": 1,
			"journal_entry": ("!=", ""),
		},
		fields=["parent", "ky", "principal_amount", "interest_amount", "journal_entry"],
		order_by="parent, ky",
	)
	lines_by_loan = {}
	for line in lines:
		lines_by_loan.setdefault(line.parent, []).append(line)

	je_names = {l.journal_entry for l in loans if l.journal_entry}
	je_names.update(line.journal_entry for line in lines)
	je_info = _je_info(je_names)

	data = []
	g_goc = g_lai = g_tong = 0.0
	for loan in loans:
		vouchers = []
		# JE nhận vốn / giải ngân
		receipt = je_info.get(loan.journal_entry)
		if receipt and _in_period(filters, receipt.posting_date):
			vouchers.append(
				{
					"posting_date": receipt.posting_date,
					"chung_tu": receipt.name,
					"nghiep_vu": _("Nhận vốn") if loan.loan_type == "Đi vay" else _("Giải ngân"),
					"dien_giai": receipt.user_remark,
					"goc": flt(loan.amount),
					"lai": 0.0,
					"tong": flt(loan.amount),
				}
			)
		# JE trả / thu từng kỳ
		for line in lines_by_loan.get(loan.name) or []:
			je = je_info.get(line.journal_entry)
			if not je or not _in_period(filters, je.posting_date):
				continue
			goc = flt(line.principal_amount)
			lai = flt(line.interest_amount)
			vouchers.append(
				{
					"posting_date": je.posting_date,
					"chung_tu": je.name,
					"nghiep_vu": _("Trả nợ kỳ {0}").format(cint(line.ky))
					if loan.loan_type == "Đi vay"
					else _("Thu nợ kỳ {0}").format(cint(line.ky)),
					"dien_giai": je.user_remark,
					"goc": goc,
					"lai": lai,
					"tong": goc + lai,
				}
			)
		if not vouchers:
			continue

		data.append(
			{
				"khe_uoc": loan.name,
				"dien_giai": _("{0} — {1}").format(loan.loan_type, loan.party_name or ""),
				"bold": 1,
				"currency": currency,
			}
		)
		s_goc = s_lai = s_tong = 0.0
		for v in sorted(vouchers, key=lambda x: (str(x["posting_date"]), x["chung_tu"])):
			data.append(
				{
					"khe_uoc": str(v["posting_date"]),
					"chung_tu": v["chung_tu"],
					"nghiep_vu": v["nghiep_vu"],
					"dien_giai": v["dien_giai"],
					"goc": v["goc"],
					"lai": v["lai"],
					"tong": v["tong"],
					"currency": currency,
				}
			)
			s_goc += v["goc"]
			s_lai += v["lai"]
			s_tong += v["tong"]
		data.append(
			{
				"dien_giai": _("Cộng khế ước {0}").format(loan.name),
				"goc": s_goc,
				"lai": s_lai,
				"tong": s_tong,
				"currency": currency,
				"bold": 1,
			}
		)
		g_goc += s_goc
		g_lai += s_lai
		g_tong += s_tong

	if data:
		data.append(
			{
				"dien_giai": _("TỔNG CỘNG"),
				"goc": g_goc,
				"lai": g_lai,
				"tong": g_tong,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
