# -*- coding: utf-8 -*-
"""Test thuần python cho data/vn_tt99_coa.json (không cần frappe/site).

Chạy: python -m unittest vn_accounting.tests.test_tt99_coa  (từ repo root)
"""

import json
import unittest
from pathlib import Path

CHART_PATH = (
	Path(__file__).resolve().parent.parent / "vn_accounting" / "data" / "vn_tt99_coa.json"
)

# Các key là thuộc tính node (theo erpnext create_charts), không phải TK con
NODE_PROPS = {"account_number", "account_type", "root_type", "is_group", "tax_rate"}

EXPECTED_ROOTS = {
	"Tài sản": "Asset",
	"Nợ phải trả": "Liability",
	"Vốn chủ sở hữu": "Equity",
	"Doanh thu": "Income",
	"Chi phí": "Expense",
}

# 71 TK cấp 1 theo Phụ lục II TT99/2025 (nguồn raw: 71 cấp 1 + 101 cấp 2 + 10 cấp 3
# + 2 cấp 4) — các TK kỹ thuật 3389/8111/8112/8118 nằm ở cấp 2 nên không tính.
EXPECTED_LEVEL1_COUNT = 71

REQUIRED_NUMBERS = [
	"111", "112", "131", "133", "151", "152", "155", "156", "211", "214",
	"331", "333", "411", "421", "511", "515", "632", "635", "642", "711",
	"811", "911",
]

# account_type then chốt để ERPNext dò default account (Company.set_default_accounts)
REQUIRED_TYPES = {
	"111": "Cash",
	"112": "Bank",
	"113": "Bank",
	"131": "Receivable",
	"331": "Payable",
	"133": "Tax",
	"3331": "Tax",
	"151": "Stock",
	"152": "Stock",
	"153": "Stock",
	"154": "Stock",
	"155": "Stock",
	"156": "Stock",
	"157": "Stock",
	"211": "Fixed Asset",
	"214": "Accumulated Depreciation",
	"2141": "Accumulated Depreciation",
	"241": "Capital Work in Progress",
	"511": "Income Account",
	"632": "Cost of Goods Sold",
	"6274": "Depreciation",
	"8118": "Round Off",
	"3389": "Stock Received But Not Billed",
	"8112": "Stock Adjustment",
}


def load_chart():
	with open(CHART_PATH, encoding="utf-8") as f:
		return json.load(f)


def iter_accounts(node, depth=0):
	"""Duyệt cây, yield (name, node_dict, depth) cho mọi TK (bỏ qua prop key)."""
	for key, value in node.items():
		if key in NODE_PROPS or not isinstance(value, dict):
			continue
		yield key, value, depth
		for item in iter_accounts(value, depth + 1):
			yield item


class TestTT99Chart(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.chart = load_chart()
		cls.tree = cls.chart["tree"]
		cls.accounts = []  # (name, node, depth) — depth 0 = root
		for root_name, root in cls.tree.items():
			cls.accounts.append((root_name, root, 0))
			cls.accounts.extend(iter_accounts(root, 1))
		cls.by_number = {}
		for name, node, depth in cls.accounts:
			number = node.get("account_number")
			if number:
				cls.by_number.setdefault(number, []).append((name, node, depth))

	def test_parse_and_metadata(self):
		self.assertEqual(self.chart["country_code"], "vn")
		self.assertEqual(self.chart["name"], "Vietnam TT99")
		self.assertEqual(self.chart["disabled"], "No")
		self.assertIsInstance(self.tree, dict)

	def test_five_roots(self):
		self.assertEqual(set(self.tree.keys()), set(EXPECTED_ROOTS.keys()))
		for root_name, root_type in EXPECTED_ROOTS.items():
			self.assertEqual(
				self.tree[root_name].get("root_type"),
				root_type,
				"root_type sai o root %s" % root_name,
			)
			self.assertNotIn(
				"account_number",
				self.tree[root_name],
				"root khong duoc mang account_number",
			)

	def test_level1_count(self):
		level1 = [name for name, node, depth in self.accounts if depth == 1]
		self.assertEqual(
			len(level1),
			EXPECTED_LEVEL1_COUNT,
			"so TK cap 1 phai la %d, thuc te %d" % (EXPECTED_LEVEL1_COUNT, len(level1)),
		)

	def test_no_duplicate_account_numbers(self):
		duplicates = {
			number: [name for name, _node, _d in entries]
			for number, entries in self.by_number.items()
			if len(entries) > 1
		}
		self.assertEqual(duplicates, {}, "trung account_number: %s" % duplicates)

	def test_every_account_has_number(self):
		missing = [
			name
			for name, node, depth in self.accounts
			if depth > 0 and not node.get("account_number")
		]
		self.assertEqual(missing, [], "TK thieu account_number: %s" % missing)

	def test_required_numbers_exist(self):
		missing = [n for n in REQUIRED_NUMBERS if n not in self.by_number]
		self.assertEqual(missing, [], "thieu TK bat buoc: %s" % missing)

	def test_required_account_types(self):
		for number, expected_type in REQUIRED_TYPES.items():
			self.assertIn(number, self.by_number, "thieu TK %s" % number)
			_name, node, _depth = self.by_number[number][0]
			self.assertEqual(
				node.get("account_type"),
				expected_type,
				"TK %s phai co account_type %s, thuc te %s"
				% (number, expected_type, node.get("account_type")),
			)

	def test_911_under_expense_root(self):
		entries = self.by_number.get("911")
		self.assertTrue(entries, "thieu TK 911")
		name, node, depth = entries[0]
		self.assertEqual(depth, 1, "911 phai la con truc tiep cua root")
		level1_expense = {
			k for k, v in self.tree["Chi phí"].items()
			if k not in NODE_PROPS and isinstance(v, dict)
		}
		self.assertIn(name, level1_expense, "911 phai nam duoi root Chi phí")

	def test_round_off_is_leaf(self):
		_name, node, _depth = self.by_number["8118"][0]
		children = [k for k in node if k not in NODE_PROPS and isinstance(node[k], dict)]
		self.assertEqual(children, [], "8118 Round Off phai la leaf")


if __name__ == "__main__":
	unittest.main()
