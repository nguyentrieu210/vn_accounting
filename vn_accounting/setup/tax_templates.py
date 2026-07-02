# -*- coding: utf-8 -*-
"""Seed template thuế GTGT (VAT) 0/5/8/10% cho các company Việt Nam.

Tạo idempotent, cho từng Company có country = "Vietnam":
- Sales Taxes and Charges Template    — VAT đầu ra, account head TK 3331
  (ưu tiên 33311 "Thuế GTGT đầu ra" của COA TT99, fallback 3331);
- Purchase Taxes and Charges Template — VAT đầu vào được khấu trừ, account
  head TK 133 (ưu tiên 1331, fallback 133);
- Item Tax Template                   — gán thuế suất theo mặt hàng (map cả
  TK đầu ra + đầu vào về cùng thuế suất).

Mọi dòng thuế đều charge_type "On Net Total" (tính trên giá chưa thuế).
Company chưa có TK 3331/133 (không dùng COA VN) thì BỎ QUA công ty đó —
không tạo template trỏ account sai.

Gọi từ install.ensure_customizations (xem openIssues "HOOK: ...").
"""

import frappe

# Thuế suất GTGT hiện hành VN: 0% (xuất khẩu), 5%, 8% (giảm theo nghị quyết),
# 10% (phổ thông).
VAT_RATES = (0, 5, 8, 10)

# Thứ tự ưu tiên tra account_number trên COA của company (leaf, không phải group)
OUTPUT_TAX_NUMBERS = ("33311", "3331")   # Thuế GTGT đầu ra
INPUT_TAX_NUMBERS = ("1331", "133")      # Thuế GTGT được khấu trừ


def _find_tax_account(company, numbers):
	"""Tìm tài khoản thuế (leaf) của company theo dãy account_number ưu tiên.

	Trả về tên Account hoặc None nếu COA của company không có số TK nào khớp.
	"""
	for number in numbers:
		rows = frappe.db.sql(
			"""
			SELECT name FROM `tabAccount`
			WHERE company = %(company)s
				AND account_number = %(number)s
				AND is_group = 0
				AND disabled = 0
			ORDER BY name
			LIMIT 1
			""",
			{"company": company, "number": number},
		)
		if rows:
			return rows[0][0]
	return None


def _ensure_sales_template(company, abbr, rate, output_account):
	"""Tạo (nếu chưa có) Sales Taxes and Charges Template "Thuế GTGT đầu ra X%"."""
	title = "Thuế GTGT đầu ra {0}%".format(rate)
	name = "{0} - {1}".format(title, abbr)
	if frappe.db.exists("Sales Taxes and Charges Template", name):
		return name

	doc = frappe.get_doc(
		{
			"doctype": "Sales Taxes and Charges Template",
			"title": title,
			"company": company,
			"taxes": [
				{
					"charge_type": "On Net Total",
					"account_head": output_account,
					"rate": rate,
					"description": "Thuế GTGT đầu ra {0}% (TK 3331)".format(rate),
				}
			],
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def _ensure_purchase_template(company, abbr, rate, input_account):
	"""Tạo (nếu chưa có) Purchase Taxes and Charges Template "Thuế GTGT đầu vào X%"."""
	title = "Thuế GTGT đầu vào {0}%".format(rate)
	name = "{0} - {1}".format(title, abbr)
	if frappe.db.exists("Purchase Taxes and Charges Template", name):
		return name

	doc = frappe.get_doc(
		{
			"doctype": "Purchase Taxes and Charges Template",
			"title": title,
			"company": company,
			"taxes": [
				{
					"category": "Total",
					"add_deduct_tax": "Add",
					"charge_type": "On Net Total",
					"account_head": input_account,
					"rate": rate,
					"description": "Thuế GTGT đầu vào được khấu trừ {0}% (TK 133)".format(rate),
				}
			],
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def _ensure_item_tax_template(company, abbr, rate, output_account, input_account):
	"""Tạo (nếu chưa có) Item Tax Template "Thuế GTGT X%" — map thuế suất
	theo mặt hàng cho cả TK đầu ra lẫn đầu vào."""
	title = "Thuế GTGT {0}%".format(rate)
	name = "{0} - {1}".format(title, abbr)
	if frappe.db.exists("Item Tax Template", name):
		return name

	doc = frappe.get_doc(
		{
			"doctype": "Item Tax Template",
			"title": title,
			"company": company,
			"taxes": [
				{"tax_type": output_account, "tax_rate": rate},
				{"tax_type": input_account, "tax_rate": rate},
			],
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


@frappe.whitelist()
def ensure_vat_templates():
	"""Seed idempotent template thuế GTGT 0/5/8/10% cho mọi company Việt Nam.

	Chạy lại nhiều lần không tạo trùng (check exists theo tên "title - abbr").
	Trả về dict {company: [tên template đã đảm bảo tồn tại]} để log/debug.

	Whitelist để gọi tay từ client/bench khi cần re-seed; chỉ System Manager
	(hàm ghi dữ liệu thiết lập).
	"""
	if frappe.session.user != "Administrator":
		frappe.only_for("System Manager")

	# DocType thuế thuộc ERPNext — app cài trên site chưa có erpnext thì thôi
	for doctype in (
		"Sales Taxes and Charges Template",
		"Purchase Taxes and Charges Template",
		"Item Tax Template",
	):
		if not frappe.db.exists("DocType", doctype):
			return {}

	ensured = {}
	companies = frappe.get_all(
		"Company", filters={"country": "Vietnam"}, fields=["name", "abbr"]
	)
	for company in companies:
		output_account = _find_tax_account(company.name, OUTPUT_TAX_NUMBERS)
		input_account = _find_tax_account(company.name, INPUT_TAX_NUMBERS)
		if not (output_account and input_account):
			# COA chưa có TK 3331/133 (chưa áp COA VN) — bỏ qua, không tạo
			# template trỏ tài khoản sai.
			continue

		names = []
		for rate in VAT_RATES:
			names.append(_ensure_sales_template(company.name, company.abbr, rate, output_account))
			names.append(_ensure_purchase_template(company.name, company.abbr, rate, input_account))
			names.append(
				_ensure_item_tax_template(
					company.name, company.abbr, rate, output_account, input_account
				)
			)
		ensured[company.name] = names

	return ensured
