# -*- coding: utf-8 -*-
"""Test thuần python cho data/tt200_to_tt99_mapping.json (không cần frappe/site).

Chạy: python -m unittest vn_accounting.tests.test_tt99_mapping_data  (từ repo root)
"""

import json
import unittest
from pathlib import Path

MAPPING_PATH = (
	Path(__file__).resolve().parent.parent
	/ "vn_accounting"
	/ "data"
	/ "tt200_to_tt99_mapping.json"
)

REQUIRED_KEYS = {
	"tk_tt200",
	"ten_tt200",
	"tk_tt99",
	"ten_tt99",
	"dieu_kien",
	"auto",
	"ghi_chu",
}


def load_mapping_file():
	with open(MAPPING_PATH, encoding="utf-8") as f:
		return json.load(f)


class TestTT99MappingData(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.data = load_mapping_file()
		cls.mapping = cls.data["mapping"]
		cls.by_tk = {}
		for row in cls.mapping:
			cls.by_tk.setdefault(row.get("tk_tt200"), []).append(row)

	def get_row(self, tk_tt200):
		rows = self.by_tk.get(tk_tt200)
		self.assertTrue(rows, "thieu dong mapping cho TK %s" % tk_tt200)
		return rows[0]

	# ------------------------------------------------------------------
	# Cấu trúc file
	# ------------------------------------------------------------------
	def test_parse_and_structure(self):
		self.assertIsInstance(self.mapping, list)
		self.assertTrue(self.mapping, "mapping rong")
		self.assertIn("DRAFT", self.data.get("trang_thai", ""), "thieu danh dau DRAFT")
		self.assertTrue(self.data.get("nguon_phap_ly"), "thieu nguon phap ly")

	def test_every_row_has_required_keys(self):
		for i, row in enumerate(self.mapping):
			missing = REQUIRED_KEYS - set(row.keys())
			self.assertEqual(
				missing, set(), "dong %d (tk %s) thieu key: %s" % (i, row.get("tk_tt200"), missing)
			)
			self.assertIsInstance(
				row["auto"], bool, "dong %d (tk %s): auto phai la bool" % (i, row.get("tk_tt200"))
			)

	def test_no_row_missing_tk_tt200(self):
		missing = [
			i
			for i, row in enumerate(self.mapping)
			if not (row.get("tk_tt200") or "").strip()
		]
		self.assertEqual(missing, [], "cac dong thieu tk_tt200 (index): %s" % missing)

	def test_no_duplicate_tk_tt200(self):
		duplicates = {tk: len(rows) for tk, rows in self.by_tk.items() if len(rows) > 1}
		self.assertEqual(duplicates, {}, "trung tk_tt200: %s" % duplicates)

	def test_auto_rows_have_target(self):
		"""Dòng auto=true phải có TK đích cụ thể (máy mới tự chuyển được)."""
		bad = [
			row["tk_tt200"]
			for row in self.mapping
			if row["auto"] and not (row.get("tk_tt99") or "").strip()
		]
		self.assertEqual(bad, [], "dong auto=true nhung khong co tk_tt99: %s" % bad)

	# ------------------------------------------------------------------
	# Các dòng bắt buộc theo Điều 29 TT99
	# ------------------------------------------------------------------
	def test_441_to_4118(self):
		row = self.get_row("441")
		self.assertEqual(row["tk_tt99"], "4118")
		self.assertTrue(row["auto"], "441 -> 4118 la chuyen thang (Dieu 29), auto phai true")

	def test_466_to_4118(self):
		row = self.get_row("466")
		self.assertEqual(row["tk_tt99"], "4118")
		self.assertTrue(row["auto"], "466 -> 4118 la chuyen thang (Dieu 29), auto phai true")

	def test_2413_to_2414(self):
		row = self.get_row("2413")
		self.assertEqual(row["tk_tt99"], "2414")
		self.assertFalse(row["auto"], "2413 phai tach so du (sua chua lon vs nang cap) — auto false")

	def test_611_not_auto_and_documented(self):
		row = self.get_row("611")
		self.assertFalse(row["auto"], "611 khong duoc auto=true")
		if not row["tk_tt99"]:
			self.assertTrue(
				(row.get("ghi_chu") or "").strip(),
				"611 dich null thi phai co ghi_chu giai thich",
			)

	def test_161_and_461_not_auto(self):
		for tk in ("161", "461"):
			row = self.get_row(tk)
			self.assertFalse(
				row["auto"], "TK %s xu ly theo ban chat (Hoi dap CSTC) — auto phai false" % tk
			)
			self.assertTrue(
				(row.get("dieu_kien") or "").strip(),
				"TK %s phai co dieu_kien mo ta cach xu ly theo ban chat" % tk,
			)


if __name__ == "__main__":
	unittest.main()
