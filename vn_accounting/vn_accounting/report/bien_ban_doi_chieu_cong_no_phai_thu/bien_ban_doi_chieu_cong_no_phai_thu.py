# -*- coding: utf-8 -*-
"""Biên bản đối chiếu & xác nhận công nợ phải thu — cho 1 KHÁCH HÀNG.

Mẫu MISA "Biên bản đối chiếu và xác nhận công nợ" (nhóm Công nợ KH):
	Dư đầu kỳ → từng chứng từ phát sinh trong kỳ (số dư lũy kế) → Cộng phát sinh
	→ Dư cuối kỳ (số đề nghị KH xác nhận).

Nguồn: GL Entry (is_cancelled = 0) TK Receivable, party_type = 'Customer' —
tái dùng helper cong_no_common (cùng nguồn Tổng hợp/Chi tiết công nợ phải thu).

Filters: company + customer (bắt buộc) + from_date + to_date.
`message` kèm tên KH + kỳ đối chiếu + số dư cuối để phần in dựng đầu biên bản.
"""

import frappe
from frappe import _
from frappe.utils import flt, formatdate, nowdate

from vn_accounting.vn_accounting.report import cong_no_common


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	columns = get_columns()
	data, closing = get_data(filters)
	return columns, data, get_message(filters, closing)


def validate_filters(filters):
	if not filters.get("customer"):
		frappe.throw(_("Vui lòng chọn Khách hàng"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	# map sang khung filter của cong_no_common
	filters.party = filters.customer
	filters._party_type = "Customer"
	filters._account_type = "Receivable"
	cong_no_common.validate_filters(filters)


def get_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
		{"fieldname": "voucher_no", "label": _("Số chứng từ"), "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 170},
		{"fieldname": "dien_giai", "label": _("Diễn giải"), "fieldtype": "Data", "width": 240},
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "so_du", "label": _("Số dư"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Data", "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	opening = flt(cong_no_common.get_opening_balances(filters).get(filters.customer, 0.0))
	entries = cong_no_common.get_period_entries(filters)

	data = [
		{
			"dien_giai": _("DƯ ĐẦU KỲ"),
			"so_du": opening,
			"currency": currency,
			"bold": 1,
		}
	]

	balance = opening
	t_no = t_co = 0.0
	for e in entries:
		debit = flt(e.debit)
		credit = flt(e.credit)
		balance += debit - credit
		t_no += debit
		t_co += credit
		data.append(
			{
				"posting_date": e.posting_date,
				"voucher_type": e.voucher_type,
				"voucher_no": e.voucher_no,
				"dien_giai": e.remarks,
				"ps_no": debit,
				"ps_co": credit,
				"so_du": balance,
				"currency": currency,
			}
		)

	data.append(
		{
			"dien_giai": _("CỘNG PHÁT SINH TRONG KỲ"),
			"ps_no": t_no,
			"ps_co": t_co,
			"currency": currency,
			"bold": 1,
		}
	)
	closing = opening + t_no - t_co
	data.append(
		{
			"dien_giai": _("DƯ CUỐI KỲ (đề nghị xác nhận)"),
			"so_du": closing,
			"currency": currency,
			"bold": 1,
		}
	)
	return data, closing


def get_message(filters, closing):
	customer_name = (
		frappe.db.get_value("Customer", filters.customer, "customer_name") or filters.customer
	)
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	period = (
		_("từ ngày {0} đến ngày {1}").format(formatdate(filters.from_date), formatdate(filters.to_date))
		if filters.get("from_date")
		else _("đến ngày {0}").format(formatdate(filters.to_date))
	)
	return (
		"<b>{title}</b><br>{body}".format(
			title=_("BIÊN BẢN ĐỐI CHIẾU VÀ XÁC NHẬN CÔNG NỢ PHẢI THU"),
			body=_("Khách hàng {0} — kỳ đối chiếu {1}. Số dư công nợ đề nghị xác nhận: <b>{2}</b>").format(
				frappe.bold(customer_name),
				period,
				frappe.utils.fmt_money(closing, currency=currency),
			),
		)
	)
