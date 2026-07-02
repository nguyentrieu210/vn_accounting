# -*- coding: utf-8 -*-
"""Unit test thuần Python cho thuật toán đọc số tiền thành chữ tiếng Việt.

Chạy KHÔNG cần site/bench Frappe (vn_words.py không import frappe):
	cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_vn_words -v
hoặc:
	python -m pytest vn_accounting/tests/test_vn_words.py
"""

import os
import sys
import unittest

# Cho phép chạy trực tiếp file test mà không cần cài package
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.utils.vn_words import _num_to_words, money_in_words_vn  # noqa: E402


class TestNumToWords(unittest.TestCase):
	"""Thuật toán lõi đọc số nguyên (không kèm đơn vị tiền)."""

	def test_zero(self):
		self.assertEqual(_num_to_words(0), "không")

	def test_single_digit(self):
		self.assertEqual(_num_to_words(5), "năm")

	def test_muoi_lam(self):
		self.assertEqual(_num_to_words(15), "mười lăm")

	def test_mot_sau_muoi(self):
		self.assertEqual(_num_to_words(21), "hai mươi mốt")

	def test_tu_sau_muoi(self):
		self.assertEqual(_num_to_words(24), "hai mươi tư")

	def test_lam_sau_muoi(self):
		self.assertEqual(_num_to_words(25), "hai mươi lăm")

	def test_linh(self):
		self.assertEqual(_num_to_words(101), "một trăm linh một")

	def test_khong_tram_linh(self):
		self.assertEqual(_num_to_words(1005), "một nghìn không trăm linh năm")

	def test_muoi_nghin(self):
		self.assertEqual(_num_to_words(10500), "mười nghìn năm trăm")

	def test_mot_trieu(self):
		self.assertEqual(_num_to_words(1000000), "một triệu")

	def test_ty(self):
		self.assertEqual(
			_num_to_words(1234567890),
			"một tỷ hai trăm ba mươi tư triệu năm trăm sáu mươi bảy nghìn tám trăm chín mươi",
		)

	def test_nghin_ty(self):
		self.assertEqual(_num_to_words(2000000000000), "hai nghìn tỷ")

	def test_khong_tram_muoi_lam(self):
		self.assertEqual(_num_to_words(1000015), "một triệu không trăm mười lăm")

	def test_nhom_giua_bang_khong(self):
		self.assertEqual(
			_num_to_words(1000000001), "một tỷ không trăm linh một"
		)

	def test_tram_tron(self):
		self.assertEqual(_num_to_words(100), "một trăm")

	def test_muoi_tron(self):
		self.assertEqual(_num_to_words(110), "một trăm mười")


class TestMoneyInWordsVN(unittest.TestCase):
	"""Hàm public dùng trong Print Format (chữ ký giữ nguyên)."""

	def test_zero_vnd(self):
		self.assertEqual(money_in_words_vn(0), "Không đồng")

	def test_five_vnd(self):
		self.assertEqual(money_in_words_vn(5), "Năm đồng chẵn")

	def test_15_vnd(self):
		self.assertEqual(money_in_words_vn(15), "Mười lăm đồng chẵn")

	def test_21_vnd(self):
		self.assertEqual(money_in_words_vn(21), "Hai mươi mốt đồng chẵn")

	def test_24_vnd(self):
		self.assertEqual(money_in_words_vn(24), "Hai mươi tư đồng chẵn")

	def test_25_vnd(self):
		self.assertEqual(money_in_words_vn(25), "Hai mươi lăm đồng chẵn")

	def test_101_vnd(self):
		self.assertEqual(money_in_words_vn(101), "Một trăm linh một đồng chẵn")

	def test_1005_vnd(self):
		self.assertEqual(
			money_in_words_vn(1005), "Một nghìn không trăm linh năm đồng chẵn"
		)

	def test_10500_vnd(self):
		self.assertEqual(money_in_words_vn(10500), "Mười nghìn năm trăm đồng chẵn")

	def test_1000000_vnd(self):
		self.assertEqual(money_in_words_vn(1000000), "Một triệu đồng chẵn")

	def test_1234567890_vnd(self):
		self.assertEqual(
			money_in_words_vn(1234567890),
			"Một tỷ hai trăm ba mươi tư triệu năm trăm sáu mươi bảy nghìn "
			"tám trăm chín mươi đồng chẵn",
		)

	def test_2000_ty_vnd(self):
		self.assertEqual(money_in_words_vn(2000000000000), "Hai nghìn tỷ đồng chẵn")

	def test_negative(self):
		self.assertEqual(money_in_words_vn(-15000), "Âm mười lăm nghìn đồng chẵn")

	def test_decimal_vnd_ignored(self):
		# VND bỏ qua phần thập phân; số không tròn nên không thêm "chẵn"
		self.assertEqual(money_in_words_vn(1000.5), "Một nghìn đồng")

	def test_string_amount(self):
		self.assertEqual(money_in_words_vn("25000"), "Hai mươi lăm nghìn đồng chẵn")

	def test_invalid_amount(self):
		self.assertEqual(money_in_words_vn("abc"), "")

	def test_usd_with_cents(self):
		self.assertEqual(
			money_in_words_vn(10.25, "USD"),
			"Mười đô la Mỹ và hai mươi lăm xu",
		)

	def test_unknown_currency_fallback(self):
		self.assertEqual(money_in_words_vn(3, "SGD"), "Ba SGD chẵn")


if __name__ == "__main__":
	unittest.main()
