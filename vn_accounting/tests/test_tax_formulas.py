# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Unit test python thuần cho tax_formulas (03/TNDN + 05/QTT-TNCN) — không cần site Frappe.

Chạy: python -m unittest vn_accounting.tests.test_tax_formulas  (từ repo root)
hoặc: python -m pytest vn_accounting/tests/test_tax_formulas.py

Kiểm chứng công thức chỉ tiêu cốt lõi (DRAFT — cần kế toán trưởng đối chiếu Phụ lục gốc):
- 03/TNDN: [A1] = tổng thu nhập − tổng chi phí; [B]=[A1]+tăng−giảm; [C3]=[C1]−lỗ (≥0);
           [C4]=[C3]×thuế suất−miễn giảm−nộp nước ngoài (≥0); [C17]=[C4]−tạm nộp.
- 05/QTT-TNCN: [21] chênh lệch = [20] đã khấu trừ − đã nộp (tách phải nộp / nộp thừa).
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.vn_accounting.doctype.vietnam_tax_declaration.tax_formulas import (  # noqa: E402
	TNDN_DEFAULT_TAX_RATE,
	compute_tncn,
	compute_tndn,
)


class TestComputeTndn(unittest.TestCase):
	def test_happy_path_profit_20pct(self):
		# Thu nhập: 511=1.000.000, 515=0, 711=0 ; Chi phí: 632=600.000 -> LN=400.000
		r = compute_tndn(
			{
				"revenue_sales": 1_000_000,
				"cogs": 600_000,
			}
		)
		self.assertEqual(r["tndn_total_revenue"], 1_000_000.0)
		self.assertEqual(r["tndn_total_expense"], 600_000.0)
		self.assertEqual(r["a1"], 400_000.0)
		self.assertEqual(r["b_total"], 400_000.0)
		self.assertEqual(r["c1"], 400_000.0)
		self.assertEqual(r["c3"], 400_000.0)
		self.assertEqual(r["tax_rate"], TNDN_DEFAULT_TAX_RATE)
		# [C4] = 400.000 × 20% = 80.000
		self.assertEqual(r["c4"], 80_000.0)
		self.assertEqual(r["c17_payable"], 80_000.0)
		self.assertEqual(r["c17_overpaid"], 0.0)

	def test_all_revenue_and_expense_accounts_summed(self):
		r = compute_tndn(
			{
				"revenue_sales": 100,
				"revenue_financial": 10,
				"revenue_other": 5,
				"cogs": 40,
				"expense_financial": 3,
				"expense_selling": 7,
				"expense_admin": 8,
				"expense_other": 2,
			}
		)
		self.assertEqual(r["tndn_total_revenue"], 115.0)
		self.assertEqual(r["tndn_total_expense"], 60.0)
		self.assertEqual(r["a1"], 55.0)

	def test_adjustments_applied(self):
		# LN kế toán = 0; điều chỉnh tăng 100.000 (chi phí không được trừ) -> [B]=100.000
		r = compute_tndn(
			{
				"adjust_increase": 100_000,
				"adjust_decrease": 30_000,
			}
		)
		self.assertEqual(r["a1"], 0.0)
		self.assertEqual(r["b_total"], 70_000.0)
		self.assertEqual(r["c3"], 70_000.0)
		self.assertEqual(r["c4"], 14_000.0)  # 70.000 × 20%

	def test_loss_carried_capped_at_taxable_income(self):
		# TN chịu thuế 100.000, lỗ chuyển 300.000 -> chỉ trừ tối đa 100.000, [C3]=0
		r = compute_tndn(
			{
				"revenue_sales": 100_000,
				"loss_carried": 300_000,
			}
		)
		self.assertEqual(r["c1"], 100_000.0)
		self.assertEqual(r["loss_carried"], 100_000.0)
		self.assertEqual(r["c3"], 0.0)
		self.assertEqual(r["c4"], 0.0)

	def test_negative_profit_no_tax(self):
		# Lỗ kế toán -> TN tính thuế 0 (không âm), thuế 0
		r = compute_tndn(
			{
				"revenue_sales": 100_000,
				"cogs": 500_000,
			}
		)
		self.assertEqual(r["a1"], -400_000.0)
		self.assertEqual(r["c3"], 0.0)
		self.assertEqual(r["c4"], 0.0)

	def test_incentive_and_abroad_reduce_tax_not_below_zero(self):
		# [C3]=400.000 -> thuế thô 80.000; miễn giảm 50.000 + nộp nước ngoài 40.000 -> [C4]=0
		r = compute_tndn(
			{
				"revenue_sales": 400_000,
				"tax_incentive": 50_000,
				"tax_paid_abroad": 40_000,
			}
		)
		self.assertEqual(r["c4"], 0.0)

	def test_custom_tax_rate(self):
		r = compute_tndn({"revenue_sales": 1_000_000, "tax_rate": 15})
		self.assertEqual(r["tax_rate"], 15.0)
		self.assertEqual(r["c4"], 150_000.0)

	def test_provisional_overpaid(self):
		# [C4]=80.000, tạm nộp 100.000 -> nộp thừa 20.000
		r = compute_tndn({"revenue_sales": 400_000, "tax_provisional": 100_000})
		self.assertEqual(r["c4"], 80_000.0)
		self.assertEqual(r["c17_payable"], 0.0)
		self.assertEqual(r["c17_overpaid"], 20_000.0)

	def test_zero_and_none_safe(self):
		r = compute_tndn({})
		self.assertEqual(r["a1"], 0.0)
		self.assertEqual(r["c4"], 0.0)
		self.assertEqual(r["c17_payable"], 0.0)
		self.assertEqual(r["c17_overpaid"], 0.0)


class TestComputeTncn(unittest.TestCase):
	def test_still_payable(self):
		# Đã khấu trừ 10.000.000, đã nộp 8.000.000 -> còn phải nộp 2.000.000
		r = compute_tncn(
			{
				"total_individuals": 12,
				"total_income": 500_000_000,
				"total_tax_withheld": 10_000_000,
				"tax_declared_paid": 8_000_000,
			}
		)
		self.assertEqual(r["tncn_total_individuals"], 12)
		self.assertEqual(r["tncn_total_income"], 500_000_000.0)
		self.assertEqual(r["tncn_total_tax_withheld"], 10_000_000.0)
		self.assertEqual(r["tncn_still_payable"], 2_000_000.0)
		self.assertEqual(r["tncn_overpaid"], 0.0)

	def test_overpaid(self):
		# Đã khấu trừ 5.000.000, đã nộp 7.000.000 -> nộp thừa 2.000.000
		r = compute_tncn(
			{
				"total_tax_withheld": 5_000_000,
				"tax_declared_paid": 7_000_000,
			}
		)
		self.assertEqual(r["tncn_still_payable"], 0.0)
		self.assertEqual(r["tncn_overpaid"], 2_000_000.0)

	def test_balanced(self):
		r = compute_tncn({"total_tax_withheld": 3_000_000, "tax_declared_paid": 3_000_000})
		self.assertEqual(r["tncn_still_payable"], 0.0)
		self.assertEqual(r["tncn_overpaid"], 0.0)

	def test_individuals_coerced_to_int(self):
		r = compute_tncn({"total_individuals": "7"})
		self.assertEqual(r["tncn_total_individuals"], 7)
		self.assertIsInstance(r["tncn_total_individuals"], int)

	def test_empty_safe(self):
		r = compute_tncn({})
		self.assertEqual(r["tncn_total_individuals"], 0)
		self.assertEqual(r["tncn_total_income"], 0.0)
		self.assertEqual(r["tncn_still_payable"], 0.0)
		self.assertEqual(r["tncn_overpaid"], 0.0)


if __name__ == "__main__":
	unittest.main()
