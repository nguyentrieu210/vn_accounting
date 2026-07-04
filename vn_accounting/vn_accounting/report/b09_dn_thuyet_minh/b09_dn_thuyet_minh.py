# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""B09-DN — Thuyết minh báo cáo tài chính (RÚT GỌN, data-driven từ GL Entry).

Không phải bản thuyết minh đầy đủ theo TT200 (nhiều phần diễn giải chính sách
kế toán phải viết tay) — báo cáo này tự động lập CÁC BẢNG SỐ LIỆU thuyết minh
từ sổ cái, mỗi mục 1 section (dòng tiêu đề đậm + dòng chi tiết + dòng cộng):

	1. Tiền và tương đương tiền     — từng TK leaf 111/112/113 (dư đầu/cuối kỳ)
	2. Phải thu của khách hàng      — TK 131 theo từng khách hàng, TOP 5 dư cuối
	                                  lớn nhất, còn lại gộp "Khách hàng khác"
	3. Hàng tồn kho                 — từng TK leaf 15x
	4. Tăng giảm TSCĐ               — nguyên giá theo TK leaf 211/212/213/217,
	                                  hao mòn lũy kế TK 214 (ghi âm)
	5. Vay và nợ thuê tài chính     — từng TK leaf 341 (dư Có)
	6. Phải trả người bán           — TK 331 theo từng NCC, TOP 5 + "NCC khác"
	7. Vốn chủ sở hữu               — từng TK leaf 411/421 (dư Có thuần)
	8. Doanh thu và chi phí SXKD    — phát sinh trong kỳ 511/515/711/521/632/
	                                  635/641/642/811 (loại chứng từ kết chuyển
	                                  911, cột "Số cuối kỳ" = phát sinh kỳ này)

Số dư đầu kỳ = GL đến hết ngày liền trước "Từ ngày"; cuối kỳ = đến hết "Đến
ngày". Mapping chỉ tiêu ↔ TK là DRAFT — cần kế toán trưởng xác nhận."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate

TOP_PARTY = 5
TOLERANCE = 0.005

# (prefix, dấu hiển thị): dư Nợ thuần → sign +1; dư Có thuần → lấy Có - Nợ
CASH_PREFIXES = ("111", "112", "113")
INVENTORY_PREFIXES = ("151", "152", "153", "154", "155", "156", "157", "158")
FIXED_ASSET_COST_PREFIXES = ("211", "212", "213", "217")
LOAN_PREFIXES = ("341",)
EQUITY_PREFIXES = ("411", "421")

# Mục 8: (nhãn, prefix, chiều phát sinh: "CO" = Có - Nợ, "NO" = Nợ - Có)
PNL_LINES = (
	("Doanh thu bán hàng và cung cấp dịch vụ (511)", "511", "CO"),
	("Các khoản giảm trừ doanh thu (521)", "521", "NO"),
	("Doanh thu hoạt động tài chính (515)", "515", "CO"),
	("Thu nhập khác (711)", "711", "CO"),
	("Giá vốn hàng bán (632)", "632", "NO"),
	("Chi phí tài chính (635)", "635", "NO"),
	("Chi phí bán hàng (641)", "641", "NO"),
	("Chi phí quản lý doanh nghiệp (642)", "642", "NO"),
	("Chi phí khác (811)", "811", "NO"),
)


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

	opening_date = add_days(from_date, -1)
	company = filters.company

	opening = _balance_by_account(company, opening_date)
	closing = _balance_by_account(company, to_date)

	data = []
	data += _section_accounts(
		"1", _("Tiền và tương đương tiền"), company, CASH_PREFIXES, opening, closing, sign=1
	)
	data += _section_party(
		"2", _("Phải thu của khách hàng (TK 131)"), company, "131", opening_date, to_date,
		sign=1, other_label=_("Khách hàng khác"),
	)
	data += _section_accounts(
		"3", _("Hàng tồn kho"), company, INVENTORY_PREFIXES, opening, closing, sign=1
	)
	data += _section_fixed_assets("4", company, opening, closing)
	data += _section_accounts(
		"5", _("Vay và nợ thuê tài chính (TK 341)"), company, LOAN_PREFIXES, opening, closing,
		sign=-1,
	)
	data += _section_party(
		"6", _("Phải trả người bán (TK 331)"), company, "331", opening_date, to_date,
		sign=-1, other_label=_("Nhà cung cấp khác"),
	)
	data += _section_accounts(
		"7", _("Vốn chủ sở hữu"), company, EQUITY_PREFIXES, opening, closing, sign=-1
	)
	data += _section_pnl("8", company, from_date, to_date)
	return get_columns(), data


def get_columns():
	return [
		{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 360},
		{"fieldname": "ma_tk", "label": _("TK"), "fieldtype": "Data", "width": 80},
		{"fieldname": "so_dau_ky", "label": _("Số đầu kỳ"), "fieldtype": "Currency", "width": 160},
		{"fieldname": "so_cuoi_ky", "label": _("Số cuối kỳ"), "fieldtype": "Currency", "width": 160},
		{"fieldname": "ghi_chu", "label": _("Ghi chú"), "fieldtype": "Data", "width": 220},
	]


# ---------------------------------------------------------------------------
# Truy vấn GL
# ---------------------------------------------------------------------------


def _balance_by_account(company, as_of_date):
	"""Số dư thuần (Nợ - Có) đến hết as_of_date theo account_number leaf."""
	rows = frappe.db.sql(
		"""
		SELECT acc.account_number, MAX(acc.account_name), SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of_date)s
			AND IFNULL(acc.account_number, '') != ''
		GROUP BY acc.account_number
		""",
		{"company": company, "as_of_date": as_of_date},
	)
	return {row[0]: (row[1], flt(row[2])) for row in rows}


def _party_balances(company, prefix, as_of_date):
	"""Số dư thuần theo đối tượng của các TK bắt đầu bằng prefix → {party: net}."""
	rows = frappe.db.sql(
		"""
		SELECT IFNULL(gle.party, ''), SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of_date)s
			AND acc.account_number LIKE %(prefix)s
		GROUP BY gle.party
		""",
		{"company": company, "as_of_date": as_of_date, "prefix": prefix + "%"},
	)
	return {row[0]: flt(row[1]) for row in rows}


# ---------------------------------------------------------------------------
# Dựng section
# ---------------------------------------------------------------------------


def _header(section, label):
	return {"chi_tieu": "{0}. {1}".format(section, label), "bold": 1}


def _total_row(label, so_dau_ky, so_cuoi_ky):
	return {
		"chi_tieu": label,
		"so_dau_ky": flt(so_dau_ky),
		"so_cuoi_ky": flt(so_cuoi_ky),
		"bold": 1,
	}


def _matching_numbers(balances, prefixes):
	out = []
	for number in balances:
		if number and any(str(number).startswith(p) for p in prefixes):
			out.append(number)
	return sorted(out)


def _section_accounts(section, label, company, prefixes, opening, closing, sign=1, note=None):
	"""Section liệt kê từng TK leaf theo prefix: dư đầu/cuối (sign=-1: dư Có)."""
	rows = [_header(section, label)]
	numbers = sorted(set(_matching_numbers(opening, prefixes)) | set(_matching_numbers(closing, prefixes)))
	total_open = total_close = 0.0
	for number in numbers:
		name_open, bal_open = opening.get(number, (None, 0.0))
		name_close, bal_close = closing.get(number, (None, 0.0))
		value_open = flt(bal_open) * sign
		value_close = flt(bal_close) * sign
		if abs(value_open) <= TOLERANCE and abs(value_close) <= TOLERANCE:
			continue
		rows.append(
			{
				"chi_tieu": "    " + (name_close or name_open or number),
				"ma_tk": number,
				"so_dau_ky": value_open,
				"so_cuoi_ky": value_close,
				"ghi_chu": note,
			}
		)
		total_open += value_open
		total_close += value_close
	rows.append(_total_row(_("Cộng"), total_open, total_close))
	return rows


def _section_party(section, label, company, prefix, opening_date, to_date, sign, other_label):
	"""Section công nợ theo đối tượng: TOP dư cuối lớn nhất + dòng gộp còn lại."""
	rows = [_header(section, label)]
	opening = _party_balances(company, prefix, opening_date)
	closing = _party_balances(company, prefix, to_date)
	parties = sorted(
		set(opening) | set(closing),
		key=lambda p: abs(flt(closing.get(p))) ,
		reverse=True,
	)
	total_open = total_close = other_open = other_close = 0.0
	shown = 0
	for party in parties:
		value_open = flt(opening.get(party)) * sign
		value_close = flt(closing.get(party)) * sign
		if abs(value_open) <= TOLERANCE and abs(value_close) <= TOLERANCE:
			continue
		total_open += value_open
		total_close += value_close
		if shown < TOP_PARTY and party:
			rows.append(
				{
					"chi_tieu": "    " + party,
					"ma_tk": prefix,
					"so_dau_ky": value_open,
					"so_cuoi_ky": value_close,
				}
			)
			shown += 1
		else:
			other_open += value_open
			other_close += value_close
	if abs(other_open) > TOLERANCE or abs(other_close) > TOLERANCE:
		rows.append(
			{
				"chi_tieu": "    " + other_label,
				"ma_tk": prefix,
				"so_dau_ky": other_open,
				"so_cuoi_ky": other_close,
			}
		)
	rows.append(_total_row(_("Cộng"), total_open, total_close))
	return rows


def _section_fixed_assets(section, company, opening, closing):
	"""Nguyên giá theo nhóm TK 211/212/213/217 + hao mòn lũy kế 214 (ghi âm)."""
	rows = _section_accounts(
		section,
		_("Tăng giảm tài sản cố định"),
		company,
		FIXED_ASSET_COST_PREFIXES,
		opening,
		closing,
		sign=1,
		note=_("Nguyên giá"),
	)
	total = rows.pop()  # dòng "Cộng" nguyên giá — thay bằng cộng sau hao mòn
	cost_open, cost_close = flt(total["so_dau_ky"]), flt(total["so_cuoi_ky"])

	dep_open = dep_close = 0.0
	for number in sorted(set(_matching_numbers(opening, ("214",))) | set(_matching_numbers(closing, ("214",)))):
		dep_open += flt(opening.get(number, (None, 0.0))[1])
		dep_close += flt(closing.get(number, (None, 0.0))[1])
	# 214 dư Có → net Nợ-Có âm: hiển thị đúng dấu âm (giá trị hao mòn trừ nguyên giá)
	if abs(dep_open) > TOLERANCE or abs(dep_close) > TOLERANCE:
		rows.append(
			{
				"chi_tieu": "    " + _("Hao mòn lũy kế"),
				"ma_tk": "214",
				"so_dau_ky": dep_open,
				"so_cuoi_ky": dep_close,
				"ghi_chu": _("Ghi âm — dư Có TK 214"),
			}
		)
	rows.append(
		_total_row(_("Giá trị còn lại"), cost_open + dep_open, cost_close + dep_close)
	)
	return rows


def _section_pnl(section, company, from_date, to_date):
	"""Mục 8: phát sinh DT-CP trong kỳ (loại chứng từ kết chuyển 911)."""
	from vn_accounting.vn_accounting.report import fs_engine

	period_rows = fs_engine.get_period_rows(company, from_date, to_date)
	sums = {}
	for number, debit, credit in period_rows:
		sums[number] = (flt(debit), flt(credit))

	rows = [_header(section, _("Doanh thu và chi phí sản xuất kinh doanh"))]
	for label, prefix, direction in PNL_LINES:
		debit = credit = 0.0
		for number, (d, c) in sums.items():
			if number and str(number).startswith(prefix):
				debit += d
				credit += c
		value = (credit - debit) if direction == "CO" else (debit - credit)
		rows.append(
			{
				"chi_tieu": "    " + _(label),
				"ma_tk": prefix,
				"so_cuoi_ky": value,
				"ghi_chu": _("Phát sinh trong kỳ"),
			}
		)
	return rows
