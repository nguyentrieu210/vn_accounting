# -*- coding: utf-8 -*-
"""Sổ chi tiết tài khoản theo đối tượng (party) — bút toán 1 TK nhóm theo party.

Tương đương MISA "Sổ chi tiết TK theo đối tượng" nhóm CÔNG NỢ (catalog mục 13
— Công nợ): chọn 1 tài khoản → dưới mỗi ĐỐI TƯỢNG (party của GL Entry:
Customer / Supplier / Employee) hiện dư đầu, từng bút toán với số dư lũy kế,
dòng cộng nhóm.

LƯU Ý TÊN REPORT: "So Chi Tiet Tai Khoan Theo Doi Tuong" đã được dùng cho sổ
chi tiết theo ĐỐI TƯỢNG TẬP HỢP CHI PHÍ (Vietnam Cost Object — catalog mục 12,
cụm giá thành). Report này là "đối tượng" nghĩa CÔNG NỢ (party) nên đặt tên
riêng ...Theo Party để không giẫm nhau.

Cấu trúc dữ liệu trả về:
	[dòng đầu nhóm: đối tượng + dư đầu kỳ (bold)]
	[các bút toán indent 1 — PS Nợ/Có + số dư lũy kế]
	[dòng "Cộng <đối tượng>": tổng PS + dư cuối (bold)]
	... nhóm kế ...
	[TỔNG CỘNG]
Bút toán không gán party gom vào nhóm "(Không có đối tượng)". Số dư quy ước
Nợ − Có (dương = dư Nợ, âm = dư Có — như sổ chi tiết công nợ).

v16: frappe.db.sql tham số hóa; party_type đối chiếu whitelist PARTY_TYPES —
KHÔNG nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

PARTY_TYPES = ("Customer", "Supplier", "Employee")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("account"):
		frappe.throw(_("Vui lòng chọn Tài khoản"))
	acc_company = frappe.db.get_value("Account", filters.account, "company")
	if not acc_company:
		frappe.throw(_("Tài khoản {0} không tồn tại.").format(frappe.bold(filters.account)))
	if acc_company != filters.company:
		frappe.throw(
			_("Tài khoản {0} không thuộc công ty {1}.").format(
				frappe.bold(filters.account), frappe.bold(filters.company)
			)
		)
	if filters.get("party_type") and filters.party_type not in PARTY_TYPES:
		frappe.throw(_("Loại đối tượng không hợp lệ: {0}").format(frappe.bold(filters.party_type)))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "doi_tuong", "label": _("Đối tượng"), "fieldtype": "Data", "width": 240},
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 220},
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "so_du", "label": _("Số dư (Nợ − Có)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _party_conditions(filters, params):
	conditions = ""
	if filters.get("party_type"):
		conditions += " and gle.party_type = %(party_type)s"
		params["party_type"] = filters.party_type
	if filters.get("party"):
		conditions += " and gle.party = %(party)s"
		params["party"] = filters.party
	return conditions


def get_openings(filters):
	"""{(party_type, party): dư đầu Nợ − Có trước from_date}."""
	if not filters.get("from_date"):
		return {}
	params = {
		"company": filters.company,
		"account": filters.account,
		"from_date": filters.from_date,
	}
	conditions = _party_conditions(filters, params)
	rows = frappe.db.sql(
		"""
		select gle.party_type, gle.party, sum(gle.debit) - sum(gle.credit) as balance
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.account = %(account)s
			and gle.is_cancelled = 0
			and gle.posting_date < %(from_date)s
			{conditions}
		group by gle.party_type, gle.party
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	return {(r.party_type or "", r.party or ""): flt(r.balance) for r in rows}


def get_entries(filters):
	params = {
		"company": filters.company,
		"account": filters.account,
		"to_date": filters.to_date,
	}
	conditions = _party_conditions(filters, params)
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	return frappe.db.sql(
		"""
		select gle.party_type, gle.party, gle.posting_date, gle.voucher_type,
			gle.voucher_no, gle.remarks, gle.debit as ps_no, gle.credit as ps_co
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.account = %(account)s
			and gle.is_cancelled = 0
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by gle.party_type, gle.party, gle.posting_date, gle.voucher_no
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	openings = get_openings(filters)
	entries = get_entries(filters)

	groups = {}
	order = []
	for r in entries:
		key = (r.party_type or "", r.party or "")
		if key not in groups:
			groups[key] = []
			order.append(key)
		groups[key].append(r)
	# đối tượng chỉ có dư đầu (không phát sinh trong kỳ) vẫn phải lên sổ
	for key in openings:
		if key not in groups:
			groups[key] = []
			order.append(key)

	data = []
	tot_open = tot_no = tot_co = 0.0
	for key in sorted(order):
		party_type, party = key
		label = party if party else _("(Không có đối tượng)")
		if party_type and party:
			label = "{0}: {1}".format(_(party_type), party)
		opening = flt(openings.get(key, 0.0))
		lines = groups[key]
		if not opening and not lines:
			continue

		data.append(
			{
				"doi_tuong": label,
				"remarks": _("Dư đầu kỳ"),
				"so_du": opening,
				"currency": currency,
				"bold": 1,
				"indent": 0,
			}
		)
		balance = opening
		g_no = g_co = 0.0
		for r in lines:
			ps_no = flt(r.ps_no)
			ps_co = flt(r.ps_co)
			balance += ps_no - ps_co
			g_no += ps_no
			g_co += ps_co
			data.append(
				{
					"posting_date": r.posting_date,
					"voucher_type": r.voucher_type,
					"voucher_no": r.voucher_no,
					"remarks": r.remarks,
					"ps_no": ps_no or None,
					"ps_co": ps_co or None,
					"so_du": balance,
					"currency": currency,
					"indent": 1,
				}
			)
		data.append(
			{
				"doi_tuong": _("Cộng {0}").format(label),
				"ps_no": g_no,
				"ps_co": g_co,
				"so_du": balance,
				"currency": currency,
				"bold": 1,
				"indent": 0,
			}
		)
		tot_open += opening
		tot_no += g_no
		tot_co += g_co

	if data:
		data.append(
			{
				"doi_tuong": _("TỔNG CỘNG"),
				"ps_no": tot_no,
				"ps_co": tot_co,
				"so_du": tot_open + tot_no - tot_co,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
