# -*- coding: utf-8 -*-
"""Lõi thuần Python cho Wizard nhập Excel: đặc tả cột theo DocType và
thuật toán gợi ý mapping cột Excel → fieldname (match theo label không dấu).

Module này KHÔNG import frappe — chạy được unit test thuần:

	cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_import_excel_matching -v

Được dùng bởi vn_accounting/api/import_excel.py (API whitelist thật).
"""

import re
import unicodedata

# ---------------------------------------------------------------------------
# Đặc tả cột nhập liệu theo DocType
#
# Mỗi field: fieldname (đúng fieldname ERPNext), label (nhãn tiếng Việt hiện
# trên file mẫu), fieldtype (Data/Select/Link/Currency/Int/Check/Date/Text),
# reqd (bắt buộc), options (Select: list giá trị; Link: tên DocType danh mục),
# default (giá trị mặc định khi bỏ trống lúc insert),
# aliases (các cách gọi phổ biến — đã bỏ dấu — để match cột do người dùng tự đặt).
#
# key_field: cột khóa dùng kiểm tra trùng (db exists) và tra bản ghi khi update.
# ---------------------------------------------------------------------------
FIELD_SPECS = {
	"Customer": {
		"key_field": "customer_name",
		"basic": [
			{"fieldname": "customer_name", "label": "Tên khách hàng", "fieldtype": "Data", "reqd": 1,
				"aliases": ["khach hang", "ten kh", "ten cong ty"]},
			{"fieldname": "customer_type", "label": "Loại khách hàng", "fieldtype": "Select",
				"options": ["Company", "Individual"], "default": "Company",
				"aliases": ["loai kh", "to chuc ca nhan"]},
			{"fieldname": "customer_group", "label": "Nhóm khách hàng", "fieldtype": "Link",
				"options": "Customer Group", "aliases": ["nhom kh"]},
			{"fieldname": "territory", "label": "Khu vực", "fieldtype": "Link",
				"options": "Territory", "aliases": ["vung", "dia ban"]},
			{"fieldname": "tax_id", "label": "Mã số thuế", "fieldtype": "Data",
				"aliases": ["mst", "ma so thue"]},
			{"fieldname": "mobile_no", "label": "Số điện thoại", "fieldtype": "Data",
				"aliases": ["dien thoai", "sdt", "phone", "di dong"]},
			{"fieldname": "email_id", "label": "Email", "fieldtype": "Data",
				"aliases": ["thu dien tu", "dia chi email"]},
		],
		"full_extra": [
			{"fieldname": "website", "label": "Website", "fieldtype": "Data",
				"aliases": ["trang web"]},
			{"fieldname": "default_currency", "label": "Tiền tệ mặc định", "fieldtype": "Link",
				"options": "Currency", "aliases": ["tien te", "loai tien"]},
			{"fieldname": "default_price_list", "label": "Bảng giá mặc định", "fieldtype": "Link",
				"options": "Price List", "aliases": ["bang gia"]},
			{"fieldname": "payment_terms", "label": "Điều khoản thanh toán", "fieldtype": "Link",
				"options": "Payment Terms Template", "aliases": ["han thanh toan"]},
			{"fieldname": "customer_details", "label": "Ghi chú", "fieldtype": "Text",
				"aliases": ["dien giai", "mo ta"]},
		],
	},
	"Supplier": {
		"key_field": "supplier_name",
		"basic": [
			{"fieldname": "supplier_name", "label": "Tên nhà cung cấp", "fieldtype": "Data", "reqd": 1,
				"aliases": ["nha cung cap", "ten ncc", "ncc"]},
			{"fieldname": "supplier_type", "label": "Loại nhà cung cấp", "fieldtype": "Select",
				"options": ["Company", "Individual"], "default": "Company",
				"aliases": ["loai ncc", "to chuc ca nhan"]},
			{"fieldname": "supplier_group", "label": "Nhóm nhà cung cấp", "fieldtype": "Link",
				"options": "Supplier Group", "aliases": ["nhom ncc"]},
			{"fieldname": "country", "label": "Quốc gia", "fieldtype": "Link",
				"options": "Country", "aliases": ["nuoc"]},
			{"fieldname": "tax_id", "label": "Mã số thuế", "fieldtype": "Data",
				"aliases": ["mst", "ma so thue"]},
			{"fieldname": "mobile_no", "label": "Số điện thoại", "fieldtype": "Data",
				"aliases": ["dien thoai", "sdt", "phone", "di dong"]},
			{"fieldname": "email_id", "label": "Email", "fieldtype": "Data",
				"aliases": ["thu dien tu", "dia chi email"]},
		],
		"full_extra": [
			{"fieldname": "website", "label": "Website", "fieldtype": "Data",
				"aliases": ["trang web"]},
			{"fieldname": "default_currency", "label": "Tiền tệ mặc định", "fieldtype": "Link",
				"options": "Currency", "aliases": ["tien te", "loai tien"]},
			{"fieldname": "payment_terms", "label": "Điều khoản thanh toán", "fieldtype": "Link",
				"options": "Payment Terms Template", "aliases": ["han thanh toan"]},
			{"fieldname": "supplier_details", "label": "Ghi chú", "fieldtype": "Text",
				"aliases": ["dien giai", "mo ta"]},
		],
	},
	"Item": {
		"key_field": "item_code",
		"basic": [
			{"fieldname": "item_code", "label": "Mã hàng", "fieldtype": "Data", "reqd": 1,
				"aliases": ["ma vat tu", "ma san pham", "ma sp", "ma hang hoa"]},
			{"fieldname": "item_name", "label": "Tên hàng", "fieldtype": "Data",
				"aliases": ["ten vat tu", "ten san pham", "ten sp", "ten hang hoa"]},
			{"fieldname": "item_group", "label": "Nhóm hàng", "fieldtype": "Link", "reqd": 1,
				"options": "Item Group", "aliases": ["nhom vat tu", "nhom san pham"]},
			{"fieldname": "stock_uom", "label": "Đơn vị tính", "fieldtype": "Link",
				"options": "UOM", "aliases": ["dvt", "don vi"]},
			{"fieldname": "standard_rate", "label": "Giá bán", "fieldtype": "Currency",
				"aliases": ["don gia ban", "gia ban chuan"]},
			{"fieldname": "valuation_rate", "label": "Giá vốn", "fieldtype": "Currency",
				"aliases": ["gia nhap", "don gia von"]},
			{"fieldname": "is_stock_item", "label": "Theo dõi tồn kho", "fieldtype": "Check",
				"default": 1, "aliases": ["ton kho", "quan ly kho"]},
		],
		"full_extra": [
			{"fieldname": "description", "label": "Mô tả", "fieldtype": "Text",
				"aliases": ["dien giai", "ghi chu"]},
			{"fieldname": "brand", "label": "Thương hiệu", "fieldtype": "Link",
				"options": "Brand", "aliases": ["nhan hieu", "hang san xuat"]},
			{"fieldname": "is_sales_item", "label": "Là hàng bán", "fieldtype": "Check",
				"default": 1, "aliases": ["hang ban", "ban ra"]},
			{"fieldname": "is_purchase_item", "label": "Là hàng mua", "fieldtype": "Check",
				"default": 1, "aliases": ["hang mua", "mua vao"]},
		],
	},
}

#: Các variant file mẫu hợp lệ
VARIANTS = ("basic", "full")


def get_fields(doctype, variant="full"):
	"""Trả về danh sách field spec của DocType theo variant.

	- ``basic``: bộ cột tối thiểu.
	- ``full``: basic + cột mở rộng (dùng cho mapping/validate để chấp nhận
	  mọi cột hợp lệ, kể cả khi người dùng tải file mẫu basic).

	Raises ``KeyError`` nếu doctype không được hỗ trợ.
	"""
	spec = FIELD_SPECS[doctype]
	fields = list(spec["basic"])
	if variant == "full":
		fields += spec["full_extra"]
	return fields


def strip_accents(text):
	"""Bỏ dấu tiếng Việt: 'Mã số thuế' → 'Ma so thue' (xử lý riêng đ/Đ)."""
	text = str(text).replace("đ", "d").replace("Đ", "D")
	nfd = unicodedata.normalize("NFD", text)
	return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def normalize_label(text):
	"""Chuẩn hóa nhãn để so khớp: bỏ dấu, lower, thay ký tự đặc biệt bằng
	khoảng trắng, gộp khoảng trắng.

	'Tên khách hàng (*)' → 'ten khach hang'; 'customer_name' → 'customer name'.
	"""
	if text is None:
		return ""
	s = strip_accents(text).lower()
	s = re.sub(r"[^a-z0-9]+", " ", s)
	return s.strip()


def suggest_mapping(columns, fields):
	"""Gợi ý mapping {tên cột Excel → fieldname} theo label không dấu.

	Thứ tự ưu tiên (mỗi fieldname chỉ gán cho 1 cột):
	1. Trùng khớp chính xác label đã chuẩn hóa (bỏ dấu).
	2. Trùng khớp chính xác fieldname đã chuẩn hóa.
	3. Trùng khớp chính xác alias (cách gọi phổ biến).
	4. Chứa nhau (label nằm trong tên cột hoặc ngược lại, tối thiểu 3 ký tự).

	:param columns: list tên cột trong file Excel.
	:param fields: list field spec (dict có fieldname/label, tùy chọn aliases).
	:return: dict {cột: fieldname} — cột không khớp thì không có trong dict.
	"""
	norm_fields = []
	for f in fields:
		norm_fields.append({
			"fieldname": f["fieldname"],
			"label": normalize_label(f.get("label", "")),
			"fname": normalize_label(f["fieldname"]),
			"aliases": [normalize_label(a) for a in f.get("aliases", [])],
		})

	mapping = {}
	used = set()

	def try_pass(match_fn):
		for col in columns:
			if col in mapping:
				continue
			nc = normalize_label(col)
			if not nc:
				continue
			for nf in norm_fields:
				if nf["fieldname"] in used:
					continue
				if match_fn(nc, nf):
					mapping[col] = nf["fieldname"]
					used.add(nf["fieldname"])
					break

	# 1. label chính xác
	try_pass(lambda nc, nf: nc == nf["label"])
	# 2. fieldname chính xác
	try_pass(lambda nc, nf: nc == nf["fname"])
	# 3. alias chính xác
	try_pass(lambda nc, nf: nc in nf["aliases"])
	# 4. chứa nhau (tránh khớp bừa với chuỗi quá ngắn)
	try_pass(
		lambda nc, nf: len(nc) >= 3
		and len(nf["label"]) >= 3
		and (nf["label"] in nc or nc in nf["label"])
	)
	return mapping
