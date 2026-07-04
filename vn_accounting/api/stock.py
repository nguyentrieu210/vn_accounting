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

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from vn_accounting.api.guards import require_accounting_read


def _leaf_account(company, *prefixes):
	"""TK chi tiết (is_group=0) của company có account_number bắt đầu bằng 1 trong
	các tiền tố (dùng cho TK chênh lệch kiểm kê)."""
	for p in prefixes:
		if not p:
			continue
		row = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": ("like", f"{p}%"),
			},
			pluck="name",
			order_by="account_number, name",
			limit=1,
		)
		if row:
			return row[0]
	return None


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


# ---------------------------------------------------------------------------
# Kiểm kê kho (Stock Reconciliation) — chứng từ kiểm kê vật tư hàng hóa
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_stock_for_count(company, warehouse):
	"""Số tồn THEO SỔ KẾ TOÁN của 1 kho (để màn kiểm kê điền sẵn cột 'Theo sổ').

	Trả list [{item_code, item_name, stock_uom, book_qty, valuation_rate}] mọi mặt
	hàng đang có Bin ở kho này. Người dùng nhập số 'Theo kiểm kê' để tính chênh lệch.
	"""
	require_accounting_read(company)
	if not warehouse:
		frappe.throw(_("Vui lòng chọn kho cần kiểm kê."))
	wh_company = frappe.db.get_value("Warehouse", warehouse, "company")
	if wh_company != company:
		frappe.throw(_("Kho {0} không thuộc công ty {1}.").format(warehouse, company))

	rows = frappe.db.sql(
		"""
		SELECT b.item_code AS item_code, i.item_name AS item_name, i.stock_uom AS stock_uom,
			b.actual_qty AS book_qty, b.valuation_rate AS valuation_rate
		FROM `tabBin` b
		LEFT JOIN `tabItem` i ON i.name = b.item_code
		WHERE b.warehouse = %(warehouse)s
		ORDER BY b.item_code ASC
		""",
		{"warehouse": warehouse},
		as_dict=True,
	)
	for r in rows:
		r["book_qty"] = flt(r.get("book_qty"))
		r["valuation_rate"] = flt(r.get("valuation_rate"))
	return rows


@frappe.whitelist()
def create_stock_count(company, warehouse, posting_date=None, rows=None, conclusion=None):
	"""Lập chứng từ kiểm kê kho = Stock Reconciliation (purpose 'Stock Reconciliation').

	rows: list dict [{item_code, counted_qty, valuation_rate}] — số lượng THỰC TẾ kiểm
	kê. ERPNext tự so với tồn sổ, sinh bút toán điều chỉnh chênh lệch (thừa/thiếu) vào
	TK chênh lệch (Company.stock_adjustment_account hoặc 1381/632). Submit ngay.

	Trả {name, difference_count, warehouse}. Guard read + insert/submit theo quyền Frappe.
	"""
	require_accounting_read(company)
	if isinstance(rows, str):
		import json

		rows = json.loads(rows)
	rows = rows or []
	if not warehouse:
		frappe.throw(_("Vui lòng chọn kho cần kiểm kê."))
	items = []
	for r in rows:
		code = (r or {}).get("item_code")
		if not code:
			continue
		items.append(
			{
				"item_code": code,
				"warehouse": warehouse,
				"qty": flt((r or {}).get("counted_qty")),
				"valuation_rate": flt((r or {}).get("valuation_rate")),
			}
		)
	if not items:
		frappe.throw(_("Chưa có mặt hàng nào để kiểm kê."))

	# TK chênh lệch kiểm kê: ưu tiên cấu hình Company, else 1381 (thiếu/thừa chờ xử lý), else 632
	diff_account = frappe.get_cached_value("Company", company, "stock_adjustment_account")
	if not diff_account:
		diff_account = _leaf_account(company, "1381", "632", "811")

	doc_dict = {
		"doctype": "Stock Reconciliation",
		"company": company,
		"purpose": "Stock Reconciliation",
		"posting_date": posting_date or nowdate(),
		"set_posting_time": 1,
		"items": items,
	}
	if diff_account:
		doc_dict["expense_account"] = diff_account
	cc = frappe.get_cached_value("Company", company, "cost_center")
	if cc:
		doc_dict["cost_center"] = cc

	doc = frappe.get_doc(doc_dict)
	doc.flags.ignore_vn_books_closing = True
	doc.insert(ignore_permissions=True)
	doc.submit()

	# Đếm dòng có chênh lệch (số kiểm kê khác tồn sổ)
	diff_count = sum(1 for it in doc.items if flt(it.get("quantity_difference")))
	return {"name": doc.name, "difference_count": diff_count, "warehouse": warehouse}


@frappe.whitelist()
def create_opening_stock(company, warehouse, posting_date=None, rows=None):
	"""Nhập tồn kho ĐẦU KỲ = Stock Reconciliation purpose 'Opening Stock'.

	rows: list [{item_code, qty, valuation_rate}]. Tạo tồn thực (Stock Ledger) không sinh
	chênh lệch chi phí (opening). Submit ngay. Trả {name, item_count, warehouse}.
	"""
	require_accounting_read(company)
	if isinstance(rows, str):
		import json

		rows = json.loads(rows)
	rows = rows or []
	if not warehouse:
		frappe.throw(_("Vui lòng chọn kho."))
	items = []
	for r in rows:
		code = (r or {}).get("item_code")
		qty = flt((r or {}).get("qty"))
		if not code or qty <= 0:
			continue
		items.append(
			{
				"item_code": code,
				"warehouse": warehouse,
				"qty": qty,
				"valuation_rate": flt((r or {}).get("valuation_rate")),
			}
		)
	if not items:
		frappe.throw(_("Chưa có mặt hàng nào có số lượng > 0 để nhập tồn đầu kỳ."))

	doc_dict = {
		"doctype": "Stock Reconciliation",
		"company": company,
		"purpose": "Opening Stock",
		"posting_date": posting_date or nowdate(),
		"set_posting_time": 1,
		"items": items,
	}
	# Opening Entry: TK chênh lệch BẮT BUỘC là Asset/Liability (không dùng 8112 chi phí).
	# Dùng 3388 (phải trả khác — Liability) làm TK đối ứng số dư mở đầu; fallback 1381.
	opening_account = _leaf_account(company, "3388", "1381", "331")
	if opening_account:
		doc_dict["expense_account"] = opening_account
	cc = frappe.get_cached_value("Company", company, "cost_center")
	if cc:
		doc_dict["cost_center"] = cc
	doc = frappe.get_doc(doc_dict)
	doc.flags.ignore_vn_books_closing = True
	doc.insert(ignore_permissions=True)
	doc.submit()
	return {"name": doc.name, "item_count": len(items), "warehouse": warehouse}


# ---------------------------------------------------------------------------
# Lắp ráp / tháo dỡ (Stock Entry Repack) + Lệnh sản xuất giản đơn (Manufacture)
# ---------------------------------------------------------------------------
def _parse_component_rows(components):
	"""Chuẩn hóa components từ FE: JSON string → list dict; giữ dòng có item_code
	và qty > 0. Trả list [{item_code, qty, warehouse, rate}]."""
	if isinstance(components, str):
		components = json.loads(components)
	rows = []
	for c in components or []:
		c = c or {}
		code = (c.get("item_code") or "").strip()
		qty = flt(c.get("qty"))
		if not code or qty <= 0:
			continue
		rows.append(
			{
				"item_code": code,
				"qty": qty,
				"warehouse": (c.get("warehouse") or "").strip(),
				"rate": flt(c.get("rate")),
			}
		)
	return rows


def _validate_warehouse_company(company, warehouse, label):
	"""Kho phải tồn tại và thuộc company (tránh trộn kho giữa các công ty)."""
	if not warehouse:
		frappe.throw(_("Vui lòng chọn {0}.").format(label))
	wh_company = frappe.db.get_value("Warehouse", warehouse, "company")
	if not wh_company:
		frappe.throw(_("Không tìm thấy kho {0}.").format(warehouse))
	if wh_company != company:
		frappe.throw(_("Kho {0} không thuộc công ty {1}.").format(warehouse, company))


def _insert_submit_stock_entry(doc_dict):
	doc = frappe.get_doc(doc_dict)
	doc.flags.ignore_vn_books_closing = True
	doc.insert(ignore_permissions=True)
	doc.submit()
	return doc


@frappe.whitelist()
def create_assembly_entry(
	company, mode, target_item, target_qty, target_warehouse, components=None, posting_date=None
):
	"""Lập phiếu LẮP RÁP / THÁO DỠ = Stock Entry purpose 'Repack' (xuất + nhập
	đồng thời trên 1 chứng từ — đúng nghiệp vụ MISA "Lắp ráp, tháo dỡ").

	Args:
		mode: 'assemble' (lắp ráp: xuất linh kiện s_warehouse, nhập thành phẩm
			t_warehouse is_finished_item=1) | 'disassemble' (tháo dỡ: ngược lại —
			xuất thành phẩm, nhập linh kiện; linh kiện là dòng "finished" của Repack
			nên phải set_basic_rate_manually theo ràng buộc ERPNext v16 khi nhiều dòng).
		target_item / target_qty / target_warehouse: thành phẩm + kho thành phẩm.
		components: list [{item_code, qty, warehouse, rate?}] — linh kiện + kho linh kiện.

	Ghi chú giá trị: khi tháo dỡ, giá nhập lại linh kiện lấy rate FE truyền hoặc
	valuation_rate hiện tại của Item (ERPNext bắt đặt tay khi nhiều dòng nhập).
	Submit ngay. Trả {name, mode, purpose}.
	"""
	require_accounting_read(company)
	mode = (mode or "").strip()
	if mode not in ("assemble", "disassemble"):
		frappe.throw(_("Chế độ không hợp lệ: {0}. Chỉ hỗ trợ assemble | disassemble.").format(mode))

	target_item = (target_item or "").strip()
	target_qty = flt(target_qty)
	if not target_item or target_qty <= 0:
		frappe.throw(_("Vui lòng chọn thành phẩm và số lượng > 0."))
	rows = _parse_component_rows(components)
	if not rows:
		frappe.throw(_("Chưa có dòng linh kiện / nguyên vật liệu nào (mã hàng + số lượng > 0)."))

	_validate_warehouse_company(company, target_warehouse, _("kho thành phẩm"))
	for r in rows:
		_validate_warehouse_company(company, r["warehouse"], _("kho linh kiện ({0})").format(r["item_code"]))

	items = []
	if mode == "assemble":
		for r in rows:
			items.append({"item_code": r["item_code"], "qty": r["qty"], "s_warehouse": r["warehouse"]})
		items.append(
			{
				"item_code": target_item,
				"qty": target_qty,
				"t_warehouse": target_warehouse,
				"is_finished_item": 1,
			}
		)
		remarks = _("Lắp ráp thành phẩm {0} (SL {1})").format(target_item, target_qty)
	else:
		items.append({"item_code": target_item, "qty": target_qty, "s_warehouse": target_warehouse})
		for r in rows:
			rate = r["rate"] or flt(frappe.db.get_value("Item", r["item_code"], "valuation_rate"))
			items.append(
				{
					"item_code": r["item_code"],
					"qty": r["qty"],
					"t_warehouse": r["warehouse"],
					"is_finished_item": 1,
					# ERPNext v16: Repack nhiều dòng thành phẩm bắt buộc đặt giá tay
					"set_basic_rate_manually": 1,
					"basic_rate": rate,
					"allow_zero_valuation_rate": 0 if rate else 1,
				}
			)
		remarks = _("Tháo dỡ thành phẩm {0} (SL {1})").format(target_item, target_qty)

	doc = _insert_submit_stock_entry(
		{
			"doctype": "Stock Entry",
			"company": company,
			"purpose": "Repack",
			"stock_entry_type": "Repack",
			"posting_date": posting_date or nowdate(),
			"set_posting_time": 1,
			"remarks": remarks,
			"items": items,
		}
	)
	return {"name": doc.name, "mode": mode, "purpose": "Repack"}


@frappe.whitelist()
def create_manufacture_entry(
	company, target_item, target_qty, target_warehouse, components=None, posting_date=None
):
	"""Lập PHIẾU SẢN XUẤT GIẢN ĐƠN = Stock Entry purpose 'Manufacture' ĐỘC LẬP
	(không Work Order / BOM — ERPNext v16 cho phép "Independent MFG Entry", đã đối
	chiếu stock_entry.py: validate_work_order/validate_finished_goods chỉ ràng khi
	có work_order; dòng thành phẩm phải tự đánh dấu is_finished_item).

	Xuất NVL (s_warehouse) + nhập thành phẩm (t_warehouse, is_finished_item=1) trên
	một chứng từ; giá thành phẩm = tổng giá trị NVL xuất (ERPNext tự tính).
	Submit ngay. Trả {name, purpose}.
	"""
	require_accounting_read(company)
	target_item = (target_item or "").strip()
	target_qty = flt(target_qty)
	if not target_item or target_qty <= 0:
		frappe.throw(_("Vui lòng chọn thành phẩm và số lượng > 0."))
	rows = _parse_component_rows(components)
	if not rows:
		frappe.throw(_("Chưa có dòng nguyên vật liệu nào (mã hàng + số lượng > 0)."))

	_validate_warehouse_company(company, target_warehouse, _("kho thành phẩm"))
	for r in rows:
		_validate_warehouse_company(company, r["warehouse"], _("kho NVL ({0})").format(r["item_code"]))

	items = [
		{"item_code": r["item_code"], "qty": r["qty"], "s_warehouse": r["warehouse"]} for r in rows
	]
	items.append(
		{
			"item_code": target_item,
			"qty": target_qty,
			"t_warehouse": target_warehouse,
			"is_finished_item": 1,
		}
	)

	doc = _insert_submit_stock_entry(
		{
			"doctype": "Stock Entry",
			"company": company,
			"purpose": "Manufacture",
			"stock_entry_type": "Manufacture",
			"posting_date": posting_date or nowdate(),
			"set_posting_time": 1,
			"remarks": _("Lệnh sản xuất (phiếu sản xuất giản đơn) — thành phẩm {0} (SL {1})").format(
				target_item, target_qty
			),
			"items": items,
		}
	)
	return {"name": doc.name, "purpose": "Manufacture"}


@frappe.whitelist()
def list_assembly_entries(company, purpose="Repack", limit=50):
	"""Danh sách Stock Entry lắp ráp/tháo dỡ (purpose 'Repack') hoặc phiếu sản xuất
	(purpose 'Manufacture') của company.

	Returns list [{name, posting_date, purpose, remarks, total_incoming_value,
	docstatus}] posting_date giảm dần. total_amount của Repack/Manufacture LUÔN null
	(ERPNext set_total_amount) nên trả total_incoming_value làm giá trị phiếu.
	"""
	require_accounting_read(company)
	purpose = (purpose or "Repack").strip()
	if purpose not in ("Repack", "Manufacture"):
		frappe.throw(_("Loại phiếu không hợp lệ: {0}.").format(purpose))
	limit = min(max(cint(limit) or 50, 1), 500)

	rows = frappe.get_all(
		"Stock Entry",
		filters={"company": company, "purpose": purpose},
		fields=["name", "posting_date", "purpose", "remarks", "total_incoming_value", "docstatus"],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)
	for r in rows:
		r["total_incoming_value"] = flt(r.get("total_incoming_value"))
	return rows
