# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API danh mục (master data) cho SPA /kt — LƯU THẬT thông tin ngầm định.

Bịt 2 gap "giả lưu" của side-panel Danh mục:

1. Hàng hóa — TK ngầm định (TK kho/doanh thu/giá vốn/chi phí/chiết khấu/trả
   lại/giảm giá) ghi vào child table ``Item Default`` chuẩn ERPNext theo từng
   company (v16 có sẵn default_inventory_account/income_account/
   default_cogs_account/expense_account/default_discount_account; 2 TK trả
   lại/giảm giá là custom field setup/fields_stock.py) + thuế suất GTGT riêng
   theo Item (custom field ``Item.vn_vat_rate``).
2. Khách hàng / Nhà cung cấp — TK công nợ ghi vào child table ``Party Account``
   (accounts, company-wise) + hạn nợ (số ngày được nợ) ghi vào
   ``payment_terms`` qua Payment Terms Template "Hạn nợ N ngày" (tự tạo).

Người dùng nhập TK theo SỐ HIỆU TT99/TT200 ("156", "5111"...) — server tự tra
Account theo account_number + company; endpoint get_* trả lại đúng số hiệu để
FE hiển thị. Guard: require_accounting_read(company) + has_permission write
trên chính bản ghi (cùng pattern api/asset_ccdc.py, api/import_excel.py).
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from vn_accounting.api.guards import require_accounting_read

# Map tham số endpoint -> fieldname trên Item Default (fieldname vn_* là custom
# field khai báo trong setup/fields_stock.py vì ERPNext không có sẵn chỗ chứa)
ITEM_DEFAULT_ACCOUNT_FIELDS = {
	"stock_account": "default_inventory_account",
	"income_account": "income_account",
	"cogs_account": "default_cogs_account",
	"expense_account": "expense_account",
	"discount_account": "default_discount_account",
	"return_account": "vn_sales_return_account",
	"allowance_account": "vn_sales_allowance_account",
}

_PARTY_ACCOUNT_TYPE = {"Customer": "Receivable", "Supplier": "Payable"}


def _check_write(doctype, name):
	"""Quyền GHI trên đúng bản ghi (tôn trọng role + User Permission)."""
	if not frappe.has_permission(doctype, "write", doc=name):
		frappe.throw(
			_("Bạn không có quyền sửa {0} {1}.").format(_(doctype), frappe.bold(name)),
			frappe.PermissionError,
		)


def _resolve_account(company, value, account_type=None):
	"""Tra Account từ số hiệu ("156", "1561") hoặc tên đầy đủ người dùng nhập.

	Trả về Account.name (tên đầy đủ) — throw nếu không tìm thấy, là TK tổng hợp,
	hoặc sai loại (account_type) khi có yêu cầu. value rỗng -> None (xóa thiết lập).
	"""
	value = (value or "").strip()
	if not value:
		return None
	acc = frappe.db.get_value(
		"Account",
		{"account_number": value, "company": company},
		["name", "is_group", "account_type"],
		as_dict=True,
	)
	if not acc:
		acc = frappe.db.get_value(
			"Account",
			{"name": value, "company": company},
			["name", "is_group", "account_type"],
			as_dict=True,
		)
	if not acc:
		frappe.throw(
			_("Không tìm thấy tài khoản {0} trong hệ thống tài khoản của công ty {1}.").format(
				frappe.bold(value), company
			)
		)
	if acc.is_group:
		frappe.throw(
			_("Tài khoản {0} là tài khoản tổng hợp — hãy chọn tài khoản chi tiết.").format(
				frappe.bold(value)
			)
		)
	if account_type and acc.account_type != account_type:
		expected = _("Phải thu") if account_type == "Receivable" else _("Phải trả")
		frappe.throw(
			_("Tài khoản {0} không phải tài khoản công nợ loại {1}.").format(
				frappe.bold(value), expected
			)
		)
	return acc.name


def _account_number(account_name):
	"""Tên đầy đủ Account -> số hiệu để FE hiển thị ('' nếu chưa thiết lập)."""
	if not account_name:
		return ""
	return frappe.db.get_value("Account", account_name, "account_number") or account_name


# ---------------------------------------------------------------------------
# Hàng hóa, dịch vụ — TK ngầm định + thuế suất GTGT riêng theo Item
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_item_defaults(item, company):
	"""Đọc TK ngầm định (Item Default theo company) + thuế suất GTGT của 1 Item.

	Trả về {stock_account, income_account, cogs_account, expense_account,
	discount_account, return_account, allowance_account, vat_rate} — TK trả về
	theo SỐ HIỆU, chưa thiết lập -> chuỗi rỗng, vat_rate chưa thiết lập -> None.
	"""
	require_accounting_read(company)
	doc = frappe.get_doc("Item", item)
	row = next((d for d in doc.get("item_defaults") or [] if d.company == company), None)
	out = {}
	for param, fieldname in ITEM_DEFAULT_ACCOUNT_FIELDS.items():
		out[param] = _account_number(row.get(fieldname)) if row else ""
	vat = doc.get("vn_vat_rate")
	out["vat_rate"] = flt(vat) if vat not in (None, "") else None
	return out


@frappe.whitelist()
def save_item_defaults(
	item,
	company,
	stock_account=None,
	income_account=None,
	cogs_account=None,
	expense_account=None,
	discount_account=None,
	return_account=None,
	allowance_account=None,
	vat_rate=None,
):
	"""LƯU THẬT TK ngầm định + thuế suất GTGT cho 1 Item.

	- TK truyền theo số hiệu ("156") hoặc tên đầy đủ; chuỗi rỗng = xóa thiết lập;
	  None = giữ nguyên (không đụng).
	- Ghi vào child table Item Default của đúng ``company`` (tạo dòng nếu chưa có).
	- vat_rate: phần trăm 0–100 ghi vào Item.vn_vat_rate; chuỗi rỗng = xóa.
	"""
	require_accounting_read(company)
	_check_write("Item", item)

	params = {
		"stock_account": stock_account,
		"income_account": income_account,
		"cogs_account": cogs_account,
		"expense_account": expense_account,
		"discount_account": discount_account,
		"return_account": return_account,
		"allowance_account": allowance_account,
	}
	doc = frappe.get_doc("Item", item)
	row = next((d for d in doc.get("item_defaults") or [] if d.company == company), None)
	if row is None:
		row = doc.append("item_defaults", {"company": company})

	for param, value in params.items():
		if value is None:
			continue  # không đụng field không truyền
		row.set(ITEM_DEFAULT_ACCOUNT_FIELDS[param], _resolve_account(company, value))

	if vat_rate is not None:
		if str(vat_rate).strip() == "":
			doc.vn_vat_rate = None
		else:
			rate = flt(vat_rate)
			if rate < 0 or rate > 100:
				frappe.throw(_("Thuế suất GTGT phải trong khoảng 0–100%."))
			doc.vn_vat_rate = rate

	doc.save(ignore_permissions=True)  # đã check quyền write ở trên
	return get_item_defaults(item, company)


# ---------------------------------------------------------------------------
# Khách hàng / Nhà cung cấp — TK công nợ + hạn nợ mặc định
# ---------------------------------------------------------------------------


def _validate_party_type(party_type):
	if party_type not in _PARTY_ACCOUNT_TYPE:
		frappe.throw(_("party_type phải là Customer hoặc Supplier."))


def _get_credit_days(template_name):
	"""Số ngày được nợ của 1 Payment Terms Template (dòng đầu tiên); None nếu không có."""
	if not template_name:
		return None
	days = frappe.db.get_value(
		"Payment Terms Template Detail",
		{"parent": template_name, "due_date_based_on": "Day(s) after invoice date"},
		"credit_days",
	)
	return cint(days) if days is not None else None


def _get_or_create_terms_template(credit_days):
	"""Payment Terms Template 'Hạn nợ N ngày' — tự tạo nếu chưa có (dùng chung toàn site)."""
	name = _("Hạn nợ {0} ngày").format(credit_days)
	if frappe.db.exists("Payment Terms Template", name):
		return name
	tpl = frappe.get_doc(
		{
			"doctype": "Payment Terms Template",
			"template_name": name,
			"terms": [
				{
					"invoice_portion": 100,
					"due_date_based_on": "Day(s) after invoice date",
					"credit_days": credit_days,
				}
			],
		}
	)
	tpl.insert(ignore_permissions=True)
	return tpl.name


@frappe.whitelist()
def get_party_defaults(party_type, party, company):
	"""Đọc TK công nợ (Party Account theo company) + hạn nợ mặc định của KH/NCC.

	Trả về {account: số hiệu TK ('' nếu chưa thiết lập), credit_days: int|None}.
	"""
	require_accounting_read(company)
	_validate_party_type(party_type)
	doc = frappe.get_doc(party_type, party)
	row = next((d for d in doc.get("accounts") or [] if d.company == company), None)
	return {
		"account": _account_number(row.account) if row else "",
		"credit_days": _get_credit_days(doc.get("payment_terms")),
	}


@frappe.whitelist()
def save_party_defaults(party_type, party, company, account=None, credit_days=None):
	"""LƯU THẬT TK công nợ + hạn nợ mặc định cho Khách hàng / Nhà cung cấp.

	- account: số hiệu ("131"/"331") hoặc tên đầy đủ — phải đúng loại Receivable
	  (Customer) / Payable (Supplier); chuỗi rỗng = xóa thiết lập; None = giữ nguyên.
	- credit_days: số ngày được nợ -> gán Payment Terms Template 'Hạn nợ N ngày'
	  (tự tạo); 0/chuỗi rỗng = xóa hạn nợ; None = giữ nguyên.
	"""
	require_accounting_read(company)
	_validate_party_type(party_type)
	_check_write(party_type, party)

	doc = frappe.get_doc(party_type, party)

	if account is not None:
		resolved = _resolve_account(company, account, _PARTY_ACCOUNT_TYPE[party_type])
		row = next((d for d in doc.get("accounts") or [] if d.company == company), None)
		if resolved:
			if row is None:
				row = doc.append("accounts", {"company": company})
			row.account = resolved
		elif row is not None:
			doc.remove(row)

	if credit_days is not None:
		days = cint(credit_days)
		if days < 0:
			frappe.throw(_("Hạn nợ (số ngày) phải ≥ 0."))
		doc.payment_terms = _get_or_create_terms_template(days) if days else None

	doc.save(ignore_permissions=True)  # đã check quyền write ở trên
	return get_party_defaults(party_type, party, company)
