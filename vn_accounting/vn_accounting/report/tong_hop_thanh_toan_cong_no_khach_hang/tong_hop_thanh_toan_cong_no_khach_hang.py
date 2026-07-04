# -*- coding: utf-8 -*-
"""Tổng hợp thanh toán công nợ khách hàng — 1 dòng / 1 KH trong kỳ.

Phủ 2 mẫu MISA nhóm Công nợ KH:
	- "TH thanh toán công nợ khách hàng": số chứng từ thu + tổng tiền đã thu.
	- "BC ngày thanh toán theo khách hàng": cột "Ngày thanh toán gần nhất"
	  (max posting_date của Payment Entry trong kỳ) — cùng engine, entry riêng.

Nguồn: Payment Entry docstatus = 1, payment_type = 'Receive',
party_type = 'Customer', posting_date trong kỳ. Số tiền = base_paid_amount
(số ghi Có TK công nợ, quy về đồng tiền sổ sách).

GHI CHÚ: chỉ đếm chứng từ Payment Entry — tiền thu KH hạch toán bằng
Journal Entry không nằm trong báo cáo này.

v16 chặn aggregate trong fields của frappe.get_all → dùng frappe.db.sql
tham số hóa.
"""

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if (
		filters.get("from_date")
		and filters.get("to_date")
		and filters.from_date > filters.to_date
	):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 160},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 220},
		{"fieldname": "so_chung_tu", "label": _("Số lần thu"), "fieldtype": "Int", "width": 100},
		{"fieldname": "tong_thu", "label": _("Tổng tiền đã thu"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "ngay_gan_nhat", "label": _("Ngày thanh toán gần nhất"), "fieldtype": "Date", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	params = {"company": filters.company}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and pe.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and pe.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("customer"):
		conditions += " and pe.party = %(customer)s"
		params["customer"] = filters.customer

	rows = frappe.db.sql(
		"""
		select pe.party as customer, max(cust.customer_name) as customer_name,
			count(*) as so_chung_tu,
			sum(ifnull(pe.base_paid_amount, 0)) as tong_thu,
			max(pe.posting_date) as ngay_gan_nhat
		from `tabPayment Entry` pe
		left join `tabCustomer` cust on cust.name = pe.party
		where pe.docstatus = 1
			and pe.company = %(company)s
			and pe.payment_type = 'Receive'
			and pe.party_type = 'Customer'
			{conditions}
		group by pe.party
		order by pe.party
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)

	data = []
	t_count = 0
	t_thu = 0.0
	for r in rows:
		data.append(
			{
				"customer": r.customer,
				"customer_name": r.customer_name or r.customer,
				"so_chung_tu": int(r.so_chung_tu or 0),
				"tong_thu": flt(r.tong_thu),
				"ngay_gan_nhat": r.ngay_gan_nhat,
				"currency": currency,
			}
		)
		t_count += int(r.so_chung_tu or 0)
		t_thu += flt(r.tong_thu)

	if data:
		data.append(
			{
				"customer_name": _("TỔNG CỘNG"),
				"so_chung_tu": t_count,
				"tong_thu": t_thu,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
