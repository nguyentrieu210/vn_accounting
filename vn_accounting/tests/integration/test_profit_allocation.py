# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT
"""Integration test — Kết chuyển lãi lỗ (nhóm 11 KC trong 07_Test_Cases.md).

Ma trận case BA -> hàm test:
- KC-01 Happy path: dựng số dư 5/6/7/8 -> kết chuyển -> JE cân, 911 về 0, 4212 đúng
        -> test_kc01_happy_path_balances_and_911_zero_and_4212
- KC-02 Chạy lần 2 cùng kỳ bị chặn (trùng kỳ)  -> test_kc02_second_run_same_period_blocked
- KC-03 Thiếu 'đến ngày'                        -> test_kc03_missing_dates_blocked
- KC-04 Kết chuyển vào kỳ đã khóa bị chặn       -> test_kc04_closed_period_blocked
- KC-05 (cho phép sửa tay grid trước lưu)       -> test_kc05_manual_edit_allowed

Số liệu bám tinh thần KC-01 (04_Accounting_Logic mục #6-10): TK đầu 5/7 -> Nợ TK/Có 911;
TK đầu 6/8 -> Nợ 911/Có TK; dòng cuối lãi Nợ 911/Có 4212, lỗ Nợ 4212/Có 911.
Dùng số tròn để assert chính xác thay vì số thật đã mask của BA.

SKIP SẠCH trên máy trần: base.requires_site().
"""

import unittest

from vn_accounting.tests.integration.base import (  # noqa: E402
	VNIntegrationTestCase,
	requires_site,
	set_closing_date,
)


def setUpModule():
	requires_site()


try:
	import frappe
	from frappe.utils import flt, getdate
except Exception:  # pragma: no cover
	frappe = None
	flt = getdate = None


class TestProfitAllocation(VNIntegrationTestCase):
	FROM_DATE = "2026-07-01"
	TO_DATE = "2026-07-31"

	# Số dư mục tiêu trong kỳ (đồng): doanh thu 515, chi phí 635/642.
	REVENUE_515 = 3_000_000  # Có 515 (doanh thu tài chính)
	EXPENSE_635 = 500_000   # Nợ 635
	EXPENSE_642 = 2_000_000  # Nợ 642
	# Lãi kỳ = 3.000.000 - (500.000 + 2.000.000) = 500.000 -> Nợ 911/Có 4212

	def setUp(self):
		# Bảo đảm không khóa sổ chặn seed/kết chuyển.
		self._unlock_if_needed()
		# Xóa các chứng từ kết chuyển đã submit của kỳ (idempotent giữa các lần chạy).
		self._cleanup_existing_vouchers()
		# Seed số dư 515/635/642 bằng 1 JE cân đối, đối ứng qua 111 (không kết chuyển).
		self._seed_pl_balances()

	def tearDown(self):
		frappe.db.rollback()
		self._unlock_if_needed()

	# ------------------------------------------------------------------
	# Helpers
	# ------------------------------------------------------------------
	def _unlock_if_needed(self):
		try:
			name = frappe.db.get_value(
				"Vietnam Books Closing Setting", {"company": self.company}
			)
			if name:
				doc = frappe.get_doc("Vietnam Books Closing Setting", name)
				if doc.closing_date:
					doc.unlock(reason="reset trước test KC")
					frappe.db.commit()
		except Exception:
			frappe.db.rollback()

	def _cleanup_existing_vouchers(self):
		for name in frappe.get_all(
			"Vietnam Profit Allocation Voucher",
			filters={"company": self.company, "docstatus": 1},
			pluck="name",
		):
			try:
				doc = frappe.get_doc("Vietnam Profit Allocation Voucher", name)
				doc.flags.ignore_permissions = True
				doc.cancel()
			except Exception:
				pass
		frappe.db.commit()

	def _seed_pl_balances(self):
		"""1 JE: Nợ 635+642, Có 515, chênh lệch đối ứng qua 111 để cân."""
		debit_total = self.EXPENSE_635 + self.EXPENSE_642
		credit_total = self.REVENUE_515
		rows = [
			{"account": self.acc("635"), "debit": self.EXPENSE_635},
			{"account": self.acc("642"), "debit": self.EXPENSE_642},
			{"account": self.acc("515"), "credit": self.REVENUE_515},
		]
		# Cân bằng phần dư qua tiền mặt 111.
		diff = debit_total - credit_total
		if diff > 0:
			rows.append({"account": self.acc("111"), "credit": diff})
		elif diff < 0:
			rows.append({"account": self.acc("111"), "debit": -diff})
		self.make_je(self.TO_DATE, rows, submit=True, ignore_closing=True)
		frappe.db.commit()

	def _new_voucher(self, to_date=None, from_date=None):
		doc = frappe.new_doc("Vietnam Profit Allocation Voucher")
		doc.company = self.company
		doc.from_date = getdate(from_date or self.FROM_DATE)
		doc.to_date = getdate(to_date or self.TO_DATE)
		doc.posting_date = getdate(to_date or self.TO_DATE)
		return doc

	def _fill_from_get_lines(self, doc):
		result = doc.get_allocation_lines()
		for line in result["lines"]:
			doc.append("allocations", line)
		return result

	# ------------------------------------------------------------------
	# KC-01
	# ------------------------------------------------------------------
	def test_kc01_happy_path_balances_and_911_zero_and_4212(self):
		"""KC-01: kết chuyển -> JE cân, 911 về 0, 4212 nhận đúng lãi kỳ."""
		doc = self._new_voucher()
		result = self._fill_from_get_lines(doc)

		# Site test dùng chung, ledger có thể đã có số dư 5/6/7/8 lũy kế từ lần
		# chạy trước -> KHÔNG hardcode theo hằng số seed. Kiểm nhất quán nội bộ:
		# seed của lần này ít nhất phải góp vào doanh thu/chi phí, và
		# lãi = doanh thu - chi phí (giá trị voucher tự tính).
		self.assertGreaterEqual(flt(result["total_income"]), float(self.REVENUE_515))
		self.assertGreaterEqual(
			flt(result["total_expense"]), float(self.EXPENSE_635 + self.EXPENSE_642)
		)
		self.assertAlmostEqual(
			flt(result["profit_amount"]),
			flt(result["total_income"]) - flt(result["total_expense"]),
			places=2,
		)
		expected_profit = flt(result["profit_amount"])

		doc.insert(ignore_permissions=True)
		doc.submit()
		frappe.db.commit()

		# JE sinh ra phải cân
		self.assertTrue(doc.journal_entry)
		je = frappe.get_doc("Journal Entry", doc.journal_entry)
		self.assertEqual(je.docstatus, 1)
		self.assertAlmostEqual(flt(je.total_debit), flt(je.total_credit), places=2)

		# 911 về 0 trong kỳ (tổng Nợ = tổng Có trên GL)
		acc_911 = self.acc("911")
		net_911 = frappe.db.sql(
			"""select ifnull(sum(debit),0)-ifnull(sum(credit),0)
			   from `tabGL Entry`
			   where is_cancelled=0 and company=%(c)s and account=%(a)s
			     and posting_date between %(f)s and %(t)s""",
			{"c": self.company, "a": acc_911, "f": self.FROM_DATE, "t": self.TO_DATE},
		)[0][0]
		self.assertEqual(flt(net_911), 0.0, "TK 911 phải về 0 sau kết chuyển")

		# 4212 nhận đúng lãi: lãi -> Có 4212 (net credit = expected_profit)
		acc_4212 = self.acc("4212")
		net_4212 = frappe.db.sql(
			"""select ifnull(sum(credit),0)-ifnull(sum(debit),0)
			   from `tabGL Entry`
			   where is_cancelled=0 and company=%(c)s and account=%(a)s
			     and voucher_no=%(v)s""",
			{"c": self.company, "a": acc_4212, "v": doc.journal_entry},
		)[0][0]
		self.assertEqual(
			flt(net_4212), float(expected_profit), "4212 phải nhận đúng lãi kỳ (ghi Có)"
		)

	# ------------------------------------------------------------------
	# KC-02
	# ------------------------------------------------------------------
	def test_kc02_second_run_same_period_blocked(self):
		"""KC-02: chứng từ kết chuyển thứ 2 cùng kỳ (đã submit) bị chặn trùng kỳ."""
		doc1 = self._new_voucher()
		self._fill_from_get_lines(doc1)
		doc1.insert(ignore_permissions=True)
		doc1.submit()
		frappe.db.commit()

		doc2 = self._new_voucher()
		# Dòng thủ công tối thiểu để qua validate lines (không cần khớp GL).
		doc2.append(
			"allocations",
			{
				"account": self.acc("515"),
				"balance": 1000,
				"debit_account": self.acc("515"),
				"credit_account": self.acc("911"),
				"remarks": "manual",
			},
		)
		with self.assertRaises(frappe.ValidationError):
			doc2.insert(ignore_permissions=True)

	# ------------------------------------------------------------------
	# KC-03
	# ------------------------------------------------------------------
	def test_kc03_missing_dates_blocked(self):
		"""KC-03: thiếu Từ ngày/Đến ngày -> get_allocation_lines & validate chặn."""
		doc = frappe.new_doc("Vietnam Profit Allocation Voucher")
		doc.company = self.company
		doc.to_date = None
		doc.from_date = None
		with self.assertRaises(frappe.ValidationError):
			doc.get_allocation_lines()

	# ------------------------------------------------------------------
	# KC-04
	# ------------------------------------------------------------------
	def test_kc04_closed_period_blocked(self):
		"""KC-04: kết chuyển vào kỳ đã khóa (posting_date ≤ khóa sổ) bị chặn khi submit."""
		doc = self._new_voucher()
		self._fill_from_get_lines(doc)
		doc.insert(ignore_permissions=True)
		# Khóa sổ tới cuối kỳ -> submit (before_cancel/validate hook trên voucher) chặn.
		set_closing_date(self.company, self.TO_DATE)
		with self.assertRaises(frappe.ValidationError):
			doc.submit()
		frappe.db.rollback()

	# ------------------------------------------------------------------
	# KC-05
	# ------------------------------------------------------------------
	def test_kc05_manual_edit_allowed(self):
		"""KC-05: cho phép sửa tay grid (xóa 1 dòng) trước khi lưu — không khóa cứng."""
		doc = self._new_voucher()
		result = self._fill_from_get_lines(doc)
		self.assertGreaterEqual(len(doc.allocations), 2)
		# Xóa dòng cuối (dòng chốt 4212) rồi vẫn insert được (draft, chưa submit).
		doc.allocations = doc.allocations[:-1]
		doc.insert(ignore_permissions=True)
		self.assertEqual(doc.docstatus, 0)
		self.assertTrue(len(doc.allocations) >= 1)
		frappe.db.rollback()


if __name__ == "__main__":
	unittest.main()
