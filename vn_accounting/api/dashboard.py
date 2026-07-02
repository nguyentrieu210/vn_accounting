# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Dashboard — nguồn số THẬT cho trang Tổng quan của SPA /kt.

Đọc GL Entry (is_cancelled = 0) + Account + Bin theo company; mọi hàm public
đều nhận company và (nếu có kỳ) from_date/to_date. Không ghi gì vào DB.

Phần helper tách tháng / bucket tuổi nợ / format tiền rút gọn là python thuần,
test được KHÔNG cần site Frappe (vn_accounting/tests/test_api_dashboard_helpers.py).
"""

import calendar
from datetime import date, datetime, timedelta


def _as_date(value):
	"""Ép value (date/datetime/'YYYY-MM-DD') về datetime.date — python thuần."""
	if isinstance(value, datetime):
		return value.date()
	if isinstance(value, date):
		return value
	return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


try:
	import frappe
	from frappe import _
	from frappe.utils import cint, flt, getdate, nowdate
except ImportError:  # cho phép unit test python thuần, không cần bench/site
	import types

	def _passthrough_whitelist(*args, **kwargs):
		def deco(fn):
			return fn

		return deco

	frappe = types.SimpleNamespace(whitelist=_passthrough_whitelist)

	def _(msg):
		return msg

	def flt(value, precision=None):
		try:
			return float(value or 0)
		except (TypeError, ValueError):
			return 0.0

	def cint(value):
		try:
			return int(float(value or 0))
		except (TypeError, ValueError):
			return 0

	def getdate(value=None):
		return _as_date(value) if value else date.today()

	def nowdate():
		return date.today().strftime("%Y-%m-%d")


# guards.py tự guard import frappe — import được cả khi chạy unit test thuần
from vn_accounting.api.guards import require_accounting_read  # noqa: E402

TOLERANCE = 0.005

# ---------------------------------------------------------------------------
# Helper python thuần (không đụng frappe.db) — unit test không cần site
# ---------------------------------------------------------------------------


def month_start(d):
	"""Ngày đầu tháng của d."""
	d = _as_date(d)
	return d.replace(day=1)


def month_end(d):
	"""Ngày cuối tháng của d."""
	d = _as_date(d)
	return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def month_key(d):
	"""Khóa nhóm theo tháng 'YYYY-MM' — khớp DATE_FORMAT(posting_date, '%Y-%m')."""
	d = _as_date(d)
	return "{0:04d}-{1:02d}".format(d.year, d.month)


def month_label(d):
	"""Nhãn tháng kiểu VN cho chart: 'T7/2025'."""
	d = _as_date(d)
	return "T{0}/{1}".format(d.month, d.year)


def month_bounds_series(anchor, months=12):
	"""N cặp (đầu tháng, cuối tháng) gần nhất, kết thúc ở tháng chứa anchor.

	Trả về list tăng dần theo thời gian, phần tử cuối là tháng của anchor.
	"""
	anchor = _as_date(anchor)
	months = max(1, int(months or 1))
	bounds = []
	year, month = anchor.year, anchor.month
	for _i in range(months):
		start = date(year, month, 1)
		bounds.append((start, month_end(start)))
		month -= 1
		if month == 0:
			month, year = 12, year - 1
	bounds.reverse()
	return bounds


def previous_period(from_date, to_date):
	"""Kỳ trước liền kề CÙNG ĐỘ DÀI: (prev_from, prev_to), prev_to = from_date - 1."""
	from_d, to_d = _as_date(from_date), _as_date(to_date)
	length_days = (to_d - from_d).days
	prev_to = from_d - timedelta(days=1)
	prev_from = prev_to - timedelta(days=length_days)
	return prev_from, prev_to


def compute_delta_pct(current, previous, has_prev_data=True):
	"""% thay đổi so kỳ trước; None nếu kỳ trước không có dữ liệu hoặc = 0.

	FE hiển thị None thành "—".
	"""
	if not has_prev_data or previous is None:
		return None
	previous = flt(previous)
	if abs(previous) < TOLERANCE:
		return None
	return round((flt(current) - previous) / abs(previous) * 100.0, 1)


AGING_BUCKET_LABELS = (
	"Trong hạn",
	"Quá hạn 1–30 ngày",
	"Quá hạn 31–60 ngày",
	"Quá hạn trên 60 ngày",
)


def aging_bucket_index(due_date, as_of):
	"""Chỉ số bucket tuổi nợ 0..3 theo số ngày quá hạn so với as_of.

	<= 0 ngày (chưa tới hạn / đúng hạn / không có hạn) → 0 "Trong hạn";
	1–30 → 1; 31–60 → 2; > 60 → 3.
	"""
	if not due_date:
		return 0
	overdue_days = (_as_date(as_of) - _as_date(due_date)).days
	if overdue_days <= 0:
		return 0
	if overdue_days <= 30:
		return 1
	if overdue_days <= 60:
		return 2
	return 3


def vi_short(n):
	"""Rút gọn số tiền kiểu VN khớp viShort của FE: 320,5tr · 2,52 tỷ."""
	n = flt(n)
	a = abs(n)
	if a >= 1e9:
		return "{0:.2f}".format(n / 1e9).replace(".", ",") + " tỷ"
	if a >= 1e6:
		return "{0:.1f}".format(n / 1e6).replace(".", ",") + "tr"
	s = "{0:,.0f}".format(a).replace(",", ".")
	return "(" + s + ")" if n < 0 else s


def _fmt_pct(value):
	"""Format % kiểu VN: 12.4 → '12,4%'."""
	return "{0:.1f}".format(flt(value)).replace(".", ",") + "%"


# Nhóm chi phí cho donut "Chi phí theo khoản mục" (thứ tự hiển thị cố định)
EXPENSE_GROUPS = (
	("632", "Giá vốn hàng bán"),
	("641", "Chi phí bán hàng"),
	("642", "Chi phí quản lý doanh nghiệp"),
	("635", "Chi phí tài chính"),
	("811", "Chi phí khác"),
)


def classify_expense_group(account_number):
	"""Xếp account_number vào nhóm chi phí 632/641/642/635/811; None = nhóm 'Khác'."""
	number = (account_number or "").strip()
	for prefix, _label in EXPENSE_GROUPS:
		if number.startswith(prefix):
			return prefix
	return None


def build_insights(current, previous, receivable_total=0.0, receivable_overdue=0.0):
	"""Sinh 3 nhận định tiếng Việt RULE-BASED từ số thật (python thuần, KHÔNG LLM).

	current: {"revenue", "expense"} của kỳ này;
	previous: dict cùng dạng của kỳ trước liền kề, hoặc None nếu kỳ trước
	KHÔNG có dữ liệu (nhận định sẽ nói đúng điều đó);
	receivable_total / receivable_overdue: tổng nợ phải thu và phần quá hạn.
	Trả về list 3 dict {"title", "text"}.
	"""
	current = current or {}
	revenue = flt(current.get("revenue"))
	expense = flt(current.get("expense"))
	profit = revenue - expense
	has_prev = previous is not None
	prev_revenue = flt(previous.get("revenue")) if has_prev else None
	prev_expense = flt(previous.get("expense")) if has_prev else None
	delta_revenue = compute_delta_pct(revenue, prev_revenue, has_prev)
	delta_expense = compute_delta_pct(expense, prev_expense, has_prev)

	# --- Nhận định 1: Doanh thu ---
	if abs(revenue) < TOLERANCE and not has_prev:
		revenue_text = (
			"Chưa có dữ liệu doanh thu trong kỳ này lẫn kỳ trước — "
			"hãy nhập chứng từ bán hàng để hệ thống đưa ra nhận định."
		)
	elif abs(revenue) < TOLERANCE:
		if prev_revenue and abs(prev_revenue) >= TOLERANCE:
			revenue_text = (
				"Kỳ này chưa ghi nhận doanh thu, trong khi kỳ trước liền kề đạt "
				+ vi_short(prev_revenue)
				+ " — cần kiểm tra việc nhập chứng từ bán hàng."
			)
		else:
			revenue_text = "Kỳ này chưa ghi nhận doanh thu — hãy nhập chứng từ bán hàng để theo dõi."
	else:
		revenue_text = "Doanh thu kỳ này đạt " + vi_short(revenue)
		if delta_revenue is None:
			revenue_text += " — chưa có dữ liệu kỳ trước để so sánh."
		elif delta_revenue >= 0:
			revenue_text += ", tăng " + _fmt_pct(delta_revenue) + " so với kỳ trước liền kề."
		else:
			revenue_text += ", giảm " + _fmt_pct(-delta_revenue) + " so với kỳ trước liền kề."

	# --- Nhận định 2: Chi phí ---
	if abs(expense) < TOLERANCE and not has_prev:
		expense_text = "Chưa có dữ liệu chi phí trong kỳ này lẫn kỳ trước — nhận định sẽ xuất hiện khi có phát sinh."
	elif abs(expense) < TOLERANCE:
		expense_text = "Kỳ này chưa ghi nhận chi phí."
	else:
		expense_text = "Chi phí kỳ này ở mức " + vi_short(expense)
		if delta_expense is None:
			expense_text += " — chưa có dữ liệu kỳ trước để so sánh."
		elif delta_expense >= 0:
			expense_text += ", tăng " + _fmt_pct(delta_expense) + " so với kỳ trước."
		else:
			expense_text += ", giảm " + _fmt_pct(-delta_expense) + " so với kỳ trước."
		if delta_expense is not None and delta_revenue is not None and abs(revenue) >= TOLERANCE:
			if delta_expense > delta_revenue:
				expense_text += " Chi phí đang tăng nhanh hơn doanh thu — nên rà soát các khoản mục lớn."
			else:
				expense_text += " Tốc độ tăng chi phí thấp hơn doanh thu — tín hiệu tích cực."

	# --- Nhận định 3: Lợi nhuận & công nợ ---
	parts = []
	if abs(revenue) >= TOLERANCE or abs(expense) >= TOLERANCE:
		if profit >= 0:
			parts.append("Lợi nhuận kỳ này đạt " + vi_short(profit) + ".")
		else:
			parts.append("Kỳ này lỗ " + vi_short(-profit) + ".")
	else:
		parts.append("Chưa có phát sinh doanh thu/chi phí trong kỳ nên chưa tính được lợi nhuận.")
	receivable_total = flt(receivable_total)
	receivable_overdue = flt(receivable_overdue)
	if receivable_total > TOLERANCE:
		if receivable_overdue > TOLERANCE:
			overdue_pct = round(receivable_overdue / receivable_total * 100.0)
			parts.append(
				"Nợ phải thu quá hạn "
				+ vi_short(receivable_overdue)
				+ ", chiếm {0}% tổng phải thu — ưu tiên thu hồi nhóm quá hạn lâu nhất.".format(overdue_pct)
			)
		else:
			parts.append("Toàn bộ nợ phải thu " + vi_short(receivable_total) + " đang trong hạn.")
	else:
		parts.append("Không có nợ phải thu tồn đọng.")

	return [
		{"title": "Doanh thu", "text": revenue_text},
		{"title": "Chi phí", "text": expense_text},
		{"title": "Lợi nhuận & công nợ", "text": " ".join(parts)},
	]


# ---------------------------------------------------------------------------
# Truy vấn GL Entry / Account / Bin (cần site) — SQL tham số hóa %(x)s
# ---------------------------------------------------------------------------

# Điều kiện chọn tài khoản theo từng chỉ số KPI (fragment + params LIKE riêng)
def _metric_condition(metric):
	"""Fragment SQL lọc Account cho từng KPI + params LIKE tương ứng."""
	if metric == "cash":
		return (
			"(acc.account_number LIKE %(pat_111)s OR acc.account_number LIKE %(pat_112)s"
			" OR acc.account_type IN ('Cash', 'Bank'))",
			{"pat_111": "111%", "pat_112": "112%"},
		)
	if metric == "receivable":
		return ("acc.account_type = 'Receivable'", {})
	if metric == "payable":
		return ("acc.account_type = 'Payable'", {})
	if metric == "inventory":
		return ("acc.account_number LIKE %(pat_15)s", {"pat_15": "15%"})
	frappe.throw(_("Chỉ số không hợp lệ: {0}").format(metric))


def _aggregate_metric(metric, nets):
	"""Gộp số dư thuần từng tài khoản thành 1 số theo tính chất chỉ số.

	receivable: chỉ cộng tài khoản đang dư NỢ; payable: chỉ cộng dư CÓ
	(trả về số dương); cash/inventory: tổng dư thuần Nợ - Có.
	"""
	if metric == "receivable":
		return sum(v for v in nets if v > 0)
	if metric == "payable":
		return sum(-v for v in nets if v < 0)
	return sum(nets)


def _per_account_net(company, metric, as_of):
	"""Số dư thuần (Nợ - Có) từng tài khoản của chỉ số tính đến hết as_of."""
	condition, params = _metric_condition(metric)
	params.update({"company": company, "as_of": as_of})
	rows = frappe.db.sql(
		"""
		SELECT gle.account, SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of)s
			AND {condition}
		GROUP BY gle.account
		""".format(condition=condition),
		params,
	)
	return {row[0]: flt(row[1]) for row in rows}


def _has_gl_asof(company, metric, as_of):
	"""Có bất kỳ GL Entry nào của chỉ số tính đến hết as_of không (xác định delta null)."""
	condition, params = _metric_condition(metric)
	params.update({"company": company, "as_of": as_of})
	rows = frappe.db.sql(
		"""
		SELECT 1
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of)s
			AND {condition}
		LIMIT 1
		""".format(condition=condition),
		params,
	)
	return bool(rows)


def _month_end_series(company, metric, bounds, cap_date=None):
	"""Chuỗi số dư CUỐI THÁNG cho sparkline: 1 số / tháng trong bounds.

	cap_date: chặn trên (thường = to_date) để điểm cuối sparkline khớp value.
	"""
	window_start = bounds[0][0]
	window_end = bounds[-1][1]
	if cap_date and _as_date(cap_date) < window_end:
		window_end = _as_date(cap_date)
	condition, params = _metric_condition(metric)
	params.update({"company": company, "window_start": window_start, "window_end": window_end})

	# Số dư mở đầu cửa sổ 12 tháng (mọi phát sinh trước đầu tháng xa nhất)
	opening_rows = frappe.db.sql(
		"""
		SELECT gle.account, SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date < %(window_start)s
			AND {condition}
		GROUP BY gle.account
		""".format(condition=condition),
		params,
	)
	running = {row[0]: flt(row[1]) for row in opening_rows}

	# Phát sinh thuần theo (tài khoản, tháng) trong cửa sổ
	monthly_rows = frappe.db.sql(
		"""
		SELECT gle.account, DATE_FORMAT(gle.posting_date, '%%Y-%%m'), SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(window_start)s
			AND gle.posting_date <= %(window_end)s
			AND {condition}
		GROUP BY gle.account, DATE_FORMAT(gle.posting_date, '%%Y-%%m')
		""".format(condition=condition),
		params,
	)
	monthly = {}
	for account, ym, net in monthly_rows:
		monthly.setdefault(ym, {})[account] = flt(net)

	series = []
	for start, _end in bounds:
		for account, delta in monthly.get(month_key(start), {}).items():
			running[account] = running.get(account, 0.0) + delta
		series.append(round(_aggregate_metric(metric, running.values()), 2))
	return series


def _kpi_block(company, metric, to_date, prev_to, bounds):
	"""Khối {value, delta_pct, spark} chuẩn cho 1 thẻ KPI."""
	value = _aggregate_metric(metric, _per_account_net(company, metric, to_date).values())
	has_prev = _has_gl_asof(company, metric, prev_to)
	prev_value = (
		_aggregate_metric(metric, _per_account_net(company, metric, prev_to).values())
		if has_prev
		else None
	)
	return {
		"value": round(flt(value), 2),
		"delta_pct": compute_delta_pct(value, prev_value, has_prev),
		"spark": _month_end_series(company, metric, bounds, cap_date=to_date),
	}


def _prefix_net_asof(company, prefix, as_of):
	"""Tổng dư thuần (Nợ - Có) các tài khoản có account_number bắt đầu bằng prefix."""
	rows = frappe.db.sql(
		"""
		SELECT SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of)s
			AND acc.account_number LIKE %(pattern)s
		""",
		{"company": company, "as_of": as_of, "pattern": prefix + "%"},
	)
	return flt(rows[0][0]) if rows else 0.0


def _count_parties_owing(company, account_type, as_of):
	"""Đếm party distinct còn dư nợ: Receivable đếm dư NỢ, Payable đếm dư CÓ."""
	having = "HAVING SUM(gle.debit - gle.credit) > 0.005"
	if account_type == "Payable":
		having = "HAVING SUM(gle.credit - gle.debit) > 0.005"
	rows = frappe.db.sql(
		"""
		SELECT gle.party
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of)s
			AND acc.account_type = %(account_type)s
			AND IFNULL(gle.party, '') != ''
		GROUP BY gle.party
		{having}
		""".format(having=having),
		{"company": company, "as_of": as_of, "account_type": account_type},
	)
	return len(rows)


# Loại trừ toàn bộ chứng từ có bút toán chạm TK 911 (kết chuyển KQKD) để
# doanh thu/chi phí trong kỳ không bị triệt tiêu — cùng cách làm với fs_engine.
PNL_CLOSING_EXCLUSION = """
	AND NOT EXISTS (
		SELECT 1
		FROM `tabGL Entry` g2
		INNER JOIN `tabAccount` a2 ON a2.name = g2.account
		WHERE g2.voucher_type = gle.voucher_type
			AND g2.voucher_no = gle.voucher_no
			AND g2.is_cancelled = 0
			AND a2.account_number LIKE %(pat_911)s
	)
"""


def _pnl_sums(company, from_date, to_date, group_monthly=False):
	"""Doanh thu (Có - Nợ TK gốc 5+7) và chi phí (Nợ - Có TK gốc 6+8) trong kỳ.

	group_monthly=True → dict {'YYYY-MM': {'revenue', 'expense'}};
	False → {'revenue', 'expense', 'rows'} (rows = số dòng GL, để biết kỳ có dữ liệu).
	"""
	params = {
		"company": company,
		"from_date": from_date,
		"to_date": to_date,
		"pat_5": "5%",
		"pat_6": "6%",
		"pat_7": "7%",
		"pat_8": "8%",
		"pat_911": "911%",
	}
	select_month = "DATE_FORMAT(gle.posting_date, '%%Y-%%m') AS ym," if group_monthly else "COUNT(*) AS ym,"
	group_by = "GROUP BY DATE_FORMAT(gle.posting_date, '%%Y-%%m')" if group_monthly else ""
	rows = frappe.db.sql(
		"""
		SELECT
			{select_month}
			SUM(CASE WHEN acc.account_number LIKE %(pat_5)s OR acc.account_number LIKE %(pat_7)s
				THEN gle.credit - gle.debit ELSE 0 END) AS revenue,
			SUM(CASE WHEN acc.account_number LIKE %(pat_6)s OR acc.account_number LIKE %(pat_8)s
				THEN gle.debit - gle.credit ELSE 0 END) AS expense
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND (acc.account_number LIKE %(pat_5)s OR acc.account_number LIKE %(pat_6)s
				OR acc.account_number LIKE %(pat_7)s OR acc.account_number LIKE %(pat_8)s)
			{pnl_closing_exclusion}
		{group_by}
		""".format(
			select_month=select_month,
			pnl_closing_exclusion=PNL_CLOSING_EXCLUSION,
			group_by=group_by,
		),
		params,
	)
	if group_monthly:
		return {row[0]: {"revenue": flt(row[1]), "expense": flt(row[2])} for row in rows}
	if not rows or not rows[0][0]:
		return {"revenue": 0.0, "expense": 0.0, "rows": 0}
	return {"revenue": flt(rows[0][1]), "expense": flt(rows[0][2]), "rows": cint(rows[0][0])}


def _aging_data(company, party_type):
	"""Tính bucket tuổi nợ từ hóa đơn còn outstanding — dùng chung cho get_aging/get_insights."""
	if party_type not in ("Customer", "Supplier"):
		frappe.throw(_("party_type phải là Customer hoặc Supplier"))
	doctype = "Sales Invoice" if party_type == "Customer" else "Purchase Invoice"
	invoices = frappe.get_all(
		doctype,
		filters={"company": company, "docstatus": 1, "outstanding_amount": (">", TOLERANCE)},
		fields=["outstanding_amount", "due_date", "posting_date"],
	)
	as_of = getdate(nowdate())
	values = [0.0, 0.0, 0.0, 0.0]
	for inv in invoices:
		idx = aging_bucket_index(inv.get("due_date") or inv.get("posting_date"), as_of)
		values[idx] += flt(inv.get("outstanding_amount"))
	total = sum(values)
	buckets = []
	for label, value in zip(AGING_BUCKET_LABELS, values):
		buckets.append(
			{
				"label": label,
				"value": round(value, 2),
				"pct": round(value / total * 100.0) if total > TOLERANCE else 0,
			}
		)
	return {"party_type": party_type, "total": round(total, 2), "buckets": buckets}


# ---------------------------------------------------------------------------
# API public — FE gọi qua /api/method/vn_accounting.api.dashboard.<hàm>
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_kpis(company, from_date, to_date):
	"""4 thẻ KPI Dashboard: tiền, phải thu, phải trả, tồn kho + meta.

	Mỗi khối: {value, delta_pct (so cuối kỳ trước cùng độ dài, null nếu kỳ
	trước không có dữ liệu), spark (12 số dư cuối tháng gần nhất)}.
	meta: đếm khách còn nợ / NCC còn nợ / mặt hàng / kho + cash_note "Quỹ X · NH Y".
	"""
	require_accounting_read(company)
	from_date, to_date = getdate(from_date), getdate(to_date)
	_prev_from, prev_to = previous_period(from_date, to_date)
	bounds = month_bounds_series(to_date, 12)

	out = {}
	for metric in ("cash", "receivable", "payable", "inventory"):
		out[metric] = _kpi_block(company, metric, to_date, prev_to, bounds)

	# Tồn kho: ưu tiên giá trị tồn thật từ Bin; delta/spark vẫn theo GL TK 15x
	bin_rows = frappe.db.sql(
		"""
		SELECT SUM(b.stock_value)
		FROM `tabBin` b
		INNER JOIN `tabWarehouse` w ON w.name = b.warehouse
		WHERE w.company = %(company)s
		""",
		{"company": company},
	)
	bin_total = flt(bin_rows[0][0]) if bin_rows else 0.0
	if bin_total > TOLERANCE:
		out["inventory"]["value"] = round(bin_total, 2)

	quy = _prefix_net_asof(company, "111", to_date)
	ngan_hang = _prefix_net_asof(company, "112", to_date)
	out["meta"] = {
		"customers_owing": _count_parties_owing(company, "Receivable", to_date),
		"suppliers_owing": _count_parties_owing(company, "Payable", to_date),
		"item_count": frappe.db.count("Item", {"disabled": 0}),
		"warehouse_count": frappe.db.count(
			"Warehouse", {"company": company, "is_group": 0, "disabled": 0}
		),
		"cash_note": "Quỹ " + vi_short(quy) + " · NH " + vi_short(ngan_hang),
	}
	return out


@frappe.whitelist()
def get_revenue_expense_series(company, months=12):
	"""Chuỗi 12 tháng cho chart cột + đường: [{month: 'T7/2025', revenue, expense, profit}].

	revenue = phát sinh Có - Nợ TK gốc 5+7; expense = Nợ - Có TK gốc 6+8;
	loại trừ chứng từ kết chuyển chạm TK 911; group theo tháng.
	"""
	require_accounting_read(company)
	months = min(max(cint(months) or 12, 1), 36)
	bounds = month_bounds_series(getdate(nowdate()), months)
	monthly = _pnl_sums(company, bounds[0][0], bounds[-1][1], group_monthly=True)
	series = []
	for start, _end in bounds:
		sums = monthly.get(month_key(start), {})
		revenue = round(flt(sums.get("revenue")), 2)
		expense = round(flt(sums.get("expense")), 2)
		series.append(
			{
				"month": month_label(start),
				"revenue": revenue,
				"expense": expense,
				"profit": round(revenue - expense, 2),
			}
		)
	return series


@frappe.whitelist()
def get_expense_revenue_breakdown(company, from_date, to_date):
	"""Dữ liệu 2 donut: doanh thu theo TK con 511/515/711, chi phí theo nhóm 632/641/642/635/811.

	Trả về {revenue: [{label, value}], expense: [{label, value}]}; đã loại trừ
	chứng từ kết chuyển 911; nhóm chi phí 6x/8x còn lại gộp vào "Khác".
	"""
	require_accounting_read(company)
	from_date, to_date = getdate(from_date), getdate(to_date)
	params = {
		"company": company,
		"from_date": from_date,
		"to_date": to_date,
		"pat_511": "511%",
		"pat_515": "515%",
		"pat_711": "711%",
		"pat_911": "911%",
	}
	revenue_rows = frappe.db.sql(
		"""
		SELECT acc.account_name, SUM(gle.credit - gle.debit) AS net
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND (acc.account_number LIKE %(pat_511)s OR acc.account_number LIKE %(pat_515)s
				OR acc.account_number LIKE %(pat_711)s)
			{pnl_closing_exclusion}
		GROUP BY acc.name
		ORDER BY net DESC
		""".format(pnl_closing_exclusion=PNL_CLOSING_EXCLUSION),
		params,
	)
	revenue = [
		{"label": row[0], "value": round(flt(row[1]), 2)}
		for row in revenue_rows
		if abs(flt(row[1])) > TOLERANCE
	]

	params_expense = {
		"company": company,
		"from_date": from_date,
		"to_date": to_date,
		"pat_6": "6%",
		"pat_8": "8%",
		"pat_911": "911%",
	}
	expense_rows = frappe.db.sql(
		"""
		SELECT acc.account_number, SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND (acc.account_number LIKE %(pat_6)s OR acc.account_number LIKE %(pat_8)s)
			{pnl_closing_exclusion}
		GROUP BY acc.account_number
		""".format(pnl_closing_exclusion=PNL_CLOSING_EXCLUSION),
		params_expense,
	)
	group_totals = {prefix: 0.0 for prefix, _label in EXPENSE_GROUPS}
	other_total = 0.0
	for account_number, net in expense_rows:
		prefix = classify_expense_group(account_number)
		if prefix:
			group_totals[prefix] += flt(net)
		else:
			other_total += flt(net)
	expense = [
		{"label": label, "value": round(group_totals[prefix], 2)}
		for prefix, label in EXPENSE_GROUPS
		if abs(group_totals[prefix]) > TOLERANCE
	]
	if abs(other_total) > TOLERANCE:
		expense.append({"label": "Khác", "value": round(other_total, 2)})
	return {"revenue": revenue, "expense": expense}


@frappe.whitelist()
def get_aging(company, party_type="Customer"):
	"""Tuổi nợ từ hóa đơn còn outstanding_amount + due_date, tính đến hôm nay.

	party_type: Customer (Sales Invoice) | Supplier (Purchase Invoice).
	Trả về {party_type, total, buckets: 4 x {label, value, pct}} đúng 4 bucket
	design: Trong hạn / 1–30 / 31–60 / trên 60 ngày.
	"""
	require_accounting_read(company)
	return _aging_data(company, party_type)


@frappe.whitelist()
def get_setup_checklist(company):
	"""6 bước thiết lập ban đầu với trạng thái THẬT — FE hiển thị x/6.

	Trả về {steps: [{label, done}], done_count, total}.
	"""
	require_accounting_read(company)
	today = getdate(nowdate())
	steps = []

	tax_id = frappe.db.get_value("Company", company, "tax_id")
	steps.append({"label": "Thiết lập thông tin công ty (mã số thuế)", "done": bool(tax_id)})

	account_count = frappe.db.count("Account", {"company": company})
	steps.append({"label": "Hệ thống tài khoản kế toán (COA)", "done": account_count > 100})

	fiscal_years = frappe.get_all(
		"Fiscal Year",
		filters={"year_start_date": ("<=", today), "year_end_date": (">=", today), "disabled": 0},
		limit=1,
	)
	steps.append({"label": "Năm tài chính hiện hành", "done": bool(fiscal_years)})

	customer_count = frappe.db.count("Customer", {"disabled": 0})
	item_count = frappe.db.count("Item", {"disabled": 0})
	steps.append(
		{"label": "Khai báo danh mục (khách hàng, hàng hóa)", "done": customer_count > 0 and item_count > 0}
	)

	gl_count = frappe.db.count("GL Entry", {"company": company, "is_cancelled": 0})
	steps.append({"label": "Nhập chứng từ phát sinh đầu tiên", "done": gl_count > 0})

	print_format_count = frappe.db.count("Print Format", {"module": "VN Accounting"})
	steps.append({"label": "Mẫu in chứng từ VN (01-TT, 02-TT, UNC...)", "done": print_format_count > 0})

	done_count = sum(1 for step in steps if step["done"])
	return {"steps": steps, "done_count": done_count, "total": len(steps)}


@frappe.whitelist()
def get_insights(company, from_date, to_date):
	"""3 nhận định tiếng Việt RULE-BASED từ số thật của kỳ (KHÔNG gọi LLM).

	So sánh doanh thu/chi phí kỳ này với kỳ trước liền kề cùng độ dài + tình
	hình nợ phải thu quá hạn; kỳ không có dữ liệu → nhận định nói đúng điều đó.
	Trả về list 3 dict {title, text}.
	"""
	require_accounting_read(company)
	from_date, to_date = getdate(from_date), getdate(to_date)
	prev_from, prev_to = previous_period(from_date, to_date)

	current = _pnl_sums(company, from_date, to_date)
	previous = _pnl_sums(company, prev_from, prev_to)
	previous_or_none = previous if previous["rows"] > 0 else None

	aging = _aging_data(company, "Customer")
	overdue = sum(bucket["value"] for bucket in aging["buckets"][1:])

	return build_insights(
		current,
		previous_or_none,
		receivable_total=aging["total"],
		receivable_overdue=overdue,
	)


@frappe.whitelist()
def get_bank_balances(company):
	"""Số dư từng tài khoản ngân hàng (TK con 112 hoặc account_type Bank, is_group=0).

	Dùng erpnext.accounts.utils.get_balance_on cho từng tài khoản.
	Trả về list {account, account_name, account_number, balance}.
	"""
	require_accounting_read(company)
	from erpnext.accounts.utils import get_balance_on

	accounts = frappe.get_all(
		"Account",
		filters={"company": company, "is_group": 0, "disabled": 0},
		or_filters=[
			["account_type", "=", "Bank"],
			["account_number", "like", "112%"],
		],
		fields=["name", "account_name", "account_number"],
		order_by="account_number asc, name asc",
	)
	result = []
	for account in accounts:
		result.append(
			{
				"account": account.name,
				"account_name": account.account_name,
				"account_number": account.account_number,
				"balance": round(flt(get_balance_on(account.name, company=company)), 2),
			}
		)
	return result
