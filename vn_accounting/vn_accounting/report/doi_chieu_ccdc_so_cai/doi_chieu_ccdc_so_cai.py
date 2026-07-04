# -*- coding: utf-8 -*-
"""Đối chiếu sổ CCDC/CPTT với sổ cái (MISA mục 8/15 — báo cáo đối chiếu).

So GIÁ TRỊ CÒN LẠI trên sổ theo dõi CCDC (Vietnam Tool and Supplies) + CPTT
(Vietnam Prepaid Expense) với SỐ DƯ NỢ TK 242 (chi phí trả trước) trên sổ cái
tại thời điểm to_date.

Giá trị còn lại sổ phụ TÍNH LẠI THEO MỐC to_date:
	còn lại as-of = total_value − seeded − Σ phân bổ (entry.posting_date ≤ to_date)
	seeded = allocated_value hiện hành − Σ TOÀN BỘ phân bổ từ chứng từ
	(phần "đã phân bổ" khai sẵn lúc ghi tăng, không đi qua Allocation Entry —
	coi như phát sinh trước to_date).
Chỉ tính chứng từ ghi tăng có hiệu lực đến to_date (posting_date/start_date ≤
to_date), loại trạng thái "Đã ghi giảm" (giá trị đã đưa ra khỏi 242 bằng bút
toán ghi giảm ngoài phạm vi sổ này — xem GHI CHÚ dòng cuối).

Sổ cái: Σ(debit−credit) GL Entry của các TK account_number LIKE '242%'
(is_cancelled=0, posting_date ≤ to_date). Kết cấu dòng: CCDC | CPTT | Cộng sổ
theo dõi | Dư Nợ TK 242 sổ cái | CHÊNH LỆCH.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

STATUS_WRITTEN_OFF = "Đã ghi giảm"

SOURCE_TYPES = {
	"Vietnam Tool and Supplies": ("CCDC", "posting_date"),
	"Vietnam Prepaid Expense": ("Chi phí trả trước", "start_date"),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 380},
		{"fieldname": "so_tien", "label": _("Số tiền"), "fieldtype": "Currency", "options": "currency", "width": 180},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _allocated(filters, source_type, upto_only):
	"""{src: Σ amount} các dòng phân bổ theo loại nguồn (≤ to_date nếu upto_only)."""
	params = {"company": filters.company, "source_type": source_type}
	conditions = ""
	if upto_only:
		conditions = " AND e.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	rows = frappe.db.sql(
		"""
		SELECT l.source_document AS src, SUM(l.amount) AS amount
		FROM `tabVietnam Tool Allocation Line` l
		INNER JOIN `tabVietnam Tool Allocation Entry` e
			ON e.name = l.parent AND l.parenttype = 'Vietnam Tool Allocation Entry'
		WHERE e.docstatus = 1
			AND e.company = %(company)s
			AND l.source_type = %(source_type)s
			{conditions}
		GROUP BY l.source_document
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {r.src: flt(r.amount) for r in rows}


def _remaining_asof(filters, doctype):
	"""Σ giá trị còn lại as-of to_date của toàn bộ chứng từ doctype (trừ Đã ghi giảm)."""
	source_type, date_field = SOURCE_TYPES[doctype]
	alloc_upto = _allocated(filters, source_type, upto_only=True)
	alloc_all = _allocated(filters, source_type, upto_only=False)

	docs = frappe.get_all(
		doctype,
		filters={
			"company": filters.company,
			"docstatus": 1,
			"status": ("!=", STATUS_WRITTEN_OFF),
			date_field: ("<=", filters.to_date),
		},
		fields=["name", "total_value", "allocated_value"],
	)
	total = 0.0
	for d in docs:
		seeded = flt(d.allocated_value) - flt(alloc_all.get(d.name))
		remaining = flt(d.total_value) - seeded - flt(alloc_upto.get(d.name))
		total += remaining
	return total


def _gl_242_balance(filters):
	row = frappe.db.sql(
		"""
		SELECT IFNULL(SUM(gle.debit - gle.credit), 0) AS balance
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(to_date)s
			AND acc.account_number LIKE '242%%'
		""",
		{"company": filters.company, "to_date": filters.to_date},
		as_dict=1,
	)
	return flt(row[0].balance) if row else 0.0


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")

	ccdc = _remaining_asof(filters, "Vietnam Tool and Supplies")
	cptt = _remaining_asof(filters, "Vietnam Prepaid Expense")
	so_phu = ccdc + cptt
	so_cai = _gl_242_balance(filters)

	return [
		{"chi_tieu": _("Giá trị còn lại CCDC (sổ theo dõi CCDC)"), "so_tien": ccdc, "currency": currency},
		{"chi_tieu": _("Giá trị còn lại chi phí trả trước (sổ CPTT)"), "so_tien": cptt, "currency": currency},
		{"chi_tieu": _("Cộng sổ theo dõi CCDC + CPTT"), "so_tien": so_phu, "currency": currency, "bold": 1},
		{"chi_tieu": _("Số dư Nợ TK 242 trên sổ cái"), "so_tien": so_cai, "currency": currency, "bold": 1},
		{"chi_tieu": _("CHÊNH LỆCH (sổ theo dõi − sổ cái)"), "so_tien": so_phu - so_cai, "currency": currency, "bold": 1},
		{
			"chi_tieu": _(
				"Ghi chú: CCDC/CPTT trạng thái \"Đã ghi giảm\" không tính vào sổ theo dõi; "
				"nếu bút toán ghi giảm chưa đưa giá trị còn lại ra khỏi TK 242 sẽ phát sinh chênh lệch."
			),
			"currency": currency,
		},
	]
