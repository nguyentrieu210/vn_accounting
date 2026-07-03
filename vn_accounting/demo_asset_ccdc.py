# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Dữ liệu demo cho 2 phân hệ CCDC (Vietnam Tool and Supplies — TK 242) và
TSCĐ (ERPNext Asset) — tạo dữ liệu THẬT để 2 màn có số liệu + tạo được chứng từ.

Chạy trên server (độc lập với demo.make_demo_data — bước verify gọi riêng):

	bench --site <site> execute vn_accounting.demo_asset_ccdc.make_demo_ccdc \\
		--kwargs "{'company': 'Tên Company'}"
	bench --site <site> execute vn_accounting.demo_asset_ccdc.make_demo_asset \\
		--kwargs "{'company': 'Tên Company'}"

Idempotent:
- CCDC: marker Vietnam Tool and Supplies có tool_name "Máy in demo CCDC".
- TSCĐ: marker Asset có asset_name "Xe tải demo TSCĐ".
Nếu marker đã tồn tại thì bỏ qua phần tạo tương ứng (chạy lại vẫn an toàn).

Tra tài khoản theo account_number ('242','642','211'...) qua _get_leaf_account
để né tài khoản nhóm (is_group=1). Mỗi thao tác bọc try/except riêng, gom lỗi
vào summary["errors"]; set frappe.flags.ignore_vn_books_closing (+ doc.flags từng
chứng từ) để nạp được cả khi Company đang khóa sổ.
"""

import frappe
from frappe import _
from frappe.utils import flt

CCDC_MARKER = "Máy in demo CCDC"
ASSET_MARKER = "Xe tải demo TSCĐ"

ASSET_CATEGORY_NAME = "Thiet bi VN"
ASSET_ITEM_CODE = "TSCD-DEMO-VN"
ASSET_LOCATION_NAME = "Kho TSCD demo VN"
ASSET_UOM = "Nos"
AVAILABLE_FOR_USE_DATE = "2026-01-01"
CCDC_POSTING_DATE = "2026-01-01"

# (tool_name, quantity, rate VND, allocation_periods, expense account_number)
# total_value = quantity * rate nằm trong 5-30tr.
CCDC_ITEMS = [
	(CCDC_MARKER, 1, 8_000_000, 12, "642"),
	("Máy chiếu phòng họp demo CCDC", 1, 15_000_000, 24, "642"),
	("Bộ bàn ghế văn phòng demo CCDC", 5, 3_000_000, 24, "627"),
	("Điều hòa xưởng demo CCDC", 1, 22_000_000, 24, "627"),
	("Kệ trưng bày demo CCDC", 3, 4_000_000, 12, "641"),
]

# (asset_name, gross_purchase_amount VND) — 50-500tr
ASSET_ITEMS = [
	(ASSET_MARKER, 350_000_000),
	("Máy CNC demo TSCĐ", 500_000_000),
	("Máy phát điện demo TSCĐ", 120_000_000),
	("Máy tính chủ demo TSCĐ", 55_000_000),
]


def _mark_ignore_closing(doc):
	"""Set cờ bỏ qua guard khóa sổ trên chính doc (hook đọc doc.flags)."""
	doc.flags.ignore_vn_books_closing = True
	return doc


def _get_leaf_account(company, *account_numbers):
	"""Tài khoản chi tiết (is_group=0) của company theo account_number, né nhóm.

	Thử lần lượt từng account_number truyền vào (ví dụ '2411','211' cho TSCĐ):
	1) khớp chính xác account_number;
	2) nếu chưa có, khớp account_number bắt đầu bằng tiền tố (LIKE '211%').
	Trả tên tài khoản đầu tiên tìm được (order theo account_number) hoặc None.
	"""
	for number in account_numbers:
		if not number:
			continue
		exact = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": number,
			},
			pluck="name",
			order_by="account_number, name",
			limit=1,
		)
		if exact:
			return exact[0]
		prefix = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": ("like", f"{number}%"),
			},
			pluck="name",
			order_by="account_number, name",
			limit=1,
		)
		if prefix:
			return prefix[0]
	return None


def _default_cost_center(company):
	"""Cost center mặc định của company (né nhóm)."""
	cc = frappe.get_cached_value("Company", company, "cost_center")
	if cc:
		return cc
	rows = frappe.get_all(
		"Cost Center",
		filters={"company": company, "is_group": 0, "disabled": 0},
		pluck="name",
		order_by="name",
		limit=1,
	)
	return rows[0] if rows else None


# ---------------------------------------------------------------------------
# CCDC — Vietnam Tool and Supplies (TK 242)
# ---------------------------------------------------------------------------
def make_demo_ccdc(company):
	"""Cấp 4-5 CCDC (Vietnam Tool and Supplies, submit) cho một Company.

	Idempotent theo marker tool_name "Máy in demo CCDC". Mỗi CCDC dùng TK 242
	(source_account/chờ phân bổ), TK chi phí 627/641/642 (expense_account) và
	cost center của company. allocation_periods 12-24, total_value 5-30tr.

	Args:
		company: tên Company nhận dữ liệu (bắt buộc, phải tồn tại).

	Returns:
		dict tổng kết {company, ccdc, skipped, source_account, cost_center, errors}.
	"""
	frappe.only_for("System Manager")
	if not company or not frappe.db.exists("Company", company):
		frappe.throw(_("Company không tồn tại: {0}").format(company))

	frappe.flags.ignore_vn_books_closing = True

	summary = {
		"company": company,
		"ccdc": 0,
		"skipped": False,
		"source_account": None,
		"cost_center": None,
		"names": [],
		"errors": [],
	}
	errors = summary["errors"]

	# Marker: nếu CCDC mẫu đã tồn tại cho company thì bỏ qua phần tạo.
	if frappe.db.exists(
		"Vietnam Tool and Supplies", {"tool_name": CCDC_MARKER, "company": company}
	):
		summary["skipped"] = True
		return summary

	source_account = _get_leaf_account(company, "242")
	cost_center = _default_cost_center(company)
	summary["source_account"] = source_account
	summary["cost_center"] = cost_center

	if not source_account:
		errors.append(
			"Không tìm thấy tài khoản 242 (chờ phân bổ) chi tiết của company — bỏ qua CCDC."
		)
		return summary

	for tool_name, qty, rate, periods, expense_number in CCDC_ITEMS:
		try:
			# Idempotent từng cái: né tạo trùng khi chạy lại từng phần.
			if frappe.db.exists(
				"Vietnam Tool and Supplies",
				{"tool_name": tool_name, "company": company},
			):
				continue
			expense_account = _get_leaf_account(company, expense_number, "642", "627", "641")
			if not expense_account:
				errors.append(
					f"CCDC {tool_name}: không tìm thấy TK chi phí {expense_number} — bỏ qua."
				)
				continue
			doc = frappe.get_doc(
				{
					"doctype": "Vietnam Tool and Supplies",
					"tool_name": tool_name,
					"company": company,
					"posting_date": CCDC_POSTING_DATE,
					"quantity": qty,
					"rate": rate,
					"allocation_periods": periods,
					"source_account": source_account,
					"expense_account": expense_account,
					"cost_center": cost_center,
				}
			)
			_mark_ignore_closing(doc)
			doc.insert(ignore_permissions=True)
			doc.submit()
			summary["ccdc"] += 1
			summary["names"].append(doc.name)
		except Exception as e:
			frappe.db.rollback()
			errors.append(f"CCDC {tool_name}: {e}")

	frappe.db.commit()
	return summary


# ---------------------------------------------------------------------------
# TSCĐ — ERPNext Asset
# ---------------------------------------------------------------------------
def _ensure_asset_category(company, summary):
	"""Bảo đảm Asset Category "Thiet bi VN" tồn tại + gắn TK 211/214/6274 leaf.

	Asset Category dùng chung tên nhưng bảng accounts gắn theo company. Nếu category
	đã có mà chưa có dòng account cho company này thì thêm dòng. Trả tên category
	hoặc None (kèm errors).
	"""
	errors = summary["errors"]

	fixed_asset_account = _get_leaf_account(company, "211")
	accumulated_depreciation_account = _get_leaf_account(company, "214")
	depreciation_expense_account = _get_leaf_account(company, "6274", "627")

	missing = []
	if not fixed_asset_account:
		missing.append("211 (nguyên giá TSCĐ)")
	if not accumulated_depreciation_account:
		missing.append("214 (hao mòn lũy kế)")
	if not depreciation_expense_account:
		missing.append("6274/627 (chi phí khấu hao)")
	if missing:
		errors.append(
			"Thiếu tài khoản leaf cho Asset Category: " + ", ".join(missing) + " — bỏ qua TSCĐ."
		)
		return None

	try:
		if frappe.db.exists("Asset Category", ASSET_CATEGORY_NAME):
			cat = frappe.get_doc("Asset Category", ASSET_CATEGORY_NAME)
		else:
			cat = frappe.get_doc(
				{
					"doctype": "Asset Category",
					"asset_category_name": ASSET_CATEGORY_NAME,
					"enable_cwip_accounting": 0,
				}
			)

		has_company_row = any(
			row.company_name == company for row in (cat.get("accounts") or [])
		)
		if not has_company_row:
			cat.append(
				"accounts",
				{
					"company_name": company,
					"fixed_asset_account": fixed_asset_account,
					"accumulated_depreciation_account": accumulated_depreciation_account,
					"depreciation_expense_account": depreciation_expense_account,
				},
			)

		if cat.get("__islocal") or not cat.name:
			cat.insert(ignore_permissions=True)
		else:
			cat.save(ignore_permissions=True)
		frappe.db.commit()
		return cat.name
	except Exception as e:
		frappe.db.rollback()
		errors.append(f"Asset Category {ASSET_CATEGORY_NAME}: {e}")
		return None


def _ensure_asset_item(category, summary):
	"""Bảo đảm Item cố định (is_fixed_asset=1) gắn Asset Category để tạo Asset.

	ERPNext bản này bắt buộc Asset.item_code trỏ tới một Item is_fixed_asset=1 có
	asset_category khớp. Tạo Item "TSCD-DEMO-VN" (item_group + stock_uom hợp lệ) nếu
	thiếu; nếu Item đã có nhưng chưa gắn category thì cập nhật. Trả item_code hoặc None.
	"""
	errors = summary["errors"]
	try:
		if frappe.db.exists("Item", ASSET_ITEM_CODE):
			item = frappe.get_doc("Item", ASSET_ITEM_CODE)
			changed = False
			if not item.is_fixed_asset:
				item.is_fixed_asset = 1
				changed = True
			if item.asset_category != category:
				item.asset_category = category
				changed = True
			if changed:
				item.save(ignore_permissions=True)
				frappe.db.commit()
			return item.name

		item_group = frappe.get_all(
			"Item Group", filters={"is_group": 0}, pluck="name", order_by="name", limit=1
		)
		if not item_group:
			errors.append("Không tìm thấy Item Group leaf để tạo Item TSCĐ — bỏ qua TSCĐ.")
			return None
		uom = ASSET_UOM if frappe.db.exists("UOM", ASSET_UOM) else (
			frappe.get_all("UOM", pluck="name", order_by="name", limit=1) or [None]
		)[0]
		if not uom:
			errors.append("Không tìm thấy UOM để tạo Item TSCĐ — bỏ qua TSCĐ.")
			return None
		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": ASSET_ITEM_CODE,
				"item_name": "Tài sản cố định demo VN",
				"item_group": item_group[0],
				"stock_uom": uom,
				"is_fixed_asset": 1,
				"is_stock_item": 0,
				"asset_category": category,
			}
		)
		item.insert(ignore_permissions=True)
		frappe.db.commit()
		return item.name
	except Exception as e:
		frappe.db.rollback()
		errors.append(f"Item TSCĐ {ASSET_ITEM_CODE}: {e}")
		return None


def _ensure_location(summary):
	"""Bảo đảm Location "Kho TSCD demo VN" tồn tại (Asset.location bắt buộc).

	Trả tên location hoặc None (kèm errors).
	"""
	errors = summary["errors"]
	try:
		existing = frappe.db.exists("Location", {"location_name": ASSET_LOCATION_NAME})
		if existing:
			return existing
		loc = frappe.get_doc(
			{"doctype": "Location", "location_name": ASSET_LOCATION_NAME}
		)
		loc.insert(ignore_permissions=True)
		frappe.db.commit()
		return loc.name
	except Exception as e:
		frappe.db.rollback()
		errors.append(f"Location {ASSET_LOCATION_NAME}: {e}")
		return None


def make_demo_asset(company):
	"""Cấp 3-4 TSCĐ (ERPNext Asset, is_existing_asset) cho một Company.

	Idempotent theo marker asset_name "Xe tải demo TSCĐ". Tạo Asset Category
	"Thiet bi VN" (nếu thiếu) gắn TK 211/214/6274 leaf của company. Mỗi Asset đặt
	is_existing_asset=1 (tránh cần Purchase Invoice), available_for_use_date
	2026-01-01, gross_purchase_amount/purchase_amount 50-500tr, calculate_depreciation=0
	cho đơn giản. Submit nếu được.

	Args:
		company: tên Company nhận dữ liệu (bắt buộc, phải tồn tại).

	Returns:
		dict tổng kết {company, assets, skipped, asset_category, cost_center, errors}.
	"""
	frappe.only_for("System Manager")
	if not company or not frappe.db.exists("Company", company):
		frappe.throw(_("Company không tồn tại: {0}").format(company))

	frappe.flags.ignore_vn_books_closing = True

	summary = {
		"company": company,
		"assets": 0,
		"skipped": False,
		"asset_category": None,
		"item_code": None,
		"location": None,
		"cost_center": None,
		"names": [],
		"errors": [],
	}
	errors = summary["errors"]

	# Marker: nếu Asset mẫu đã tồn tại cho company thì bỏ qua phần tạo.
	if frappe.db.exists("Asset", {"asset_name": ASSET_MARKER, "company": company}):
		summary["skipped"] = True
		return summary

	category = _ensure_asset_category(company, summary)
	summary["asset_category"] = category
	if not category:
		return summary

	item_code = _ensure_asset_item(category, summary)
	summary["item_code"] = item_code
	if not item_code:
		return summary

	location = _ensure_location(summary)
	summary["location"] = location
	if not location:
		return summary

	cost_center = _default_cost_center(company)
	summary["cost_center"] = cost_center

	for asset_name, amount in ASSET_ITEMS:
		try:
			if frappe.db.exists(
				"Asset", {"asset_name": asset_name, "company": company}
			):
				continue
			doc_dict = {
				"doctype": "Asset",
				"asset_name": asset_name,
				"asset_category": category,
				"item_code": item_code,
				"location": location,
				"company": company,
				"is_existing_asset": 1,
				"available_for_use_date": AVAILABLE_FOR_USE_DATE,
				"purchase_date": AVAILABLE_FOR_USE_DATE,
				"gross_purchase_amount": amount,
				"net_purchase_amount": amount,
				"purchase_amount": amount,
				"asset_quantity": 1,
				"calculate_depreciation": 0,
			}
			if cost_center:
				doc_dict["cost_center"] = cost_center
			doc = frappe.get_doc(doc_dict)
			_mark_ignore_closing(doc)
			doc.insert(ignore_permissions=True)
			# Submit nếu được (Asset draft cũng đủ để list; submit cho gần thực tế).
			try:
				_mark_ignore_closing(doc)
				doc.submit()
			except Exception as e_submit:
				errors.append(f"Asset {asset_name} submit: {e_submit}")
			summary["assets"] += 1
			summary["names"].append(doc.name)
		except Exception as e:
			frappe.db.rollback()
			errors.append(f"Asset {asset_name}: {e}")

	frappe.db.commit()
	return summary


@frappe.whitelist()
def make_demo_asset_ccdc(company):
	"""Cấp cả CCDC + TSCĐ cho một Company (gọi 1 lần cho tiện verify).

	Returns dict {ccdc: <summary make_demo_ccdc>, asset: <summary make_demo_asset>}.
	"""
	frappe.only_for("System Manager")
	if not company or not frappe.db.exists("Company", company):
		frappe.throw(_("Company không tồn tại: {0}").format(company))
	return {
		"ccdc": make_demo_ccdc(company),
		"asset": make_demo_asset(company),
	}
