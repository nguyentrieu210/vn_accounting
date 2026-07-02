# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT
"""Integration test — provision Company TT99 (idempotent + COA đúng số hiệu).

Bám mã case BA: provision không có nhóm test case riêng trong 07_Test_Cases.md
(là hạ tầng dựng company), nhưng phục vụ tiền đề cho MH-01/BH-01/NVK/KC/GTGT —
mọi case đều giả định COA TT99 đã áp đúng (mục 0 Quy ước chung + provision.py).

SKIP SẠCH trên máy trần: xem base.requires_site().
"""

import unittest

from vn_accounting.tests.integration.base import (  # noqa: E402
	TEST_ABBR,
	TEST_COMPANY,
	load_coa_numbers,
	requires_site,
)


def setUpModule():
	requires_site()


# Import provision ở cấp module là an toàn: provision.py chỉ `import frappe`
# và `from frappe.utils import getdate` — cả 2 tồn tại khi đã qua requires_site().
try:
	import frappe
	from vn_accounting import provision
except Exception:  # pragma: no cover - máy trần; setUpModule đã SkipTest trước khi chạy
	frappe = None
	provision = None


class TestProvisionIdempotent(unittest.TestCase):
	"""provision_site chạy 2 lần không nhân đôi COA/company/fiscal year."""

	def test_provision_twice_is_idempotent(self):
		"""Tiền đề cho toàn bộ case: gọi provision_site 2 lần cho cùng company
		phải cho cùng số Account, không sinh Company/Fiscal Year trùng."""
		first = provision.provision_site(TEST_COMPANY, TEST_ABBR)
		frappe.db.commit()
		second = provision.provision_site(TEST_COMPANY, TEST_ABBR)
		frappe.db.commit()

		self.assertEqual(first["company"], second["company"])
		self.assertEqual(first["fiscal_year"], second["fiscal_year"])
		# Không nhân đôi COA
		self.assertEqual(
			first["accounts_created"],
			second["accounts_created"],
			"provision_site lần 2 làm thay đổi số lượng Account (nhân đôi COA)",
		)
		# Company chỉ 1 bản ghi
		self.assertEqual(frappe.db.count("Company", {"name": TEST_COMPANY}), 1)

	def test_no_duplicate_naming_or_fiscal_year(self):
		"""Chạy lại provision không tạo Fiscal Year trùng cho cùng kỳ."""
		result = provision.provision_site(TEST_COMPANY, TEST_ABBR)
		frappe.db.commit()
		fy = result["fiscal_year"]
		self.assertEqual(frappe.db.count("Fiscal Year", {"name": fy}), 1)


class TestCoaAppliedFromJson(unittest.TestCase):
	"""COA áp đúng số TK đọc từ data/vn_tt99_coa.json."""

	@classmethod
	def setUpClass(cls):
		provision.provision_site(TEST_COMPANY, TEST_ABBR)
		frappe.db.commit()
		cls.json_numbers = load_coa_numbers()

	def _company_numbers(self):
		rows = frappe.get_all(
			"Account",
			filters={"company": TEST_COMPANY},
			fields=["account_number"],
		)
		return {str(r.account_number) for r in rows if r.account_number}

	def test_key_accounts_present(self):
		"""Các TK lõi mà case MH/BH/NVK/KC/GTGT đụng tới phải tồn tại trong company."""
		company_numbers = self._company_numbers()
		# 111/131/156/1331/331/632/5111/33311/911/4212/6428/515/635 ...
		required = ["111", "131", "156", "133", "331", "632", "511", "711",
					"642", "635", "515", "811", "911", "421"]
		missing = [n for n in required if n not in company_numbers]
		self.assertEqual(missing, [], "COA company thiếu TK lõi: %s" % missing)

	def test_json_numbers_are_subset_of_company(self):
		"""Mọi account_number khai báo trong JSON phải hiện diện trong company sau provision.

		(ERPNext có thể sinh thêm vài TK hệ thống, nên chỉ kiểm chiều JSON ⊆ company.)
		"""
		company_numbers = self._company_numbers()
		missing = sorted(self.json_numbers - company_numbers)
		self.assertEqual(
			missing,
			[],
			"COA đã provision thiếu %d số TK khai trong JSON: %s"
			% (len(missing), missing[:20]),
		)

	def test_911_and_4212_are_ledger(self):
		"""911 và 4212 phải là ledger (is_group=0) để kết chuyển lãi lỗ dùng được."""
		for number in ("911", "4212"):
			name = frappe.db.get_value(
				"Account",
				{"company": TEST_COMPANY, "account_number": number, "is_group": 0},
				"name",
			)
			self.assertTrue(name, "TK %s phải tồn tại dạng ledger trong company" % number)


if __name__ == "__main__":
	unittest.main()
