# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""costing_common.py — helper dùng chung cho CỤM REPORT GIÁ THÀNH (catalog mục 12).

Nguyên tắc chung của cụm:
- Đối tượng THCP là Accounting Dimension "Vietnam Cost Object" trên GL Entry /
  Stock Entry (Detail) — fieldname ASCII lấy TỪ setup/dimensions.py (COST_OBJECT_FIELD),
  KHÔNG hardcode để không bao giờ lệch với engine costing (api/costing.py).
- Trục "công trình / đơn hàng / hợp đồng / sản phẩm" KHÔNG phải dimension riêng mà là
  Vietnam Cost Object.object_type (Select: Sản phẩm/Công trình/Đơn hàng/Hợp đồng/
  Phân xưởng/Khác) — cùng cách engine costing phân loại (_METHOD_OBJECT_TYPES).
  Preset của FE chỉ khác filter object_type.
- Khoản mục chi phí (KMCP) = dimension "Vietnam Expense Item" (EXPENSE_ITEM_FIELD).
- ERPNext v16 chặn aggregate trong fields của frappe.get_all → tổng hợp bằng
  frappe.db.sql THAM SỐ HÓA; tên cột dimension nội suy vào SQL là hằng ASCII
  code-owned (DIMENSIONS trong setup/dimensions.py), KHÔNG BAO GIỜ từ input FE.
"""

import frappe
from frappe import _

from vn_accounting.setup.dimensions import DIMENSIONS

#: fieldname dimension "Đối tượng tập hợp chi phí" — cùng nguồn api/costing.py
COST_OBJECT_FIELD = next(
	fieldname for doctype, _label, fieldname in DIMENSIONS if doctype == "Vietnam Cost Object"
)
#: fieldname dimension "Khoản mục chi phí"
EXPENSE_ITEM_FIELD = next(
	fieldname for doctype, _label, fieldname in DIMENSIONS if doctype == "Vietnam Expense Item"
)

#: Whitelist Loại đối tượng (Vietnam Cost Object.object_type) — khớp options doctype.
OBJECT_TYPES = ("Sản phẩm", "Công trình", "Đơn hàng", "Hợp đồng", "Phân xưởng", "Khác")


def require_dimension(*doctypes):
	"""Chặn report với hướng dẫn rõ ràng khi dimension đối tượng THCP chưa cài.

	Site chưa chạy setup/dimensions.create_accounting_dimensions → custom field
	chưa có trên doctype → SQL sẽ nổ "Unknown column" khó hiểu. Check meta trước.
	"""
	for doctype in doctypes or ("GL Entry",):
		if not frappe.get_meta(doctype).has_field(COST_OBJECT_FIELD):
			frappe.throw(
				_(
					"Chưa cài chiều phân tích 'Đối tượng tập hợp chi phí' trên {0}. "
					"Chạy vn_accounting.setup.dimensions.create_accounting_dimensions rồi thử lại."
				).format(_(doctype))
			)


def has_expense_item_field(doctype="GL Entry"):
	"""Dimension Khoản mục chi phí đã có trên doctype chưa (cột KMCP tùy hiện diện)."""
	return frappe.get_meta(doctype).has_field(EXPENSE_ITEM_FIELD)


def validate_object_type(filters):
	"""object_type (nếu truyền) phải nằm trong whitelist — không nội suy tự do."""
	object_type = (filters.get("object_type") or "").strip()
	if object_type and object_type not in OBJECT_TYPES:
		frappe.throw(_("Loại đối tượng không hợp lệ: {0}").format(frappe.bold(object_type)))
	filters.object_type = object_type or None


def validate_dates(filters):
	from frappe.utils import getdate, nowdate

	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def leaf_account_names(company, *prefixes):
	"""Tên các TK leaf theo tiền tố account_number — tái dùng _leaf_accounts (COA TT99
	nhiều TK group nên phải giải leaf theo account_number LIKE)."""
	from vn_accounting.api.asset_ccdc import _leaf_accounts

	return [r["name"] for r in _leaf_accounts(company, *prefixes)]


def cost_object_names(codes):
	"""{code: object_name} — hiển thị tên đối tượng cạnh mã."""
	codes = [c for c in set(codes or []) if c]
	if not codes:
		return {}
	rows = frappe.get_all(
		"Vietnam Cost Object",
		filters={"name": ("in", codes)},
		fields=["name", "object_name"],
	)
	return {r["name"]: r["object_name"] or r["name"] for r in rows}


def company_currency(company):
	return frappe.get_cached_value("Company", company, "default_currency")


def object_type_join_condition(filters, alias, params):
	"""(join_sql, cond_sql) lọc theo Vietnam Cost Object.object_type nếu có filter.

	alias = alias bảng mang cột dimension (vd "gle"). Giá trị tham số hóa; tên cột
	dimension là hằng code-owned.
	"""
	if not filters.get("object_type"):
		return "", ""
	join = (
		f"left join `tabVietnam Cost Object` vco on vco.name = {alias}.{COST_OBJECT_FIELD}"
	)
	params["object_type"] = filters.object_type
	return join, " and vco.object_type = %(object_type)s"
