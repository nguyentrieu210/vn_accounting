# -*- coding: utf-8 -*-
"""Phân tích theo thời gian — ENGINE PHÂN TÍCH PERIOD-SERIES (mỗi kỳ 1 cột).

Một Script Report phủ cụm báo cáo MISA "Báo cáo phân tích" mục 2 catalog
(docs/MISA_Report_Catalog.md — phần Phân tích BCTC): chia khoảng [from_date,
to_date] thành các KỲ (Tháng | Quý | Năm) trong Python, mỗi kỳ 1 cột, chọn
nội dung bằng filter `view` (Select — WHITELIST, không nội suy vào SQL):

	bcdtk                    → BCĐTK theo thời gian: dư cuối mỗi kỳ theo TK cấp 1
	                           (3 số đầu account_number; TK loại 3/4 hiển thị dư
	                           Có dương theo _net_sign_balance của fs_engine)
	kqkd                     → KQKD theo thời gian: DT/GV/CP/LN từng kỳ
	kqkd_tyle                → KQKD so sánh TỶ LỆ % trên doanh thu thuần từng kỳ
	doanh_thu_chitiet        → chi tiết doanh thu: từng TK 511* × kỳ (Có - Nợ)
	chi_phi_chitiet          → chi tiết chi phí: từng TK 6* × kỳ (Nợ - Có);
	                           nhận thêm filter cost_center (tùy chọn) → phủ mẫu
	                           "KQKD chi tiết DT+CP theo đơn vị" ở mức chi phí
	tang_truong_bcdkt        → Δ% chỉ tiêu lớn TS/NV giữa các kỳ (giá trị + Δ%)
	tang_truong_bcdkt_tomluoc→ như trên nhưng chỉ các dòng tổng (tóm lược)
	co_cau_ts_nv             → % cơ cấu: dòng tài sản / Tổng TS, dòng nguồn vốn
	                           / Tổng NV cuối mỗi kỳ
	tang_truong_kqkd         → KQKD từng kỳ + Δ% so kỳ liền trước
	kha_nang_tao_tien        → thu/chi tiền (111+112) mỗi kỳ tách theo hoạt động
	                           KD/ĐT/TC — GHI CHÚ: phân loại ĐƠN GIẢN theo TK
	                           đối ứng cùng chứng từ (đối ứng 12/21/22/24 → Đầu
	                           tư; 34/41 → Tài chính; còn lại → Kinh doanh);
	                           chứng từ chỉ chạm TK tiền (chuyển nội bộ) bỏ qua.
	lctt_theo_thoi_gian      → B03-DN (PP trực tiếp, data-driven fs_engine)
	                           mỗi kỳ 1 cột.

Nguồn số liệu: GL Entry (is_cancelled = 0) qua fs_engine.get_balance_rows /
get_period_rows (loại chứng từ kết chuyển 911 với số phát sinh kỳ) — cùng
nguồn với B01/B02/B03 nên số khớp giữa các báo cáo.

GHI CHÚ đơn giản hóa (DRAFT — cần kế toán trưởng xác nhận):
- KQKD gom theo prefix TK: 511/521 doanh thu-giảm trừ, 632 giá vốn, 515/635
  tài chính, 641 CPBH, 642 CPQLDN (site TT133 hạch toán 6421/6422 thì cả hai
  nằm trong dòng 642), 711/811 khác, 821 thuế TNDN.
- Nhóm chỉ tiêu BCĐKT gom theo prefix 2 số đầu (11 tiền, 12 ĐTTC NH, 13 phải
  thu, 15 HTK, 21 TSCĐ...) — chưa tách ngắn/dài hạn theo TK chi tiết.

v16 chặn aggregate trong fields của frappe.get_all → mọi tổng hợp dùng
frappe.db.sql THAM SỐ HÓA; view/granularity lấy từ whitelist dict.
"""

import frappe
from frappe import _
from frappe.utils import add_months, flt, get_first_day, get_last_day, getdate

from vn_accounting.vn_accounting.report import fs_engine

INDENT = " " * 4
GRANULARITIES = ("Tháng", "Quý", "Năm")
MAX_PERIODS = 36
TOL = 0.005

# ---------------------------------------------------------------------------
# Chia kỳ (Python thuần — không đụng SQL)
# ---------------------------------------------------------------------------


def build_periods(from_date, to_date, granularity):
	"""Chia [from_date, to_date] thành các kỳ theo lịch, clamp 2 đầu.

	Trả list dict: {"key": "p1", "label": "Tháng 11/2026", "from_date", "to_date"}.
	"""
	from_date, to_date = getdate(from_date), getdate(to_date)
	if granularity == "Năm":
		start = getdate("{0}-01-01".format(from_date.year))
		step = 12
	elif granularity == "Quý":
		quarter_month = ((from_date.month - 1) // 3) * 3 + 1
		start = getdate("{0}-{1:02d}-01".format(from_date.year, quarter_month))
		step = 3
	else:  # Tháng
		start = get_first_day(from_date)
		step = 1

	periods = []
	idx = 0
	while start <= to_date:
		idx += 1
		if idx > MAX_PERIODS:
			frappe.throw(
				_("Khoảng thời gian quá dài: tối đa {0} kỳ. Hãy thu hẹp Từ/Đến ngày hoặc tăng độ chia kỳ.").format(
					MAX_PERIODS
				)
			)
		end = get_last_day(add_months(start, step - 1))
		periods.append(
			{
				"key": "p{0}".format(idx),
				"label": _period_label(start, granularity),
				"from_date": max(start, from_date),
				"to_date": min(end, to_date),
			}
		)
		start = add_months(start, step)
	return periods


def _period_label(start, granularity):
	if granularity == "Năm":
		return "Năm {0}".format(start.year)
	if granularity == "Quý":
		return "Quý {0}/{1}".format((start.month - 1) // 3 + 1, start.year)
	return "Tháng {0:02d}/{1}".format(start.month, start.year)


def period_key_for(periods, posting_date):
	posting_date = getdate(posting_date)
	for p in periods:
		if p["from_date"] <= posting_date <= p["to_date"]:
			return p["key"]
	return None


# ---------------------------------------------------------------------------
# Khung report
# ---------------------------------------------------------------------------


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	periods = build_periods(filters.from_date, filters.to_date, filters.granularity)
	handler = VIEWS[filters.view]["handler"]
	return handler(filters, periods)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày và Đến ngày"))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	if not filters.get("granularity"):
		filters.granularity = "Tháng"
	if filters.granularity not in GRANULARITIES:
		frappe.throw(_("Độ chia kỳ không hợp lệ: {0}").format(frappe.bold(filters.granularity)))
	if not filters.get("view"):
		filters.view = "kqkd"
	if filters.view not in VIEWS:
		frappe.throw(_("Nội dung phân tích không hợp lệ: {0}").format(frappe.bold(filters.view)))


def _label_column(label=None, width=340):
	return {"fieldname": "chi_tieu", "label": label or _("Chỉ tiêu"), "fieldtype": "Data", "width": width}


def _period_columns(periods, fieldtype="Currency", with_growth=False, precision=None):
	columns = []
	for p in periods:
		col = {"fieldname": p["key"], "label": p["label"], "fieldtype": fieldtype, "width": 140}
		if precision is not None:
			col["precision"] = precision
		columns.append(col)
		if with_growth:
			columns.append(
				{
					"fieldname": p["key"] + "_g",
					"label": "Δ% {0}".format(p["label"]),
					"fieldtype": "Percent",
					"precision": 2,
					"width": 110,
				}
			)
	return columns


def _growth(cur, prev):
	"""Δ% so kỳ trước — None khi không có kỳ trước hoặc kỳ trước = 0."""
	if prev is None or abs(flt(prev)) < 1e-9:
		return None
	return (flt(cur) - flt(prev)) / abs(flt(prev)) * 100.0


# ---------------------------------------------------------------------------
# Snapshot số liệu theo kỳ (dùng chung fs_engine)
# ---------------------------------------------------------------------------


def _prefix_net(rows, prefixes, mode):
	"""Tổng phát sinh theo prefix account_number: mode 'co' = Có - Nợ, 'no' = Nợ - Có."""
	total = 0.0
	for row in rows:
		acc, debit, credit = str(row[0] or ""), flt(row[1]), flt(row[2])
		if any(acc.startswith(p) for p in prefixes):
			total += (credit - debit) if mode == "co" else (debit - credit)
	return total


KQKD_ROWS = [
	{"key": "doanh_thu_thuan", "label": "1. Doanh thu thuần bán hàng và CCDV", "bold": 1},
	{"key": "gia_von", "label": "2. Giá vốn hàng bán", "bold": 0},
	{"key": "ln_gop", "label": "3. Lợi nhuận gộp (1 - 2)", "bold": 1},
	{"key": "dt_tc", "label": "4. Doanh thu hoạt động tài chính", "bold": 0},
	{"key": "cp_tc", "label": "5. Chi phí tài chính", "bold": 0},
	{"key": "cp_bh", "label": "6. Chi phí bán hàng", "bold": 0},
	{"key": "cp_ql", "label": "7. Chi phí quản lý doanh nghiệp", "bold": 0},
	{"key": "ln_thuan", "label": "8. LN thuần từ HĐKD (3 + 4 - 5 - 6 - 7)", "bold": 1},
	{"key": "tn_khac", "label": "9. Thu nhập khác", "bold": 0},
	{"key": "cp_khac", "label": "10. Chi phí khác", "bold": 0},
	{"key": "ln_truoc_thue", "label": "11. Tổng lợi nhuận kế toán trước thuế", "bold": 1},
	{"key": "thue_tndn", "label": "12. Chi phí thuế TNDN", "bold": 0},
	{"key": "ln_sau_thue", "label": "13. Lợi nhuận sau thuế TNDN", "bold": 1},
]


def _kqkd_snapshot(period_rows):
	s = {}
	s["doanh_thu_thuan"] = _prefix_net(period_rows, ("511",), "co") - _prefix_net(
		period_rows, ("521",), "no"
	)
	s["gia_von"] = _prefix_net(period_rows, ("632",), "no")
	s["ln_gop"] = s["doanh_thu_thuan"] - s["gia_von"]
	s["dt_tc"] = _prefix_net(period_rows, ("515",), "co")
	s["cp_tc"] = _prefix_net(period_rows, ("635",), "no")
	s["cp_bh"] = _prefix_net(period_rows, ("641",), "no")
	s["cp_ql"] = _prefix_net(period_rows, ("642",), "no")
	s["ln_thuan"] = s["ln_gop"] + s["dt_tc"] - s["cp_tc"] - s["cp_bh"] - s["cp_ql"]
	s["tn_khac"] = _prefix_net(period_rows, ("711",), "co")
	s["cp_khac"] = _prefix_net(period_rows, ("811",), "no")
	s["ln_truoc_thue"] = s["ln_thuan"] + s["tn_khac"] - s["cp_khac"]
	s["thue_tndn"] = _prefix_net(period_rows, ("821",), "no")
	s["ln_sau_thue"] = s["ln_truoc_thue"] - s["thue_tndn"]
	return s


def _kqkd_by_period(filters, periods):
	return {
		p["key"]: _kqkd_snapshot(
			fs_engine.get_period_rows(filters.company, p["from_date"], p["to_date"])
		)
		for p in periods
	}


# (key, label, prefixes, sign, bold, indent) — sign +1: dư Nợ - Có (tài sản),
# sign -1: dư Có - Nợ (nguồn vốn). Gom theo prefix account_number (DRAFT).
BS_ROWS_FULL = [
	("ts_nh", "A. TÀI SẢN NGẮN HẠN (loại 1)", ("1",), 1, 1, 0),
	("tien", "Tiền và tương đương tiền", ("11",), 1, 0, 1),
	("dttc_nh", "Đầu tư tài chính ngắn hạn", ("12",), 1, 0, 1),
	("phai_thu", "Các khoản phải thu", ("13",), 1, 0, 1),
	("ton_kho", "Hàng tồn kho", ("15",), 1, 0, 1),
	("ts_nh_khac", "Tài sản ngắn hạn khác", ("14", "16", "17", "18", "19"), 1, 0, 1),
	("ts_dh", "B. TÀI SẢN DÀI HẠN (loại 2)", ("2",), 1, 1, 0),
	("tscd", "Tài sản cố định", ("21",), 1, 0, 1),
	("ts_dh_khac", "Tài sản dài hạn khác", ("22", "23", "24", "25", "26", "27", "28", "29"), 1, 0, 1),
	("tong_ts", "TỔNG TÀI SẢN (A + B)", ("1", "2"), 1, 1, 0),
	("no_pt", "C. NỢ PHẢI TRẢ (loại 3)", ("3",), -1, 1, 0),
	("vcsh", "D. VỐN CHỦ SỞ HỮU (loại 4)", ("4",), -1, 1, 0),
	("tong_nv", "TỔNG NGUỒN VỐN (C + D)", ("3", "4"), -1, 1, 0),
]
BS_KEYS_TOMLUOC = ("ts_nh", "ts_dh", "tong_ts", "no_pt", "vcsh", "tong_nv")


def _bs_by_period(filters, periods):
	out = {}
	for p in periods:
		rows = fs_engine.get_balance_rows(filters.company, p["to_date"])
		vals = {}
		for key, _label, prefixes, sign, _bold, _indent in BS_ROWS_FULL:
			total = 0.0
			for acc, bal in rows:
				acc = str(acc or "")
				if any(acc.startswith(pf) for pf in prefixes):
					total += flt(bal)
			vals[key] = total * sign
		out[p["key"]] = vals
	return out


# ---------------------------------------------------------------------------
# View: BCĐTK theo thời gian
# ---------------------------------------------------------------------------


def _account_names_level1(company):
	accounts = frappe.get_all(
		"Account", filters={"company": company}, fields=["account_number", "account_name"]
	)
	names = {}
	for acc in accounts:
		number = (acc.account_number or "").strip()
		if len(number) == 3 and number not in names:
			names[number] = acc.account_name
	return names


def _view_bcdtk(filters, periods):
	names = _account_names_level1(filters.company)
	values = {}
	for p in periods:
		for acc, bal in fs_engine.get_balance_rows(filters.company, p["to_date"]):
			tk = str(acc or "")[:3]
			if len(tk) < 3:
				continue
			values.setdefault(tk, {})
			values[tk][p["key"]] = values[tk].get(p["key"], 0.0) + flt(bal)

	data = []
	for tk in sorted(values):
		sign = fs_engine._net_sign_balance(tk)
		row = {"account_number": tk, "chi_tieu": names.get(tk) or ""}
		has_value = False
		for p in periods:
			val = flt(values[tk].get(p["key"])) * sign
			row[p["key"]] = val
			if abs(val) > TOL:
				has_value = True
		if has_value:
			data.append(row)

	columns = [
		{"fieldname": "account_number", "label": _("Số hiệu TK"), "fieldtype": "Data", "width": 100},
		_label_column(_("Tên tài khoản"), 260),
	] + _period_columns(periods)
	return columns, data


# ---------------------------------------------------------------------------
# View: KQKD theo thời gian (+ tỷ lệ trên DT, + tăng trưởng)
# ---------------------------------------------------------------------------


def _view_kqkd(filters, periods):
	by_period = _kqkd_by_period(filters, periods)
	data = []
	for spec in KQKD_ROWS:
		row = {"chi_tieu": spec["label"], "bold": spec["bold"]}
		for p in periods:
			row[p["key"]] = flt(by_period[p["key"]].get(spec["key"]))
		data.append(row)
	return [_label_column()] + _period_columns(periods), data


def _view_kqkd_tyle(filters, periods):
	by_period = _kqkd_by_period(filters, periods)
	data = []
	for spec in KQKD_ROWS:
		row = {"chi_tieu": spec["label"], "bold": spec["bold"]}
		for p in periods:
			revenue = flt(by_period[p["key"]].get("doanh_thu_thuan"))
			value = flt(by_period[p["key"]].get(spec["key"]))
			row[p["key"]] = (value / revenue * 100.0) if abs(revenue) > 1e-9 else None
		data.append(row)
	return [_label_column()] + _period_columns(periods, "Percent", precision=2), data


def _view_tang_truong_kqkd(filters, periods):
	by_period = _kqkd_by_period(filters, periods)
	data = []
	for spec in KQKD_ROWS:
		row = {"chi_tieu": spec["label"], "bold": spec["bold"]}
		prev = None
		for p in periods:
			value = flt(by_period[p["key"]].get(spec["key"]))
			row[p["key"]] = value
			row[p["key"] + "_g"] = _growth(value, prev)
			prev = value
		data.append(row)
	return [_label_column()] + _period_columns(periods, with_growth=True), data


# ---------------------------------------------------------------------------
# View: tăng trưởng / cơ cấu BCĐKT
# ---------------------------------------------------------------------------


def _bs_growth_view(filters, periods, keys=None):
	by_period = _bs_by_period(filters, periods)
	data = []
	for key, label, _prefixes, _sign, bold, indent in BS_ROWS_FULL:
		if keys and key not in keys:
			continue
		row = {"chi_tieu": (INDENT * indent) + label, "bold": bold}
		prev = None
		for p in periods:
			value = flt(by_period[p["key"]].get(key))
			row[p["key"]] = value
			row[p["key"] + "_g"] = _growth(value, prev)
			prev = value
		data.append(row)
	return [_label_column()] + _period_columns(periods, with_growth=True), data


def _view_tang_truong_bcdkt(filters, periods):
	return _bs_growth_view(filters, periods)


def _view_tang_truong_bcdkt_tomluoc(filters, periods):
	return _bs_growth_view(filters, periods, keys=BS_KEYS_TOMLUOC)


def _view_co_cau_ts_nv(filters, periods):
	by_period = _bs_by_period(filters, periods)
	data = []
	for key, label, _prefixes, sign, bold, indent in BS_ROWS_FULL:
		row = {"chi_tieu": (INDENT * indent) + label, "bold": bold}
		for p in periods:
			vals = by_period[p["key"]]
			denom = flt(vals.get("tong_ts")) if sign > 0 else flt(vals.get("tong_nv"))
			value = flt(vals.get(key))
			row[p["key"]] = (value / denom * 100.0) if abs(denom) > 1e-9 else None
		data.append(row)
	return [_label_column()] + _period_columns(periods, "Percent", precision=2), data


# ---------------------------------------------------------------------------
# View: chi tiết doanh thu / chi phí theo kỳ
# ---------------------------------------------------------------------------


def _detail_rows(company, from_date, to_date, pattern, cost_center=None):
	"""Phát sinh Nợ/Có theo (TK khớp pattern, ngày) — loại chứng từ kết chuyển 911.

	pattern là hằng trong code ('511%' / '6%') — KHÔNG từ input người dùng;
	cost_center tham số hóa.
	"""
	conditions = ""
	params = {
		"company": company,
		"from_date": from_date,
		"to_date": to_date,
		"pattern": pattern,
		"pnl_closing": fs_engine.PNL_CLOSING_ACCOUNT_PREFIX + "%",
	}
	if cost_center:
		conditions += " AND gle.cost_center = %(cost_center)s"
		params["cost_center"] = cost_center
	return frappe.db.sql(
		"""
		SELECT acc.account_number, MAX(acc.account_name), gle.posting_date,
			SUM(gle.debit), SUM(gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND acc.account_number LIKE %(pattern)s
			{conditions}
			AND NOT EXISTS (
				SELECT 1
				FROM `tabGL Entry` g2
				INNER JOIN `tabAccount` a2 ON a2.name = g2.account
				WHERE g2.voucher_type = gle.voucher_type
					AND g2.voucher_no = gle.voucher_no
					AND g2.is_cancelled = 0
					AND a2.account_number LIKE %(pnl_closing)s
			)
		GROUP BY acc.account_number, gle.posting_date
		""".format(conditions=conditions),
		params,
	)


def _detail_view(filters, periods, pattern, mode, account_label):
	rows = _detail_rows(
		filters.company,
		periods[0]["from_date"],
		periods[-1]["to_date"],
		pattern,
		filters.get("cost_center"),
	)
	accounts = {}
	for acc_no, acc_name, posting_date, debit, credit in rows:
		pkey = period_key_for(periods, posting_date)
		if not pkey:
			continue
		value = (flt(credit) - flt(debit)) if mode == "co" else (flt(debit) - flt(credit))
		entry = accounts.setdefault(str(acc_no), {"account_name": acc_name})
		entry[pkey] = entry.get(pkey, 0.0) + value

	data = []
	totals = {p["key"]: 0.0 for p in periods}
	for acc_no in sorted(accounts):
		entry = accounts[acc_no]
		row = {"account_number": acc_no, "chi_tieu": entry.get("account_name") or ""}
		has_value = False
		for p in periods:
			value = flt(entry.get(p["key"]))
			row[p["key"]] = value
			totals[p["key"]] += value
			if abs(value) > TOL:
				has_value = True
		if has_value:
			data.append(row)
	if data:
		total_row = {"account_number": "", "chi_tieu": _("TỔNG CỘNG"), "bold": 1}
		total_row.update(totals)
		data.append(total_row)

	columns = [
		{"fieldname": "account_number", "label": _("Số hiệu TK"), "fieldtype": "Data", "width": 100},
		_label_column(account_label, 260),
	] + _period_columns(periods)
	return columns, data


def _view_doanh_thu_chitiet(filters, periods):
	return _detail_view(filters, periods, "511%", "co", _("Tài khoản doanh thu"))


def _view_chi_phi_chitiet(filters, periods):
	return _detail_view(filters, periods, "6%", "no", _("Tài khoản chi phí"))


# ---------------------------------------------------------------------------
# View: khả năng tạo tiền từng hoạt động
# ---------------------------------------------------------------------------

# Phân loại hoạt động theo TK ĐỐI ỨNG cùng chứng từ — mức ĐƠN GIẢN (DRAFT):
# đối ứng chạm 12/21/22/24 (đầu tư TC, TSCĐ, BĐSĐT, XDCB) → Đầu tư;
# chạm 34/41 (vay nợ, vốn chủ) → Tài chính; còn lại → Kinh doanh.
CF_INVEST_PREFIXES = ("12", "21", "22", "24")
CF_FINANCE_PREFIXES = ("34", "41")

CF_ROWS = [
	("thu_kd", "Thu từ hoạt động kinh doanh", 0, 1),
	("chi_kd", "Chi cho hoạt động kinh doanh", 0, 1),
	("thuan_kd", "Lưu chuyển thuần từ HĐ kinh doanh", 1, 0),
	("thu_dt", "Thu từ hoạt động đầu tư", 0, 1),
	("chi_dt", "Chi cho hoạt động đầu tư", 0, 1),
	("thuan_dt", "Lưu chuyển thuần từ HĐ đầu tư", 1, 0),
	("thu_tc", "Thu từ hoạt động tài chính", 0, 1),
	("chi_tc", "Chi cho hoạt động tài chính", 0, 1),
	("thuan_tc", "Lưu chuyển thuần từ HĐ tài chính", 1, 0),
	("tong_thu", "Tổng thu trong kỳ", 1, 0),
	("tong_chi", "Tổng chi trong kỳ", 1, 0),
	("thuan", "Lưu chuyển tiền thuần trong kỳ", 1, 0),
]


def _classify_activity(counter_accounts):
	for acc in counter_accounts:
		if acc.startswith(CF_INVEST_PREFIXES):
			return "dt"
	for acc in counter_accounts:
		if acc.startswith(CF_FINANCE_PREFIXES):
			return "tc"
	return "kd"


def _cash_activity(company, from_date, to_date):
	params = {"company": company, "from_date": from_date, "to_date": to_date}
	cash_rows = frappe.db.sql(
		"""
		SELECT gle.voucher_type, gle.voucher_no, SUM(gle.debit), SUM(gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND (acc.account_number LIKE '111%%' OR acc.account_number LIKE '112%%')
		GROUP BY gle.voucher_type, gle.voucher_no
		""",
		params,
	)
	counter_rows = frappe.db.sql(
		"""
		SELECT gle.voucher_type, gle.voucher_no, acc.account_number
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND NOT (acc.account_number LIKE '111%%' OR acc.account_number LIKE '112%%')
			AND IFNULL(acc.account_number, '') != ''
			AND EXISTS (
				SELECT 1
				FROM `tabGL Entry` g2
				INNER JOIN `tabAccount` a2 ON a2.name = g2.account
				WHERE g2.voucher_type = gle.voucher_type
					AND g2.voucher_no = gle.voucher_no
					AND g2.is_cancelled = 0
					AND (a2.account_number LIKE '111%%' OR a2.account_number LIKE '112%%')
			)
		GROUP BY gle.voucher_type, gle.voucher_no, acc.account_number
		""",
		params,
	)
	counters = {}
	for vtype, vno, acc in counter_rows:
		counters.setdefault((vtype, vno), set()).add(str(acc))

	vals = {key: 0.0 for key, _label, _bold, _indent in CF_ROWS}
	for vtype, vno, debit, credit in cash_rows:
		counter_accounts = counters.get((vtype, vno))
		if not counter_accounts:
			continue  # chứng từ chỉ chạm TK tiền → chuyển nội bộ, bỏ qua
		activity = _classify_activity(counter_accounts)
		vals["thu_" + activity] += flt(debit)
		vals["chi_" + activity] += flt(credit)
	for activity in ("kd", "dt", "tc"):
		vals["thuan_" + activity] = vals["thu_" + activity] - vals["chi_" + activity]
	vals["tong_thu"] = vals["thu_kd"] + vals["thu_dt"] + vals["thu_tc"]
	vals["tong_chi"] = vals["chi_kd"] + vals["chi_dt"] + vals["chi_tc"]
	vals["thuan"] = vals["tong_thu"] - vals["tong_chi"]
	return vals


def _view_kha_nang_tao_tien(filters, periods):
	by_period = {
		p["key"]: _cash_activity(filters.company, p["from_date"], p["to_date"]) for p in periods
	}
	data = []
	for key, label, bold, indent in CF_ROWS:
		row = {"chi_tieu": (INDENT * indent) + label, "bold": bold}
		for p in periods:
			row[p["key"]] = flt(by_period[p["key"]].get(key))
		data.append(row)
	return [_label_column()] + _period_columns(periods), data


# ---------------------------------------------------------------------------
# View: LCTT (B03-DN trực tiếp) theo thời gian
# ---------------------------------------------------------------------------


def _view_lctt(filters, periods):
	template = fs_engine.get_default_template("B03-DN", filters.company)
	fs_periods = [
		{"key": p["key"], "mode": "period", "from_date": p["from_date"], "to_date": p["to_date"]}
		for p in periods
	]
	rows = fs_engine.compute_statement(template, filters.company, fs_periods)

	data = []
	for row in rows:
		out = {
			"chi_tieu": (INDENT * (row["indent"] or 0)) + (row["chi_tieu"] or ""),
			"ma_so": row["ma_so"],
			"bold": row["is_bold"],
		}
		for p in periods:
			out[p["key"]] = row.get(p["key"])
		data.append(out)

	columns = [
		_label_column(_("Chỉ tiêu"), 380),
		{"fieldname": "ma_so", "label": _("Mã số"), "fieldtype": "Data", "width": 70},
	] + _period_columns(periods)
	return columns, data


# Whitelist view — key = giá trị filter `view` (Select, cố định, an toàn)
VIEWS = {
	"bcdtk": {"label": "BCĐTK theo thời gian", "handler": _view_bcdtk},
	"kqkd": {"label": "KQKD theo thời gian", "handler": _view_kqkd},
	"kqkd_tyle": {"label": "KQKD so sánh tỷ lệ trên DT", "handler": _view_kqkd_tyle},
	"doanh_thu_chitiet": {"label": "Chi tiết doanh thu theo kỳ", "handler": _view_doanh_thu_chitiet},
	"chi_phi_chitiet": {"label": "Chi tiết chi phí theo kỳ", "handler": _view_chi_phi_chitiet},
	"tang_truong_bcdkt": {"label": "Tăng trưởng chỉ tiêu BCĐKT", "handler": _view_tang_truong_bcdkt},
	"tang_truong_bcdkt_tomluoc": {
		"label": "Tăng trưởng BCĐKT (tóm lược)",
		"handler": _view_tang_truong_bcdkt_tomluoc,
	},
	"co_cau_ts_nv": {"label": "Cơ cấu tài sản - nguồn vốn", "handler": _view_co_cau_ts_nv},
	"tang_truong_kqkd": {"label": "Tăng trưởng KQKD", "handler": _view_tang_truong_kqkd},
	"kha_nang_tao_tien": {"label": "Khả năng tạo tiền từng hoạt động", "handler": _view_kha_nang_tao_tien},
	"lctt_theo_thoi_gian": {"label": "LCTT theo thời gian", "handler": _view_lctt},
}
