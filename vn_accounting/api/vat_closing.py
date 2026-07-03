# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Kết chuyển thuế GTGT cuối kỳ (P1) — nguồn cho màn Tổng hợp/Thuế của SPA /kt.

Cuối kỳ kế toán, bù trừ GTGT đầu vào được khấu trừ (TK 133/1331 dư Nợ) với GTGT
đầu ra phải nộp (TK 3331/33311 dư Có) bằng bút toán:

    Nợ 33311 (thuế đầu ra) / Có 1331 (thuế đầu vào) = min(dư_có_33311, dư_nợ_133)

Sau kết chuyển:
- Còn dư Có 33311  → thuế GTGT còn phải nộp trong kỳ.
- Còn dư Nợ 133/1331 → thuế GTGT được khấu trừ chuyển sang kỳ sau.

Hai endpoint:
- preview_vat_closing(company, to_date): tính 2 số dư + số kết chuyển, KHÔNG ghi.
- close_vat_period(company, posting_date): tính như trên; nếu offset>0 tạo Journal
  Entry Nợ 33311 / Có 1331 = offset rồi submit; nếu offset<=0 không tạo JE.

Quy ước dấu số dư (không dùng get_balance_on để tránh lệ thuộc dấu theo root_type):
số dư một tài khoản = SUM(debit) − SUM(credit) trên GL Entry đã ghi sổ đến hết
``to_date`` (loại chứng từ đã hủy is_cancelled=1). Từ đó:
- Đầu ra 33311 (Liability) dư Có → output_vat = −(debit − credit) = credit − debit.
- Đầu vào 133/1331 (Asset)  dư Nợ → input_vat  =  debit − credit.

Guard: mọi endpoint gọi require_accounting_read(company) ở dòng đầu.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from vn_accounting.api.guards import require_accounting_read


# Tiền tố account_number: đầu ra thuế GTGT phải nộp / đầu vào được khấu trừ.
# Ưu tiên leaf khớp tiền tố dài trước (33311, 1331) rồi mới tới nhóm (3331, 133).
_OUTPUT_PREFIXES = ("33311", "3331")
_INPUT_PREFIXES = ("1331", "133")


def _pick_leaf(company, *prefixes):
	"""TK chi tiết (is_group=0, chưa disabled) của company có account_number bắt
	đầu bằng tiền tố đầu tiên khớp — thử lần lượt các tiền tố (dài → ngắn)."""
	for p in prefixes:
		if not p:
			continue
		row = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": ("like", f"{p}%"),
			},
			pluck="name",
			order_by="account_number, name",
			limit=1,
		)
		if row:
			return row[0]
	return None


def _leaves_under(company, *prefixes):
	"""Tất cả TK chi tiết (is_group=0) của company khớp tiền tố đầu tiên có kết quả.

	Dùng để gom số dư CẢ NHÓM đầu vào 133 (1331 GTGT hàng hóa/dịch vụ + 1332 GTGT
	TSCĐ …) — bù trừ đúng bản chất "tổng GTGT đầu vào được khấu trừ".
	"""
	for p in prefixes:
		if not p:
			continue
		rows = frappe.get_all(
			"Account",
			filters={
				"company": company,
				"is_group": 0,
				"disabled": 0,
				"account_number": ("like", f"{p}%"),
			},
			pluck="name",
			order_by="account_number, name",
		)
		if rows:
			return rows
	return []


def _net_debit(accounts, company, to_date):
	"""SUM(debit) − SUM(credit) trên GL Entry đã ghi sổ (bỏ is_cancelled) của danh
	sách ``accounts`` thuộc ``company`` đến hết ngày ``to_date``. Dương = dư Nợ.

	Dùng frappe.db.sql tham số hóa: v16 chặn hàm SQL dạng chuỗi trong get_all.
	"""
	if not accounts:
		return 0.0
	placeholders = ", ".join(["%s"] * len(accounts))
	row = frappe.db.sql(
		f"""
		SELECT COALESCE(SUM(debit), 0) - COALESCE(SUM(credit), 0)
		FROM `tabGL Entry`
		WHERE account IN ({placeholders})
		  AND company = %s
		  AND posting_date <= %s
		  AND is_cancelled = 0
		""",
		tuple(accounts) + (company, to_date),
	)
	return flt(row[0][0]) if row and row[0] else 0.0


def _compute(company, to_date):
	"""Lõi dùng chung cho preview + close. Trả dict đầy đủ số liệu kết chuyển.

	Raise nếu company thiếu cấu hình TK 33311 hoặc 133/1331.
	"""
	output_account = _pick_leaf(company, *_OUTPUT_PREFIXES)
	input_account = _pick_leaf(company, *_INPUT_PREFIXES)
	if not output_account:
		frappe.throw(
			_("Chưa cấu hình TK thuế GTGT đầu ra (33311/3331) cho công ty {0}.").format(company)
		)
	if not input_account:
		frappe.throw(
			_("Chưa cấu hình TK thuế GTGT đầu vào (1331/133) cho công ty {0}.").format(company)
		)

	# Đầu ra: gom cả nhóm 3331* (33311 nội địa, 33312 nhập khẩu …) → dư Có.
	output_leaves = _leaves_under(company, *_OUTPUT_PREFIXES)
	# Đầu vào: gom cả nhóm 133* (1331, 1332 …) → dư Nợ.
	input_leaves = _leaves_under(company, *_INPUT_PREFIXES)

	output_vat = -_net_debit(output_leaves, company, to_date)  # dư Có = credit − debit
	input_vat = _net_debit(input_leaves, company, to_date)  # dư Nợ = debit − credit

	# Chỉ bù trừ phần DƯƠNG của mỗi bên (âm nghĩa là bên đó không có số phải nộp/khấu trừ).
	pos_output = max(flt(output_vat), 0.0)
	pos_input = max(flt(input_vat), 0.0)
	offset = min(pos_output, pos_input)

	remaining_payable = flt(pos_output - offset)  # còn phải nộp (dư Có 33311)
	remaining_deductible = flt(pos_input - offset)  # còn được khấu trừ chuyển kỳ sau (dư Nợ 133)

	return {
		"company": company,
		"to_date": to_date,
		"output_vat": flt(output_vat),
		"input_vat": flt(input_vat),
		"offset": flt(offset),
		"remaining_payable": remaining_payable,
		"remaining_deductible": remaining_deductible,
		"output_account": output_account,
		"input_account": input_account,
	}


@frappe.whitelist()
def preview_vat_closing(company, to_date=None):
	"""Xem trước kết chuyển thuế GTGT đến hết ngày ``to_date`` (KHÔNG ghi sổ).

	Returns:
		{
			output_vat,            # dư Có 3331* (thuế đầu ra phải nộp) đến to_date
			input_vat,             # dư Nợ 133*  (thuế đầu vào được khấu trừ) đến to_date
			offset,                # số kết chuyển = min(output_vat, input_vat), ≥ 0
			remaining_payable,     # sau kết chuyển: còn phải nộp
			remaining_deductible,  # sau kết chuyển: còn được khấu trừ chuyển kỳ sau
			output_account,        # TK ghi Nợ khi kết chuyển (leaf 33311)
			input_account,         # TK ghi Có khi kết chuyển (leaf 1331)
		}
	"""
	require_accounting_read(company)
	to_date = to_date or nowdate()
	return _compute(company, to_date)


@frappe.whitelist()
def close_vat_period(company, posting_date=None):
	"""Thực hiện kết chuyển thuế GTGT cuối kỳ đến hết ngày ``posting_date``.

	Tính số dư như preview; nếu offset>0 tạo Journal Entry **Nợ 33311 / Có 1331 =
	offset** và submit. Nếu offset<=0 → KHÔNG tạo JE (không có gì để bù trừ), trả
	journal_entry=None kèm cờ ``message`` giải thích.

	Returns:
		{journal_entry, offset, remaining_payable, remaining_deductible,
		 output_account, input_account, message}
	"""
	require_accounting_read(company)
	posting_date = posting_date or nowdate()

	data = _compute(company, posting_date)
	offset = flt(data["offset"])

	if offset <= 0:
		# Không có gì để bù trừ — nêu rõ lý do dựa trên số dư 2 bên.
		if flt(data["output_vat"]) <= 0:
			msg = _("Không có thuế GTGT đầu ra phải nộp đến {0} — không cần kết chuyển.").format(
				posting_date
			)
		elif flt(data["input_vat"]) <= 0:
			msg = _(
				"Không có thuế GTGT đầu vào được khấu trừ đến {0} — không cần kết chuyển."
			).format(posting_date)
		else:
			msg = _("Số kết chuyển bằng 0 — không tạo bút toán.")
		return {
			"journal_entry": None,
			"offset": 0.0,
			"remaining_payable": flt(data["remaining_payable"]),
			"remaining_deductible": flt(data["remaining_deductible"]),
			"output_account": data["output_account"],
			"input_account": data["input_account"],
			"message": msg,
		}

	cost_center = frappe.get_cached_value("Company", company, "cost_center")

	debit_line = {
		"account": data["output_account"],  # 33311 — giảm thuế đầu ra phải nộp
		"debit_in_account_currency": offset,
	}
	credit_line = {
		"account": data["input_account"],  # 1331 — giảm thuế đầu vào được khấu trừ
		"credit_in_account_currency": offset,
	}
	if cost_center:
		debit_line["cost_center"] = cost_center
		credit_line["cost_center"] = cost_center

	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": posting_date,
			"user_remark": _("Kết chuyển thuế GTGT cuối kỳ đến {0}: Nợ {1} / Có {2} = {3}").format(
				posting_date, data["output_account"], data["input_account"], offset
			),
			"accounts": [debit_line, credit_line],
		}
	)
	# Bút toán kết chuyển cuối kỳ có thể rơi vào kỳ đang khóa sổ theo ngày cuối kỳ —
	# cờ này để guard đóng sổ (hooks.py) cho phép ghi, giống asset_ccdc/stock.
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	return {
		"journal_entry": je.name,
		"offset": offset,
		"remaining_payable": flt(data["remaining_payable"]),
		"remaining_deductible": flt(data["remaining_deductible"]),
		"output_account": data["output_account"],
		"input_account": data["input_account"],
		"message": _("Đã kết chuyển {0} — bút toán {1} (Nợ {2} / Có {3}).").format(
			offset, je.name, data["output_account"], data["input_account"]
		),
	}
