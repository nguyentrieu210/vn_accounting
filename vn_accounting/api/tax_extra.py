# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API nhóm tờ khai thuế MỞ RỘNG (đợt D) — nguồn cho màn Thuế của SPA /kt.

4 tờ khai nhập liệu, mỗi tờ là một DocType submittable riêng (KHÔNG đụng
Vietnam Tax Declaration 01/GTGT đang chạy):

- 01/TTĐB  → Vietnam Excise Tax Declaration    (thuế tiêu thụ đặc biệt)
- 01/TAIN  → Vietnam Resource Tax Declaration  (thuế tài nguyên)
- 02/GTGT  → Vietnam VAT Investment Declaration (GTGT dự án đầu tư đề nghị hoàn)
- 03/GTGT  → Vietnam VAT Direct Declaration    (GTGT trực tiếp trên doanh thu)

Endpoint đọc dữ liệu cho FE đi qua đây (frappe.get_all server-side — v16 chặn
field-permission qua client get_list). Guard: require_accounting_read ở dòng đầu.
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from vn_accounting.api.guards import get_allowed_companies, require_accounting_read
from vn_accounting.utils.tax_extra_common import DIRECT_VAT_GROUPS

#: Danh mục 4 loại tờ khai mở rộng: mã mẫu → doctype + nhãn + print format.
EXTRA_DECLARATION_TYPES = [
	{
		"code": "01/TTĐB",
		"doctype": "Vietnam Excise Tax Declaration",
		"label": "Tờ khai thuế tiêu thụ đặc biệt",
		"print_format": "To Khai Thue TTDB 01TTDB",
		"default_period_type": "Tháng",
	},
	{
		"code": "01/TAIN",
		"doctype": "Vietnam Resource Tax Declaration",
		"label": "Tờ khai thuế tài nguyên",
		"print_format": "To Khai Thue Tai Nguyen 01TAIN",
		"default_period_type": "Tháng",
	},
	{
		"code": "02/GTGT",
		"doctype": "Vietnam VAT Investment Declaration",
		"label": "Tờ khai thuế GTGT dự án đầu tư",
		"print_format": "To Khai 02 GTGT",
		"default_period_type": "Tháng",
	},
	{
		"code": "03/GTGT",
		"doctype": "Vietnam VAT Direct Declaration",
		"label": "Tờ khai thuế GTGT trực tiếp trên doanh thu",
		"print_format": "To Khai 03 GTGT",
		"default_period_type": "Quý",
	},
]

_DOCTYPE_BY_CODE = {t["code"]: t["doctype"] for t in EXTRA_DECLARATION_TYPES}

#: Field danh sách chung của cả 4 doctype (cùng khuôn header kỳ tính thuế).
_LIST_FIELDS = [
	"name",
	"company",
	"status",
	"docstatus",
	"period_type",
	"fiscal_year_number",
	"period_number",
	"creation",
]


@frappe.whitelist()
def get_extra_tax_defaults(company=None):
	"""Danh mục loại tờ khai mở rộng + company user được phép + nhóm ngành 03/GTGT.

	FE gọi 1 lần khi vào màn Thuế để dựng nút "Lập tờ khai" và form nhập liệu.
	company (tùy chọn): nếu truyền thì kiểm tra luôn quyền truy cập company đó.
	"""
	if company:
		require_accounting_read(company)
	else:
		require_accounting_read()
	return {
		"types": EXTRA_DECLARATION_TYPES,
		"companies": get_allowed_companies(),
		"direct_vat_groups": [
			{"group": g, "rate": r} for g, r in DIRECT_VAT_GROUPS.items()
		],
	}


@frappe.whitelist()
def list_extra_declarations(company=None, limit=50):
	"""Danh sách tờ khai của CẢ 4 doctype mở rộng, mới nhất trước.

	- company (tùy chọn): lọc theo 1 company (kiểm tra quyền); không truyền thì
	  lấy theo toàn bộ company user được phép (User Permission).
	- Trả về list dict có thêm khóa ``doctype`` + ``code`` để FE mở đúng chi tiết.
	"""
	if company:
		require_accounting_read(company)
		companies = [company]
	else:
		require_accounting_read()
		companies = get_allowed_companies()
	if not companies:
		return []

	limit = min(int(limit or 50), 200)
	rows = []
	for t in EXTRA_DECLARATION_TYPES:
		for d in frappe.get_all(
			t["doctype"],
			filters={"company": ["in", companies]},
			fields=_LIST_FIELDS,
			order_by="creation desc",
			limit=limit,
		):
			d["doctype"] = t["doctype"]
			d["code"] = t["code"]
			d["type_label"] = t["label"]
			rows.append(d)
	rows.sort(key=lambda d: str(d.get("creation") or ""), reverse=True)
	return rows[:limit]


@frappe.whitelist()
def get_extra_declaration(code, name):
	"""Đọc 1 tờ khai mở rộng theo mã mẫu + tên — kèm bảng dòng đầy đủ.

	Đi qua frappe.get_doc (tôn trọng role permission của doctype); guard công ty
	theo chính company trên tờ khai.
	"""
	doctype = _DOCTYPE_BY_CODE.get(code)
	if not doctype:
		frappe.throw(_("Loại tờ khai không hợp lệ: {0}").format(code))
	doc = frappe.get_doc(doctype, name)
	require_accounting_read(doc.company)
	doc.check_permission("read")
	return doc.as_dict()


# ---------------------------------------------------------------------------
# Giấy nộp tiền thuế (MISA "Giấy nộp tiền") — nộp thuế phải nộp vào NSNN
# ---------------------------------------------------------------------------

#: Tiền tố TK thuế phải nộp hiện trên màn "Giấy nộp tiền": 3331* (GTGT đầu ra),
#: 3334 (TNDN), 3335 (TNCN), 3338* (thuế khác — BVMT, lệ phí...).
TAX_PAYABLE_PREFIXES = ("3331", "3334", "3335", "3338")


def _leaf_account(company, *prefixes):
	"""TK chi tiết (is_group=0) đầu tiên của company có account_number bắt đầu bằng 1
	trong các tiền tố (thứ tự ưu tiên) — cùng pattern api/advance.py. None nếu không có."""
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


def _tax_account_balance(company, account):
	"""Số dư CÓ hiện tại (SUM credit − debit trên GL Entry, bỏ bút toán hủy) của một
	TK thuế phải nộp — dương = còn phải nộp."""
	row = frappe.db.sql(
		"""
		SELECT IFNULL(SUM(credit - debit), 0)
		FROM `tabGL Entry`
		WHERE company = %(company)s
		  AND account = %(account)s
		  AND is_cancelled = 0
		""",
		{"company": company, "account": account},
	)
	return flt(row[0][0]) if row else 0.0


@frappe.whitelist()
def list_tax_payables(company):
	"""Số dư CÓ hiện tại các TK thuế phải nộp leaf (3331*/3334/3335/3338*) của company
	— nguồn cho FE dựng màn "Giấy nộp tiền" (chọn TK thuế + số còn phải nộp).

	SUM(credit − debit) trên GL Entry theo account (bỏ is_cancelled). Chỉ trả TK có
	balance > 0. Returns [{account, account_number, account_name, balance}] sắp theo
	account_number.
	"""
	require_accounting_read(company)

	like_clauses = " OR ".join(
		["acc.account_number LIKE %s" for _p in TAX_PAYABLE_PREFIXES]
	)
	params = [company, company] + [f"{p}%" for p in TAX_PAYABLE_PREFIXES]
	rows = frappe.db.sql(
		f"""
		SELECT
			acc.name AS account,
			acc.account_number AS account_number,
			acc.account_name AS account_name,
			IFNULL(SUM(gle.credit - gle.debit), 0) AS balance
		FROM `tabAccount` acc
		LEFT JOIN `tabGL Entry` gle
			ON gle.account = acc.name
			AND gle.company = %s
			AND gle.is_cancelled = 0
		WHERE acc.company = %s
		  AND acc.is_group = 0
		  AND acc.disabled = 0
		  AND ({like_clauses})
		GROUP BY acc.name, acc.account_number, acc.account_name
		HAVING balance > 0.005
		ORDER BY acc.account_number, acc.name
		""",
		params,
		as_dict=True,
	)
	for r in rows:
		r["balance"] = flt(r["balance"])
	return rows


@frappe.whitelist()
def pay_tax(company, tax_account, amount, posting_date=None, mode="bank"):
	"""Giấy nộp tiền thuế (MISA "Giấy nộp tiền") — tạo + ghi sổ 1 Journal Entry:

		Nợ <tax_account 333*>              = amount
		  Có 112 (mode='bank', ưu tiên 1121) hoặc Có 111 (mode='cash', ưu tiên 1111)

	Chặn: amount <= 0; amount vượt số dư CÓ hiện tại của TK thuế (+0.01 dung sai);
	tax_account phải là leaf 333* thuộc company. JE gắn ignore_vn_books_closing,
	insert + submit ignore_permissions. Không commit — request API tự commit.

	Trả {journal_entry, tax_account, amount, paid_from, balance_before}.
	"""
	require_accounting_read(company)

	# --- TK thuế: tồn tại, thuộc company, leaf, số hiệu 333* ---
	acc = frappe.db.get_value(
		"Account", tax_account, ["company", "is_group", "account_number"], as_dict=True
	)
	if not acc:
		frappe.throw(_("Tài khoản thuế {0} không tồn tại.").format(tax_account))
	if acc.company != company:
		frappe.throw(
			_("Tài khoản thuế {0} không thuộc công ty {1}.").format(tax_account, company)
		)
	if acc.is_group:
		frappe.throw(
			_("Tài khoản thuế {0} là nhóm — chọn tài khoản chi tiết.").format(tax_account)
		)
	num = (acc.account_number or "").strip()
	if not num.startswith("333"):
		frappe.throw(
			_(
				"Tài khoản {0} không phải TK thuế phải nộp (333*) — không lập được giấy nộp tiền."
			).format(tax_account)
		)

	# --- Số tiền: > 0 và không vượt số dư còn phải nộp ---
	amount = flt(amount)
	if amount <= 0:
		frappe.throw(_("Số tiền nộp thuế phải lớn hơn 0."))
	balance = _tax_account_balance(company, tax_account)
	if amount > balance + 0.01:
		frappe.throw(
			_(
				"Số tiền nộp {0} vượt số thuế còn phải nộp {1} của tài khoản {2}."
			).format(
				frappe.format_value(amount, {"fieldtype": "Currency"}),
				frappe.format_value(balance, {"fieldtype": "Currency"}),
				tax_account,
			)
		)

	# --- TK tiền: bank → 1121/112, cash → 1111/111 ---
	mode = (mode or "bank").strip().lower()
	if mode not in ("bank", "cash"):
		frappe.throw(_("Hình thức nộp {0} không hợp lệ — chỉ 'bank' hoặc 'cash'.").format(mode))
	if mode == "bank":
		cash_account = _leaf_account(company, "1121", "112")
	else:
		cash_account = _leaf_account(company, "1111", "111")
	if not cash_account:
		frappe.throw(
			_("Chưa có tài khoản tiền ({0}) chi tiết cho công ty {1}.").format(
				"112" if mode == "bank" else "111", company
			)
		)

	post_date = posting_date or nowdate()
	cost_center = frappe.get_cached_value("Company", company, "cost_center")

	debit_row = {"account": tax_account, "debit_in_account_currency": amount}
	credit_row = {"account": cash_account, "credit_in_account_currency": amount}
	if cost_center:
		debit_row["cost_center"] = cost_center
		credit_row["cost_center"] = cost_center

	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": post_date,
			"user_remark": _(
				"Giấy nộp tiền thuế {0} ({1}) ngày {2} — nộp {3} từ {4}"
			).format(
				num or tax_account, tax_account, post_date, amount, cash_account
			),
			"accounts": [debit_row, credit_row],
		}
	)
	je.flags.ignore_permissions = True
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	return {
		"journal_entry": je.name,
		"tax_account": tax_account,
		"amount": amount,
		"paid_from": cash_account,
		"balance_before": balance,
	}
