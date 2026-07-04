# -*- coding: utf-8 -*-
"""Đối chiếu chứng từ công nợ vs chứng từ thanh toán — DÙNG CHUNG phải thu/phải trả.

MISA_Report_Catalog.md mục 5/6 — "Đối chiếu chi tiết công nợ phải trả (phải thu)
với chi tiết thanh toán": mỗi Payment Entry đã ghi sổ trong kỳ 1..n dòng:
	- 1 dòng cho MỖI phân bổ (Payment Entry Reference) → thanh toán này trả cho
	  chứng từ công nợ nào (Purchase Invoice / Sales Invoice / Journal Entry...),
	  số tiền phân bổ, tổng tiền + dư nợ chứng từ tại thời điểm lập phiếu.
	- 1 dòng "(Chưa phân bổ)" nếu phiếu còn unallocated_amount (kể cả phiếu không
	  gắn chứng từ nào) → cột "Đối chiếu" giúp soát phiếu thanh toán treo.
Filter `party_type` whitelist ("Customer" | "Supplier") → phủ cả 2 báo cáo
đối chiếu phải thu / phải trả vs thanh toán (2 entry preset party_type).

GHI CHÚ đơn tệ: allocated_amount / unallocated_amount của ERPNext theo đồng tiền
thanh toán — app vận hành đơn tệ VND nên trùng base. Dòng TỔNG CỘNG cuối bảng.
SQL tham số hóa — party_type đối chiếu whitelist, không nội suy input vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

PARTY_TYPES = ("Customer", "Supplier")
UNALLOC = "(Chưa phân bổ)"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("party_type"):
		filters.party_type = "Supplier"
	if filters.party_type not in PARTY_TYPES:
		frappe.throw(_("Loại đối tượng không hợp lệ: {0}").format(frappe.bold(filters.party_type)))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns(filters):
	party_label = _("Nhà cung cấp") if filters.party_type == "Supplier" else _("Khách hàng")
	return [
		{"fieldname": "payment_entry", "label": _("Chứng từ thanh toán"), "fieldtype": "Link", "options": "Payment Entry", "width": 170},
		{"fieldname": "posting_date", "label": _("Ngày thanh toán"), "fieldtype": "Date", "width": 105},
		{"fieldname": "party", "label": party_label, "fieldtype": "Link", "options": filters.party_type, "width": 150},
		{"fieldname": "party_name", "label": _("Tên đối tượng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "so_tien_tt", "label": _("Số tiền thanh toán"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "reference_type", "label": _("Loại chứng từ công nợ"), "fieldtype": "Data", "width": 140},
		{
			"fieldname": "reference_name",
			"label": _("Chứng từ công nợ"),
			"fieldtype": "Dynamic Link",
			"options": "reference_type",
			"width": 180,
		},
		{"fieldname": "tong_tien_ct", "label": _("Tổng tiền chứng từ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "phan_bo", "label": _("Số tiền phân bổ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_payment_entries(filters):
	params = {"company": filters.company, "party_type": filters.party_type, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and pe.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("party"):
		conditions += " and pe.party = %(party)s"
		params["party"] = filters.party
	return frappe.db.sql(
		"""
		select pe.name, pe.posting_date, pe.payment_type, pe.party, pe.party_name,
			ifnull(pe.paid_amount, 0) as paid_amount,
			ifnull(pe.received_amount, 0) as received_amount,
			ifnull(pe.unallocated_amount, 0) as unallocated_amount
		from `tabPayment Entry` pe
		where pe.docstatus = 1
			and pe.company = %(company)s
			and pe.party_type = %(party_type)s
			and pe.posting_date <= %(to_date)s
			{conditions}
		order by pe.posting_date asc, pe.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_references(pe_names):
	if not pe_names:
		return {}
	rows = frappe.db.sql(
		"""
		select per.parent, per.reference_doctype, per.reference_name,
			ifnull(per.total_amount, 0) as total_amount,
			ifnull(per.allocated_amount, 0) as allocated_amount
		from `tabPayment Entry Reference` per
		where per.parenttype = 'Payment Entry'
			and per.parent in %(names)s
		order by per.parent asc, per.idx asc
		""",
		{"names": tuple(pe_names)},
		as_dict=1,
	)
	refs = {}
	for r in rows:
		refs.setdefault(r.parent, []).append(r)
	return refs


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	pes = get_payment_entries(filters)
	refs = get_references([pe.name for pe in pes])

	data = []
	t_tt = t_pb = 0.0
	for pe in pes:
		# Số tiền thanh toán theo chiều phiếu: Pay → paid, Receive → received
		so_tien = flt(pe.paid_amount) if pe.payment_type == "Pay" else flt(pe.received_amount)
		t_tt += so_tien
		base = {
			"payment_entry": pe.name,
			"posting_date": pe.posting_date,
			"party": pe.party,
			"party_name": pe.party_name,
			"currency": currency,
		}
		first = True
		for r in refs.get(pe.name, []):
			row = dict(
				base,
				so_tien_tt=so_tien if first else None,
				reference_type=r.reference_doctype,
				reference_name=r.reference_name,
				tong_tien_ct=flt(r.total_amount),
				phan_bo=flt(r.allocated_amount),
			)
			data.append(row)
			t_pb += flt(r.allocated_amount)
			first = False
		un = flt(pe.unallocated_amount)
		if un or first:
			data.append(
				dict(
					base,
					so_tien_tt=so_tien if first else None,
					reference_type=None,
					reference_name=None,
					tong_tien_ct=None,
					phan_bo=un,
					party_name="{0} — {1}".format(pe.party_name or pe.party, _(UNALLOC)),
				)
			)
			t_pb += un

	if data:
		data.append(
			{
				"party_name": _("TỔNG CỘNG"),
				"so_tien_tt": t_tt,
				"phan_bo": t_pb,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
