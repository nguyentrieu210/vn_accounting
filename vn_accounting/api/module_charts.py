# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Biểu đồ riêng từng phân hệ — nhân bản màn "Biểu đồ" của MISA cho SPA /kt.

Mỗi phân hệ 1 endpoint whitelist ĐỌC số THẬT (frappe.get_all / raw SQL tham số
hóa), guard bằng ``require_accounting_read(company)``. KHÔNG ghi gì vào DB.

Cấu trúc trả về thống nhất cho FE dựng dashboard:
    {
      "kpis":   [{"key", "label", "value"}, ...],     # 3-4 thẻ số
      "series": [{"key", "title", "type", "rows": [{"label", "value"}]}, ...]
    }
FE chỉ cần đọc series theo key để vẽ bar ngang / donut / aging, không cần biết
nội dung nghiệp vụ từng phân hệ.

Quy ước số hiệu TT99 (COA nhóm → leaf theo số hiệu): doanh thu 511, giá vốn 632,
phải thu 131 (account_type Receivable), phải trả 331 (Payable), tồn kho 15x/Bin.
"""

from datetime import date, datetime

try:
	import frappe
	from frappe import _
	from frappe.utils import cint, flt, getdate, nowdate
except ImportError:  # cho phép py_compile / unit test thuần không cần bench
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
		if not value:
			return date.today()
		if isinstance(value, datetime):
			return value.date()
		if isinstance(value, date):
			return value
		return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()

	def nowdate():
		return date.today().strftime("%Y-%m-%d")


from vn_accounting.api.guards import require_accounting_read  # noqa: E402

TOLERANCE = 0.005
TOP_N = 5  # số dòng top mỗi bảng xếp hạng (mặt hàng / đối tác)


# ---------------------------------------------------------------------------
# Helper python thuần (không đụng frappe.db) — dựng payload thống nhất
# ---------------------------------------------------------------------------


def _kpi(key, label, value):
	"""1 thẻ KPI chuẩn — value làm tròn 2 số lẻ."""
	return {"key": key, "label": label, "value": round(flt(value), 2)}


def _series(key, title, stype, rows):
	"""1 khối series (bar ngang / donut / aging) — rows: list {label, value}.

	Lọc bỏ dòng value <= 0, làm tròn value; giữ nguyên thứ tự caller đưa vào.
	"""
	clean = []
	for r in rows or []:
		value = round(flt(r.get("value")), 2)
		if value > TOLERANCE:
			clean.append({"label": r.get("label") or "—", "value": value})
	return {"key": key, "title": title, "type": stype, "rows": clean}


def _aging_series(key, title, values):
	"""Series aging 4 bucket (Trong hạn / 1-30 / 31-60 / >60) — luôn đủ 4 dòng.

	values: list 4 số theo đúng thứ tự bucket; KHÔNG lọc dòng 0 (aging cần đủ cột).
	"""
	labels = ("Trong hạn", "Quá hạn 1–30 ngày", "Quá hạn 31–60 ngày", "Quá hạn trên 60 ngày")
	rows = [{"label": lb, "value": round(flt(v), 2)} for lb, v in zip(labels, values)]
	return {"key": key, "title": title, "type": "aging", "rows": rows}


def aging_bucket_index(due_date, as_of):
	"""Chỉ số bucket tuổi nợ 0..3 theo số ngày quá hạn so với as_of — python thuần.

	<= 0 ngày → 0 (Trong hạn); 1–30 → 1; 31–60 → 2; > 60 → 3; không có hạn → 0.
	"""
	if not due_date:
		return 0
	overdue_days = (getdate(as_of) - getdate(due_date)).days
	if overdue_days <= 0:
		return 0
	if overdue_days <= 30:
		return 1
	if overdue_days <= 60:
		return 2
	return 3


def _empty_payload():
	"""Payload rỗng nhưng đúng cấu trúc (dùng khi phân hệ không có gì trong kỳ)."""
	return {"kpis": [], "series": []}


# ---------------------------------------------------------------------------
# Truy vấn dùng chung (cần site)
# ---------------------------------------------------------------------------


def _receivable_net_by_party(company, as_of):
	"""Dư nợ phải thu (Nợ - Có, chỉ lấy > 0) từng Customer tính đến hết as_of.

	Đọc GL Entry TK account_type='Receivable' — số THẬT theo sổ, không phụ thuộc
	outstanding hóa đơn.
	"""
	rows = frappe.db.sql(
		"""
		SELECT gle.party, SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of)s
			AND acc.account_type = 'Receivable'
			AND IFNULL(gle.party, '') != ''
		GROUP BY gle.party
		HAVING SUM(gle.debit - gle.credit) > %(tol)s
		ORDER BY SUM(gle.debit - gle.credit) DESC
		""",
		{"company": company, "as_of": as_of, "tol": TOLERANCE},
	)
	return [(row[0], flt(row[1])) for row in rows]


def _payable_net_by_party(company, as_of):
	"""Dư có phải trả (Có - Nợ, chỉ lấy > 0) từng Supplier tính đến hết as_of."""
	rows = frappe.db.sql(
		"""
		SELECT gle.party, SUM(gle.credit - gle.debit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of)s
			AND acc.account_type = 'Payable'
			AND IFNULL(gle.party, '') != ''
		GROUP BY gle.party
		HAVING SUM(gle.credit - gle.debit) > %(tol)s
		ORDER BY SUM(gle.credit - gle.debit) DESC
		""",
		{"company": company, "as_of": as_of, "tol": TOLERANCE},
	)
	return [(row[0], flt(row[1])) for row in rows]


# ---------------------------------------------------------------------------
# API public — FE gọi qua /api/method/vn_accounting.api.module_charts.<hàm>
# ---------------------------------------------------------------------------


@frappe.whitelist()
def sales_charts(company, from_date, to_date):
	"""Dashboard phân hệ BÁN HÀNG trong kỳ [from_date, to_date].

	KPI: doanh thu 511 (Có-Nợ), đã thu (tiền về TK 131 giảm nợ), còn phải thu 131,
	số hóa đơn bán đã ghi sổ. Series: top mặt hàng bán chạy (SUM amount) + top khách
	hàng doanh thu lớn — đều group từ Sales Invoice đã submit trong kỳ.
	"""
	require_accounting_read(company)
	from_date, to_date = getdate(from_date), getdate(to_date)
	params = {"company": company, "from_date": from_date, "to_date": to_date}

	# Doanh thu 511 theo GL (Có - Nợ) — loại chứng từ kết chuyển 911
	revenue_rows = frappe.db.sql(
		"""
		SELECT SUM(gle.credit - gle.debit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND acc.account_number LIKE '511%%'
			AND NOT EXISTS (
				SELECT 1 FROM `tabGL Entry` g2
				INNER JOIN `tabAccount` a2 ON a2.name = g2.account
				WHERE g2.voucher_type = gle.voucher_type
					AND g2.voucher_no = gle.voucher_no
					AND g2.is_cancelled = 0
					AND a2.account_number LIKE '911%%'
			)
		""",
		params,
	)
	revenue = flt(revenue_rows[0][0]) if revenue_rows else 0.0

	# Số hóa đơn bán đã ghi sổ trong kỳ + tổng đã thu / còn phải thu của các HĐ đó
	inv_rows = frappe.db.sql(
		"""
		SELECT COUNT(*), SUM(si.grand_total), SUM(si.outstanding_amount)
		FROM `tabSales Invoice` si
		WHERE si.company = %(company)s
			AND si.docstatus = 1
			AND si.posting_date >= %(from_date)s
			AND si.posting_date <= %(to_date)s
			AND IFNULL(si.is_return, 0) = 0
		""",
		params,
	)
	invoice_count = cint(inv_rows[0][0]) if inv_rows else 0
	billed_total = flt(inv_rows[0][1]) if inv_rows and inv_rows[0][1] else 0.0
	outstanding = flt(inv_rows[0][2]) if inv_rows and inv_rows[0][2] else 0.0
	collected = billed_total - outstanding

	# Top mặt hàng bán chạy — SUM(sii.amount) group theo item, top N
	item_rows = frappe.db.sql(
		"""
		SELECT COALESCE(NULLIF(sii.item_name, ''), sii.item_code) AS lbl, SUM(sii.amount)
		FROM `tabSales Invoice Item` sii
		INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
		WHERE si.company = %(company)s
			AND si.docstatus = 1
			AND si.posting_date >= %(from_date)s
			AND si.posting_date <= %(to_date)s
			AND IFNULL(si.is_return, 0) = 0
		GROUP BY lbl
		ORDER BY SUM(sii.amount) DESC
		LIMIT %(top_n)s
		""",
		dict(params, top_n=TOP_N),
	)
	top_items = [{"label": row[0], "value": flt(row[1])} for row in item_rows]

	# Top khách hàng doanh thu lớn — group theo customer, top N
	cust_rows = frappe.db.sql(
		"""
		SELECT COALESCE(NULLIF(si.customer_name, ''), si.customer) AS lbl, SUM(si.base_net_total)
		FROM `tabSales Invoice` si
		WHERE si.company = %(company)s
			AND si.docstatus = 1
			AND si.posting_date >= %(from_date)s
			AND si.posting_date <= %(to_date)s
			AND IFNULL(si.is_return, 0) = 0
		GROUP BY lbl
		ORDER BY SUM(si.base_net_total) DESC
		LIMIT %(top_n)s
		""",
		dict(params, top_n=TOP_N),
	)
	top_customers = [{"label": row[0], "value": flt(row[1])} for row in cust_rows]

	return {
		"kpis": [
			_kpi("revenue", "Doanh thu (TK 511)", revenue),
			_kpi("collected", "Đã thu tiền", collected),
			_kpi("receivable", "Còn phải thu (TK 131)", outstanding),
			_kpi("invoice_count", "Số hóa đơn bán", invoice_count),
		],
		"series": [
			_series("top_items", "Top mặt hàng bán chạy", "bar", top_items),
			_series("top_customers", "Top khách hàng doanh thu lớn", "bar", top_customers),
		],
	}


@frappe.whitelist()
def purchase_charts(company, from_date, to_date):
	"""Dashboard phân hệ MUA HÀNG trong kỳ.

	KPI: tổng mua (grand_total HĐ mua), đã trả, còn phải trả 331, số HĐ mua.
	Series: top NCC giá trị mua lớn + top mặt hàng mua nhiều — group từ Purchase
	Invoice đã submit trong kỳ.
	"""
	require_accounting_read(company)
	from_date, to_date = getdate(from_date), getdate(to_date)
	params = {"company": company, "from_date": from_date, "to_date": to_date}

	pi_rows = frappe.db.sql(
		"""
		SELECT COUNT(*), SUM(pi.grand_total), SUM(pi.outstanding_amount), SUM(pi.base_net_total)
		FROM `tabPurchase Invoice` pi
		WHERE pi.company = %(company)s
			AND pi.docstatus = 1
			AND pi.posting_date >= %(from_date)s
			AND pi.posting_date <= %(to_date)s
			AND IFNULL(pi.is_return, 0) = 0
		""",
		params,
	)
	invoice_count = cint(pi_rows[0][0]) if pi_rows else 0
	billed_total = flt(pi_rows[0][1]) if pi_rows and pi_rows[0][1] else 0.0
	outstanding = flt(pi_rows[0][2]) if pi_rows and pi_rows[0][2] else 0.0
	net_purchase = flt(pi_rows[0][3]) if pi_rows and pi_rows[0][3] else 0.0
	paid = billed_total - outstanding

	# Top mặt hàng mua nhiều — SUM(pii.amount) group theo item
	item_rows = frappe.db.sql(
		"""
		SELECT COALESCE(NULLIF(pii.item_name, ''), pii.item_code) AS lbl, SUM(pii.amount)
		FROM `tabPurchase Invoice Item` pii
		INNER JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
		WHERE pi.company = %(company)s
			AND pi.docstatus = 1
			AND pi.posting_date >= %(from_date)s
			AND pi.posting_date <= %(to_date)s
			AND IFNULL(pi.is_return, 0) = 0
		GROUP BY lbl
		ORDER BY SUM(pii.amount) DESC
		LIMIT %(top_n)s
		""",
		dict(params, top_n=TOP_N),
	)
	top_items = [{"label": row[0], "value": flt(row[1])} for row in item_rows]

	# Top NCC giá trị mua lớn — group theo supplier
	sup_rows = frappe.db.sql(
		"""
		SELECT COALESCE(NULLIF(pi.supplier_name, ''), pi.supplier) AS lbl, SUM(pi.base_net_total)
		FROM `tabPurchase Invoice` pi
		WHERE pi.company = %(company)s
			AND pi.docstatus = 1
			AND pi.posting_date >= %(from_date)s
			AND pi.posting_date <= %(to_date)s
			AND IFNULL(pi.is_return, 0) = 0
		GROUP BY lbl
		ORDER BY SUM(pi.base_net_total) DESC
		LIMIT %(top_n)s
		""",
		dict(params, top_n=TOP_N),
	)
	top_suppliers = [{"label": row[0], "value": flt(row[1])} for row in sup_rows]

	return {
		"kpis": [
			_kpi("purchase", "Tổng mua (chưa thuế)", net_purchase),
			_kpi("paid", "Đã trả tiền", paid),
			_kpi("payable", "Còn phải trả (TK 331)", outstanding),
			_kpi("invoice_count", "Số hóa đơn mua", invoice_count),
		],
		"series": [
			_series("top_items", "Top mặt hàng mua nhiều", "bar", top_items),
			_series("top_suppliers", "Top nhà cung cấp giá trị lớn", "bar", top_suppliers),
		],
	}


@frappe.whitelist()
def inventory_charts(company, from_date, to_date):
	"""Dashboard phân hệ KHO.

	KPI: tổng giá trị tồn (Bin), số kho, tổng SL nhập / xuất trong kỳ (SLE).
	Series: giá trị tồn theo kho (donut) + top mặt hàng giá trị tồn cao (bar).
	"""
	require_accounting_read(company)
	from_date, to_date = getdate(from_date), getdate(to_date)

	# Giá trị tồn theo kho (Bin group warehouse) — chỉ kho của company
	wh_rows = frappe.db.sql(
		"""
		SELECT b.warehouse, SUM(b.stock_value)
		FROM `tabBin` b
		INNER JOIN `tabWarehouse` w ON w.name = b.warehouse
		WHERE w.company = %(company)s
		GROUP BY b.warehouse
		HAVING SUM(b.stock_value) > %(tol)s
		ORDER BY SUM(b.stock_value) DESC
		""",
		{"company": company, "tol": TOLERANCE},
	)
	by_warehouse = [{"label": row[0], "value": flt(row[1])} for row in wh_rows]
	stock_total = sum(r["value"] for r in by_warehouse)
	warehouse_count = len(by_warehouse)

	# Top mặt hàng giá trị tồn cao — Bin group item, cộng mọi kho company
	item_rows = frappe.db.sql(
		"""
		SELECT b.item_code, SUM(b.stock_value)
		FROM `tabBin` b
		INNER JOIN `tabWarehouse` w ON w.name = b.warehouse
		WHERE w.company = %(company)s
		GROUP BY b.item_code
		HAVING SUM(b.stock_value) > %(tol)s
		ORDER BY SUM(b.stock_value) DESC
		LIMIT %(top_n)s
		""",
		{"company": company, "tol": TOLERANCE, "top_n": TOP_N},
	)
	top_items = [{"label": row[0], "value": flt(row[1])} for row in item_rows]

	# SL nhập / xuất trong kỳ từ Stock Ledger Entry (actual_qty +/- ), kho company
	sle_rows = frappe.db.sql(
		"""
		SELECT
			SUM(CASE WHEN sle.actual_qty > 0 THEN sle.actual_qty ELSE 0 END),
			SUM(CASE WHEN sle.actual_qty < 0 THEN -sle.actual_qty ELSE 0 END)
		FROM `tabStock Ledger Entry` sle
		INNER JOIN `tabWarehouse` w ON w.name = sle.warehouse
		WHERE w.company = %(company)s
			AND sle.is_cancelled = 0
			AND sle.posting_date >= %(from_date)s
			AND sle.posting_date <= %(to_date)s
		""",
		{"company": company, "from_date": from_date, "to_date": to_date},
	)
	qty_in = flt(sle_rows[0][0]) if sle_rows and sle_rows[0][0] else 0.0
	qty_out = flt(sle_rows[0][1]) if sle_rows and sle_rows[0][1] else 0.0

	return {
		"kpis": [
			_kpi("stock_value", "Giá trị tồn kho", stock_total),
			_kpi("warehouse_count", "Số kho có tồn", warehouse_count),
			_kpi("qty_in", "SL nhập trong kỳ", qty_in),
			_kpi("qty_out", "SL xuất trong kỳ", qty_out),
		],
		"series": [
			_series("by_warehouse", "Giá trị tồn theo kho", "donut", by_warehouse),
			_series("top_items", "Top mặt hàng giá trị tồn cao", "bar", top_items),
		],
	}


@frappe.whitelist()
def debt_charts(company, from_date, to_date):
	"""Dashboard phân hệ CÔNG NỢ.

	KPI: tổng phải thu 131, tổng phải trả 331, phải thu quá hạn, số đối tác còn nợ.
	Series: aging phải thu theo tuổi nợ (từ Sales Invoice outstanding + due_date) +
	top khách hàng nợ (bar) + phải trả theo NCC (bar).

	from_date/to_date nhận cho đồng bộ chữ ký (aging tính đến hôm nay như Dashboard),
	không dùng để cắt kỳ số dư công nợ.
	"""
	require_accounting_read(company)
	getdate(from_date), getdate(to_date)  # validate định dạng, giữ chữ ký nhất quán
	as_of = getdate(nowdate())

	# Aging phải thu từ Sales Invoice còn outstanding + due_date
	invoices = frappe.get_all(
		"Sales Invoice",
		filters={"company": company, "docstatus": 1, "outstanding_amount": (">", TOLERANCE)},
		fields=["outstanding_amount", "due_date", "posting_date"],
		limit_page_length=0,
	)
	aging_values = [0.0, 0.0, 0.0, 0.0]
	for inv in invoices:
		idx = aging_bucket_index(inv.get("due_date") or inv.get("posting_date"), as_of)
		aging_values[idx] += flt(inv.get("outstanding_amount"))
	receivable_total = sum(aging_values)
	receivable_overdue = sum(aging_values[1:])

	# Top khách hàng nợ + phải trả theo NCC — từ GL số dư (số THẬT theo sổ)
	ar_by_party = _receivable_net_by_party(company, as_of)
	ap_by_party = _payable_net_by_party(company, as_of)

	def _party_label(doctype, name):
		field = "customer_name" if doctype == "Customer" else "supplier_name"
		return frappe.db.get_value(doctype, name, field) or name

	top_debtors = [
		{"label": _party_label("Customer", party), "value": net}
		for party, net in ar_by_party[:TOP_N]
	]
	top_creditors = [
		{"label": _party_label("Supplier", party), "value": net}
		for party, net in ap_by_party[:TOP_N]
	]
	payable_total = sum(net for _p, net in ap_by_party)
	party_owing = len([1 for _p, n in ar_by_party if n > TOLERANCE]) + len(
		[1 for _p, n in ap_by_party if n > TOLERANCE]
	)

	return {
		"kpis": [
			_kpi("receivable", "Tổng phải thu (TK 131)", receivable_total),
			_kpi("payable", "Tổng phải trả (TK 331)", payable_total),
			_kpi("overdue", "Phải thu quá hạn", receivable_overdue),
			_kpi("party_owing", "Số đối tác còn nợ", party_owing),
		],
		"series": [
			_aging_series("ar_aging", "Phải thu theo tuổi nợ", aging_values),
			_series("top_debtors", "Top khách hàng còn nợ", "bar", top_debtors),
			_series("top_creditors", "Top nhà cung cấp phải trả", "bar", top_creditors),
		],
	}
