# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Unit test python thuần cho fs_engine (parse + evaluate) — không cần site Frappe.

Chạy: python -m unittest vn_accounting.tests.test_fs_engine  (từ repo root)
hoặc: python -m pytest vn_accounting/tests/test_fs_engine.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.vn_accounting.report.fs_engine import (  # noqa: E402
	evaluate_balance_tokens,
	evaluate_lines,
	evaluate_period_tokens,
	parse_account_tokens,
	parse_maso_tokens,
)


class TestParseAccountTokens(unittest.TestCase):
	def test_single_code_defaults_to_net(self):
		tokens = parse_account_tokens("4111")
		self.assertEqual(tokens, [{"code": "4111", "negative": False, "mode": "NET"}])

	def test_multiple_codes_with_modes(self):
		tokens = parse_account_tokens("111:DU_NO, 112:DU_NO ,113:DU_NO")
		self.assertEqual(len(tokens), 3)
		self.assertEqual([t["code"] for t in tokens], ["111", "112", "113"])
		self.assertTrue(all(t["mode"] == "DU_NO" for t in tokens))
		self.assertTrue(all(not t["negative"] for t in tokens))

	def test_negative_prefix_and_du_co(self):
		tokens = parse_account_tokens("-2291:DU_CO")
		self.assertEqual(tokens, [{"code": "2291", "negative": True, "mode": "DU_CO"}])

	def test_mixed_expression(self):
		tokens = parse_account_tokens("461:DU_CO,-161:DU_NO")
		self.assertEqual(tokens[0], {"code": "461", "negative": False, "mode": "DU_CO"})
		self.assertEqual(tokens[1], {"code": "161", "negative": True, "mode": "DU_NO"})

	def test_lowercase_suffix_accepted(self):
		tokens = parse_account_tokens("131:du_no")
		self.assertEqual(tokens[0]["mode"], "DU_NO")

	def test_skips_empty_parts(self):
		tokens = parse_account_tokens("111, ,112,")
		self.assertEqual([t["code"] for t in tokens], ["111", "112"])

	def test_invalid_suffix_raises(self):
		with self.assertRaises(ValueError):
			parse_account_tokens("131:DU_XYZ")

	def test_empty_expression_raises(self):
		with self.assertRaises(ValueError):
			parse_account_tokens("")
		with self.assertRaises(ValueError):
			parse_account_tokens(" , , ")

	def test_invalid_code_raises(self):
		with self.assertRaises(ValueError):
			parse_account_tokens("13 1")
		with self.assertRaises(ValueError):
			parse_account_tokens("-:DU_NO")


class TestParseMasoTokens(unittest.TestCase):
	def test_simple_sum(self):
		tokens = parse_maso_tokens("110,120,130")
		self.assertEqual(
			tokens,
			[
				{"code": "110", "negative": False},
				{"code": "120", "negative": False},
				{"code": "130", "negative": False},
			],
		)

	def test_negative_maso(self):
		tokens = parse_maso_tokens("50,-51,-52")
		self.assertEqual(tokens[1], {"code": "51", "negative": True})
		self.assertEqual(tokens[2], {"code": "52", "negative": True})

	def test_alpha_suffix_maso(self):
		tokens = parse_maso_tokens("421a,421b")
		self.assertEqual([t["code"] for t in tokens], ["421a", "421b"])

	def test_mode_suffix_rejected(self):
		with self.assertRaises(ValueError):
			parse_maso_tokens("110:DU_NO")

	def test_empty_raises(self):
		with self.assertRaises(ValueError):
			parse_maso_tokens("  ")


class TestEvaluateBalanceTokens(unittest.TestCase):
	# rows: (account_number, số dư Nợ - Có) — mỗi dòng 1 tổ hợp (TK, đối tượng)
	ROWS = [
		("1111", 500.0),
		("1121", 300.0),
		("131", 200.0),   # khách A dư Nợ
		("131", -80.0),   # khách B dư Có (người mua trả trước)
		("331", -150.0),  # NCC X dư Có
		("331", 40.0),    # NCC Y dư Nợ (trả trước người bán)
		("4111", -1000.0),
		("2141", -60.0),
	]

	def test_prefix_match_du_no(self):
		tokens = parse_account_tokens("111:DU_NO,112:DU_NO")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), 800.0)

	def test_du_no_takes_only_debit_rows(self):
		tokens = parse_account_tokens("131:DU_NO")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), 200.0)

	def test_du_co_returns_positive(self):
		tokens = parse_account_tokens("131:DU_CO")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), 80.0)
		tokens = parse_account_tokens("331:DU_CO")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), 150.0)

	def test_net_auto_sign_for_equity(self):
		# TK đầu 4: dư thuần = Có - Nợ → vốn góp 1000 dương
		tokens = parse_account_tokens("4111")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), 1000.0)

	def test_net_auto_sign_for_asset(self):
		# TK đầu 2: dư thuần = Nợ - Có → hao mòn 2141 âm
		tokens = parse_account_tokens("2141")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), -60.0)

	def test_negative_token_subtracts(self):
		tokens = parse_account_tokens("-2141:DU_CO")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), -60.0)

	def test_no_match_returns_zero(self):
		tokens = parse_account_tokens("999:DU_NO")
		self.assertAlmostEqual(evaluate_balance_tokens(tokens, self.ROWS), 0.0)


class TestEvaluatePeriodTokens(unittest.TestCase):
	# rows: (account_number, phát sinh Nợ, phát sinh Có)
	ROWS = [
		("5111", 20.0, 1000.0),   # doanh thu (có hàng bán trả lại hạch toán Nợ)
		("5211", 50.0, 0.0),      # chiết khấu thương mại
		("632", 600.0, 30.0),     # giá vốn (30 nhập lại)
		("642", 100.0, 0.0),
		("711", 0.0, 15.0),
	]

	def test_du_co_is_credit_minus_debit(self):
		tokens = parse_account_tokens("511:DU_CO")
		self.assertAlmostEqual(evaluate_period_tokens(tokens, self.ROWS), 980.0)

	def test_du_no_is_debit_minus_credit(self):
		tokens = parse_account_tokens("632:DU_NO")
		self.assertAlmostEqual(evaluate_period_tokens(tokens, self.ROWS), 570.0)
		tokens = parse_account_tokens("521:DU_NO")
		self.assertAlmostEqual(evaluate_period_tokens(tokens, self.ROWS), 50.0)

	def test_net_auto_sign_income_vs_expense(self):
		# TK đầu 5/7: Có - Nợ; TK đầu 6/8: Nợ - Có
		self.assertAlmostEqual(
			evaluate_period_tokens(parse_account_tokens("711"), self.ROWS), 15.0
		)
		self.assertAlmostEqual(
			evaluate_period_tokens(parse_account_tokens("642"), self.ROWS), 100.0
		)


class TestEvaluateLines(unittest.TestCase):
	BALANCE_ROWS = [
		("1111", 500.0),
		("1121", 300.0),
		("131", 200.0),
		("131", -80.0),
	]

	def _line(self, ma_so, formula_type, expression, sign="+"):
		return {
			"ma_so": ma_so,
			"formula_type": formula_type,
			"expression": expression,
			"sign": sign,
		}

	def test_sum_of_maso_lines(self):
		lines = [
			self._line("111", "Số dư TK", "111:DU_NO,112:DU_NO"),
			self._line("112", "Nhập tay", ""),
			self._line("110", "Tổng mã số", "111,112"),
			self._line("131", "Số dư TK", "131:DU_NO"),
			self._line("100", "Tổng mã số", "110,131"),
		]
		values = evaluate_lines(lines, self.BALANCE_ROWS, mode="balance")
		self.assertAlmostEqual(values["111"], 800.0)
		self.assertAlmostEqual(values["112"], 0.0)
		self.assertAlmostEqual(values["110"], 800.0)
		self.assertAlmostEqual(values["100"], 1000.0)

	def test_negative_maso_reference(self):
		lines = [
			self._line("01", "Số dư TK", "111:DU_NO"),
			self._line("02", "Số dư TK", "112:DU_NO"),
			self._line("10", "Tổng mã số", "01,-02"),
		]
		values = evaluate_lines(lines, self.BALANCE_ROWS, mode="balance")
		self.assertAlmostEqual(values["10"], 200.0)

	def test_line_sign_applied(self):
		lines = [self._line("99", "Số dư TK", "111:DU_NO", sign="-")]
		values = evaluate_lines(lines, self.BALANCE_ROWS, mode="balance")
		self.assertAlmostEqual(values["99"], -500.0)

	def test_forward_reference_resolves(self):
		# Dòng tổng đứng TRƯỚC dòng con vẫn tính đúng
		lines = [
			self._line("100", "Tổng mã số", "110"),
			self._line("110", "Số dư TK", "111:DU_NO"),
		]
		values = evaluate_lines(lines, self.BALANCE_ROWS, mode="balance")
		self.assertAlmostEqual(values["100"], 500.0)

	def test_unknown_reference_raises(self):
		lines = [self._line("100", "Tổng mã số", "888")]
		with self.assertRaises(ValueError):
			evaluate_lines(lines, self.BALANCE_ROWS, mode="balance")

	def test_circular_reference_raises(self):
		lines = [
			self._line("100", "Tổng mã số", "200"),
			self._line("200", "Tổng mã số", "100"),
		]
		with self.assertRaises(ValueError):
			evaluate_lines(lines, self.BALANCE_ROWS, mode="balance")

	def test_header_line_without_maso_is_skipped(self):
		lines = [
			{"ma_so": "", "formula_type": "Nhập tay", "expression": "", "sign": "+"},
			self._line("111", "Số dư TK", "111:DU_NO"),
		]
		values = evaluate_lines(lines, self.BALANCE_ROWS, mode="balance")
		self.assertNotIn("", values)
		self.assertAlmostEqual(values["111"], 500.0)


if __name__ == "__main__":
	unittest.main()
