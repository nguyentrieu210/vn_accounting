# -*- coding: utf-8 -*-
"""API tiện ích cho module Mua hàng của SPA /kt — hỗ trợ 4 loại chứng từ mua.

Hai endpoint:
- get_import_duty_accounts (đọc, KHÔNG ghi sổ) — tra tài khoản thuế cho nghiệp vụ
  MUA HÀNG NHẬP KHẨU của một company theo dãy account_number của COA TT99/TT200:
    * thuế nhập khẩu phải nộp : TK 3333 "Thuế xuất, nhập khẩu";
    * GTGT hàng nhập khẩu     : TK 33312 "Thuế GTGT hàng nhập khẩu" (phải nộp)
                                / TK 1331 (khấu trừ).
- create_import_vat_je (GHI SỔ) — dựng + submit 1 Journal Entry Nợ 1331 / Có 33312
  cho khoản GTGT hàng nhập khẩu nộp ở khâu HẢI QUAN (không do NCC nước ngoài thu,
  nên KHÔNG qua công nợ NCC 331 — vì thế tách riêng khỏi Purchase Invoice). FE gọi
  sau khi ghi sổ (submit) Purchase Invoice nhập khẩu. Xem docstring hàm.
"""

import frappe
from frappe import _
from frappe.utils import flt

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

	GTGT HÀNG NHẬP KHẨU — cách xử lý (đã hoàn thiện):
	  GTGT hàng NK đúng chuẩn tính trên (giá + thuế NK [+ TTĐB]) và hạch toán
	  Nợ 1331 / Có 33312 — là khoản nộp ở khâu HẢI QUAN, KHÔNG do NCC nước ngoài
	  thu. ERPNext Purchase Taxes and Charges mỗi dòng chỉ ghi 1 account_head, đối
	  ứng mặc định vào công nợ NCC (Creditors/331) — không khớp bên Có 33312. Vì vậy
	  KHÔNG nhét GTGT hàng NK vào dòng thuế của Purchase Invoice (sẽ định khoản sai
	  vào 331). Thay vào đó ``create_import_vat_je`` tạo 1 Journal Entry riêng
	  Nợ 1331 / Có 33312, FE gọi sau khi ghi sổ PI nhập khẩu. Hai TK 33312/1331 trả
	  về đây để FE hiển thị + truyền lại khi gọi JE.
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


@frappe.whitelist()
def create_import_vat_je(company, purchase_invoice, vat_amount, posting_date=None):
	"""Ghi sổ GTGT HÀNG NHẬP KHẨU (khâu hải quan): Journal Entry Nợ 1331 / Có 33312.

	Vì sao là Journal Entry riêng, KHÔNG nhét vào Purchase Invoice:
	  GTGT hàng NK là khoản DN nộp cho HẢI QUAN (tính trên giá + thuế NK), KHÔNG do
	  NCC nước ngoài thu ⇒ KHÔNG được đi qua công nợ NCC 331. Purchase Invoice của
	  ERPNext mặc định đối ứng mọi dòng thuế vào Creditors/331 nên không tách sạch
	  bên Có sang 33312 — dùng JE riêng là cách ĐÚNG bản chất và verify được.

	Tham số:
	- ``company``          : công ty (bị guard company access);
	- ``purchase_invoice`` : tên PI nhập khẩu đã GHI SỔ (docstatus=1) — để tham chiếu
	  trong user_remark và kiểm tra thuộc đúng company;
	- ``vat_amount``       : số tiền GTGT hàng NK (VND, > 0);
	- ``posting_date``     : ngày ghi sổ (ISO); mặc định ngày ghi sổ của PI.

	Định khoản (đúng chuẩn VN): Nợ 1331 (GTGT được khấu trừ) / Có 33312 (GTGT hàng
	NK phải nộp). Trả {journal_entry, debit_account, credit_account, vat_amount}.

	Ghi sổ (submit) trong 1 giao dịch; PermissionError nếu user không có quyền
	kế toán / company. Không tự rollback — caller/JE cancel nếu cần đảo.
	"""
	require_accounting_read(company)
	if not frappe.db.exists("Company", company):
		frappe.throw(_("Công ty {0} không tồn tại.").format(company))

	vat_amount = flt(vat_amount)
	if vat_amount <= 0:
		frappe.throw(_("Số tiền GTGT hàng nhập khẩu phải lớn hơn 0."))

	pi = frappe.db.get_value(
		"Purchase Invoice",
		purchase_invoice,
		["company", "docstatus", "posting_date"],
		as_dict=True,
	)
	if not pi:
		frappe.throw(_("Không tìm thấy chứng từ mua hàng {0}.").format(purchase_invoice))
	if pi.company != company:
		frappe.throw(
			_("Chứng từ {0} không thuộc công ty {1}.").format(purchase_invoice, company)
		)
	if pi.docstatus != 1:
		frappe.throw(
			_("Chỉ ghi GTGT hàng NK cho chứng từ đã ghi sổ (submit): {0}.").format(
				purchase_invoice
			)
		)

	debit_account = _find_leaf_tax_account(company, _INPUT_VAT_NUMBERS)  # 1331
	credit_account = _find_leaf_tax_account(company, _IMPORT_VAT_PAYABLE_NUMBERS)  # 33312
	if not debit_account:
		frappe.throw(
			_("Công ty {0} chưa có TK 1331 (GTGT được khấu trừ).").format(company)
		)
	if not credit_account:
		frappe.throw(
			_("Công ty {0} chưa có TK 33312 (GTGT hàng nhập khẩu phải nộp).").format(company)
		)

	post_date = posting_date or pi.posting_date or frappe.utils.nowdate()
	cost_center = frappe.get_cached_value("Company", company, "cost_center")

	debit_line = {"account": debit_account, "debit_in_account_currency": vat_amount}
	credit_line = {"account": credit_account, "credit_in_account_currency": vat_amount}
	if cost_center:
		debit_line["cost_center"] = cost_center
		credit_line["cost_center"] = cost_center

	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": post_date,
			"user_remark": _("GTGT hàng nhập khẩu (khâu hải quan) — chứng từ {0}").format(
				purchase_invoice
			),
			"accounts": [debit_line, credit_line],
		}
	)
	je.insert(ignore_permissions=True)
	je.submit()
	frappe.db.commit()

	return {
		"journal_entry": je.name,
		"debit_account": debit_account,
		"credit_account": credit_account,
		"vat_amount": vat_amount,
	}
