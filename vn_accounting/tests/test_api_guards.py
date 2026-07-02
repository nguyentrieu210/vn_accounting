# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Unit test thuần Python cho lõi guard phân quyền API (api/guards.py).

Chạy KHÔNG cần site/bench Frappe (guards.py guard import frappe):
	cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_api_guards -v
hoặc:
	python -m pytest vn_accounting/tests/test_api_guards.py
"""

import os
import sys
import unittest

# Cho phép chạy trực tiếp file test mà không cần cài package
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from vn_accounting.api.guards import (  # noqa: E402
	ACCOUNTING_BASE_ROLES,
	VN_ROLE_PREFIX,
	has_accounting_read,
	is_accounting_read_role,
	is_company_allowed,
)

# 9 role kế toán VN của app (khớp setup/roles.py — không import được trực tiếp
# vì setup/roles.py import frappe không guard)
VN_ROLES = [
	"Vietnam Chief Accountant",
	"Vietnam General Accountant",
	"Vietnam Cash Accountant",
	"Vietnam Bank Accountant",
	"Vietnam Purchase Accountant",
	"Vietnam Sales Accountant",
	"Vietnam Tax Accountant",
	"Vietnam Cashier",
	"Vietnam Storekeeper",
]


class TestIsAccountingReadRole(unittest.TestCase):
	"""Phân loại TỪNG role: role nào được xem số liệu kế toán."""

	def test_base_roles_allowed(self):
		for role in ("Administrator", "System Manager", "Accounts Manager", "Accounts User"):
			self.assertTrue(is_accounting_read_role(role), role)
			self.assertIn(role, ACCOUNTING_BASE_ROLES)

	def test_all_9_vn_roles_allowed(self):
		self.assertEqual(len(VN_ROLES), 9)
		for role in VN_ROLES:
			self.assertTrue(role.startswith(VN_ROLE_PREFIX), role)
			self.assertTrue(is_accounting_read_role(role), role)

	def test_site_added_vietnam_role_allowed(self):
		# Cùng ngữ nghĩa LIKE 'Vietnam %' của api/permissions.py._vn_roles()
		self.assertTrue(is_accounting_read_role("Vietnam Internal Auditor"))

	def test_common_non_accounting_roles_denied(self):
		for role in (
			"Guest",
			"All",
			"Employee",
			"Sales User",
			"Purchase User",
			"Stock User",
			"HR Manager",
			"Website Manager",
			"Customer",
			"Supplier",
		):
			self.assertFalse(is_accounting_read_role(role), role)

	def test_prefix_must_have_name_after(self):
		# "Vietnam " trần (chỉ tiền tố) và "Vietnam" (không dấu cách) đều bị từ chối
		self.assertFalse(is_accounting_read_role("Vietnam "))
		self.assertFalse(is_accounting_read_role("Vietnam"))

	def test_lookalike_prefix_denied(self):
		# "Vietnamese ..." không phải tiền tố "Vietnam " (thiếu dấu cách đúng chỗ)
		self.assertFalse(is_accounting_read_role("Vietnamese Accountant"))

	def test_case_sensitive_like_frappe_role_names(self):
		self.assertFalse(is_accounting_read_role("vietnam cash accountant"))
		self.assertFalse(is_accounting_read_role("system manager"))

	def test_empty_and_non_string_denied(self):
		self.assertFalse(is_accounting_read_role(""))
		self.assertFalse(is_accounting_read_role(None))
		self.assertFalse(is_accounting_read_role(123))


class TestHasAccountingRead(unittest.TestCase):
	"""Xét CẢ danh sách role của user (như frappe.get_roles trả về)."""

	def test_one_matching_role_is_enough(self):
		self.assertTrue(has_accounting_read(["All", "Guest", "Vietnam Cashier"]))
		self.assertTrue(has_accounting_read(["Employee", "Accounts User"]))

	def test_typical_logged_in_non_accounting_user_denied(self):
		# User thường sau đăng nhập: chỉ All + Guest (+ role ngoài kế toán)
		self.assertFalse(has_accounting_read(["All", "Guest"]))
		self.assertFalse(has_accounting_read(["All", "Guest", "Employee", "Sales User"]))

	def test_empty_or_none_denied(self):
		self.assertFalse(has_accounting_read([]))
		self.assertFalse(has_accounting_read(None))
		self.assertFalse(has_accounting_read(()))

	def test_accepts_any_iterable(self):
		self.assertTrue(has_accounting_read(("System Manager",)))
		self.assertTrue(has_accounting_read({"Vietnam Chief Accountant"}))


class TestIsCompanyAllowed(unittest.TestCase):
	"""Đối chiếu company với danh sách company user được phép (User Permission)."""

	def test_company_in_allowed_list(self):
		self.assertTrue(is_company_allowed("Công ty A", ["Công ty A", "Công ty B"]))

	def test_company_not_in_allowed_list(self):
		self.assertFalse(is_company_allowed("Công ty C", ["Công ty A", "Công ty B"]))

	def test_empty_company_denied(self):
		# Endpoint đọc theo company bắt buộc truyền company — rỗng/None đều chặn
		self.assertFalse(is_company_allowed("", ["Công ty A"]))
		self.assertFalse(is_company_allowed(None, ["Công ty A"]))

	def test_empty_allowed_list_denied(self):
		# User không được phép company nào (User Permission chặn hết / mất quyền read)
		self.assertFalse(is_company_allowed("Công ty A", []))
		self.assertFalse(is_company_allowed("Công ty A", None))

	def test_exact_match_case_sensitive(self):
		self.assertFalse(is_company_allowed("công ty a", ["Công ty A"]))
		self.assertFalse(is_company_allowed("Công ty A ", ["Công ty A"]))


class TestModulesImportWithoutFrappe(unittest.TestCase):
	"""Các module API đã gắn guard vẫn import được ngoài bench (frappe=None)."""

	def test_import_guarded_modules(self):
		import vn_accounting.api.ai  # noqa: F401
		import vn_accounting.api.dashboard  # noqa: F401
		import vn_accounting.api.guards  # noqa: F401


if __name__ == "__main__":
	unittest.main()
