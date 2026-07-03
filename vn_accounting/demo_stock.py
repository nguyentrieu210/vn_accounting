"""Dữ liệu demo cho phân hệ Kho — tạo TỒN KHO THẬT để phiếu nhập/xuất/chuyển chạy được.

Chạy trên server (độc lập với demo.make_demo_data — bước verify gọi riêng):

	bench --site <site> execute vn_accounting.demo_stock.make_demo_stock \\
		--kwargs "{'company': 'Tên Company'}"

Idempotent: marker là Item "VTHH-KHO-001" — nếu đã tồn tại thì bỏ qua phần tạo
Item, nhưng các bước Warehouse / tồn kho đầu kỳ vẫn kiểm tra tồn tại từng cái nên
chạy lại nhiều lần vẫn an toàn (không nạp trùng tồn đầu kỳ).

Sinh ra:
- 6 Item TỒN KHO (is_stock_item=1): VTHH-KHO-001..006 (Sofa da, Gỗ MDF, Vải bọc,
  Ốc vít, Sơn PU, Bản lề) với stock_uom, item_group, valuation_rate 200k–8tr.
- ≥2 Warehouse tồn kho của company (Kho Chính, Kho Phụ) — tạo dưới warehouse gốc
  company nếu thiếu (is_group=0).
- Tồn kho đầu kỳ tại 2026-01-01: nạp 20–200 đơn vị mỗi item vào Kho Chính bằng
  Stock Reconciliation (purpose "Opening Stock"); nếu lỗi thì fallback sang
  Material Receipt Stock Entry. Submit → Bin có actual_qty>0, stock_value>0.

Mỗi thao tác bọc try/except riêng, gom lỗi vào summary["errors"], set cờ
frappe.flags.ignore_vn_books_closing (+ doc.flags từng chứng từ) để nạp được cả
khi Company đang khóa sổ.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

MARKER = "VTHH-KHO-001"

ITEM_GROUP = "Vật tư Kho VN"
UOM_VI = "Cái"

WAREHOUSE_MAIN = "Kho Chính"
WAREHOUSE_SUB = "Kho Phụ"

OPENING_DATE = "2026-01-01"

# (item_code, item_name, stock_uom, valuation_rate VND, opening_qty)
STOCK_ITEMS = [
	("VTHH-KHO-001", "Sofa da cao cấp 3 chỗ", "Cái", 8_000_000, 20),
	("VTHH-KHO-002", "Gỗ MDF chống ẩm 18mm", "Tấm", 450_000, 200),
	("VTHH-KHO-003", "Vải bọc nỉ nhập khẩu", "Mét", 200_000, 150),
	("VTHH-KHO-004", "Ốc vít inox M6 (hộp 100)", "Hộp", 250_000, 120),
	("VTHH-KHO-005", "Sơn PU bóng trong 1 lít", "Lon", 380_000, 80),
	("VTHH-KHO-006", "Bản lề giảm chấn", "Cái", 210_000, 60),
]


def _mark_ignore_closing(doc):
	"""Set cờ bỏ qua guard khóa sổ trên chính doc (hook đọc doc.flags)."""
	doc.flags.ignore_vn_books_closing = True
	return doc


def _company_root_warehouse(company):
	"""Warehouse gốc (is_group=1) của company để làm parent cho Kho Chính/Phụ.

	Ưu tiên warehouse group đầu tiên của company; nếu không có group nào thì trả
	None (Warehouse.insert sẽ tự gắn parent mặc định).
	"""
	root = frappe.db.get_value(
		"Warehouse",
		{"company": company, "is_group": 1},
		"name",
		order_by="lft",
	)
	return root


def _ensure_uom(errors):
	if frappe.db.exists("UOM", UOM_VI):
		return
	try:
		frappe.get_doc({"doctype": "UOM", "uom_name": UOM_VI}).insert(
			ignore_permissions=True
		)
	except Exception as e:
		errors.append(f"UOM {UOM_VI}: {e}")


def _ensure_item_group(errors):
	if frappe.db.exists("Item Group", ITEM_GROUP):
		return
	root_item_group = frappe.db.get_value(
		"Item Group", {"is_group": 1, "parent_item_group": ("in", ("", None))}, "name"
	)
	try:
		frappe.get_doc(
			{
				"doctype": "Item Group",
				"item_group_name": ITEM_GROUP,
				"parent_item_group": root_item_group,
				"is_group": 0,
			}
		).insert(ignore_permissions=True)
	except Exception as e:
		errors.append(f"Item Group {ITEM_GROUP}: {e}")


def _ensure_stock_uoms(errors):
	"""Bảo đảm mọi stock_uom dùng trong STOCK_ITEMS tồn tại."""
	for _c, _n, uom, _r, _q in STOCK_ITEMS:
		if uom == "Nos":
			continue
		if frappe.db.exists("UOM", uom):
			continue
		try:
			frappe.get_doc({"doctype": "UOM", "uom_name": uom}).insert(
				ignore_permissions=True
			)
		except Exception as e:
			errors.append(f"UOM {uom}: {e}")


def _ensure_items(summary):
	"""Tạo 6 Item tồn kho (is_stock_item=1) — idempotent từng cái."""
	errors = summary["errors"]
	group = ITEM_GROUP if frappe.db.exists("Item Group", ITEM_GROUP) else frappe.db.get_value(
		"Item Group", {"is_group": 1, "parent_item_group": ("in", ("", None))}, "name"
	)
	for code, item_name, uom, valuation_rate, _qty in STOCK_ITEMS:
		if frappe.db.exists("Item", code):
			continue
		stock_uom = uom if frappe.db.exists("UOM", uom) else "Nos"
		try:
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": code,
					"item_name": item_name,
					"item_group": group,
					"stock_uom": stock_uom,
					"is_stock_item": 1,
					"is_sales_item": 1,
					"is_purchase_item": 1,
					"valuation_rate": valuation_rate,
					"standard_rate": valuation_rate,
				}
			).insert(ignore_permissions=True)
			summary["items"] += 1
		except Exception as e:
			errors.append(f"Item {code}: {e}")


def _ensure_warehouse(company, name, parent, summary):
	"""Tạo 1 Warehouse tồn kho (is_group=0) của company nếu chưa có; trả tên thật.

	Frappe thêm hậu tố ' - <abbr>' vào tên Warehouse nên phải dò theo
	(warehouse_name, company) thay vì so tên đầy đủ.
	"""
	errors = summary["errors"]
	existing = frappe.db.get_value(
		"Warehouse", {"warehouse_name": name, "company": company}, "name"
	)
	if existing:
		return existing
	try:
		doc_dict = {
			"doctype": "Warehouse",
			"warehouse_name": name,
			"company": company,
			"is_group": 0,
		}
		if parent:
			doc_dict["parent_warehouse"] = parent
		doc = frappe.get_doc(doc_dict)
		doc.insert(ignore_permissions=True)
		summary["warehouses"] += 1
		return doc.name
	except Exception as e:
		errors.append(f"Warehouse {name}: {e}")
		return None


def _bin_has_stock(item_code, warehouse):
	"""Bin của (item, warehouse) đã có actual_qty>0 chưa — tránh nạp trùng đầu kỳ."""
	qty = frappe.db.get_value(
		"Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty"
	)
	return flt(qty) > 0


def _opening_via_reconciliation(company, warehouse, cost_center, summary):
	"""Nạp tồn đầu kỳ bằng Stock Reconciliation purpose 'Opening Stock' (1 chứng từ).

	Chỉ nạp item chưa có tồn ở warehouse này. Trả tên chứng từ hoặc None.
	"""
	items = []
	for code, _n, _u, valuation_rate, qty in STOCK_ITEMS:
		if not frappe.db.exists("Item", code):
			continue
		if _bin_has_stock(code, warehouse):
			continue
		items.append(
			{
				"item_code": code,
				"warehouse": warehouse,
				"qty": qty,
				"valuation_rate": valuation_rate,
			}
		)
	if not items:
		return None

	doc_dict = {
		"doctype": "Stock Reconciliation",
		"company": company,
		"purpose": "Opening Stock",
		"posting_date": OPENING_DATE,
		"set_posting_time": 1,
		"items": items,
	}
	if cost_center:
		doc_dict["cost_center"] = cost_center
	sr = frappe.get_doc(doc_dict)
	_mark_ignore_closing(sr)
	sr.insert(ignore_permissions=True)
	sr.submit()
	summary["opening_entries"] += 1
	return sr.name


def _opening_via_material_receipt(company, warehouse, cost_center, summary):
	"""Fallback: nạp tồn đầu kỳ bằng Material Receipt Stock Entry (1 chứng từ).

	Chỉ nạp item chưa có tồn ở warehouse này. Trả tên chứng từ hoặc None.
	"""
	rows = []
	for code, _n, _u, valuation_rate, qty in STOCK_ITEMS:
		if not frappe.db.exists("Item", code):
			continue
		if _bin_has_stock(code, warehouse):
			continue
		rows.append(
			{
				"item_code": code,
				"qty": qty,
				"t_warehouse": warehouse,
				"basic_rate": valuation_rate,
				"allow_zero_valuation_rate": 0,
			}
		)
	if not rows:
		return None

	doc_dict = {
		"doctype": "Stock Entry",
		"company": company,
		"stock_entry_type": "Material Receipt",
		"purpose": "Material Receipt",
		"posting_date": OPENING_DATE,
		"set_posting_time": 1,
		"to_warehouse": warehouse,
		"items": rows,
	}
	se = frappe.get_doc(doc_dict)
	if cost_center:
		for r in se.items:
			r.cost_center = cost_center
	_mark_ignore_closing(se)
	se.insert(ignore_permissions=True)
	se.submit()
	summary["opening_entries"] += 1
	return se.name


@frappe.whitelist()
def make_demo_stock(company):
	"""Cấp Item tồn kho + Warehouse + tồn kho đầu kỳ cho một Company.

	Args:
		company: tên Company nhận dữ liệu kho (bắt buộc, phải tồn tại).

	Returns:
		dict tổng kết {items, warehouses, opening_entries, errors, ...}.
		Nếu marker Item VTHH-KHO-001 đã tồn tại thì phần Item được bỏ qua nhưng
		vẫn cố bảo đảm Warehouse + tồn đầu kỳ (idempotent, không nạp trùng).
	"""
	frappe.only_for("System Manager")
	if not company or not frappe.db.exists("Company", company):
		frappe.throw(_("Company không tồn tại: {0}").format(company))

	# Company có thể đang khóa sổ — cờ site + doc.flags từng chứng từ bỏ qua guard
	frappe.flags.ignore_vn_books_closing = True

	summary = {
		"company": company,
		"items": 0,
		"warehouses": 0,
		"opening_entries": 0,
		"warehouse_main": None,
		"warehouse_sub": None,
		"skipped_items": frappe.db.exists("Item", MARKER) and True or False,
		"errors": [],
	}
	errors = summary["errors"]

	# 1. Master: UOM + Item Group + Item tồn kho
	_ensure_uom(errors)
	_ensure_stock_uoms(errors)
	_ensure_item_group(errors)
	_ensure_items(summary)
	frappe.db.commit()

	# 2. Warehouse tồn kho: Kho Chính + Kho Phụ dưới warehouse gốc company
	parent = _company_root_warehouse(company)
	wh_main = _ensure_warehouse(company, WAREHOUSE_MAIN, parent, summary)
	wh_sub = _ensure_warehouse(company, WAREHOUSE_SUB, parent, summary)
	summary["warehouse_main"] = wh_main
	summary["warehouse_sub"] = wh_sub
	frappe.db.commit()

	# 3. Tồn kho đầu kỳ vào Kho Chính tại 2026-01-01
	if wh_main:
		cost_center = frappe.get_cached_value("Company", company, "cost_center")
		try:
			name = _opening_via_reconciliation(company, wh_main, cost_center, summary)
			if name:
				summary["opening_voucher"] = name
				summary["opening_method"] = "Stock Reconciliation"
		except Exception as e:
			frappe.db.rollback()
			errors.append(f"Opening Stock Reconciliation: {e}")
			# fallback: Material Receipt Stock Entry
			try:
				name = _opening_via_material_receipt(company, wh_main, cost_center, summary)
				if name:
					summary["opening_voucher"] = name
					summary["opening_method"] = "Material Receipt"
			except Exception as e2:
				frappe.db.rollback()
				errors.append(f"Opening Material Receipt: {e2}")
	else:
		errors.append("Không có Kho Chính — bỏ qua nạp tồn đầu kỳ.")

	frappe.db.commit()
	return summary
