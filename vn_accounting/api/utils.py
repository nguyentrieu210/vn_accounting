# -*- coding: utf-8 -*-
"""API tiện ích cho frontend SPA /kt — thay dữ liệu mock bằng dữ liệu thật.

Gồm các endpoint đọc (read-only, không ghi sổ):
- money_in_words        — đọc số tiền thành chữ tiếng Việt (wrapper vn_words);
- get_series_preview    — xem trước số chứng từ kế tiếp, KHÔNG tăng counter;
- get_account_balance   — số dư tài khoản (wrapper erpnext get_balance_on);
- get_closing_state     — trạng thái khóa sổ của công ty (vn_closing_date);
- get_valuation_rate    — đơn giá vốn tồn kho (Bin → fallback Item);
- get_party_balances    — số dư công nợ theo đối tượng (Customer/Supplier);
- get_opening_status    — tổng hợp Số dư ban đầu (GL is_opening='Yes').

Mọi hàm đều @frappe.whitelist() và chỉ đọc — không insert/update chứng từ.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

from vn_accounting.api.guards import require_accounting_read, require_company_access
from vn_accounting.utils.vn_words import money_in_words_vn


@frappe.whitelist()
def money_in_words(amount, currency="VND"):
	"""Đọc số tiền thành chữ tiếng Việt cho dòng "Số tiền viết bằng chữ".

	Wrapper whitelist quanh vn_accounting.utils.vn_words.money_in_words_vn
	(thuật toán chuẩn đọc số kế toán VN, mẫu chứng từ Thông tư 200).

	Ví dụ: money_in_words(1500000) → "Một triệu năm trăm nghìn đồng chẵn".

	Chỉ format chữ từ số caller tự đưa vào, KHÔNG đọc dữ liệu — cố ý giữ mức
	"đăng nhập là gọi được" (whitelist mặc định chặn Guest), không cần guard role.
	"""
	return money_in_words_vn(amount, currency or "VND")


# Placeholder ngày hỗ trợ trong naming series (tập con frappe hay dùng nhất;
# các placeholder khác — WW, FY... — giữ nguyên văn như text tĩnh).
_DATE_TOKENS = ("YYYY", "YY", "MM", "DD")


@frappe.whitelist()
def get_series_preview(doctype, series):
	"""Xem trước số chứng từ KẾ TIẾP của một naming series — KHÔNG tăng counter.

	Tái hiện logic frappe.model.naming.parse_naming_series/getseries nhưng chỉ
	ĐỌC tabSeries.current (số cuối đã cấp) rồi cộng 1, không UPDATE — an toàn
	gọi nhiều lần từ form Phiếu thu/Phiếu chi trước khi Cất.

	Trả về: {series, prefix, current, next_number, preview}.
	Ví dụ series "PT-.#####", đã cấp PT-00012 → preview "PT-00013".
	"""
	require_accounting_read()
	if not series:
		frappe.throw(_("Thiếu tham số series."))

	# Series thuộc field naming_series của DocType — chỉ để kiểm tra đầu vào,
	# không bắt buộc (frontend có thể hỏi series chưa khai báo trong options).
	if doctype and not frappe.db.exists("DocType", doctype):
		frappe.throw(_("DocType {0} không tồn tại.").format(doctype))

	series = str(series).strip()
	# frappe.model.naming.make_autoname: series không có phần '#' thì mặc định .#####
	if "#" not in series:
		series = series + ".#####"

	today = now_datetime()
	prefix = ""
	suffix = ""
	digits = 0
	seen_hash = False
	for part in series.split("."):
		if not part:
			continue
		if part.startswith("#") and not seen_hash:
			digits = len(part)
			seen_hash = True
			continue
		if part == "YYYY":
			token = today.strftime("%Y")
		elif part == "YY":
			token = today.strftime("%y")
		elif part == "MM":
			token = today.strftime("%m")
		elif part == "DD":
			token = today.strftime("%d")
		else:
			token = part
		if seen_hash:
			suffix += token
		else:
			prefix += token

	# tabSeries: name = prefix, current = số cuối cùng ĐÃ cấp (getseries tăng
	# rồi trả về; ở đây chỉ đọc). Chưa có bản ghi → current = 0, kế tiếp = 1.
	row = frappe.db.sql(
		"SELECT current FROM `tabSeries` WHERE name = %(prefix)s",
		{"prefix": prefix},
	)
	current = cint(row[0][0]) if row else 0
	next_number = current + 1

	return {
		"series": series,
		"prefix": prefix,
		"current": current,
		"next_number": next_number,
		"preview": prefix + str(next_number).zfill(digits) + suffix,
	}


@frappe.whitelist()
def get_account_balance(account, company=None, date=None):
	"""Số dư tài khoản đến hết ngày ``date`` (mặc định: đến hiện tại).

	Wrapper whitelist quanh erpnext.accounts.utils.get_balance_on — quy ước dấu
	ERPNext: Nợ dương / Có âm (theo root type của tài khoản).
	"""
	require_accounting_read()
	if not account:
		frappe.throw(_("Thiếu tham số account."))

	# Company đọc số dư = company truyền vào, hoặc company CỦA tài khoản khi
	# caller bỏ trống — validate cả hai để không đọc chéo company qua account.
	account_company = frappe.db.get_value("Account", account, "company")
	if not account_company:
		frappe.throw(_("Tài khoản {0} không tồn tại.").format(account))
	for check_company in dict.fromkeys([company or account_company, account_company]):
		require_company_access(check_company)

	from erpnext.accounts.utils import get_balance_on

	return flt(get_balance_on(account=account, date=date or None, company=company or None))


@frappe.whitelist()
def get_closing_state(company):
	"""Trạng thái khóa sổ của công ty — đọc custom field Company.vn_closing_date.

	Khóa sổ kiểu rolling-date (utils/closing.py): mọi chứng từ có ngày hạch toán
	<= vn_closing_date đều bị chặn thêm/sửa/hủy/xóa.

	Trả về: {company, closing_date, locked_until, is_locked}.
	closing_date = locked_until = Company.vn_closing_date (None nếu chưa khóa).
	"""
	require_accounting_read(company)
	if not frappe.db.exists("Company", company):
		frappe.throw(_("Công ty {0} không tồn tại.").format(company))

	from vn_accounting.utils.closing import get_closing_date

	closing_date = get_closing_date(company)
	return {
		"company": company,
		"closing_date": closing_date,
		"locked_until": closing_date,
		"is_locked": bool(closing_date),
	}


@frappe.whitelist()
def get_valuation_rate(item_code, warehouse=None):
	"""Đơn giá vốn hiện hành của mặt hàng (gợi ý đơn giá trên Phiếu xuất kho).

	Ưu tiên Bin.valuation_rate (giá bình quân di động thực tế): có warehouse thì
	lấy đúng kho đó; không có thì bình quân gia quyền trên mọi kho còn tồn.
	Fallback Item.valuation_rate (giá khai báo trên danh mục mặt hàng).
	"""
	require_accounting_read()
	if not item_code:
		frappe.throw(_("Thiếu tham số item_code."))

	if warehouse:
		# Kho thuộc một company — chặn dò giá vốn chéo company qua warehouse
		warehouse_company = frappe.db.get_value("Warehouse", warehouse, "company")
		if warehouse_company:
			require_company_access(warehouse_company)
		rate = frappe.db.get_value(
			"Bin", {"item_code": item_code, "warehouse": warehouse}, "valuation_rate"
		)
		if flt(rate):
			return flt(rate)
	else:
		row = frappe.db.sql(
			"""
			SELECT SUM(stock_value) / NULLIF(SUM(actual_qty), 0)
			FROM `tabBin`
			WHERE item_code = %(item_code)s AND actual_qty > 0
			""",
			{"item_code": item_code},
		)
		if row and flt(row[0][0]):
			return flt(row[0][0])

	return flt(frappe.db.get_value("Item", item_code, "valuation_rate"))


@frappe.whitelist()
def get_party_balances(company, party_type="Customer", limit=50):
	"""Số dư công nợ theo đối tượng — cho combobox/gợi ý trên form thu chi.

	Tính từ GL Entry (đã loại bút toán hủy). Quy ước dấu theo bản chất công nợ:
	- Customer: outstanding = Nợ − Có (dương = khách còn nợ mình);
	- Supplier: outstanding = Có − Nợ (dương = mình còn nợ nhà cung cấp).

	Trả về tối đa ``limit`` dòng [{party, party_name, outstanding}], sắp theo
	|outstanding| giảm dần; bỏ đối tượng đã tất toán (|số dư| < 0.005).
	"""
	require_accounting_read(company)
	if party_type not in ("Customer", "Supplier"):
		frappe.throw(_("party_type phải là Customer hoặc Supplier."))

	limit = min(max(cint(limit) or 50, 1), 500)
	# Biểu thức dấu chọn từ 2 hằng cố định theo party_type đã validate ở trên —
	# không chèn input người dùng vào SQL.
	balance_expr = "SUM(gle.debit - gle.credit)" if party_type == "Customer" else "SUM(gle.credit - gle.debit)"

	rows = frappe.db.sql(
		"""
		SELECT gle.party AS party, {balance_expr} AS outstanding
		FROM `tabGL Entry` gle
		WHERE gle.company = %(company)s
			AND gle.party_type = %(party_type)s
			AND gle.is_cancelled = 0
			AND IFNULL(gle.party, '') != ''
		GROUP BY gle.party
		HAVING ABS({balance_expr}) >= 0.005
		ORDER BY ABS({balance_expr}) DESC
		LIMIT %(limit)s
		""".format(balance_expr=balance_expr),
		{"company": company, "party_type": party_type, "limit": limit},
		as_dict=True,
	)

	if not rows:
		return []

	name_field = "customer_name" if party_type == "Customer" else "supplier_name"
	names = dict(
		frappe.get_all(
			party_type,
			filters={"name": ("in", [r.party for r in rows])},
			fields=["name", name_field],
			as_list=True,
		)
	)
	return [
		{
			"party": r.party,
			"party_name": names.get(r.party) or r.party,
			"outstanding": flt(r.outstanding),
		}
		for r in rows
	]


# Phân nhóm tài khoản cho màn "Số dư ban đầu" — theo account_type ERPNext.
_OPENING_GROUPS = (
	("cash", "Tiền mặt", ("Cash",)),
	("bank", "Tiền gửi ngân hàng", ("Bank",)),
	("receivable", "Công nợ khách hàng", ("Receivable",)),
	("payable", "Công nợ nhà cung cấp", ("Payable",)),
	("stock", "Tồn kho", ("Stock",)),
	("fixed_asset", "TSCĐ & khấu hao", ("Fixed Asset", "Accumulated Depreciation")),
)


@frappe.whitelist()
def get_opening_status(company):
	"""Tổng hợp Số dư ban đầu của công ty từ GL Entry is_opening='Yes'.

	Trả về:
	- total_debit / total_credit: tổng Nợ / Có các bút toán mở sổ;
	- balanced: True khi tổng Nợ = tổng Có (lệch < 0.005 — sổ cân);
	- total_entries: tổng số dòng GL mở sổ;
	- groups: [{key, label, entries, debit, credit}] đếm theo nhóm tài khoản
	  (tiền mặt / ngân hàng / công nợ KH / công nợ NCC / tồn kho / TSCĐ / khác).
	"""
	require_accounting_read(company)
	if not frappe.db.exists("Company", company):
		frappe.throw(_("Công ty {0} không tồn tại.").format(company))

	rows = frappe.db.sql(
		"""
		SELECT IFNULL(acc.account_type, '') AS account_type,
			COUNT(*) AS entries,
			SUM(gle.debit) AS debit,
			SUM(gle.credit) AS credit
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_opening = 'Yes'
			AND gle.is_cancelled = 0
		GROUP BY IFNULL(acc.account_type, '')
		""",
		{"company": company},
		as_dict=True,
	)

	groups = {
		key: {"key": key, "label": label, "entries": 0, "debit": 0.0, "credit": 0.0}
		for key, label, _types in _OPENING_GROUPS
	}
	groups["other"] = {"key": "other", "label": "Khác", "entries": 0, "debit": 0.0, "credit": 0.0}

	type_to_key = {}
	for key, _label, types in _OPENING_GROUPS:
		for account_type in types:
			type_to_key[account_type] = key

	total_debit = total_credit = 0.0
	total_entries = 0
	for row in rows:
		key = type_to_key.get(row.account_type, "other")
		groups[key]["entries"] += cint(row.entries)
		groups[key]["debit"] += flt(row.debit)
		groups[key]["credit"] += flt(row.credit)
		total_entries += cint(row.entries)
		total_debit += flt(row.debit)
		total_credit += flt(row.credit)

	return {
		"company": company,
		"total_debit": flt(total_debit),
		"total_credit": flt(total_credit),
		"balanced": abs(total_debit - total_credit) < 0.005,
		"total_entries": total_entries,
		"groups": list(groups.values()),
	}
