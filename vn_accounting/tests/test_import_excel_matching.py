# -*- coding: utf-8 -*-
"""Unit test thuần Python cho thuật toán match cột Excel không dấu
(Wizard nhập liệu Excel — vn_accounting/api/excel_matching.py).

Chạy KHÔNG cần site/bench Frappe (excel_matching.py không import frappe):
	cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_import_excel_matching -v
"""

import os
import sys
import unittest

# Cho phép chạy trực tiếp file test mà không cần cài package
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.api.excel_matching import (  # noqa: E402
	FIELD_SPECS,
	get_fields,
	normalize_label,
	strip_accents,
	suggest_mapping,
)


class TestStripAccents(unittest.TestCase):
	"""Bỏ dấu tiếng Việt."""

	def test_basic(self):
		self.assertEqual(strip_accents("Mã số thuế"), "Ma so thue")

	def test_d_stroke(self):
		self.assertEqual(strip_accents("Đơn vị tính"), "Don vi tinh")
		self.assertEqual(strip_accents("điện thoại"), "dien thoai")

	def test_ascii_unchanged(self):
		self.assertEqual(strip_accents("customer_name"), "customer_name")


class TestNormalizeLabel(unittest.TestCase):
	"""Chuẩn hóa nhãn để so khớp."""

	def test_accents_and_case(self):
		self.assertEqual(normalize_label("Tên Khách Hàng"), "ten khach hang")

	def test_strips_required_marker(self):
		self.assertEqual(normalize_label("Tên khách hàng (*)"), "ten khach hang")

	def test_fieldname_underscore(self):
		self.assertEqual(normalize_label("customer_name"), "customer name")

	def test_none_and_empty(self):
		self.assertEqual(normalize_label(None), "")
		self.assertEqual(normalize_label("   "), "")

	def test_collapses_specials(self):
		self.assertEqual(normalize_label("  Số  ĐT / di động!! "), "so dt di dong")


class TestSuggestMapping(unittest.TestCase):
	"""Gợi ý mapping cột Excel → fieldname."""

	def setUp(self):
		self.customer_fields = get_fields("Customer", "full")
		self.item_fields = get_fields("Item", "full")

	def test_exact_label_match(self):
		mapping = suggest_mapping(
			["Tên khách hàng", "Mã số thuế", "Email"], self.customer_fields
		)
		self.assertEqual(mapping["Tên khách hàng"], "customer_name")
		self.assertEqual(mapping["Mã số thuế"], "tax_id")
		self.assertEqual(mapping["Email"], "email_id")

	def test_label_without_accents(self):
		mapping = suggest_mapping(
			["ten khach hang", "MA SO THUE"], self.customer_fields
		)
		self.assertEqual(mapping["ten khach hang"], "customer_name")
		self.assertEqual(mapping["MA SO THUE"], "tax_id")

	def test_label_with_required_marker(self):
		mapping = suggest_mapping(["Mã hàng (*)", "Nhóm hàng (*)"], self.item_fields)
		self.assertEqual(mapping["Mã hàng (*)"], "item_code")
		self.assertEqual(mapping["Nhóm hàng (*)"], "item_group")

	def test_fieldname_match(self):
		mapping = suggest_mapping(["customer_name", "tax_id"], self.customer_fields)
		self.assertEqual(mapping["customer_name"], "customer_name")
		self.assertEqual(mapping["tax_id"], "tax_id")

	def test_alias_match(self):
		mapping = suggest_mapping(["MST", "SĐT", "ĐVT"], self.customer_fields)
		self.assertEqual(mapping["MST"], "tax_id")
		self.assertEqual(mapping["SĐT"], "mobile_no")
		self.assertNotIn("ĐVT", mapping)  # ĐVT là alias của Item, không phải Customer

		mapping_item = suggest_mapping(["ĐVT"], self.item_fields)
		self.assertEqual(mapping_item["ĐVT"], "stock_uom")

	def test_containment_match(self):
		mapping = suggest_mapping(["Cột Tên khách hàng đầy đủ"], self.customer_fields)
		self.assertEqual(mapping["Cột Tên khách hàng đầy đủ"], "customer_name")

	def test_unmatched_column_absent(self):
		mapping = suggest_mapping(["Cột lạ hoắc XYZ"], self.customer_fields)
		self.assertNotIn("Cột lạ hoắc XYZ", mapping)

	def test_no_double_assign(self):
		# 2 cột cùng khớp customer_name → chỉ cột đầu được gán
		mapping = suggest_mapping(
			["Tên khách hàng", "ten khach hang copy"], self.customer_fields
		)
		values = list(mapping.values())
		self.assertEqual(values.count("customer_name"), 1)
		self.assertEqual(mapping["Tên khách hàng"], "customer_name")

	def test_template_headers_fully_mapped(self):
		"""Header sinh từ chính file mẫu phải map đủ 100% cột."""
		for doctype in FIELD_SPECS:
			fields = get_fields(doctype, "full")
			headers = [
				f["label"] + (" (*)" if f.get("reqd") else "") for f in fields
			]
			mapping = suggest_mapping(headers, fields)
			self.assertEqual(
				len(mapping), len(fields),
				"Map thiếu cột cho {0}: {1}".format(doctype, set(h for h in headers) - set(mapping)),
			)
			for f, header in zip(fields, headers):
				self.assertEqual(mapping[header], f["fieldname"])


class TestFieldSpecs(unittest.TestCase):
	"""Sanity check đặc tả cột."""

	def test_supported_doctypes(self):
		self.assertEqual(set(FIELD_SPECS), {"Customer", "Supplier", "Item"})

	def test_key_field_is_required_and_in_basic(self):
		for doctype, spec in FIELD_SPECS.items():
			basic_names = {f["fieldname"]: f for f in spec["basic"]}
			self.assertIn(spec["key_field"], basic_names, doctype)
			self.assertTrue(basic_names[spec["key_field"]].get("reqd"), doctype)

	def test_full_superset_of_basic(self):
		for doctype in FIELD_SPECS:
			basic = {f["fieldname"] for f in get_fields(doctype, "basic")}
			full = {f["fieldname"] for f in get_fields(doctype, "full")}
			self.assertTrue(basic <= full, doctype)

	def test_no_duplicate_fieldnames(self):
		for doctype in FIELD_SPECS:
			names = [f["fieldname"] for f in get_fields(doctype, "full")]
			self.assertEqual(len(names), len(set(names)), doctype)


if __name__ == "__main__":
	unittest.main()
