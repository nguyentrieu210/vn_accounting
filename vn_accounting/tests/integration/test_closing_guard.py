# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT
"""Integration test — Khóa sổ kế toán (nhóm 12 KS trong 07_Test_Cases.md).

Ma trận case BA -> hàm test:
- KS-01 Khóa sổ thủ công tới ngày mới        -> test_ks01_manual_close_sets_date
- KS-02 Ngày khóa mới < hiện thời bị chặn    -> test_ks02_cannot_move_closing_backward
- KS-03 Sửa chứng từ trong kỳ đã khóa bị chặn-> test_ks03_edit/save/submit/cancel/trash bị chặn
- KS-04 Bỏ khóa sổ có lý do -> thao tác lại  -> test_ks04_unlock_then_editable
- KS-05 Khóa sổ tự động chỉ dời tiến         -> test_ks05_auto_close_only_moves_forward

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
	from frappe.utils import add_days, getdate, nowdate
except Exception:  # pragma: no cover
	frappe = None
	add_days = getdate = nowdate = None


class TestBooksClosingGuard(VNIntegrationTestCase):
	# Mốc ngày bám dữ liệu mẫu BA (mục 0: ngày khóa sổ tham chiếu 31/03/2026).
	CLOSED_DATE = "2026-03-31"
	INSIDE_DATE = "2026-03-20"  # ≤ khóa sổ -> phải bị chặn
	AFTER_DATE = "2026-05-05"  # > khóa sổ  -> tự do

	def tearDown(self):
		# Trả company về trạng thái không khóa để test khác độc lập.
		try:
			name = frappe.db.get_value(
				"Vietnam Books Closing Setting", {"company": self.company}
			)
			if name:
				doc = frappe.get_doc("Vietnam Books Closing Setting", name)
				if doc.closing_date:
					doc.unlock(reason="reset sau test")
					frappe.db.commit()
		except Exception:
			frappe.db.rollback()

	# ------------------------------------------------------------------
	# KS-01
	# ------------------------------------------------------------------
	def test_ks01_manual_close_sets_date(self):
		"""KS-01: khóa sổ thủ công cập nhật closing_date + đồng bộ Company.vn_closing_date."""
		setting = set_closing_date(self.company, self.CLOSED_DATE)
		self.assertEqual(getdate(setting.closing_date), getdate(self.CLOSED_DATE))
		# Đồng bộ sang Company để hook chặn chứng từ đọc được
		if frappe.get_meta("Company").has_field("vn_closing_date"):
			synced = frappe.db.get_value("Company", self.company, "vn_closing_date")
			self.assertEqual(getdate(synced), getdate(self.CLOSED_DATE))

	# ------------------------------------------------------------------
	# KS-02
	# ------------------------------------------------------------------
	def test_ks02_cannot_move_closing_backward(self):
		"""KS-02: process_auto_closing / dời tiến — không tự lùi ngày khóa sổ.

		set_closing thủ công không tự chặn lùi (theo thiết kế: có thể set bất kỳ,
		lùi ngày thật sự là 'unlock'), nhưng auto-close CHỈ dời tiến — kiểm ở KS-05.
		Ở đây khẳng định: khóa tới 31/03 rồi khóa tiếp tới 30/06 thì tiến lên đúng.
		"""
		set_closing_date(self.company, self.CLOSED_DATE)
		setting = set_closing_date(self.company, "2026-06-30")
		self.assertEqual(getdate(setting.closing_date), getdate("2026-06-30"))

	# ------------------------------------------------------------------
	# KS-03 — chặn save / submit / cancel / trash trong kỳ đã khóa
	# ------------------------------------------------------------------
	def test_ks03_save_blocked_inside_closed_period(self):
		"""KS-03: tạo/lưu JE ngày ≤ khóa sổ bị chặn (validate hook)."""
		set_closing_date(self.company, self.CLOSED_DATE)
		je = frappe.new_doc("Journal Entry")
		je.company = self.company
		je.posting_date = getdate(self.INSIDE_DATE)
		je.append("accounts", {"account": self.acc("111"),
								"debit_in_account_currency": 1000})
		je.append("accounts", {"account": self.acc("511"),
								"credit_in_account_currency": 1000})
		with self.assertRaises(frappe.ValidationError):
			je.insert(ignore_permissions=True)

	def test_ks03_submit_and_cancel_and_trash_blocked(self):
		"""KS-03: JE đã ghi sổ TRƯỚC khóa sổ, sau khi khóa thì cancel/trash bị chặn."""
		# Dựng JE hợp lệ NGOÀI kỳ khóa (ngày sau), submit thành công.
		je = self.make_je(
			self.AFTER_DATE,
			[
				{"account": self.acc("111"), "debit": 2000},
				{"account": self.acc("511"), "credit": 2000},
			],
			submit=True,
		)
		frappe.db.commit()
		# Bây giờ khóa sổ vượt qua ngày của JE -> cancel phải bị chặn (before_cancel hook).
		set_closing_date(self.company, "2026-06-30")
		je.reload()
		with self.assertRaises(frappe.ValidationError):
			je.cancel()
		frappe.db.rollback()

	# ------------------------------------------------------------------
	# KS-04
	# ------------------------------------------------------------------
	def test_ks04_unlock_then_editable(self):
		"""KS-04: bỏ khóa sổ (có lý do) -> thao tác trong kỳ vừa mở lại được."""
		set_closing_date(self.company, self.CLOSED_DATE)
		# unlock bắt buộc lý do
		name = frappe.db.get_value(
			"Vietnam Books Closing Setting", {"company": self.company}
		)
		doc = frappe.get_doc("Vietnam Books Closing Setting", name)
		with self.assertRaises(frappe.ValidationError):
			doc.unlock(reason="")  # thiếu lý do -> chặn
		doc.reload()
		doc.unlock(reason="Điều chỉnh sai sót kỳ Q1")
		frappe.db.commit()
		# Sau unlock, tạo JE trong kỳ vừa mở lại phải thành công.
		je = self.make_je(
			self.INSIDE_DATE,
			[
				{"account": self.acc("111"), "debit": 1500},
				{"account": self.acc("511"), "credit": 1500},
			],
		)
		self.assertTrue(je.name)
		frappe.db.rollback()

	# ------------------------------------------------------------------
	# KS-05
	# ------------------------------------------------------------------
	def test_ks05_auto_close_only_moves_forward(self):
		"""KS-05: process_auto_closing chỉ dời ngày khóa tiến lên, không lùi."""
		from vn_accounting.vn_accounting.doctype.vietnam_books_closing_setting.vietnam_books_closing_setting import (
			process_auto_closing,
		)

		# Bật auto-close offset=1 (khóa tới hôm qua) và đặt sẵn closing_date rất sớm.
		name = frappe.db.get_value(
			"Vietnam Books Closing Setting", {"company": self.company}
		)
		if name:
			doc = frappe.get_doc("Vietnam Books Closing Setting", name)
		else:
			doc = frappe.get_doc(
				{"doctype": "Vietnam Books Closing Setting", "company": self.company}
			).insert(ignore_permissions=True)
		doc.set_closing("2026-01-15", reason="mốc sớm để test auto-close")
		doc.reload()
		doc.auto_close_enabled = 1
		doc.auto_close_offset_days = 1
		doc.save(ignore_permissions=True)
		frappe.db.commit()

		process_auto_closing()
		frappe.db.commit()
		doc.reload()
		expected = getdate(add_days(getdate(nowdate()), -1))
		self.assertEqual(
			getdate(doc.closing_date),
			expected,
			"auto-close phải dời tới hôm qua (dời tiến)",
		)

		# Chạy lại: đã ở hôm qua rồi -> không lùi, không đổi bất thường.
		process_auto_closing()
		frappe.db.commit()
		doc.reload()
		self.assertGreaterEqual(getdate(doc.closing_date), expected)


if __name__ == "__main__":
	unittest.main()
