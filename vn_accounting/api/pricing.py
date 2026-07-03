# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Chính sách giá + tính giá bán cho SPA /kt — nhân bản nghiệp vụ MISA.

Dùng ĐÚNG bộ doctype giá chuẩn ERPNext v16, KHÔNG chế DocType mới:

1. ``Price List`` (Bảng giá)          — khung bảng giá bán/mua.
2. ``Item Price`` (Giá theo mặt hàng) — đơn giá của 1 Item trong 1 bảng giá.
3. ``Pricing Rule`` (Quy tắc giá)     — quy tắc giá/chiết khấu theo khách hàng /
   nhóm khách / số lượng tối thiểu (apply_on Item Code hoặc Item Group).

Endpoint tra giá gợi ý cho form bán (``get_item_selling_rate``) tra Item Price
theo Selling Price List của khách hàng/công ty rồi áp Pricing Rule qua hàm chuẩn
``erpnext.accounts.doctype.pricing_rule.pricing_rule.apply_pricing_rule`` — trả
đơn giá + chiết khấu gợi ý để FE tự điền.

Guard: ĐỌC → require_accounting_read(company); GHI (tạo bảng giá / đặt giá / tạo
quy tắc) → require_accounting_read + has_permission create/write chuẩn ERPNext
(cùng pattern api/masters.py, api/asset_ccdc.py).
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from vn_accounting.api.guards import require_accounting_read


# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------


def _check_create(doctype):
	"""Quyền TẠO mới 1 doctype (tôn trọng role permission chuẩn ERPNext)."""
	if not frappe.has_permission(doctype, "create"):
		frappe.throw(
			_("Bạn không có quyền tạo {0}.").format(_(doctype)),
			frappe.PermissionError,
		)


def _resolve_selling_price_list(company, customer=None):
	"""Bảng giá bán áp dụng: ưu tiên bảng giá của khách hàng, sau đó default
	của công ty (selling_price_list), cuối cùng bảng giá bán bật đầu tiên.

	Trả về tên Price List hoặc None nếu site chưa có bảng giá bán nào.
	"""
	# 1) Bảng giá riêng của khách hàng
	if customer:
		pl = frappe.db.get_value("Customer", customer, "default_price_list")
		if pl and frappe.db.get_value("Price List", pl, "selling"):
			return pl
	# 2) Bảng giá bán mặc định của công ty
	if company:
		pl = frappe.db.get_value("Company", company, "default_selling_price_list") or frappe.db.get_value(
			"Company", company, "selling_price_list"
		)
		if pl and frappe.db.get_value("Price List", pl, "selling"):
			return pl
	# 3) Bảng giá bán (selling) đang bật, tạo sớm nhất
	rows = frappe.get_all(
		"Price List",
		filters={"selling": 1, "enabled": 1},
		pluck="name",
		order_by="creation",
		limit=1,
	)
	return rows[0] if rows else None


# ---------------------------------------------------------------------------
# Bảng giá (Price List)
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_price_lists(selling=None):
	"""Danh sách Price List (bảng giá) — lọc theo selling/buying nếu truyền.

	Trả về [{name, price_list_name, currency, selling, buying, enabled}].
	"""
	require_accounting_read()
	filters = {}
	if selling is not None and str(selling) != "":
		filters["selling"] = cint(selling)
	return frappe.get_all(
		"Price List",
		filters=filters,
		fields=[
			"name",
			"price_list_name",
			"currency",
			"selling",
			"buying",
			"enabled",
		],
		order_by="selling desc, creation",
	)


@frappe.whitelist()
def create_price_list(name, selling=1, buying=0, currency="VND"):
	"""Tạo Price List mới (bảng giá). Mặc định là bảng giá BÁN (selling=1).

	Trả về {name, price_list_name, selling, buying, enabled}.
	"""
	require_accounting_read()
	_check_create("Price List")
	title = (name or "").strip()
	if not title:
		frappe.throw(_("Tên bảng giá không được để trống."))
	if frappe.db.exists("Price List", title):
		frappe.throw(_("Bảng giá {0} đã tồn tại.").format(frappe.bold(title)))
	doc = frappe.get_doc(
		{
			"doctype": "Price List",
			"price_list_name": title,
			"enabled": 1,
			"selling": cint(selling),
			"buying": cint(buying),
			"currency": currency or "VND",
		}
	)
	doc.insert(ignore_permissions=True)  # đã check quyền create ở trên
	return {
		"name": doc.name,
		"price_list_name": doc.price_list_name,
		"selling": cint(doc.selling),
		"buying": cint(doc.buying),
		"enabled": cint(doc.enabled),
	}


# ---------------------------------------------------------------------------
# Giá theo mặt hàng (Item Price)
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_item_prices(price_list):
	"""Danh sách Item Price trong 1 bảng giá.

	Trả về [{name, item_code, item_name, price_list_rate, currency, uom,
	valid_from}].
	"""
	require_accounting_read()
	if not price_list:
		frappe.throw(_("Thiếu tham số price_list."))
	return frappe.get_all(
		"Item Price",
		filters={"price_list": price_list},
		fields=[
			"name",
			"item_code",
			"item_name",
			"price_list_rate",
			"currency",
			"uom",
			"valid_from",
		],
		order_by="item_code",
	)


@frappe.whitelist()
def set_item_price(item_code, price_list, rate):
	"""Đặt/cập nhật giá của 1 mặt hàng trong 1 bảng giá.

	- Có sẵn Item Price (item_code + price_list) → cập nhật price_list_rate;
	  chưa có → tạo mới. Kế thừa selling/buying + currency từ Price List.
	Trả về {name, item_code, price_list, price_list_rate}.
	"""
	require_accounting_read()
	item_code = (item_code or "").strip()
	if not item_code or not price_list:
		frappe.throw(_("Thiếu mã hàng hoặc bảng giá."))
	if not frappe.db.exists("Item", item_code):
		frappe.throw(_("Không tìm thấy mặt hàng {0}.").format(frappe.bold(item_code)))
	pl = frappe.db.get_value(
		"Price List", price_list, ["name", "selling", "buying", "currency"], as_dict=True
	)
	if not pl:
		frappe.throw(_("Không tìm thấy bảng giá {0}.").format(frappe.bold(price_list)))
	rate_val = flt(rate)
	if rate_val < 0:
		frappe.throw(_("Đơn giá phải ≥ 0."))

	existing = frappe.db.get_value(
		"Item Price", {"item_code": item_code, "price_list": price_list}, "name"
	)
	if existing:
		_check_create("Item Price")  # cùng quyền write/create Item Price
		doc = frappe.get_doc("Item Price", existing)
		doc.price_list_rate = rate_val
		doc.save(ignore_permissions=True)
	else:
		_check_create("Item Price")
		doc = frappe.get_doc(
			{
				"doctype": "Item Price",
				"item_code": item_code,
				"price_list": price_list,
				"price_list_rate": rate_val,
				"selling": cint(pl.selling),
				"buying": cint(pl.buying),
				"currency": pl.currency or "VND",
			}
		)
		doc.insert(ignore_permissions=True)
	return {
		"name": doc.name,
		"item_code": doc.item_code,
		"price_list": doc.price_list,
		"price_list_rate": flt(doc.price_list_rate),
	}


# ---------------------------------------------------------------------------
# Quy tắc giá / chiết khấu (Pricing Rule)
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_pricing_rules(company=None):
	"""Danh sách Pricing Rule (bán) — lọc theo company nếu truyền.

	Trả về [{name, title, apply_on, price_or_product_discount, rate_or_discount,
	rate, discount_percentage, min_qty, customer, customer_group, disable}].
	"""
	require_accounting_read(company) if company else require_accounting_read()
	filters = {"selling": 1}
	if company:
		filters["company"] = company
	rows = frappe.get_all(
		"Pricing Rule",
		filters=filters,
		fields=[
			"name",
			"title",
			"apply_on",
			"price_or_product_discount",
			"rate_or_discount",
			"rate",
			"discount_percentage",
			"min_qty",
			"customer",
			"customer_group",
			"disable",
		],
		order_by="creation desc",
	)
	# Suy MODE hiển thị của FE từ rate_or_discount: 'Rate' → 'Price' (đặt giá cố định),
	# còn lại ('Discount Percentage') → 'Discount' (chiết khấu %). DocType field luôn 'Price'.
	for r in rows:
		r["price_or_product_discount"] = "Price" if r.get("rate_or_discount") == "Rate" else "Discount"
	return rows


def _apply_on_field(apply_on):
	"""apply_on → tên child table + fieldname trên dòng con của Pricing Rule."""
	return {
		"Item Code": ("items", "item_code"),
		"Item Group": ("item_groups", "item_group"),
		"Brand": ("brands", "brand"),
	}.get(apply_on)


@frappe.whitelist()
def create_pricing_rule(payload):
	"""Tạo Pricing Rule bán từ payload (dict hoặc JSON string như FE gửi).

	Trường payload:
	  - title (bắt buộc), company (bắt buộc)
	  - apply_on: 'Item Code' | 'Item Group' (mặc định 'Item Code')
	  - items: [mã hàng] khi apply_on='Item Code'; item_groups: [nhóm hàng]
	  - price_or_product_discount: 'Price' | 'Discount' (mặc định 'Discount')
	  - rate_or_discount: 'Rate' | 'Discount Percentage' (suy từ price_or_...)
	  - rate (khi đặt giá cố định) / discount_percentage (khi chiết khấu %)
	  - customer / customer_group (điều kiện áp dụng) / min_qty (số lượng tối thiểu)
	Trả về {name, title, apply_on, ...} của Pricing Rule vừa tạo.
	"""
	if isinstance(payload, str):
		payload = json.loads(payload)
	company = payload.get("company")
	require_accounting_read(company)
	_check_create("Pricing Rule")

	title = (payload.get("title") or "").strip()
	if not title:
		frappe.throw(_("Tên quy tắc giá không được để trống."))
	if not company:
		frappe.throw(_("Thiếu công ty cho quy tắc giá."))

	apply_on = payload.get("apply_on") or "Item Code"
	table_field = _apply_on_field(apply_on)
	if not table_field:
		frappe.throw(_("apply_on phải là Item Code hoặc Item Group."))
	child_table, child_field = table_field

	# CHẾ ĐỘ giá của FE (mode): 'Price' = đặt giá cố định; 'Discount' = chiết khấu %.
	# LƯU Ý ERPNext: field DocType `price_or_product_discount` CHỈ nhận 'Price' | 'Product'
	# ('Product' = tặng hàng). Phân biệt giá cố định vs chiết khấu là ở `rate_or_discount`
	# ('Rate' vs 'Discount Percentage'), KHÔNG ở price_or_product_discount → luôn ghi 'Price'.
	mode = payload.get("price_or_product_discount") or "Discount"
	if mode not in ("Price", "Discount"):
		frappe.throw(_("price_or_product_discount phải là Price hoặc Discount."))
	rate_or_discount = "Rate" if mode == "Price" else "Discount Percentage"

	doc = frappe.get_doc(
		{
			"doctype": "Pricing Rule",
			"title": title,
			"company": company,
			"selling": 1,
			"apply_on": apply_on,
			"price_or_product_discount": "Price",  # chiết khấu tiền/%%, KHÔNG phải tặng hàng ('Product')
			"rate_or_discount": rate_or_discount,
		}
	)

	# Dòng con áp dụng (mã hàng / nhóm hàng)
	values = payload.get("items") if apply_on == "Item Code" else payload.get("item_groups")
	values = [v for v in (values or []) if v]
	if not values:
		frappe.throw(
			_("Chọn ít nhất một {0} để áp quy tắc.").format(
				_("mặt hàng") if apply_on == "Item Code" else _("nhóm hàng")
			)
		)
	for v in values:
		doc.append(child_table, {child_field: v})

	# Giá trị áp: đặt giá cố định hoặc chiết khấu %
	if mode == "Price":
		rate = flt(payload.get("rate"))
		if rate < 0:
			frappe.throw(_("Đơn giá cố định phải ≥ 0."))
		doc.rate = rate
	else:
		dp = flt(payload.get("discount_percentage"))
		if dp < 0 or dp > 100:
			frappe.throw(_("Phần trăm chiết khấu phải trong khoảng 0–100%."))
		doc.discount_percentage = dp

	# Điều kiện áp dụng
	if payload.get("customer"):
		doc.applicable_for = "Customer"
		doc.customer = payload.get("customer")
	elif payload.get("customer_group"):
		doc.applicable_for = "Customer Group"
		doc.customer_group = payload.get("customer_group")

	min_qty = payload.get("min_qty")
	if min_qty not in (None, ""):
		mq = flt(min_qty)
		if mq < 0:
			frappe.throw(_("Số lượng tối thiểu phải ≥ 0."))
		doc.min_qty = mq

	doc.insert(ignore_permissions=True)  # đã check quyền create ở trên
	return {
		"name": doc.name,
		"title": doc.title,
		"apply_on": doc.apply_on,
		# Trả về MODE của FE ('Price'|'Discount') suy từ rate_or_discount, KHÔNG phải
		# giá trị thô của DocType (luôn 'Price') — giữ đúng hợp đồng hiển thị của FE.
		"price_or_product_discount": mode,
		"rate_or_discount": doc.rate_or_discount,
		"rate": flt(doc.rate),
		"discount_percentage": flt(doc.discount_percentage),
		"min_qty": flt(doc.min_qty),
		"customer": doc.customer,
		"customer_group": doc.customer_group,
	}


# ---------------------------------------------------------------------------
# Tra giá bán gợi ý cho form bán (Item Price + Pricing Rule)
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_item_selling_rate(company, item_code, customer=None, qty=1):
	"""Đơn giá bán gợi ý cho 1 mặt hàng — tra Item Price theo Selling Price List
	của khách/công ty rồi áp Pricing Rule.

	Trả về {
	  price_list,           # tên bảng giá bán áp dụng ('' nếu không có)
	  price_list_rate,      # đơn giá gốc từ Item Price (0 nếu chưa đặt)
	  rate,                 # đơn giá gợi ý sau khi áp quy tắc (đưa vào ô Đơn giá)
	  discount_percentage,  # % chiết khấu quy tắc áp (0 nếu không)
	  pricing_rule,         # tên Pricing Rule trúng ('' nếu không)
	}
	"""
	require_accounting_read(company)
	item_code = (item_code or "").strip()
	if not item_code:
		frappe.throw(_("Thiếu mã hàng."))
	if not frappe.db.exists("Item", item_code):
		frappe.throw(_("Không tìm thấy mặt hàng {0}.").format(frappe.bold(item_code)))

	qty = flt(qty) or 1
	price_list = _resolve_selling_price_list(company, customer)

	# Đơn giá gốc từ Item Price của bảng giá bán
	base_rate = 0.0
	if price_list:
		plr = frappe.db.get_value(
			"Item Price",
			{"item_code": item_code, "price_list": price_list, "selling": 1},
			"price_list_rate",
		)
		if plr is None:
			plr = frappe.db.get_value(
				"Item Price",
				{"item_code": item_code, "price_list": price_list},
				"price_list_rate",
			)
		base_rate = flt(plr)

	result = {
		"price_list": price_list or "",
		"price_list_rate": base_rate,
		"rate": base_rate,
		"discount_percentage": 0.0,
		"pricing_rule": "",
	}

	# Áp Pricing Rule qua hàm chuẩn ERPNext (tôn trọng điều kiện KH/nhóm/min_qty)
	try:
		from erpnext.accounts.doctype.pricing_rule.pricing_rule import apply_pricing_rule

		args = {
			"items": [
				{
					"item_code": item_code,
					"qty": qty,
					# stock_qty BẮT BUỘC: ERPNext lọc quy tắc theo min_qty/max_qty dựa trên
					# stock_qty (KHÔNG phải qty) — thiếu thì 0 >= min_qty luôn sai → rule bị loại.
					"stock_qty": qty,
					"price_list_rate": base_rate,
					"doctype": "Sales Invoice Item",
					"name": None,
					"conversion_factor": 1,
					"child_docname": "new",
				}
			],
			"customer": customer,
			"company": company,
			"price_list": price_list,
			"currency": frappe.db.get_value("Company", company, "default_currency") or "VND",
			"transaction_date": nowdate(),
			"transaction_type": "selling",
			"conversion_rate": 1,
			"plc_conversion_rate": 1,
			"doctype": "Sales Invoice",
			"ignore_pricing_rule": 0,
		}
		rules = apply_pricing_rule(json.dumps(args))
		row = rules[0] if isinstance(rules, list) and rules else None
		if row:
			# ERPNext trả price_list_rate mới (khi rule đặt Rate) và/hoặc
			# discount_percentage (khi rule chiết khấu %).
			pr = row.get("pricing_rules") or row.get("pricing_rule")
			if pr:
				# pricing_rules là JSON list tên rule; lấy tên đầu tiên hiển thị
				try:
					names = json.loads(pr) if isinstance(pr, str) else pr
					result["pricing_rule"] = names[0] if isinstance(names, list) and names else str(pr)
				except (ValueError, TypeError):
					result["pricing_rule"] = str(pr)
			if row.get("price_list_rate") not in (None, ""):
				result["price_list_rate"] = flt(row.get("price_list_rate"))
			dp = flt(row.get("discount_percentage"))
			if dp:
				result["discount_percentage"] = dp
			# Đơn giá gợi ý: nếu rule đặt Rate → dùng rate mới; nếu chiết khấu %
			# → giá gốc trừ chiết khấu.
			if row.get("rate") not in (None, ""):
				result["rate"] = flt(row.get("rate"))
			elif dp:
				result["rate"] = flt(result["price_list_rate"]) * (100 - dp) / 100.0
			else:
				result["rate"] = flt(result["price_list_rate"])
	except ImportError:
		# Môi trường không có erpnext (unit test thuần) — trả giá gốc bảng giá
		pass

	return result
