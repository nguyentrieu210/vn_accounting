# -*- coding: utf-8 -*-
"""API tiện ích cho module Mua hàng của SPA /kt — hỗ trợ 4 loại chứng từ mua.

Hiện chỉ có 1 endpoint đọc (read-only, KHÔNG ghi sổ):
- get_import_duty_accounts — tra tài khoản thuế cho nghiệp vụ MUA HÀNG NHẬP KHẨU
  của một company theo dãy account_number của COA TT99/TT200:
    * thuế nhập khẩu phải nộp : TK 3333 "Thuế xuất, nhập khẩu";
    * GTGT hàng nhập khẩu     : TK 33312 "Thuế GTGT hàng nhập khẩu" (phải nộp)
                                / TK 1331 (khấu trừ) — trả về để tham chiếu.

Endpoint KHÔNG tự dựng chứng từ; FE (PurchaseInvoiceForm.vue) mới lắp dòng thuế
Purchase Taxes and Charges khi Cất. Xem RỦI RO / giới hạn phần GTGT hàng NK ở
docstring get_import_duty_accounts.
"""

import frappe
from frappe import _

from vn_accounting.api.guards import require_accounting_read


# Dãy account_number ưu tiên trên COA của company (leaf, không group, chưa disable).
# Thuế nhập khẩu phải nộp — TK 3333 "Thuế xuất, nhập khẩu" (TT99/TT200).
_IMPORT_DUTY_NUMBERS = ("3333",)
# GTGT hàng nhập khẩu phải nộp — TK 33312 (con của 3331). Trả về để tham chiếu.
_IMPORT_VAT_PAYABLE_NUMBERS = ("33312",)
# GTGT được khấu trừ (đầu vào) — TK 1331, fallback 133 group.
_INPUT_VAT_NUMBERS = ("1331", "133")


def _find_leaf_tax_account(company, numbers):
	"""Tìm tài khoản (leaf, chưa disable) của company theo dãy account_number ưu tiên.

	Trả về tên Account hoặc None nếu COA của company không có số nào khớp.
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


def _first_tax_account(company):
	"""Fallback: tài khoản account_type='Tax' bất kỳ (leaf) của company.

	Chỉ dùng khi không tìm được TK 3333 — kèm cờ ``fallback`` để FE cảnh báo
	người dùng KIỂM TRA lại tài khoản trước khi ghi sổ.
	"""
	rows = frappe.db.sql(
		"""
		SELECT name FROM `tabAccount`
		WHERE company = %(company)s
			AND account_type = 'Tax'
			AND is_group = 0
			AND disabled = 0
		ORDER BY account_number, name
		LIMIT 1
		""",
		{"company": company},
	)
	return rows[0][0] if rows else None


@frappe.whitelist()
def get_import_duty_accounts(company):
	"""Tài khoản thuế cho chứng từ MUA HÀNG NHẬP KHẨU của ``company``.

	Trả về dict:
	- ``import_duty_account``  : TK thuế nhập khẩu phải nộp (ưu tiên 3333). FE lắp
	  dòng Purchase Taxes and Charges charge_type='Actual', category='Valuation',
	  add_deduct_tax='Add' trỏ tài khoản này → thuế NK CỘNG VÀO GIÁ TRỊ HÀNG NHẬP
	  KHO (Nợ 152/156 / Có 3333), KHÔNG cộng vào công nợ NCC (đúng nghiệp vụ VN);
	- ``import_duty_fallback`` : True khi KHÔNG tìm được TK 3333 và phải dùng một
	  TK Tax bất kỳ — FE PHẢI cảnh báo người dùng kiểm tra lại;
	- ``import_vat_payable_account`` / ``input_vat_account`` : TK 33312 (GTGT hàng
	  NK phải nộp) và 1331 (GTGT được khấu trừ) — TRẢ VỀ ĐỂ THAM CHIẾU. Xem giới
	  hạn dưới đây.

	GIỚI HẠN — GTGT HÀNG NHẬP KHẨU (cần rà soát khi tích hợp đầy đủ):
	  GTGT hàng NK đúng chuẩn phải tính trên (giá + thuế NK [+ TTĐB]) và hạch toán
	  Nợ 1331 / Có 33312 — là khoản nộp ở khâu HẢI QUAN, KHÔNG do NCC thu. ERPNext
	  Purchase Taxes and Charges mỗi dòng chỉ ghi 1 account_head, đối ứng mặc định
	  vào công nợ NCC (Creditors/331) — không khớp bên Có 33312. Vì vậy FE hiện chỉ
	  tự động phần THUẾ NHẬP KHẨU (Valuation, đúng), và ĐỂ NGƯỜI DÙNG tự khai GTGT
	  hàng NK nếu cần (hoặc hạch toán tay). Không tự sinh dòng GTGT-trên-thuế-NK để
	  tránh định khoản sai. Hai TK 33312/1331 chỉ trả về để FE hiển thị/tham chiếu.
	"""
	require_accounting_read(company)
	if not frappe.db.exists("Company", company):
		frappe.throw(_("Công ty {0} không tồn tại.").format(company))

	import_duty_account = _find_leaf_tax_account(company, _IMPORT_DUTY_NUMBERS)
	fallback = False
	if not import_duty_account:
		import_duty_account = _first_tax_account(company)
		fallback = True

	return {
		"company": company,
		"import_duty_account": import_duty_account,
		"import_duty_fallback": fallback,
		"import_vat_payable_account": _find_leaf_tax_account(company, _IMPORT_VAT_PAYABLE_NUMBERS),
		"input_vat_account": _find_leaf_tax_account(company, _INPUT_VAT_NUMBERS),
	}
