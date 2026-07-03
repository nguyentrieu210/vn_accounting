# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Kho — nguồn dữ liệu cho màn hình nhập/xuất/chuyển kho của SPA /kt.

Ba endpoint đọc (không ghi):
- get_stock_defaults(company): danh mục kho + item tồn kho + kho mặc định để FE
  dựng form phiếu.
- list_stock_entries(company, limit): danh sách Stock Entry gần đây của company.
- get_stock_balance_rows(company, limit): tồn kho hiện thời từ Bin.

Mọi endpoint gọi require_accounting_read(company) ở dòng đầu. Dùng frappe.get_all
(server-side, bỏ qua field-level permission v16) cho Stock Entry; Bin đọc bằng SQL
tham số hóa join Item để lấy item_name/uom.
"""

import frappe
from frappe.utils import cint, flt

from vn_accounting.api.guards import require_accounting_read


@frappe.whitelist()
def get_stock_defaults(company):
	"""Danh mục để FE dựng form phiếu nhập/xuất/chuyển kho.

	Returns:
		{
			warehouses: [{name}],           # kho tồn (is_group=0) của company
			items: [{item_code, item_name, stock_uom, valuation_rate}],
			default_warehouse: <name|None>, # kho mặc định gợi ý cho form
		}
	"""
	require_accounting_read(company)

	warehouses = frappe.get_all(
		"Warehouse",
		filters={"company": company, "is_group": 0, "disabled": 0},
		fields=["name"],
		order_by="name",
	)

	items = frappe.get_all(
		"Item",
		filters={"is_stock_item": 1, "disabled": 0},
		fields=["item_code", "item_name", "stock_uom", "valuation_rate"],
		order_by="item_code",
	)
	for it in items:
		it["valuation_rate"] = flt(it.get("valuation_rate"))

	default_warehouse = None
	if warehouses:
		# ưu tiên default_warehouse cấu hình trên Company; else kho đầu tiên
		cfg = frappe.get_cached_value("Company", company, "default_warehouse")
		names = [w["name"] for w in warehouses]
		default_warehouse = cfg if cfg in names else names[0]

	return {
		"warehouses": warehouses,
		"items": items,
		"default_warehouse": default_warehouse,
	}


@frappe.whitelist()
def list_stock_entries(company, limit=50):
	"""Danh sách Stock Entry gần đây của company (nhập/xuất/chuyển kho).

	Returns list [{name, posting_date, stock_entry_type, vn_stock_voucher_type,
	total_amount, docstatus}] sắp xếp posting_date giảm dần. Dùng frappe.get_all
	server-side để không vướng field-permission v16.
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 500)

	rows = frappe.get_all(
		"Stock Entry",
		filters={"company": company},
		fields=[
			"name",
			"posting_date",
			"stock_entry_type",
			"vn_stock_voucher_type",
			"total_amount",
			"docstatus",
		],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)
	for r in rows:
		r["total_amount"] = flt(r.get("total_amount"))
	return rows


@frappe.whitelist()
def get_stock_balance_rows(company, limit=50):
	"""Tồn kho hiện thời từ Bin của company (actual_qty != 0).

	Returns list [{item_code, item_name, stock_uom, warehouse, actual_qty,
	valuation_rate, stock_value}] sắp theo giá trị tồn giảm dần. Join Item lấy
	item_name/stock_uom; lọc theo Warehouse.company. SQL tham số hóa.
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 1000)

	rows = frappe.db.sql(
		"""
		SELECT
			b.item_code       AS item_code,
			i.item_name       AS item_name,
			i.stock_uom       AS stock_uom,
			b.warehouse       AS warehouse,
			b.actual_qty      AS actual_qty,
			b.valuation_rate  AS valuation_rate,
			b.stock_value     AS stock_value
		FROM `tabBin` b
		INNER JOIN `tabWarehouse` w ON w.name = b.warehouse
		LEFT JOIN `tabItem` i ON i.name = b.item_code
		WHERE w.company = %(company)s
		  AND b.actual_qty != 0
		ORDER BY b.stock_value DESC, b.item_code ASC
		LIMIT %(limit)s
		""",
		{"company": company, "limit": limit},
		as_dict=True,
	)
	for r in rows:
		r["actual_qty"] = flt(r.get("actual_qty"))
		r["valuation_rate"] = flt(r.get("valuation_rate"))
		r["stock_value"] = flt(r.get("stock_value"))
	return rows
