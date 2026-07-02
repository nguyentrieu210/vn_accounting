# -*- coding: utf-8 -*-
"""Unit test thuần Python cho bộ phân tích lệnh tiếng Việt tạo Phiếu thu/chi.

Chạy KHÔNG cần site/bench Frappe (api/ai.py guard import frappe):
	cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_ai_parse -v
hoặc:
	python -m pytest vn_accounting/tests/test_ai_parse.py
"""

import os
import sys
import unittest

# Cho phép chạy trực tiếp file test mà không cần cài package
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.api.ai import parse_voucher_command_core  # noqa: E402


class TestParseVoucherCommand(unittest.TestCase):
	"""≥10 case cho parse_voucher_command (lõi thuần parse_voucher_command_core)."""

	def test_chi_tr_voi_doi_tuong(self):
		"""Case chuẩn trong spec: chi 5tr tiền điện cho Điện lực."""
		out = parse_voucher_command_core("chi 5tr tiền điện cho Điện lực")
		self.assertEqual(out["voucher_kind"], "Phiếu chi")
		self.assertEqual(out["amount"], 5_000_000)
		self.assertEqual(out["party_guess"], "Điện lực")
		self.assertEqual(out["remark"], "tiền điện")
		self.assertGreaterEqual(out["confidence"], 0.9)

	def test_thu_so_phan_tach_nghin(self):
		"""Case chuẩn trong spec: thu 12.500.000 của ABC."""
		out = parse_voucher_command_core("thu 12.500.000 của ABC")
		self.assertEqual(out["voucher_kind"], "Phiếu thu")
		self.assertEqual(out["amount"], 12_500_000)
		self.assertEqual(out["party_guess"], "ABC")
		self.assertGreaterEqual(out["confidence"], 0.9)

	def test_thu_trieu_thap_phan(self):
		out = parse_voucher_command_core("thu 1,5 triệu của khách lẻ")
		self.assertEqual(out["voucher_kind"], "Phiếu thu")
		self.assertEqual(out["amount"], 1_500_000)
		self.assertEqual(out["party_guess"], "khách lẻ")

	def test_chi_nghin_k(self):
		out = parse_voucher_command_core("chi 250k mua văn phòng phẩm")
		self.assertEqual(out["voucher_kind"], "Phiếu chi")
		self.assertEqual(out["amount"], 250_000)
		self.assertEqual(out["remark"], "mua văn phòng phẩm")
		self.assertIsNone(out["party_guess"])

	def test_tra_ty_cho_ncc(self):
		out = parse_voucher_command_core("trả 2 tỷ cho nhà cung cấp Thép Việt")
		self.assertEqual(out["voucher_kind"], "Phiếu chi")
		self.assertEqual(out["amount"], 2_000_000_000)
		self.assertEqual(out["party_guess"], "nhà cung cấp Thép Việt")

	def test_nop_thue_khong_doi_tuong(self):
		out = parse_voucher_command_core("nộp thuế TNDN tạm tính 30 triệu")
		self.assertEqual(out["voucher_kind"], "Phiếu chi")
		self.assertEqual(out["amount"], 30_000_000)
		self.assertIsNone(out["party_guess"])
		self.assertGreaterEqual(out["confidence"], 0.7)

	def test_thu_don_vi_m(self):
		out = parse_voucher_command_core("thu 5m từ công ty TNHH Alpha")
		self.assertEqual(out["voucher_kind"], "Phiếu thu")
		self.assertEqual(out["amount"], 5_000_000)
		self.assertEqual(out["party_guess"], "công ty TNHH Alpha")

	def test_chi_so_tron(self):
		out = parse_voucher_command_core("thu 3000000 của cty Beta")
		self.assertEqual(out["voucher_kind"], "Phiếu thu")
		self.assertEqual(out["amount"], 3_000_000)
		self.assertEqual(out["party_guess"], "cty Beta")

	def test_thanh_toan_khong_dau_cach(self):
		"""Động từ "thanh toán" + số phân tách bằng dấu phẩy kiểu US."""
		out = parse_voucher_command_core("thanh toán 74,200,000 cho Gỗ An Cường")
		self.assertEqual(out["voucher_kind"], "Phiếu chi")
		self.assertEqual(out["amount"], 74_200_000)
		self.assertEqual(out["party_guess"], "Gỗ An Cường")

	def test_tam_ung_nhan_vien(self):
		out = parse_voucher_command_core("tạm ứng 500 nghìn cho Nguyễn Văn A")
		self.assertEqual(out["voucher_kind"], "Phiếu chi")
		self.assertEqual(out["amount"], 500_000)
		self.assertEqual(out["party_guess"], "Nguyễn Văn A")

	def test_khong_ro_rang_confidence_thap(self):
		"""Câu không phải lệnh thu/chi → confidence thấp, không đoán bừa."""
		out = parse_voucher_command_core("hello world")
		self.assertIsNone(out["voucher_kind"])
		self.assertIsNone(out["amount"])
		self.assertLess(out["confidence"], 0.5)

	def test_thieu_so_tien_confidence_thap(self):
		out = parse_voucher_command_core("thu tiền khách hàng")
		self.assertEqual(out["voucher_kind"], "Phiếu thu")
		self.assertIsNone(out["amount"])
		self.assertLess(out["confidence"], 0.5)

	def test_chuoi_rong(self):
		out = parse_voucher_command_core("")
		self.assertIsNone(out["voucher_kind"])
		self.assertIsNone(out["amount"])
		self.assertEqual(out["confidence"], 0.0)

	def test_phieu_thu_tuong_minh(self):
		"""Nêu tên chứng từ tường minh dù động từ không đứng đầu câu."""
		out = parse_voucher_command_core("lập phiếu thu 10 triệu của Công ty CP Bắc Hà")
		self.assertEqual(out["voucher_kind"], "Phiếu thu")
		self.assertEqual(out["amount"], 10_000_000)
		self.assertEqual(out["party_guess"], "Công ty CP Bắc Hà")


if __name__ == "__main__":
	unittest.main()
