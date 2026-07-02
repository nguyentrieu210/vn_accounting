# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT
"""Nền tảng chung cho integration test vn_accounting — skip-guard + provision rút gọn.

QUY TẮC SKIP-GUARD (làm sai là phá 198 test xanh trên máy trần):
- Mọi `import frappe` / `from frappe...` ở đây bọc trong try/except; thất bại thì
  đặt cờ `_IMPORT_ERROR` và các tên frappe = None. Module vẫn import được.
- `FrappeTestCase` import guarded; khi không có frappe thì fallback về
  `unittest.TestCase` để lớp con `VNIntegrationTestCase` vẫn định nghĩa được
  (không NameError lúc collection), nhưng setUpModule/requires_site sẽ SkipTest
  TRƯỚC khi bất kỳ test nào chạm frappe.
- `requires_site()` SkipTest khi: (a) import frappe thất bại, HOẶC (b) có frappe
  nhưng KHÔNG có site context (getattr(frappe.local, "site", None) rỗng).

Mỗi module test integration:
    from vn_accounting.tests.integration.base import (
        requires_site, VNIntegrationTestCase, ...
    )
    def setUpModule():
        requires_site()
"""

import json
import unittest
from pathlib import Path

# ----------------------------------------------------------------------
# Import frappe có bảo vệ — không bao giờ nổ lúc collection trên máy trần
# ----------------------------------------------------------------------
_IMPORT_ERROR = None
try:  # pragma: no cover - phụ thuộc môi trường bench
	import frappe
	from frappe.utils import add_days, flt, getdate, nowdate
except Exception as exc:  # frappe chưa cài / không có site
	frappe = None
	add_days = flt = getdate = nowdate = None
	_IMPORT_ERROR = exc

# FrappeTestCase import guarded; fallback unittest.TestCase để lớp con luôn dựng được.
try:  # pragma: no cover - phụ thuộc môi trường bench
	from frappe.tests.utils import FrappeTestCase as _BaseTestCase
except Exception:
	try:  # bản Frappe mới đổi chỗ (frappe.tests)
		from frappe.tests import IntegrationTestCase as _BaseTestCase
	except Exception:
		_BaseTestCase = unittest.TestCase


# Đường dẫn COA JSON — đọc trực tiếp bằng pathlib, KHÔNG cần frappe.get_app_path,
# để test_provision so khớp số TK ngay cả khi frappe chưa sẵn (dùng ở nhánh có site).
COA_JSON_PATH = (
	Path(__file__).resolve().parents[2] / "vn_accounting" / "data" / "vn_tt99_coa.json"
)

# Node prop keys trong cây COA (theo erpnext create_charts) — không phải TK con.
_NODE_PROPS = {"account_number", "account_type", "root_type", "is_group", "tax_rate"}


# ----------------------------------------------------------------------
# Skip-guard
# ----------------------------------------------------------------------
def has_site():
	"""True chỉ khi frappe import được VÀ đang có site context."""
	if frappe is None:
		return False
	return bool(getattr(getattr(frappe, "local", None), "site", None))


def requires_site():
	"""Gọi trong setUpModule(): SkipTest nếu thiếu frappe hoặc thiếu site context."""
	if frappe is None:
		raise unittest.SkipTest(
			"integration cần bench site (không import được frappe: {0})".format(_IMPORT_ERROR)
		)
	if not has_site():
		raise unittest.SkipTest("integration cần bench site (không có site context)")


# ----------------------------------------------------------------------
# COA JSON helper (thuần python, chạy được cả khi không có frappe)
# ----------------------------------------------------------------------
def load_coa_numbers():
	"""Trả về set các account_number khai báo trong data/vn_tt99_coa.json."""
	with open(COA_JSON_PATH, encoding="utf-8") as f:
		chart = json.load(f)
	numbers = set()

	def walk(node):
		for key, value in node.items():
			if key in _NODE_PROPS or not isinstance(value, dict):
				continue
			num = value.get("account_number")
			if num:
				numbers.add(str(num))
			walk(value)

	walk(chart["tree"])
	return numbers


# ----------------------------------------------------------------------
# Provision rút gọn — dùng lại provision_site thật của app
# ----------------------------------------------------------------------
# Company test cố định để idempotent giữa các lần chạy trong cùng site.
TEST_COMPANY = "VN Integration Test Co"
TEST_ABBR = "VNIT"
TEST_FY_START = "2026-01-01"
TEST_FY_END = "2026-12-31"


def ensure_test_company():
	"""Dựng Company test chuẩn TT99 (idempotent) qua provision.provision_site.

	Trả về tên Company. Chỉ gọi khi đã qua requires_site().
	"""
	from vn_accounting import provision

	result = provision.provision_site(
		TEST_COMPANY,
		TEST_ABBR,
		fy_start=TEST_FY_START,
		fy_end=TEST_FY_END,
	)
	frappe.db.commit()
	return result["company"]


def get_account(company, account_number):
	"""Tra tên Account (ledger, is_group=0) theo account_number trong company.

	Trả về name hoặc None. Ưu tiên leaf trùng số hiệu; nếu số hiệu là TK cha
	(group — vd 641/642/811 trong COA TT99) thì trả 1 leaf con (số hiệu bắt đầu
	bằng số cha), vì group account không hạch toán được.
	"""
	name = frappe.db.get_value(
		"Account",
		{"company": company, "account_number": account_number, "is_group": 0},
		"name",
	)
	if name:
		return name
	# Số hiệu là TK cha (group) -> lấy 1 leaf con để hạch toán được.
	child = frappe.get_all(
		"Account",
		filters={
			"company": company,
			"account_number": ["like", "{0}%".format(account_number)],
			"is_group": 0,
		},
		pluck="name",
		order_by="account_number",
		limit=1,
	)
	if child:
		return child[0]
	return frappe.db.get_value(
		"Account", {"company": company, "account_number": account_number}, "name"
	)


def make_journal_entry(
	company,
	posting_date,
	rows,
	voucher_type="Journal Entry",
	naming_series=None,
	submit=False,
	user_remark=None,
	extra=None,
	ignore_closing=False,
):
	"""Dựng 1 Journal Entry cân đối từ danh sách rows và (tùy chọn) submit.

	rows: list dict {"account", "debit"/"credit", ...(field JE account khác)}.
	Trả về doc JE (chưa reload). Set flags.ignore_vn_books_closing khi ignore_closing.
	"""
	je = frappe.new_doc("Journal Entry")
	je.voucher_type = voucher_type
	je.company = company
	je.posting_date = getdate(posting_date)
	if naming_series:
		je.naming_series = naming_series
	if user_remark:
		je.user_remark = user_remark
	for key, value in (extra or {}).items():
		setattr(je, key, value)
	for r in rows:
		je.append(
			"accounts",
			{
				"account": r["account"],
				"debit_in_account_currency": flt(r.get("debit")),
				"credit_in_account_currency": flt(r.get("credit")),
				"party_type": r.get("party_type"),
				"party": r.get("party"),
				"user_remark": r.get("user_remark"),
			},
		)
	if ignore_closing:
		je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	if submit:
		je.flags.ignore_vn_books_closing = ignore_closing
		je.submit()
	return je


def set_closing_date(company, closing_date, reason=None):
	"""Khóa sổ company đến closing_date qua Vietnam Books Closing Setting (idempotent).

	Trả về doc setting. closing_date=None -> bỏ khóa (cần reason).
	"""
	name = frappe.db.get_value("Vietnam Books Closing Setting", {"company": company})
	if name:
		setting = frappe.get_doc("Vietnam Books Closing Setting", name)
	else:
		setting = frappe.get_doc(
			{"doctype": "Vietnam Books Closing Setting", "company": company}
		).insert(ignore_permissions=True)
	if closing_date is None:
		setting.unlock(reason=reason or "Bỏ khóa phục vụ test")
	else:
		setting.set_closing(getdate(closing_date), reason=reason)
	frappe.db.commit()
	return setting


class VNIntegrationTestCase(_BaseTestCase):
	"""Lớp cơ sở: dựng sẵn Company test TT99 dùng chung cho các test con.

	setUpClass gọi requires_site() lần nữa (phòng khi module quên setUpModule)
	rồi ensure_test_company(). Không xóa Company giữa các test — idempotent.
	"""

	company = None

	@classmethod
	def setUpClass(cls):
		requires_site()
		# FrappeTestCase.setUpClass mở transaction/rollback wrapper — gọi nếu có.
		parent_setup = getattr(super(), "setUpClass", None)
		if parent_setup:
			parent_setup()
		cls.company = ensure_test_company()

	# Tiện ích dùng chung ----------------------------------------------
	def acc(self, account_number):
		return get_account(self.company, account_number)

	def make_je(self, posting_date, rows, **kwargs):
		return make_journal_entry(self.company, posting_date, rows, **kwargs)
