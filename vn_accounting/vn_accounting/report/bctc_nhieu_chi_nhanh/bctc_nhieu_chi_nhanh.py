# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""BCTC nhiều chi nhánh — REPORT ENGINE THAM SỐ HÓA VIEW, mỗi CÔNG TY = 1 chi nhánh.

Một Script Report phủ cụm báo cáo MISA "nhiều chi nhánh" (MISA_Report_Catalog.md
mục 2): mỗi công ty (chi nhánh) 1 (cụm) cột riêng + cột CỘNG HỢP NHẤT (cộng
ngang theo cùng số hiệu TK / cùng mã số chỉ tiêu — chưa loại trừ giao dịch
nội bộ, ghi chú ở tên cột).

	view = bcdtk         → Bảng cân đối tài khoản nhiều chi nhánh
	                       (mỗi chi nhánh 3 cột: PS Nợ, PS Có, Dư cuối Nợ-Có)
	view = bcdkt         → Bảng cân đối kế toán (B01-DN) nhiều chi nhánh
	                       (số cuối kỳ theo mẫu mặc định của từng company)
	view = kqkd          → KQKD (B02-DN) nhiều chi nhánh (phát sinh trong kỳ)
	view = kqkd_chitiet  → KQKD chi tiết theo TK loại 5-8 nhiều chi nhánh
	view = doanh_thu     → Chi tiết doanh thu (511/515/711/521) theo chi nhánh
	view = chi_phi       → Chi tiết chi phí (6xx/8xx) theo chi nhánh
	view = phan_tich     → Phân tích DT / CP / Tài sản giữa các chi nhánh
	                       (bộ chỉ tiêu tổng hợp cố định)

Filters: companies (danh sách — bỏ trống = TẤT CẢ company), view (whitelist
VIEWS — KHÔNG nội suy input vào SQL), from_date, to_date.

Với view theo mẫu (bcdkt/kqkd): mỗi company tính bằng mẫu MẶC ĐỊNH theo chế độ
kế toán CỦA CHÍNH company đó (fs_engine.get_default_template) rồi khớp dòng
theo MÃ SỐ — company dùng Thông tư khác nhau vẫn cộng được theo mã số chung;
khung dòng hiển thị lấy theo company đầu tiên.

Các view phát sinh DT/CP (kqkd_chitiet/doanh_thu/chi_phi/phan_tich) loại trừ
chứng từ kết chuyển 911 (fs_engine.get_period_rows). View bcdtk lấy phát sinh
THÔ (gồm cả kết chuyển) đúng bản chất bảng cân đối tài khoản."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from vn_accounting.vn_accounting.report import fs_engine

TOLERANCE = 0.005

# Whitelist view — key = giá trị filter `view` (an toàn, không nội suy vào SQL)
VIEWS = {
	"bcdtk": {"label": "Bảng cân đối tài khoản", "measures": [
		("ps_no", "PS Nợ"), ("ps_co", "PS Có"), ("du_cuoi", "Dư cuối (Nợ-Có)"),
	]},
	"bcdkt": {"label": "Bảng cân đối kế toán (B01)", "measures": [("gia_tri", "Số cuối kỳ")]},
	"kqkd": {"label": "KQKD (B02)", "measures": [("gia_tri", "Kỳ này")]},
	"kqkd_chitiet": {"label": "KQKD chi tiết theo TK", "measures": [("gia_tri", "Kỳ này")]},
	"doanh_thu": {"label": "Chi tiết doanh thu", "measures": [("gia_tri", "Doanh thu")]},
	"chi_phi": {"label": "Chi tiết chi phí", "measures": [("gia_tri", "Chi phí")]},
	"phan_tich": {"label": "Phân tích DT/CP/TS", "measures": [("gia_tri", "Giá trị")]},
}

# Tiền tố TK từng view chi tiết theo TK
REVENUE_PREFIXES = ("511", "515", "521", "711")
EXPENSE_PREFIXES = ("6", "8")
PNL_DETAIL_PREFIXES = ("5", "6", "7", "8")

# Bộ chỉ tiêu view phan_tich: (key, nhãn, kiểu, tham số, bold)
#   kiểu "period": tham số = list (prefix, "CO"|"NO") cộng phát sinh thuần
#   kiểu "balance": tham số = biểu thức token fs_engine (dư cuối kỳ)
#   kiểu "calc": tham số = list (key, +1/-1) cộng từ các dòng đã tính
PHAN_TICH_LINES = (
	("dt_thuan", "Doanh thu thuần bán hàng (511 - 521)", "period", (("511", "CO"), ("521", "CO")), 0),
	("dt_tc", "Doanh thu hoạt động tài chính (515)", "period", (("515", "CO"),), 0),
	("tn_khac", "Thu nhập khác (711)", "period", (("711", "CO"),), 0),
	("tong_dt", "TỔNG DOANH THU", "calc", (("dt_thuan", 1), ("dt_tc", 1), ("tn_khac", 1)), 1),
	("gia_von", "Giá vốn hàng bán (632)", "period", (("632", "NO"),), 0),
	("cp_tc", "Chi phí tài chính (635)", "period", (("635", "NO"),), 0),
	("cp_bh", "Chi phí bán hàng (641)", "period", (("641", "NO"),), 0),
	("cp_ql", "Chi phí quản lý doanh nghiệp (642)", "period", (("642", "NO"),), 0),
	("cp_khac", "Chi phí khác (811)", "period", (("811", "NO"),), 0),
	(
		"tong_cp",
		"TỔNG CHI PHÍ",
		"calc",
		(("gia_von", 1), ("cp_tc", 1), ("cp_bh", 1), ("cp_ql", 1), ("cp_khac", 1)),
		1,
	),
	("loi_nhuan", "LỢI NHUẬN (DT - CP)", "calc", (("tong_dt", 1), ("tong_cp", -1)), 1),
	("tong_ts", "TỔNG TÀI SẢN cuối kỳ (dư TK loại 1 + 2)", "balance", "1,2", 1),
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	view = (filters.get("view") or "bcdtk").strip()
	if view not in VIEWS:
		frappe.throw(_("View không hợp lệ: {0}").format(frappe.bold(view)))
	if not filters.get("to_date"):
		frappe.throw(_("Vui lòng chọn Đến ngày"))
	if not filters.get("from_date"):
		frappe.throw(_("Vui lòng chọn Từ ngày"))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))

	companies = _resolve_companies(filters)
	columns = get_columns(view, companies)
	if view == "bcdkt":
		data = _template_view(companies, filters, "B01-DN", balance=True)
	elif view == "kqkd":
		data = _template_view(companies, filters, "B02-DN", balance=False)
	elif view == "phan_tich":
		data = _phan_tich_view(companies, filters)
	elif view == "bcdtk":
		data = _bcdtk_view(companies, filters)
	else:
		prefixes = {
			"kqkd_chitiet": PNL_DETAIL_PREFIXES,
			"doanh_thu": REVENUE_PREFIXES,
			"chi_phi": EXPENSE_PREFIXES,
		}[view]
		data = _account_period_view(companies, filters, prefixes)
	return columns, data


def _resolve_companies(filters):
	"""Danh sách company từ filter (list / JSON string / CSV) — trống = tất cả."""
	raw = filters.get("companies")
	if isinstance(raw, str) and raw.strip():
		try:
			raw = frappe.parse_json(raw)
		except ValueError:
			raw = [part.strip() for part in raw.split(",") if part.strip()]
	companies = [c for c in (raw or []) if c]
	if not companies:
		companies = frappe.get_all("Company", pluck="name", order_by="name")
	if not companies:
		frappe.throw(_("Chưa có Company nào"))
	for company in companies:
		if not frappe.db.exists("Company", company):
			frappe.throw(_("Company không tồn tại: {0}").format(frappe.bold(company)))
	return companies


def _company_label(company):
	return frappe.get_cached_value("Company", company, "abbr") or company


def get_columns(view, companies):
	measures = VIEWS[view]["measures"]
	if view in ("bcdkt", "kqkd"):
		columns = [
			{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 340},
			{"fieldname": "ma_so", "label": _("Mã số"), "fieldtype": "Data", "width": 70},
		]
	elif view == "phan_tich":
		columns = [
			{"fieldname": "chi_tieu", "label": _("Chỉ tiêu"), "fieldtype": "Data", "width": 340},
		]
	else:
		columns = [
			{"fieldname": "ma_tk", "label": _("Số hiệu TK"), "fieldtype": "Data", "width": 100},
			{"fieldname": "chi_tieu", "label": _("Tên tài khoản"), "fieldtype": "Data", "width": 280},
		]
	for i, company in enumerate(companies):
		label = _company_label(company)
		for key, mlabel in measures:
			columns.append(
				{
					"fieldname": "c{0}_{1}".format(i, key),
					"label": "{0} — {1}".format(label, _(mlabel)) if len(measures) > 1 else label,
					"fieldtype": "Currency",
					"width": 150,
				}
			)
	for key, mlabel in measures:
		columns.append(
			{
				"fieldname": "hop_nhat_{0}".format(key),
				"label": _("Cộng hợp nhất — {0}").format(_(mlabel))
				if len(measures) > 1
				else _("Cộng hợp nhất"),
				"fieldtype": "Currency",
				"width": 160,
			}
		)
	return columns


# ---------------------------------------------------------------------------
# View theo mẫu BCTC (bcdkt = B01, kqkd = B02)
# ---------------------------------------------------------------------------


def _template_view(companies, filters, statement_type, balance):
	"""Mỗi company tính theo mẫu mặc định của chính nó, khớp dòng theo mã số."""
	if balance:
		period = {"key": "value", "mode": "balance", "to_date": filters.to_date}
	else:
		period = {
			"key": "value",
			"mode": "period",
			"from_date": filters.from_date,
			"to_date": filters.to_date,
		}

	frame = None  # khung dòng hiển thị: lấy theo company đầu tiên
	values_by_company = []
	for company in companies:
		template = fs_engine.get_default_template(statement_type, company)
		rows = fs_engine.compute_statement(template, company, [dict(period)])
		if frame is None:
			frame = rows
		values_by_company.append(
			{(r.get("ma_so") or "").strip(): flt(r.get("value")) for r in rows if (r.get("ma_so") or "").strip()}
		)

	data = []
	for row in frame or []:
		ma_so = (row.get("ma_so") or "").strip()
		out = {
			"chi_tieu": ("    " * (row.get("indent") or 0)) + (row.get("chi_tieu") or ""),
			"ma_so": ma_so,
			"bold": row.get("is_bold") or 0,
		}
		if ma_so:
			total = 0.0
			for i, values in enumerate(values_by_company):
				value = flt(values.get(ma_so))
				out["c{0}_gia_tri".format(i)] = value
				total += value
			out["hop_nhat_gia_tri"] = total
		data.append(out)
	return data


# ---------------------------------------------------------------------------
# View theo tài khoản
# ---------------------------------------------------------------------------


def _account_names(companies, numbers):
	"""account_number → account_name (bản ghi đầu tiên tìm thấy trong các company)."""
	if not numbers:
		return {}
	rows = frappe.get_all(
		"Account",
		filters={"company": ("in", companies), "account_number": ("in", list(numbers))},
		fields=["account_number", "account_name"],
		order_by="account_number, creation",
	)
	names = {}
	for row in rows:
		names.setdefault(row.account_number, row.account_name)
	return names


def _rows_from_account_values(companies, per_company, measures):
	"""per_company: list dict {account_number: {measure: value}} → dòng report."""
	numbers = set()
	for values in per_company:
		numbers.update(values.keys())
	names = _account_names(companies, numbers)

	data = []
	totals = {key: 0.0 for key, _label in measures}
	grand = [{key: 0.0 for key, _label in measures} for _c in companies]
	for number in sorted(numbers):
		row = {"ma_tk": number, "chi_tieu": names.get(number) or number}
		has_value = False
		for key, _label in measures:
			total = 0.0
			for i, values in enumerate(per_company):
				value = flt((values.get(number) or {}).get(key))
				row["c{0}_{1}".format(i, key)] = value
				total += value
				grand[i][key] += value
			row["hop_nhat_{0}".format(key)] = total
			totals[key] += total
			if abs(total) > TOLERANCE:
				has_value = True
		if has_value:
			data.append(row)
		else:
			# dòng toàn 0 đã cộng vào grand/totals bằng 0 — bỏ khỏi hiển thị
			continue

	if data:
		total_row = {"ma_tk": "", "chi_tieu": _("TỔNG CỘNG"), "bold": 1}
		for key, _label in measures:
			for i in range(len(companies)):
				total_row["c{0}_{1}".format(i, key)] = grand[i][key]
			total_row["hop_nhat_{0}".format(key)] = totals[key]
		data.append(total_row)
	return data


def _account_period_view(companies, filters, prefixes):
	"""Phát sinh thuần theo tính chất TK trong kỳ (loại chứng từ kết chuyển 911)."""
	per_company = []
	for company in companies:
		rows = fs_engine.get_period_rows(company, filters.from_date, filters.to_date)
		values = {}
		for number, debit, credit in rows:
			number = str(number or "")
			if not number or not number.startswith(prefixes):
				continue
			sign = fs_engine._net_sign_period(number)
			values[number] = {
				"gia_tri": values.get(number, {}).get("gia_tri", 0.0)
				+ (flt(debit) - flt(credit)) * sign
			}
		per_company.append(values)
	return _rows_from_account_values(companies, per_company, VIEWS["doanh_thu"]["measures"])


def _bcdtk_view(companies, filters):
	"""PS Nợ / PS Có trong kỳ (thô, gồm kết chuyển) + dư cuối kỳ Nợ-Có theo TK."""
	measures = VIEWS["bcdtk"]["measures"]
	per_company = []
	for company in companies:
		values = {}
		period = frappe.db.sql(
			"""
			SELECT acc.account_number, SUM(gle.debit), SUM(gle.credit)
			FROM `tabGL Entry` gle
			INNER JOIN `tabAccount` acc ON acc.name = gle.account
			WHERE gle.company = %(company)s
				AND gle.is_cancelled = 0
				AND gle.posting_date >= %(from_date)s
				AND gle.posting_date <= %(to_date)s
				AND IFNULL(acc.account_number, '') != ''
			GROUP BY acc.account_number
			""",
			{
				"company": company,
				"from_date": filters.from_date,
				"to_date": filters.to_date,
			},
		)
		for number, debit, credit in period:
			values.setdefault(number, {"ps_no": 0.0, "ps_co": 0.0, "du_cuoi": 0.0})
			values[number]["ps_no"] += flt(debit)
			values[number]["ps_co"] += flt(credit)
		for number, balance in fs_engine.get_balance_rows(company, filters.to_date):
			values.setdefault(number, {"ps_no": 0.0, "ps_co": 0.0, "du_cuoi": 0.0})
			values[number]["du_cuoi"] += flt(balance)
		per_company.append(values)
	return _rows_from_account_values(companies, per_company, measures)


# ---------------------------------------------------------------------------
# View phân tích DT/CP/TS
# ---------------------------------------------------------------------------


def _phan_tich_view(companies, filters):
	per_company = []
	for company in companies:
		period_rows = fs_engine.get_period_rows(company, filters.from_date, filters.to_date)
		balance_rows = fs_engine.get_balance_rows(company, filters.to_date)
		values = {}
		for key, _label, kind, spec, _bold in PHAN_TICH_LINES:
			if kind == "period":
				total = 0.0
				for prefix, direction in spec:
					for number, debit, credit in period_rows:
						if not number or not str(number).startswith(prefix):
							continue
						raw = flt(credit) - flt(debit) if direction == "CO" else flt(debit) - flt(credit)
						total += raw
				values[key] = total
			elif kind == "balance":
				tokens = fs_engine.parse_account_tokens(spec)
				values[key] = fs_engine.evaluate_balance_tokens(tokens, balance_rows)
			else:  # calc
				values[key] = sum(values.get(ref, 0.0) * sign for ref, sign in spec)
		per_company.append(values)

	data = []
	for key, label, _kind, _spec, bold in PHAN_TICH_LINES:
		row = {"chi_tieu": _(label), "bold": bold}
		total = 0.0
		for i, values in enumerate(per_company):
			value = flt(values.get(key))
			row["c{0}_gia_tri".format(i)] = value
			total += value
		row["hop_nhat_gia_tri"] = total
		data.append(row)
	return data
