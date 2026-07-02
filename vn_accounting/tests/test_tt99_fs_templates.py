# -*- coding: utf-8 -*-
"""Test thuần python cho data/vn_tt99_fs_templates.json (không cần frappe/site).

Kiểm tra 3 mẫu BCTC TT99/2025 (B01-DN, B02-DN, B03-DN trực tiếp): parse JSON,
số lượng chỉ tiêu, mã số bắt buộc, và mọi expression hợp lệ theo grammar của
fs_engine (formula_type "Số dư TK" / "Tổng mã số" / "Nhập tay").

Chạy: python -m unittest vn_accounting.tests.test_tt99_fs_templates  (từ repo root)
"""

import json
import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.vn_accounting.report.fs_engine import (  # noqa: E402
	parse_account_tokens,
	parse_maso_tokens,
)

TEMPLATES_PATH = (
	Path(__file__).resolve().parent.parent
	/ "vn_accounting"
	/ "data"
	/ "vn_tt99_fs_templates.json"
)

FORMULA_TYPES = ("Số dư TK", "Tổng mã số", "Nhập tay")

# Ký tự hợp lệ trong expression "Số dư TK" theo grammar fs_engine:
# mã TK alnum, tiền tố "-", hậu tố ":DU_NO"/":DU_CO", phân cách bằng dấu phẩy
ACCOUNT_EXPRESSION_RE = re.compile(r"^\s*-?[0-9A-Za-z]+(:(DU_NO|DU_CO))?(\s*,\s*-?[0-9A-Za-z]+(:(DU_NO|DU_CO))?)*\s*$")

B02_EXPECTED_MA_SO = [
	"01", "02", "10", "11", "20", "21", "22", "23", "24", "25", "26",
	"30", "31", "32", "40", "50", "51", "52", "60", "70", "71",
]


def load_templates():
	with open(TEMPLATES_PATH, encoding="utf-8") as f:
		return json.load(f)


class TestTT99FSTemplates(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.data = load_templates()
		cls.templates = {t["template_name"]: t for t in cls.data["templates"]}
		cls.b01 = cls.templates["B01-DN TT99"]
		cls.b02 = cls.templates["B02-DN TT99"]
		cls.b03 = cls.templates["B03-DN TT99 Truc Tiep"]

	# ------------------------------------------------------------------
	# Cấu trúc chung
	# ------------------------------------------------------------------

	def test_three_templates(self):
		self.assertEqual(len(self.data["templates"]), 3)
		self.assertEqual(
			{t["statement_type"] for t in self.data["templates"]},
			{"B01-DN", "B02-DN", "B03-DN"},
		)

	def test_all_circular_tt99(self):
		for name, tpl in self.templates.items():
			self.assertEqual(tpl["circular"], "TT99", "mau %s phai co circular TT99" % name)

	def test_description_marked_draft(self):
		for name, tpl in self.templates.items():
			self.assertIn("DRAFT", tpl.get("description") or "", "mau %s thieu danh dau DRAFT" % name)

	def test_line_keys_and_formula_types(self):
		required = {"ma_so", "chi_tieu", "formula_type", "expression", "sign", "indent", "is_bold"}
		for name, tpl in self.templates.items():
			for i, line in enumerate(tpl["lines"]):
				missing = required - set(line)
				self.assertEqual(missing == set(), True, "mau %s dong %d thieu key %s" % (name, i, missing))
				self.assertIn(
					line["formula_type"], FORMULA_TYPES,
					"mau %s dong %d formula_type la %r" % (name, i, line["formula_type"]),
				)
				self.assertIn(line["sign"], ("+", "-"))
				self.assertTrue(line["chi_tieu"], "mau %s dong %d thieu chi_tieu" % (name, i))
				if not (line["ma_so"] or "").strip():
					# dòng tiêu đề trình bày phải là "Nhập tay" (theo validate của DocType)
					self.assertEqual(line["formula_type"], "Nhập tay")

	def test_no_duplicate_ma_so(self):
		for name, tpl in self.templates.items():
			seen = set()
			for line in tpl["lines"]:
				ma_so = (line["ma_so"] or "").strip()
				if not ma_so:
					continue
				self.assertNotIn(ma_so, seen, "mau %s trung ma so %s" % (name, ma_so))
				seen.add(ma_so)

	# ------------------------------------------------------------------
	# B01-DN — Báo cáo tình hình tài chính
	# ------------------------------------------------------------------

	def test_b01_line_count(self):
		ma_so_lines = [l for l in self.b01["lines"] if (l["ma_so"] or "").strip()]
		self.assertGreaterEqual(len(ma_so_lines), 120, "B01 phai co >= 120 chi tieu")

	def test_b01_required_ma_so(self):
		ma_so = {(l["ma_so"] or "").strip() for l in self.b01["lines"]}
		for code in ("100", "200", "270", "280", "300", "400", "440"):
			self.assertIn(code, ma_so, "B01 thieu ma so %s" % code)

	def test_b01_totals(self):
		by_maso = {(l["ma_so"] or "").strip(): l for l in self.b01["lines"]}
		# TT99: TỔNG CỘNG TÀI SẢN đổi mã 270 → 280 (= 100 + 200); 440 = 300 + 400
		self.assertEqual(by_maso["280"]["formula_type"], "Tổng mã số")
		self.assertEqual(
			[t["code"] for t in parse_maso_tokens(by_maso["280"]["expression"])], ["100", "200"]
		)
		self.assertEqual(by_maso["440"]["formula_type"], "Tổng mã số")
		self.assertEqual(
			[t["code"] for t in parse_maso_tokens(by_maso["440"]["expression"])], ["300", "400"]
		)
		# 270 theo TT99 là "Tài sản dài hạn khác" (không còn là tổng cộng tài sản)
		self.assertIn("khác", by_maso["270"]["chi_tieu"].lower())

	# ------------------------------------------------------------------
	# B02-DN — Báo cáo kết quả hoạt động kinh doanh
	# ------------------------------------------------------------------

	def test_b02_ma_so_01_to_71(self):
		ma_so = [(l["ma_so"] or "").strip() for l in self.b02["lines"] if (l["ma_so"] or "").strip()]
		self.assertEqual(ma_so, B02_EXPECTED_MA_SO)

	def test_b02_ma_21_bds_dau_tu(self):
		line_21 = next(l for l in self.b02["lines"] if (l["ma_so"] or "").strip() == "21")
		self.assertIn(
			"bất động sản đầu tư", line_21["chi_tieu"].lower(),
			"ma 21 TT99 phai la chi tieu lai/lo ban, thanh ly BDS dau tu",
		)

	# ------------------------------------------------------------------
	# B03-DN — Báo cáo lưu chuyển tiền tệ (trực tiếp)
	# ------------------------------------------------------------------

	def test_b03_27_lines(self):
		ma_so_lines = [l for l in self.b03["lines"] if (l["ma_so"] or "").strip()]
		self.assertEqual(len(ma_so_lines), 27, "B03 truc tiep phai co dung 27 chi tieu")

	def test_b03_totals_reference_details(self):
		by_maso = {(l["ma_so"] or "").strip(): l for l in self.b03["lines"]}
		self.assertEqual(by_maso["20"]["formula_type"], "Tổng mã số")
		self.assertEqual(by_maso["50"]["formula_type"], "Tổng mã số")
		self.assertEqual(
			[t["code"] for t in parse_maso_tokens(by_maso["50"]["expression"])],
			["20", "30", "40"],
		)
		self.assertEqual(
			[t["code"] for t in parse_maso_tokens(by_maso["70"]["expression"])],
			["50", "60", "61"],
		)

	# ------------------------------------------------------------------
	# Expression hợp lệ theo grammar fs_engine
	# ------------------------------------------------------------------

	def test_account_expressions_valid(self):
		for name, tpl in self.templates.items():
			for line in tpl["lines"]:
				if line["formula_type"] != "Số dư TK":
					continue
				expr = line["expression"]
				ctx = "mau %s ma so %s" % (name, line["ma_so"])
				self.assertTrue(expr, "%s: 'Số dư TK' phai co expression" % ctx)
				self.assertRegex(expr, ACCOUNT_EXPRESSION_RE, "%s: ky tu khong hop le" % ctx)
				tokens = parse_account_tokens(expr)  # raise ValueError neu sai grammar
				for token in tokens:
					self.assertTrue(token["code"].isalnum(), ctx)
					self.assertIn(token["mode"], ("NET", "DU_NO", "DU_CO"), ctx)

	def test_maso_expressions_valid_and_resolvable(self):
		for name, tpl in self.templates.items():
			all_maso = {(l["ma_so"] or "").strip() for l in tpl["lines"] if (l["ma_so"] or "").strip()}
			for line in tpl["lines"]:
				if line["formula_type"] != "Tổng mã số":
					continue
				ctx = "mau %s ma so %s" % (name, line["ma_so"])
				tokens = parse_maso_tokens(line["expression"])  # raise ValueError neu sai
				for token in tokens:
					self.assertIn(
						token["code"], all_maso,
						"%s: tham chieu ma so %s khong ton tai" % (ctx, token["code"]),
					)

	def test_nhap_tay_has_empty_expression(self):
		for name, tpl in self.templates.items():
			for line in tpl["lines"]:
				if line["formula_type"] == "Nhập tay":
					self.assertEqual(
						(line["expression"] or "").strip(), "",
						"mau %s ma so %s: 'Nhập tay' phai de trong expression" % (name, line["ma_so"]),
					)


if __name__ == "__main__":
	unittest.main()
