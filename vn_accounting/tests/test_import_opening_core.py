# -*- coding: utf-8 -*-
"""Unit test THUẦN PYTHON cho lõi nhập số dư ban đầu từ Excel
(vn_accounting/api/import_opening.py) — không cần bench/site Frappe.

Chạy:
	cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_import_opening_core -v
"""

import unittest

from vn_accounting.api.excel_matching import suggest_mapping
from vn_accounting.api.import_opening import (
	OPENING_FIELDS,
	build_opening_record,
	check_opening_record,
	normalize_party_type,
	parse_amount,
)


class TestNormalizePartyType(unittest.TestCase):
	def test_vietnamese_labels(self):
		self.assertEqual(normalize_party_type("Khách hàng"), ("Customer", None))
		self.assertEqual(normalize_party_type("nhà cung cấp"), ("Supplier", None))
		self.assertEqual(normalize_party_type("Nhân viên"), ("Employee", None))

	def test_ascii_and_erpnext_names(self):
		self.assertEqual(normalize_party_type("khach hang"), ("Customer", None))
		self.assertEqual(normalize_party_type("NCC"), ("Supplier", None))
		self.assertEqual(normalize_party_type("Customer"), ("Customer", None))
		self.assertEqual(normalize_party_type("employee"), ("Employee", None))

	def test_empty_is_none_without_error(self):
		self.assertEqual(normalize_party_type(None), (None, None))
		self.assertEqual(normalize_party_type("  "), (None, None))

	def test_invalid_returns_message(self):
		pt, err = normalize_party_type("Đối tác")
		self.assertIsNone(pt)
		self.assertIn("không phải Loại đối tượng hợp lệ", err)


class TestParseAmount(unittest.TestCase):
	def test_numbers_and_strings(self):
		self.assertEqual(parse_amount(1500000, "Dư Nợ"), 1500000.0)
		self.assertEqual(parse_amount("2,500,000", "Dư Nợ"), 2500000.0)
		self.assertEqual(parse_amount(None, "Dư Có"), 0.0)
		self.assertEqual(parse_amount("  ", "Dư Có"), 0.0)

	def test_invalid_and_negative(self):
		with self.assertRaises(ValueError):
			parse_amount("abc", "Dư Nợ")
		with self.assertRaises(ValueError):
			parse_amount(-5, "Dư Có")


class TestBuildOpeningRecord(unittest.TestCase):
	MAPPING = {
		"Số tài khoản (*)": "account",
		"Loại đối tượng": "party_type",
		"Mã đối tượng": "party",
		"Dư Nợ": "opening_debit",
		"Dư Có": "opening_credit",
	}
	COL_INDEX = {
		"Số tài khoản (*)": 0,
		"Loại đối tượng": 1,
		"Mã đối tượng": 2,
		"Dư Nợ": 3,
		"Dư Có": 4,
	}

	def test_full_row(self):
		record, messages = build_opening_record(
			["131", "Khách hàng", "KH-001", 5000000, None], self.MAPPING, self.COL_INDEX
		)
		self.assertEqual(messages, [])
		self.assertEqual(record["account"], "131")
		self.assertEqual(record["party_type"], "Customer")
		self.assertEqual(record["party"], "KH-001")
		self.assertEqual(record["opening_debit"], 5000000.0)
		self.assertEqual(record["opening_credit"], 0.0)

	def test_bad_amount_collects_message(self):
		record, messages = build_opening_record(
			["1111", None, None, "x?", None], self.MAPPING, self.COL_INDEX
		)
		self.assertEqual(record["opening_debit"], 0.0)
		self.assertEqual(len(messages), 1)
		self.assertIn("không phải số", messages[0])


class TestCheckOpeningRecord(unittest.TestCase):
	def _rec(self, **kw):
		base = {"account": "1111", "opening_debit": 100.0, "opening_credit": 0.0}
		base.update(kw)
		return base

	def test_ok_row(self):
		self.assertEqual(check_opening_record(self._rec(), {}, 2), [])

	def test_missing_account(self):
		msgs = check_opening_record(self._rec(account=None), {}, 2)
		self.assertTrue(any("Số tài khoản" in m for m in msgs))

	def test_both_debit_and_credit(self):
		msgs = check_opening_record(
			self._rec(opening_debit=10.0, opening_credit=20.0), {}, 2
		)
		self.assertTrue(any("MỘT trong hai" in m for m in msgs))

	def test_no_amount(self):
		msgs = check_opening_record(
			self._rec(opening_debit=0.0, opening_credit=0.0), {}, 2
		)
		self.assertTrue(any("chưa có số dư" in m for m in msgs))

	def test_party_without_type_and_reverse(self):
		msgs = check_opening_record(self._rec(party="KH-001"), {}, 2)
		self.assertTrue(any("thiếu Loại đối tượng" in m for m in msgs))
		msgs = check_opening_record(self._rec(party_type="Customer"), {}, 3)
		self.assertTrue(any("thiếu Mã đối tượng" in m for m in msgs))

	def test_duplicate_account_party_in_file(self):
		seen = {}
		self.assertEqual(
			check_opening_record(
				self._rec(account="131", party_type="Customer", party="KH-001"), seen, 2
			),
			[],
		)
		# Cùng TK 131 nhưng KHÁC đối tượng → hợp lệ (công nợ theo từng đối tượng)
		self.assertEqual(
			check_opening_record(
				self._rec(account="131", party_type="Customer", party="KH-002"), seen, 3
			),
			[],
		)
		msgs = check_opening_record(
			self._rec(account="131", party_type="Customer", party="KH-001"), seen, 4
		)
		self.assertTrue(any("Trùng tài khoản" in m and "dòng 2" in m for m in msgs))


class TestOpeningTemplateMapping(unittest.TestCase):
	def test_template_headers_map_back_to_fields(self):
		"""Cột file mẫu (label + (*)) phải được suggest_mapping nhận lại đủ."""
		columns = [
			f["label"] + (" (*)" if f.get("reqd") else "") for f in OPENING_FIELDS
		]
		mapping = suggest_mapping(columns, OPENING_FIELDS)
		self.assertEqual(
			sorted(mapping.values()),
			sorted(f["fieldname"] for f in OPENING_FIELDS),
		)

	def test_common_vietnamese_aliases(self):
		mapping = suggest_mapping(
			["TK", "Đối tượng", "Mã KH", "Dư Nợ đầu kỳ", "Dư Có đầu kỳ"],
			OPENING_FIELDS,
		)
		self.assertEqual(mapping.get("TK"), "account")
		self.assertEqual(mapping.get("Dư Nợ đầu kỳ"), "opening_debit")
		self.assertEqual(mapping.get("Dư Có đầu kỳ"), "opening_credit")
