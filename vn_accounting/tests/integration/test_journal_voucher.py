# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT
"""Integration test — Chứng từ nghiệp vụ khác / Phiếu thu-chi (nhóm 10 NVK).

Ma trận case BA -> hàm test:
- NVK-01 Happy path JE cân, ghi sổ         -> test_nvk01_balanced_je_submits
- NVK-02 Tổng Nợ ≠ Tổng Có bị chặn         -> test_nvk02_unbalanced_blocked
- NVK-03 Thiếu diễn giải (dòng thiếu TK)   -> test_nvk03_missing_account_blocked
- NVK-04 Ngày ≤ khóa sổ bị chặn            -> test_nvk04_closed_period_blocked
- NVK-05 Naming PT-/PC- đúng series + cancel đảo GL
          -> test_nvk05_naming_series_pt_pc / test_nvk05_cancel_reverses_gl

Naming PT-/PC- bám setup/fields_cash_bank.py (series "PT-.#####", "PC-.#####"
gắn trên Journal Entry). Số tiền dùng NVK-01 minh họa BA: 5.500.000 (Nợ 6428/Có 331).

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


class TestJournalVoucher(VNIntegrationTestCase):
	POSTING = "2026-06-30"
	CLOSED = "2026-03-31"
	INSIDE = "2026-03-15"  # ≤ khóa sổ
	AMOUNT = 5_500_000

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Bảo đảm series PT-/PC- có trên site.
		try:
			from vn_accounting.setup.fields_cash_bank import ensure_naming_series

			ensure_naming_series()
			frappe.db.commit()
		except Exception:
			frappe.db.rollback()

	def setUp(self):
		self._unlock()

	def tearDown(self):
		frappe.db.rollback()
		self._unlock()

	def _unlock(self):
		try:
			name = frappe.db.get_value(
				"Vietnam Books Closing Setting", {"company": self.company}
			)
			if name:
				doc = frappe.get_doc("Vietnam Books Closing Setting", name)
				if doc.closing_date:
					doc.unlock(reason="reset test NVK")
					frappe.db.commit()
		except Exception:
			frappe.db.rollback()

	# ------------------------------------------------------------------
	# NVK-01
	# ------------------------------------------------------------------
	def test_nvk01_balanced_je_submits(self):
		"""NVK-01: JE Nợ 6428/Có 331 5.500.000 cân đối -> ghi sổ thành công."""
		je = self.make_je(
			self.POSTING,
			[
				{"account": self.acc("6428") or self.acc("642"), "debit": self.AMOUNT},
				{
					"account": self.acc("331"),
					"credit": self.AMOUNT,
					"party_type": "Supplier",
					"party": self._any_supplier(),
				},
			],
			user_remark="Chi phí thuê nhà tháng 6/2026",
			submit=True,
		)
		frappe.db.commit()
		self.assertEqual(je.docstatus, 1)
		self.assertAlmostEqual(flt(je.total_debit), flt(je.total_credit), places=2)
		self.assertEqual(flt(je.total_debit), float(self.AMOUNT))
		frappe.db.rollback()

	# ------------------------------------------------------------------
	# NVK-02
	# ------------------------------------------------------------------
	def test_nvk02_unbalanced_blocked(self):
		"""NVK-02: Tổng Nợ ≠ Tổng Có -> Frappe chặn khi lưu/ghi sổ."""
		je = frappe.new_doc("Journal Entry")
		je.company = self.company
		je.posting_date = getdate(self.POSTING)
		# TK không yêu cầu đối tượng (6428 chi phí, 111 tiền mặt) để lỗi DUY NHẤT
		# là mất cân đối, không phải thiếu Party của TK công nợ 331.
		je.append("accounts", {"account": self.acc("6428") or self.acc("642"),
								"debit_in_account_currency": 5_500_000})
		je.append("accounts", {"account": self.acc("111"),
								"credit_in_account_currency": 5_000_000})
		# Bọc cả insert lẫn submit: ERPNext chặn mất cân đối ở validate (lúc lưu)
		# nhưng không phụ thuộc điểm chặn — miễn là bị chặn.
		with self.assertRaises(frappe.ValidationError):
			je.insert(ignore_permissions=True)
			je.submit()
		frappe.db.rollback()

	# ------------------------------------------------------------------
	# NVK-03
	# ------------------------------------------------------------------
	def test_nvk03_missing_account_blocked(self):
		"""NVK-03: dòng hạch toán thiếu tài khoản -> chặn khi lưu."""
		je = frappe.new_doc("Journal Entry")
		je.company = self.company
		je.posting_date = getdate(self.POSTING)
		# account="" (không phải None) để kích hoạt kiểm tra trường bắt buộc sạch
		# (MandatoryError ⊂ ValidationError); None sẽ ném TypeError ở bước ghép tên TK.
		je.append("accounts", {"account": "", "debit_in_account_currency": 1000})
		je.append("accounts", {"account": self.acc("511"),
								"credit_in_account_currency": 1000})
		with self.assertRaises(frappe.ValidationError):
			je.insert(ignore_permissions=True)
		frappe.db.rollback()

	# ------------------------------------------------------------------
	# NVK-04
	# ------------------------------------------------------------------
	def test_nvk04_closed_period_blocked(self):
		"""NVK-04: JE ngày ≤ khóa sổ (bằng ngày khóa cũng chặn) -> validate hook chặn."""
		set_closing_date(self.company, self.CLOSED)
		je = frappe.new_doc("Journal Entry")
		je.company = self.company
		je.posting_date = getdate(self.INSIDE)
		je.append("accounts", {"account": self.acc("6428") or self.acc("642"),
								"debit_in_account_currency": 1000})
		je.append("accounts", {"account": self.acc("511"),
								"credit_in_account_currency": 1000})
		with self.assertRaises(frappe.ValidationError):
			je.insert(ignore_permissions=True)
		frappe.db.rollback()

	# ------------------------------------------------------------------
	# NVK-05 — naming PT-/PC-
	# ------------------------------------------------------------------
	def test_nvk05_naming_series_pt(self):
		"""NVK-05: Phiếu thu dùng series PT- -> name bắt đầu 'PT-'."""
		je = self.make_je(
			self.POSTING,
			[
				{"account": self.acc("111"), "debit": 1_010_000},
				{"account": self.acc("511"), "credit": 1_010_000},
			],
			voucher_type="Cash Entry",
			naming_series="PT-.#####",
			submit=True,
		)
		frappe.db.commit()
		self.assertTrue(
			je.name.startswith("PT-"), "Phiếu thu phải đánh số series PT-, got %s" % je.name
		)
		frappe.db.rollback()

	def test_nvk05_naming_series_pc(self):
		"""NVK-05: Phiếu chi dùng series PC- -> name bắt đầu 'PC-'."""
		je = self.make_je(
			self.POSTING,
			[
				{
					"account": self.acc("331"),
					"debit": 5_500_000,
					"party_type": "Supplier",
					"party": self._any_supplier(),
				},
				{"account": self.acc("111"), "credit": 5_500_000},
			],
			voucher_type="Cash Entry",
			naming_series="PC-.#####",
			submit=True,
		)
		frappe.db.commit()
		self.assertTrue(
			je.name.startswith("PC-"), "Phiếu chi phải đánh số series PC-, got %s" % je.name
		)
		frappe.db.rollback()

	def test_nvk05_cancel_reverses_gl(self):
		"""NVK-05: cancel JE đã ghi sổ -> GL Entry đảo (net theo voucher = 0)."""
		acc_debit = self.acc("6428") or self.acc("642")
		je = self.make_je(
			self.POSTING,
			[
				{"account": acc_debit, "debit": self.AMOUNT},
				{
					"account": self.acc("331"),
					"credit": self.AMOUNT,
					"party_type": "Supplier",
					"party": self._any_supplier(),
				},
			],
			submit=True,
		)
		frappe.db.commit()

		# Sau submit: có GL Entry chưa hủy
		active = frappe.db.count(
			"GL Entry", {"voucher_no": je.name, "is_cancelled": 0}
		)
		self.assertTrue(active >= 2)

		je.reload()
		je.cancel()
		frappe.db.commit()

		# Sau cancel: tổng debit-credit của mọi GL (kể cả đảo) theo voucher = 0
		net = frappe.db.sql(
			"""select ifnull(sum(debit),0)-ifnull(sum(credit),0)
			   from `tabGL Entry` where voucher_no=%(v)s""",
			{"v": je.name},
		)[0][0]
		self.assertEqual(flt(net), 0.0, "Cancel phải đảo GL: net Nợ-Có = 0")
		frappe.db.rollback()

	# ------------------------------------------------------------------
	def _any_supplier(self):
		name = frappe.db.get_value("Supplier", {}, "name")
		if not name:
			sg = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
			doc = frappe.get_doc(
				{
					"doctype": "Supplier",
					"supplier_name": "NCC Test NVK",
					"supplier_group": sg,
				}
			).insert(ignore_permissions=True)
			name = doc.name
		return name


if __name__ == "__main__":
	unittest.main()
