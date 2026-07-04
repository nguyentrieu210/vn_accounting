# -*- coding: utf-8 -*-
"""Báo cáo phát sinh theo cặp định khoản — GROUP theo (TK Nợ, TK Có) từ GL.

Tương đương MISA "BC phát sinh theo cặp định khoản" (catalog mục 13 — Sổ sách):
mỗi dòng là 1 cặp định khoản Nợ/Có với tổng số tiền và số lượng chứng từ trong
kỳ — dùng rà soát các cặp định khoản lạ trước khi khóa sổ.

Cặp định khoản dựng lại theo TỪNG CHỨNG TỪ bằng engine
dinh_khoan_common.compute_pairs (cột `against` của GL Entry là chuỗi gộp không
group được — xem docstring engine): net Nợ/Có từng TK trong voucher rồi phân
bổ tỉ lệ. Chứng từ 1 Nợ - 1 Có (đại đa số) cho cặp chính xác tuyệt đối.

Filter `account` tùy chọn: chỉ giữ các cặp có mặt tài khoản đó (bên Nợ hoặc Có).

v16: SQL trong engine tham số hóa — KHÔNG nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from vn_accounting.vn_accounting.report.dinh_khoan_common import account_names, compute_pairs


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("account"):
		acc_company = frappe.db.get_value("Account", filters.account, "company")
		if not acc_company:
			frappe.throw(_("Tài khoản {0} không tồn tại.").format(frappe.bold(filters.account)))
		if acc_company != filters.company:
			frappe.throw(
				_("Tài khoản {0} không thuộc công ty {1}.").format(
					frappe.bold(filters.account), frappe.bold(filters.company)
				)
			)
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns():
	return [
		{"fieldname": "tk_no", "label": _("TK Nợ"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "tk_no_ten", "label": _("Tên TK Nợ"), "fieldtype": "Data", "width": 200},
		{"fieldname": "tk_co", "label": _("TK Có"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "tk_co_ten", "label": _("Tên TK Có"), "fieldtype": "Data", "width": 200},
		{"fieldname": "so_chung_tu", "label": _("Số chứng từ"), "fieldtype": "Int", "width": 110},
		{"fieldname": "so_tien", "label": _("Số tiền"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	pairs = compute_pairs(filters)

	if filters.get("account"):
		pairs = {
			key: info
			for key, info in pairs.items()
			if filters.account in key
		}

	all_accounts = set()
	for dr_acc, cr_acc in pairs:
		all_accounts.add(dr_acc)
		all_accounts.add(cr_acc)
	names = account_names(all_accounts)

	data = []
	tot_amount = 0.0
	tot_vouchers = set()
	for dr_acc, cr_acc in sorted(pairs):
		info = pairs[(dr_acc, cr_acc)]
		amount = flt(info["amount"])
		data.append(
			{
				"tk_no": dr_acc,
				"tk_no_ten": names.get(dr_acc, dr_acc),
				"tk_co": cr_acc,
				"tk_co_ten": names.get(cr_acc, cr_acc),
				"so_chung_tu": len(info["vouchers"]),
				"so_tien": amount,
				"currency": currency,
			}
		)
		tot_amount += amount
		tot_vouchers |= info["vouchers"]

	if data:
		data.append(
			{
				"tk_co_ten": _("TỔNG CỘNG"),
				"so_chung_tu": len(tot_vouchers),
				"so_tien": tot_amount,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
