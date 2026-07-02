# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT
"""Integration test — Tờ khai thuế GTGT 01/GTGT (nhóm 13 GTGT trong 07_Test_Cases.md).

Ma trận case BA -> hàm test:
- GTGT-01 Happy path: SI/PI có thuế -> lập tờ khai -> [25]/[35]/[36] đúng
          -> test_gtgt01_fetch_and_indicators
- GTGT-02 Thiếu kỳ tính thuế              -> test_gtgt02_missing_period_blocked
- GTGT-03 Bảng kê bán ra gom đúng [32]/[33]/[35] -> test_gtgt03_sales_register_10pct
- GTGT-04 Tờ khai đã nộp -> lập trùng kỳ bị chặn -> test_gtgt04_duplicate_period_blocked
- GTGT-05 Công thức tổng hợp [22][25][28-35][36][43]
          -> test_gtgt05_summary_formulas

Bám chỉ tiêu BA: [25]=[24]; [34]=[26]+[27]; [35]=[28]; [36]=[35]-[25];
[43]=[41]-[42]; [41]=max(-([36]-[22]+...),0). Dữ liệu: SI thuế ra 500.000,
PI thuế vào 600.000 (đồng bộ số minh họa GTGT-01/GTGT-05 của BA).

SKIP SẠCH trên máy trần: base.requires_site().
"""

import unittest

from vn_accounting.tests.integration.base import (  # noqa: E402
	VNIntegrationTestCase,
	requires_site,
)


def setUpModule():
	requires_site()


try:
	import frappe
	from frappe.utils import flt, getdate
except Exception:  # pragma: no cover
	frappe = None
	flt = getdate = None


class TestTaxDeclaration(VNIntegrationTestCase):
	YEAR = 2026
	MONTH = 6
	POSTING = "2026-06-15"

	# Số minh họa BA GTGT-01/05: mua vào chịu thuế 10% (thuế 600.000),
	# bán ra chịu thuế 10% (thuế 500.000).
	SALE_NET = 5_000_000
	SALE_VAT = 500_000
	PURCHASE_NET = 6_000_000
	PURCHASE_VAT = 600_000

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._ensure_masters()

	@classmethod
	def _ensure_masters(cls):
		# Customer / Supplier / Item tối thiểu cho SI/PI.
		if not frappe.db.exists("Customer", "VNIT-KH-01"):
			cg = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
			terr = frappe.db.get_value("Territory", {"is_group": 0}, "name")
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": "Khách hàng Test GTGT",
					"customer_group": cg,
					"territory": terr,
				}
			).insert(ignore_permissions=True, set_name="VNIT-KH-01")
		if not frappe.db.exists("Supplier", "VNIT-NCC-01"):
			sg = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
			frappe.get_doc(
				{
					"doctype": "Supplier",
					"supplier_name": "Nhà cung cấp Test GTGT",
					"supplier_group": sg,
				}
			).insert(ignore_permissions=True, set_name="VNIT-NCC-01")
		if not frappe.db.exists("Item", "VNIT-ITEM-01"):
			ig = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": "VNIT-ITEM-01",
					"item_name": "Hàng test GTGT",
					"item_group": ig,
					"stock_uom": "Nos",
					"is_stock_item": 0,
					"is_sales_item": 1,
					"is_purchase_item": 1,
				}
			).insert(ignore_permissions=True)

	def setUp(self):
		self._cleanup()

	def tearDown(self):
		frappe.db.rollback()

	def _cleanup(self):
		"""Hủy tờ khai + hóa đơn test của kỳ để idempotent."""
		for dt, flt_ in (
			("Vietnam Tax Declaration", {"company": self.company}),
			("Sales Invoice", {"company": self.company, "customer": "VNIT-KH-01"}),
			("Purchase Invoice", {"company": self.company, "supplier": "VNIT-NCC-01"}),
		):
			for name in frappe.get_all(dt, filters=flt_, pluck="name"):
				try:
					doc = frappe.get_doc(dt, name)
					doc.flags.ignore_permissions = True
					doc.flags.ignore_vn_books_closing = True
					if doc.docstatus == 1:
						doc.cancel()
					doc.delete(ignore_permissions=True)
				except Exception:
					pass
		frappe.db.commit()

	# ------------------------------------------------------------------
	def _make_sales_invoice(self):
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"company": self.company,
				"customer": "VNIT-KH-01",
				"posting_date": getdate(self.POSTING),
				"set_posting_time": 1,
				"due_date": getdate(self.POSTING),
				"items": [
					{
						"item_code": "VNIT-ITEM-01",
						"qty": 1,
						"rate": self.SALE_NET,
						"income_account": self.acc("511") or self.acc("5111"),
					}
				],
				"taxes": [
					{
						"charge_type": "Actual",
						"account_head": self.acc("33311") or self.acc("3331"),
						"description": "Thuế GTGT đầu ra 10%",
						"tax_amount": self.SALE_VAT,
					}
				],
			}
		)
		si.flags.ignore_vn_books_closing = True
		si.insert(ignore_permissions=True)
		si.submit()
		return si

	def _make_purchase_invoice(self):
		pi = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"company": self.company,
				"supplier": "VNIT-NCC-01",
				"posting_date": getdate(self.POSTING),
				"set_posting_time": 1,
				"bill_no": "HD-GTGT-TEST-001",
				"bill_date": getdate(self.POSTING),
				"items": [
					{
						"item_code": "VNIT-ITEM-01",
						"qty": 1,
						"rate": self.PURCHASE_NET,
						"expense_account": self.acc("642") or self.acc("6428"),
					}
				],
				"taxes": [
					{
						"charge_type": "Actual",
						"account_head": self.acc("1331") or self.acc("133"),
						"description": "Thuế GTGT đầu vào 10%",
						"add_deduct_tax": "Add",
						"category": "Total",
						"tax_amount": self.PURCHASE_VAT,
					}
				],
			}
		)
		pi.flags.ignore_vn_books_closing = True
		pi.insert(ignore_permissions=True)
		pi.submit()
		return pi

	def _new_declaration(self):
		doc = frappe.new_doc("Vietnam Tax Declaration")
		doc.company = self.company
		doc.declaration_type = "01/GTGT"
		doc.period_type = "Tháng"
		doc.fiscal_year_number = self.YEAR
		doc.period_number = self.MONTH
		return doc

	# ------------------------------------------------------------------
	# GTGT-01
	# ------------------------------------------------------------------
	def test_gtgt01_fetch_and_indicators(self):
		"""GTGT-01: SI/PI có thuế -> fetch -> [22][25][28-35] và [36]=[35]-[25]."""
		self._make_sales_invoice()
		self._make_purchase_invoice()
		frappe.db.commit()

		doc = self._new_declaration()
		doc.insert(ignore_permissions=True)
		doc.fetch_invoices()

		# [24]/[25]: thuế mua vào & được khấu trừ = 600.000
		self.assertEqual(flt(doc.ct24), float(self.PURCHASE_VAT))
		self.assertEqual(flt(doc.ct25), float(self.PURCHASE_VAT))
		# [23]: giá trị mua vào chưa thuế
		self.assertEqual(flt(doc.ct23), float(self.PURCHASE_NET))

		# [32]/[33]: bán ra nhóm 10% (thuế 500.000) ; [28]=[31]+[33]=500.000
		self.assertEqual(flt(doc.ct33), float(self.SALE_VAT))
		self.assertEqual(flt(doc.ct28), float(self.SALE_VAT))
		# [35]=[28]
		self.assertEqual(flt(doc.ct35), float(self.SALE_VAT))

		# [36]=[35]-[25] = 500.000 - 600.000 = -100.000
		self.assertEqual(flt(doc.ct36), float(self.SALE_VAT - self.PURCHASE_VAT))

	# ------------------------------------------------------------------
	# GTGT-02
	# ------------------------------------------------------------------
	def test_gtgt02_missing_period_blocked(self):
		"""GTGT-02: kỳ tính thuế không hợp lệ (period=0) -> chặn khi validate/fetch."""
		doc = self._new_declaration()
		doc.period_number = 0  # tháng 0 không hợp lệ
		with self.assertRaises(frappe.ValidationError):
			doc.insert(ignore_permissions=True)

	# ------------------------------------------------------------------
	# GTGT-03
	# ------------------------------------------------------------------
	def test_gtgt03_sales_register_10pct(self):
		"""GTGT-03: bảng kê bán ra gom hóa đơn 10% -> [32]=net, [33]=vat, [35] cộng đúng."""
		self._make_sales_invoice()
		frappe.db.commit()

		doc = self._new_declaration()
		doc.insert(ignore_permissions=True)
		doc.fetch_invoices()

		self.assertEqual(len(doc.sales_register), 1)
		self.assertEqual(flt(doc.ct32), float(self.SALE_NET))
		self.assertEqual(flt(doc.ct33), float(self.SALE_VAT))
		self.assertEqual(flt(doc.ct35), float(self.SALE_VAT))

	# ------------------------------------------------------------------
	# GTGT-04
	# ------------------------------------------------------------------
	def test_gtgt04_duplicate_period_blocked(self):
		"""GTGT-04: đã có tờ khai lần đầu cùng kỳ -> lập tờ khai lần đầu thứ 2 bị chặn."""
		doc1 = self._new_declaration()
		doc1.insert(ignore_permissions=True)
		doc1.submit()  # -> Đã nộp
		frappe.db.commit()

		doc2 = self._new_declaration()  # cũng is_first_time mặc định =1
		with self.assertRaises(frappe.ValidationError):
			doc2.insert(ignore_permissions=True)

	# ------------------------------------------------------------------
	# GTGT-05
	# ------------------------------------------------------------------
	def test_gtgt05_summary_formulas(self):
		"""GTGT-05: [34]=[26]+[27]; [36]=[35]-[25]; [43]=[41]-[42] và [41] chuyển kỳ."""
		self._make_sales_invoice()
		self._make_purchase_invoice()
		frappe.db.commit()

		doc = self._new_declaration()
		doc.insert(ignore_permissions=True)
		doc.fetch_invoices()

		# [34]=[26]+[27]
		self.assertEqual(flt(doc.ct34), flt(doc.ct26) + flt(doc.ct27))
		# [35]=[28]
		self.assertEqual(flt(doc.ct35), flt(doc.ct28))
		# [36]=[35]-[25]
		self.assertEqual(flt(doc.ct36), flt(doc.ct35) - flt(doc.ct25))

		# base = [36]-[22]+[37]-[38]-[39a] = -100.000 (âm) -> [41]=100.000, [40a]=0
		self.assertEqual(flt(doc.ct40a), 0.0)
		self.assertEqual(flt(doc.ct41), float(self.PURCHASE_VAT - self.SALE_VAT))
		# [43]=[41]-[42], [42]=0 -> [43]=[41]: thuế còn khấu trừ chuyển kỳ sau
		self.assertEqual(flt(doc.ct43), flt(doc.ct41) - flt(doc.ct42))
		self.assertEqual(flt(doc.ct43), float(self.PURCHASE_VAT - self.SALE_VAT))


if __name__ == "__main__":
	unittest.main()
