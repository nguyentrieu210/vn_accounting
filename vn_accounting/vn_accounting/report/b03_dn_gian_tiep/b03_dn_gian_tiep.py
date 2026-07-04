# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""B03-DN-GT — Báo cáo lưu chuyển tiền tệ (PHƯƠNG PHÁP GIÁN TIẾP), TT200 RÚT GỌN.

Khác B03-DN (PP trực tiếp, data-driven qua template): báo cáo này TÍNH TRỰC TIẾP
từ GL Entry + engine B02, mỗi dòng có cột "Nguồn số liệu" (thuyết minh) nêu rõ
cách lấy:

	01  Lợi nhuận trước thuế            = mã số 50 của B02-DN (fs_engine, mẫu mặc
	                                      định theo chế độ kế toán của Company)
	02  Khấu hao TSCĐ và BĐSĐT           = phát sinh CÓ TK 214 trong kỳ
	08  LN trước thay đổi vốn lưu động   = 01 + 02
	09  Tăng/giảm các khoản phải thu     = dư ĐẦU − dư CUỐI (131,138 phía dư Nợ
	                                      theo từng đối tượng) — phải thu TĂNG
	                                      thì dòng tiền GIẢM (số âm)
	10  Tăng/giảm hàng tồn kho           = dư ĐẦU − dư CUỐI TK 15x (dư thuần Nợ)
	11  Tăng/giảm các khoản phải trả     = dư CUỐI − dư ĐẦU (331,333,334,335,338
	                                      phía dư Có theo từng đối tượng)
	20  LCTT thuần từ HĐ kinh doanh      = 08 + 09 + 10 + 11
	60  Tiền & tương đương tiền đầu kỳ   = dư Nợ TK 111,112,113 đầu kỳ
	70  Tiền & tương đương tiền cuối kỳ  = dư Nợ TK 111,112,113 cuối kỳ
	50  LCTT thuần trong kỳ              = 70 − 60 (gồm cả HĐ đầu tư/tài chính
	                                      chưa bóc tách — mẫu rút gọn)

Đây là mức TT200 RÚT GỌN: chưa tách dự phòng, lãi/lỗ CLTG, lãi vay... (các
điều chỉnh đó nằm lẫn trong LN trước thuế và chênh lệch 50 − 20).
Kỳ trước = khoảng thời gian liền trước cùng độ dài với kỳ này (như B02/B03).
Mapping chỉ tiêu ↔ TK là DRAFT — cần kế toán trưởng xác nhận."""

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, getdate

from vn_accounting.vn_accounting.report import fs_engine

INDENT = " " * 4

# Nhóm TK vốn lưu động (token theo quy ước fs_engine.parse_account_tokens)
RECEIVABLE_TOKENS = "131:DU_NO,138:DU_NO"
INVENTORY_TOKENS = "15"
PAYABLE_TOKENS = "331:DU_CO,333:DU_CO,334:DU_CO,335:DU_CO,338:DU_CO"
CASH_TOKENS = "111:DU_NO,112:DU_NO,113:DU_NO"

# Mã số B02-DN của "Tổng lợi nhuận kế toán trước thuế"
B02_PROFIT_BEFORE_TAX_CODE = "50"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))

	from_date = getdate(filters.from_date)
	to_date = getdate(filters.to_date)
	if from_date > to_date:
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))

	# Kỳ trước = khoảng liền trước cùng độ dài với kỳ này (như B02/B03)
	period_days = date_diff(to_date, from_date)
	prev_to = add_days(from_date, -1)
	prev_from = add_days(prev_to, -period_days)

	current = _compute_period(filters.company, from_date, to_date)
	previous = _compute_period(filters.company, prev_from, prev_to)

	data = []
	for row in _build_rows():
		out = {
			"chi_tieu": (INDENT * row.get("indent", 0)) + row["chi_tieu"],
			"ma_so": row.get("ma_so"),
			"thuyet_minh": row.get("thuyet_minh"),
			"bold": row.get("bold", 0),
		}
		key = row.get("key")
		out["so_ky_nay"] = current.get(key) if key else None
		out["so_ky_truoc"] = previous.get(key) if key else None
		data.append(out)
	return get_columns(), data


def _compute_period(company, from_date, to_date):
	"""Tính mọi chỉ tiêu của 1 kỳ → dict {key: value}."""
	values = {}

	# 01 — LN trước thuế: mã số 50 của B02-DN qua fs_engine (mẫu mặc định)
	values["profit_before_tax"] = _profit_before_tax(company, from_date, to_date)

	# 02 — khấu hao: phát sinh CÓ TK 214 trong kỳ
	values["depreciation"] = _credit_of_214(company, from_date, to_date)

	values["operating_before_wc"] = values["profit_before_tax"] + values["depreciation"]

	# Δ vốn lưu động: snapshot số dư đầu kỳ (liền trước from_date) vs cuối kỳ
	opening_rows = fs_engine.get_balance_rows(company, add_days(from_date, -1))
	closing_rows = fs_engine.get_balance_rows(company, to_date)

	def balance(expression, rows):
		tokens = fs_engine.parse_account_tokens(expression)
		return fs_engine.evaluate_balance_tokens(tokens, rows)

	# Phải thu/tồn kho TĂNG → tiền GIẢM: lấy đầu − cuối
	values["delta_receivable"] = balance(RECEIVABLE_TOKENS, opening_rows) - balance(
		RECEIVABLE_TOKENS, closing_rows
	)
	values["delta_inventory"] = balance(INVENTORY_TOKENS, opening_rows) - balance(
		INVENTORY_TOKENS, closing_rows
	)
	# Phải trả TĂNG → tiền TĂNG: lấy cuối − đầu
	values["delta_payable"] = balance(PAYABLE_TOKENS, closing_rows) - balance(
		PAYABLE_TOKENS, opening_rows
	)

	values["net_operating"] = (
		values["operating_before_wc"]
		+ values["delta_receivable"]
		+ values["delta_inventory"]
		+ values["delta_payable"]
	)

	values["cash_opening"] = balance(CASH_TOKENS, opening_rows)
	values["cash_closing"] = balance(CASH_TOKENS, closing_rows)
	values["net_change"] = values["cash_closing"] - values["cash_opening"]
	return {key: flt(value) for key, value in values.items()}


def _profit_before_tax(company, from_date, to_date):
	"""Mã số 50 (Tổng LN kế toán trước thuế) của B02-DN cho kỳ from-to."""
	template = fs_engine.get_default_template("B02-DN", company)
	rows = fs_engine.compute_statement(
		template,
		company,
		[{"key": "value", "mode": "period", "from_date": from_date, "to_date": to_date}],
	)
	for row in rows:
		if (row.get("ma_so") or "").strip() == B02_PROFIT_BEFORE_TAX_CODE:
			return flt(row.get("value"))
	frappe.throw(
		_("Mẫu B02-DN {0} không có mã số {1} (Tổng lợi nhuận kế toán trước thuế)").format(
			template, B02_PROFIT_BEFORE_TAX_CODE
		)
	)


def _credit_of_214(company, from_date, to_date):
	"""Phát sinh Có TK 214 (hao mòn lũy kế) trong kỳ — số khấu hao đã trích."""
	row = frappe.db.sql(
		"""
		SELECT SUM(gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND acc.account_number LIKE %(prefix)s
		""",
		{"company": company, "from_date": from_date, "to_date": to_date, "prefix": "214%"},
	)
	return flt(row[0][0]) if row else 0.0


def _build_rows():
	"""Khung dòng cố định của mẫu rút gọn (key → giá trị từng kỳ)."""
	return [
		{
			"chi_tieu": _("I. LƯU CHUYỂN TIỀN TỪ HOẠT ĐỘNG KINH DOANH"),
			"bold": 1,
		},
		{
			"chi_tieu": _("Lợi nhuận trước thuế"),
			"ma_so": "01",
			"key": "profit_before_tax",
			"thuyet_minh": _("B02-DN mã số 50"),
			"indent": 1,
		},
		{
			"chi_tieu": _("Điều chỉnh: Khấu hao TSCĐ và BĐSĐT"),
			"ma_so": "02",
			"key": "depreciation",
			"thuyet_minh": _("Phát sinh Có TK 214 trong kỳ"),
			"indent": 1,
		},
		{
			"chi_tieu": _("Lợi nhuận từ HĐKD trước thay đổi vốn lưu động"),
			"ma_so": "08",
			"key": "operating_before_wc",
			"thuyet_minh": _("= 01 + 02"),
			"bold": 1,
			"indent": 1,
		},
		{
			"chi_tieu": _("Tăng (-)/giảm (+) các khoản phải thu"),
			"ma_so": "09",
			"key": "delta_receivable",
			"thuyet_minh": _("Δ dư Nợ 131,138 (đầu kỳ − cuối kỳ)"),
			"indent": 1,
		},
		{
			"chi_tieu": _("Tăng (-)/giảm (+) hàng tồn kho"),
			"ma_so": "10",
			"key": "delta_inventory",
			"thuyet_minh": _("Δ dư TK 15x (đầu kỳ − cuối kỳ)"),
			"indent": 1,
		},
		{
			"chi_tieu": _("Tăng (+)/giảm (-) các khoản phải trả"),
			"ma_so": "11",
			"key": "delta_payable",
			"thuyet_minh": _("Δ dư Có 331,333,334,335,338 (cuối kỳ − đầu kỳ)"),
			"indent": 1,
		},
		{
			"chi_tieu": _("Lưu chuyển tiền thuần từ hoạt động kinh doanh"),
			"ma_so": "20",
			"key": "net_operating",
			"thuyet_minh": _("= 08 + 09 + 10 + 11"),
			"bold": 1,
		},
		{
			"chi_tieu": _("II. THAM CHIẾU TIỀN VÀ TƯƠNG ĐƯƠNG TIỀN"),
			"bold": 1,
		},
		{
			"chi_tieu": _("Tiền và tương đương tiền đầu kỳ"),
			"ma_so": "60",
			"key": "cash_opening",
			"thuyet_minh": _("Dư Nợ 111,112,113 đầu kỳ"),
			"indent": 1,
		},
		{
			"chi_tieu": _("Tiền và tương đương tiền cuối kỳ"),
			"ma_so": "70",
			"key": "cash_closing",
			"thuyet_minh": _("Dư Nợ 111,112,113 cuối kỳ"),
			"indent": 1,
		},
		{
			"chi_tieu": _("Lưu chuyển tiền thuần trong kỳ"),
			"ma_so": "50",
			"key": "net_change",
			"thuyet_minh": _("= 70 − 60 (gồm HĐ đầu tư/tài chính chưa bóc tách)"),
			"bold": 1,
		},
	]


def get_columns():
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 380},
		{"fieldname": "ma_so", "label": _("Mã số"), "fieldtype": "Data", "width": 70},
		{
			"fieldname": "thuyet_minh",
			"label": _("Nguồn số liệu"),
			"fieldtype": "Data",
			"width": 280,
		},
		{"fieldname": "so_ky_nay", "label": _("Kỳ này"), "fieldtype": "Currency", "width": 160},
		{"fieldname": "so_ky_truoc", "label": _("Kỳ trước"), "fieldtype": "Currency", "width": 160},
	]
