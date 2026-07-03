# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API 2 phân hệ CCDC (Vietnam Tool and Supplies — TK 242) và TSCĐ (Asset).

Bốn endpoint đọc + hai endpoint danh mục để FE dựng form tạo chứng từ:
- get_ccdc_defaults(company): danh mục TK 242 (nguồn) + 627/641/642 (chi phí) +
  cost center để dựng form ghi tăng CCDC.
- get_asset_defaults(company): danh mục Asset Category + TK 211/214/6274 (leaf) +
  cost center để dựng form ghi tăng TSCĐ.
- list_ccdc(company, limit): danh sách Vietnam Tool and Supplies gần đây.
- list_assets(company, limit): danh sách Asset gần đây.

Mọi endpoint gọi require_accounting_read(company) ở dòng đầu. Đọc bằng
frappe.get_all / frappe.db.sql (server-side) để né field-level permission v16
(ví dụ purchase_amount trên Asset bị chặn qua /api/resource).
"""

import frappe
from frappe.utils import cint, flt

from vn_accounting.api.guards import require_accounting_read


def _leaf_accounts(company, *account_numbers):
	"""Các TK chi tiết (is_group=0) của company có account_number bắt đầu bằng
	một trong các tiền tố truyền vào (LIKE '242%', '627%'...).

	Trả list [{name, account_number, account_name}] sắp theo account_number. SQL
	tham số hóa; xây điều kiện LIKE động nhưng CHỈ từ tiền tố cố định trong code
	(không nhận từ FE) nên an toàn.
	"""
	prefixes = [p for p in account_numbers if p]
	if not prefixes:
		return []
	# Điều kiện OR các LIKE — placeholder tham số hóa, giá trị là "<prefix>%".
	like_clauses = " OR ".join(["account_number LIKE %s" for _ in prefixes])
	params = [company] + [f"{p}%" for p in prefixes]
	rows = frappe.db.sql(
		f"""
		SELECT name, account_number, account_name
		FROM `tabAccount`
		WHERE company = %s
		  AND is_group = 0
		  AND disabled = 0
		  AND ({like_clauses})
		ORDER BY account_number, name
		""",
		params,
		as_dict=True,
	)
	return rows


def _cost_centers(company):
	"""Cost center chi tiết (is_group=0) của company."""
	return frappe.get_all(
		"Cost Center",
		filters={"company": company, "is_group": 0, "disabled": 0},
		fields=["name"],
		order_by="name",
	)


@frappe.whitelist()
def get_ccdc_defaults(company):
	"""Danh mục để FE dựng form ghi tăng CCDC (Vietnam Tool and Supplies).

	Returns:
		{
			source_accounts:  [{name, account_number, account_name}],  # TK 242
			expense_accounts: [{name, account_number, account_name}],  # 627/641/642
			cost_centers:     [{name}],
			default_source_account: <name|None>,   # TK 242 đầu tiên gợi ý
			default_cost_center:    <name|None>,
		}
	"""
	require_accounting_read(company)

	source_accounts = _leaf_accounts(company, "242")
	expense_accounts = _leaf_accounts(company, "627", "641", "642")
	cost_centers = _cost_centers(company)

	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	return {
		"source_accounts": source_accounts,
		"expense_accounts": expense_accounts,
		"cost_centers": cost_centers,
		"default_source_account": source_accounts[0]["name"] if source_accounts else None,
		"default_cost_center": default_cc,
	}


@frappe.whitelist()
def get_asset_defaults(company):
	"""Danh mục để FE dựng form ghi tăng TSCĐ (ERPNext Asset).

	Returns:
		{
			categories: [{name}],                                       # Asset Category
			fixed_asset_accounts:  [{name, account_number, account_name}],  # 211
			accumulated_depreciation_accounts: [{...}],                 # 214
			depreciation_expense_accounts: [{...}],                     # 6274/627
			cost_centers: [{name}],
			default_available_for_use_date: <str>,
			default_cost_center: <name|None>,
		}
	"""
	require_accounting_read(company)

	# Asset Category: danh mục dùng chung, lọc theo company có dòng account cấu hình.
	category_rows = frappe.db.sql(
		"""
		SELECT DISTINCT ac.name AS name
		FROM `tabAsset Category` ac
		INNER JOIN `tabAsset Category Account` aca ON aca.parent = ac.name
		WHERE aca.company_name = %(company)s
		ORDER BY ac.name
		""",
		{"company": company},
		as_dict=True,
	)

	cost_centers = _cost_centers(company)
	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	# Asset ở ERPNext bản này bắt buộc item_code (Item is_fixed_asset=1) + location.
	# Trả danh mục fixed-asset Item và Location để FE gắn vào doc khi tạo Asset.
	fixed_asset_items = frappe.get_all(
		"Item",
		filters={"is_fixed_asset": 1, "disabled": 0},
		fields=["name", "item_name", "asset_category"],
		order_by="name",
	)
	locations = frappe.get_all(
		"Location", fields=["name"], order_by="name"
	)

	return {
		"categories": category_rows,
		"fixed_asset_accounts": _leaf_accounts(company, "211"),
		"accumulated_depreciation_accounts": _leaf_accounts(company, "214"),
		"depreciation_expense_accounts": _leaf_accounts(company, "6274", "627"),
		"cost_centers": cost_centers,
		"items": fixed_asset_items,
		"locations": locations,
		"default_item_code": fixed_asset_items[0]["name"] if fixed_asset_items else None,
		"default_location": locations[0]["name"] if locations else None,
		"default_available_for_use_date": "2026-01-01",
		"default_cost_center": default_cc,
	}


@frappe.whitelist()
def list_ccdc(company, limit=50):
	"""Danh sách Vietnam Tool and Supplies (ghi tăng CCDC) gần đây của company.

	Returns list [{name, tool_name, posting_date, quantity, rate, total_value,
	allocation_periods, allocated_value, remaining_value, source_account,
	expense_account, cost_center, status, docstatus}] sắp posting_date giảm dần.
	Dùng frappe.get_all server-side (né field-permission v16).
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 500)

	rows = frappe.get_all(
		"Vietnam Tool and Supplies",
		filters={"company": company},
		fields=[
			"name",
			"tool_name",
			"posting_date",
			"quantity",
			"rate",
			"total_value",
			"allocation_periods",
			"allocated_value",
			"remaining_value",
			"source_account",
			"expense_account",
			"cost_center",
			"status",
			"docstatus",
		],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)
	for r in rows:
		r["quantity"] = flt(r.get("quantity"))
		r["rate"] = flt(r.get("rate"))
		r["total_value"] = flt(r.get("total_value"))
		r["allocated_value"] = flt(r.get("allocated_value"))
		r["remaining_value"] = flt(r.get("remaining_value"))
	return rows


@frappe.whitelist()
def list_assets(company, limit=50):
	"""Danh sách Asset (TSCĐ) gần đây của company.

	Returns list [{name, asset_name, asset_category, purchase_amount,
	value_after_depreciation, status, available_for_use_date, docstatus}] sắp
	available_for_use_date giảm dần. Dùng frappe.get_all server-side để lấy được
	purchase_amount (field bị chặn qua /api/resource ở v16).
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 500)

	rows = frappe.get_all(
		"Asset",
		filters={"company": company, "docstatus": ["<", 2]},
		fields=[
			"name",
			"asset_name",
			"asset_category",
			"purchase_amount",
			"value_after_depreciation",
			"status",
			"available_for_use_date",
			"docstatus",
		],
		order_by="available_for_use_date desc, creation desc",
		limit=limit,
	)
	for r in rows:
		r["purchase_amount"] = flt(r.get("purchase_amount"))
		r["value_after_depreciation"] = flt(r.get("value_after_depreciation"))
	return rows
