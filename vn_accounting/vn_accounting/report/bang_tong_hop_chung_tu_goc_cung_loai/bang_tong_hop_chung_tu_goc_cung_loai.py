# -*- coding: utf-8 -*-
"""Bảng tổng hợp chứng từ gốc cùng loại — nhóm theo TÀI KHOẢN ĐỐI ỨNG.

Tương đương MISA "Bảng tổng hợp chứng từ gốc cùng loại (Nợ/Có)" (catalog mục
13 — Sổ sách): chọn 1 tài khoản + bên phát sinh (Nợ hoặc Có) + (tùy chọn) loại
chứng từ gốc → tổng hợp số tiền theo từng TK đối ứng.

Cặp TK đối ứng dựng lại bằng engine dinh_khoan_common.compute_pairs (net Nợ/Có
từng TK theo từng voucher rồi phân bổ tỉ lệ — xem docstring module đó; cột
`against` của GL Entry KHÔNG dùng được để group).

	dr_or_cr = "no" → tài khoản đứng bên NỢ, liệt kê các TK đối ứng bên Có
	dr_or_cr = "co" → tài khoản đứng bên CÓ, liệt kê các TK đối ứng bên Nợ

v16: SQL trong engine tham số hóa; dr_or_cr đối chiếu whitelist — KHÔNG nội
suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from vn_accounting.vn_accounting.report.dinh_khoan_common import account_names, compute_pairs

DR_CR = {"no": "Nợ", "co": "Có"}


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
	if not filters.get("dr_or_cr"):
		filters.dr_or_cr = "no"
	if filters.dr_or_cr not in DR_CR:
		frappe.throw(_("Bên phát sinh không hợp lệ: {0}").format(frappe.bold(filters.dr_or_cr)))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{
			"fieldname": "tk_doi_ung",
			"label": _("Tài khoản đối ứng"),
			"fieldtype": "Link",
			"options": "Account",
			"width": 220,
		},
		{"fieldname": "ten_tk", "label": _("Tên tài khoản"), "fieldtype": "Data", "width": 240},
		{"fieldname": "so_chung_tu", "label": _("Số chứng từ"), "fieldtype": "Int", "width": 110},
		{"fieldname": "so_tien", "label": _("Số tiền"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	pairs = compute_pairs(filters)

	# gom theo TK đối ứng của account đã chọn ở bên dr_or_cr
	by_counter = {}
	for (dr_acc, cr_acc), info in pairs.items():
		if filters.dr_or_cr == "no" and dr_acc == filters.account:
			counter = cr_acc
		elif filters.dr_or_cr == "co" and cr_acc == filters.account:
			counter = dr_acc
		else:
			continue
		entry = by_counter.setdefault(counter, {"amount": 0.0, "vouchers": set()})
		entry["amount"] += flt(info["amount"])
		entry["vouchers"] |= info["vouchers"]

	names = account_names(by_counter.keys())

	data = []
	tot_amount = 0.0
	tot_vouchers = set()
	for counter in sorted(by_counter):
		info = by_counter[counter]
		data.append(
			{
				"tk_doi_ung": counter,
				"ten_tk": names.get(counter, counter),
				"so_chung_tu": len(info["vouchers"]),
				"so_tien": flt(info["amount"]),
				"currency": currency,
			}
		)
		tot_amount += flt(info["amount"])
		tot_vouchers |= info["vouchers"]

	if data:
		data.append(
			{
				"ten_tk": _("TỔNG CỘNG"),
				"so_chung_tu": len(tot_vouchers),
				"so_tien": tot_amount,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
