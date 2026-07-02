# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Unit test python thuần cho helper của api/dashboard.py — KHÔNG cần site Frappe.

Chạy: cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_api_dashboard_helpers -v
hoặc: python -m pytest vn_accounting/tests/test_api_dashboard_helpers.py
"""

import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.api.dashboard import (  # noqa: E402
	AGING_BUCKET_LABELS,
	aging_bucket_index,
	build_insights,
	classify_expense_group,
	compute_delta_pct,
	month_bounds_series,
	month_end,
	month_key,
	month_label,
	month_start,
	previous_period,
	vi_short,
)


class TestMonthHelpers(unittest.TestCase):
	"""Tách tháng: đầu/cuối tháng, khóa nhóm, nhãn VN, chuỗi 12 tháng."""

	def test_month_start_end(self):
		self.assertEqual(month_start(date(2026, 7, 15)), date(2026, 7, 1))
		self.assertEqual(month_end(date(2026, 7, 15)), date(2026, 7, 31))
		self.assertEqual(month_end(date(2026, 2, 10)), date(2026, 2, 28))
		# Năm nhuận
		self.assertEqual(month_end(date(2028, 2, 1)), date(2028, 2, 29))

	def test_month_helpers_accept_string(self):
		self.assertEqual(month_start("2026-07-15"), date(2026, 7, 1))
		self.assertEqual(month_key("2026-07-15"), "2026-07")

	def test_month_label_vietnamese(self):
		self.assertEqual(month_label(date(2025, 7, 31)), "T7/2025")
		self.assertEqual(month_label(date(2026, 12, 1)), "T12/2026")

	def test_month_key_matches_sql_date_format(self):
		self.assertEqual(month_key(date(2026, 1, 9)), "2026-01")

	def test_month_bounds_series_12_months(self):
		bounds = month_bounds_series(date(2026, 7, 2), 12)
		self.assertEqual(len(bounds), 12)
		# Tháng xa nhất: 8/2025; tháng cuối: tháng chứa anchor
		self.assertEqual(bounds[0], (date(2025, 8, 1), date(2025, 8, 31)))
		self.assertEqual(bounds[-1], (date(2026, 7, 1), date(2026, 7, 31)))
		# Tăng dần, liền mạch không hở tháng
		for (prev_start, prev_end), (cur_start, _cur_end) in zip(bounds, bounds[1:]):
			self.assertLess(prev_end, cur_start)
			self.assertEqual(month_key(prev_end), month_key(prev_start))

	def test_month_bounds_series_crosses_year(self):
		bounds = month_bounds_series(date(2026, 1, 15), 3)
		self.assertEqual([b[0] for b in bounds], [date(2025, 11, 1), date(2025, 12, 1), date(2026, 1, 1)])


class TestPreviousPeriod(unittest.TestCase):
	"""Kỳ trước liền kề cùng độ dài."""

	def test_full_month(self):
		prev_from, prev_to = previous_period(date(2026, 7, 1), date(2026, 7, 31))
		self.assertEqual(prev_to, date(2026, 6, 30))
		self.assertEqual(prev_from, date(2026, 5, 31))
		# Cùng độ dài (số ngày)
		self.assertEqual((prev_to - prev_from).days, 30)

	def test_single_day(self):
		prev_from, prev_to = previous_period("2026-07-02", "2026-07-02")
		self.assertEqual((prev_from, prev_to), (date(2026, 7, 1), date(2026, 7, 1)))

	def test_quarter(self):
		prev_from, prev_to = previous_period(date(2026, 4, 1), date(2026, 6, 30))
		self.assertEqual(prev_to, date(2026, 3, 31))
		self.assertEqual((prev_to - prev_from).days, (date(2026, 6, 30) - date(2026, 4, 1)).days)


class TestComputeDeltaPct(unittest.TestCase):
	"""delta_pct so với kỳ trước — null khi không có dữ liệu."""

	def test_increase(self):
		self.assertEqual(compute_delta_pct(110.0, 100.0), 10.0)

	def test_decrease(self):
		self.assertEqual(compute_delta_pct(90.0, 100.0), -10.0)

	def test_rounding_one_decimal(self):
		self.assertEqual(compute_delta_pct(112.44, 100.0), 12.4)

	def test_no_prev_data_returns_none(self):
		self.assertIsNone(compute_delta_pct(100.0, None, has_prev_data=False))
		self.assertIsNone(compute_delta_pct(100.0, 50.0, has_prev_data=False))

	def test_prev_zero_returns_none(self):
		self.assertIsNone(compute_delta_pct(100.0, 0.0))

	def test_negative_previous_uses_abs(self):
		# Từ -100 lên -50: cải thiện 50%
		self.assertEqual(compute_delta_pct(-50.0, -100.0), 50.0)


class TestAgingBucket(unittest.TestCase):
	"""Bucket tuổi nợ 4 mức: Trong hạn / 1-30 / 31-60 / >60."""

	AS_OF = date(2026, 7, 2)

	def test_labels_has_4_buckets(self):
		self.assertEqual(len(AGING_BUCKET_LABELS), 4)
		self.assertEqual(AGING_BUCKET_LABELS[0], "Trong hạn")

	def test_not_due_yet(self):
		self.assertEqual(aging_bucket_index(date(2026, 7, 10), self.AS_OF), 0)

	def test_due_today_is_in_terms(self):
		self.assertEqual(aging_bucket_index(self.AS_OF, self.AS_OF), 0)

	def test_no_due_date_is_in_terms(self):
		self.assertEqual(aging_bucket_index(None, self.AS_OF), 0)

	def test_overdue_1_day(self):
		self.assertEqual(aging_bucket_index(date(2026, 7, 1), self.AS_OF), 1)

	def test_overdue_30_days(self):
		self.assertEqual(aging_bucket_index(date(2026, 6, 2), self.AS_OF), 1)

	def test_overdue_31_days(self):
		self.assertEqual(aging_bucket_index(date(2026, 6, 1), self.AS_OF), 2)

	def test_overdue_60_days(self):
		self.assertEqual(aging_bucket_index(date(2026, 5, 3), self.AS_OF), 2)

	def test_overdue_61_days(self):
		self.assertEqual(aging_bucket_index(date(2026, 5, 2), self.AS_OF), 3)

	def test_accepts_string_dates(self):
		self.assertEqual(aging_bucket_index("2026-05-01", "2026-07-02"), 3)


class TestViShort(unittest.TestCase):
	"""Rút gọn tiền kiểu VN khớp viShort của FE."""

	def test_billion(self):
		self.assertEqual(vi_short(2_520_000_000), "2,52 tỷ")

	def test_million(self):
		self.assertEqual(vi_short(320_500_000), "320,5tr")

	def test_small_grouped_with_dots(self):
		self.assertEqual(vi_short(950_000), "950.000")

	def test_negative_small_wrapped_in_parens(self):
		self.assertEqual(vi_short(-950_000), "(950.000)")

	def test_negative_billion_keeps_sign(self):
		self.assertEqual(vi_short(-1_500_000_000), "-1,50 tỷ")

	def test_zero(self):
		self.assertEqual(vi_short(0), "0")


class TestClassifyExpenseGroup(unittest.TestCase):
	"""Nhóm chi phí donut: 632/641/642/635/811, còn lại None."""

	def test_known_groups(self):
		self.assertEqual(classify_expense_group("632"), "632")
		self.assertEqual(classify_expense_group("6321"), "632")
		self.assertEqual(classify_expense_group("6411"), "641")
		self.assertEqual(classify_expense_group("6428"), "642")
		self.assertEqual(classify_expense_group("635"), "635")
		self.assertEqual(classify_expense_group("8111"), "811")

	def test_other_expense_accounts_return_none(self):
		self.assertIsNone(classify_expense_group("621"))
		self.assertIsNone(classify_expense_group("821"))
		self.assertIsNone(classify_expense_group(""))
		self.assertIsNone(classify_expense_group(None))


class TestBuildInsights(unittest.TestCase):
	"""Nhận định rule-based: đúng 3 mục, tiếng Việt, nói đúng khi thiếu dữ liệu."""

	def test_returns_3_items_with_titles(self):
		insights = build_insights({"revenue": 100e6, "expense": 80e6}, {"revenue": 90e6, "expense": 70e6})
		self.assertEqual(len(insights), 3)
		self.assertEqual([i["title"] for i in insights], ["Doanh thu", "Chi phí", "Lợi nhuận & công nợ"])
		for item in insights:
			self.assertTrue(item["text"])

	def test_revenue_increase_mentioned(self):
		insights = build_insights({"revenue": 110e6, "expense": 0}, {"revenue": 100e6, "expense": 0})
		self.assertIn("tăng 10,0%", insights[0]["text"])

	def test_revenue_decrease_mentioned(self):
		insights = build_insights({"revenue": 90e6, "expense": 0}, {"revenue": 100e6, "expense": 0})
		self.assertIn("giảm 10,0%", insights[0]["text"])

	def test_no_data_at_all_says_so(self):
		insights = build_insights({"revenue": 0, "expense": 0}, None)
		self.assertIn("Chưa có dữ liệu doanh thu", insights[0]["text"])
		self.assertIn("chưa tính được lợi nhuận", insights[2]["text"])

	def test_no_prev_period_says_cannot_compare(self):
		insights = build_insights({"revenue": 50e6, "expense": 30e6}, None)
		self.assertIn("chưa có dữ liệu kỳ trước", insights[0]["text"])

	def test_expense_growing_faster_than_revenue_warns(self):
		insights = build_insights(
			{"revenue": 105e6, "expense": 120e6}, {"revenue": 100e6, "expense": 100e6}
		)
		self.assertIn("nhanh hơn doanh thu", insights[1]["text"])

	def test_loss_reported(self):
		insights = build_insights({"revenue": 50e6, "expense": 80e6}, None)
		self.assertIn("lỗ", insights[2]["text"].lower())

	def test_overdue_receivable_reported_with_pct(self):
		insights = build_insights(
			{"revenue": 100e6, "expense": 80e6},
			{"revenue": 100e6, "expense": 80e6},
			receivable_total=200e6,
			receivable_overdue=50e6,
		)
		self.assertIn("quá hạn", insights[2]["text"])
		self.assertIn("25%", insights[2]["text"])

	def test_all_receivable_in_terms(self):
		insights = build_insights(
			{"revenue": 100e6, "expense": 80e6}, None, receivable_total=200e6, receivable_overdue=0
		)
		self.assertIn("trong hạn", insights[2]["text"])


if __name__ == "__main__":
	unittest.main()
