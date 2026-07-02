"""Provision Company kế toán VN — module provision.

Áp Hệ thống tài khoản Phụ lục II Thông tư 99/2025/TT-BTC (data/vn_tt99_coa.json,
hiệu lực 01/01/2026, thay thế TT200/2014) cho Company mới có country = Vietnam và
"Chế độ kế toán (VN)" = TT99/2025, CHỈ khi company chưa có chứng từ/bút toán nào.
Hook khai báo trong hooks.py: Company before_insert -> ensure_prerequisites,
Company on_update -> apply_vn_coa.

Nguồn danh mục TK: đối chiếu 2 nguồn độc lập khớp 100% (ketoanthienung.net,
ketoanquocviet.com), kiểm tra chéo điểm bỏ/thêm so với TT200 với is.duytan.edu.vn
và amis.misa.vn (văn bản gốc thuvienphapluat.vn bị chặn 403 không fetch được).

DRAFT — cần kế toán trưởng xác nhận (quy ước ARCHITECTURE.md):
- TK 911 "Xác định kết quả kinh doanh" đặt dưới root "Chi phí" (root_type Expense)
  vì ERPNext bắt buộc mọi Account thuộc 1 trong 5 root; TT99 coi 911 là TK trung gian
  xác định KQKD, không thuần chi phí.
- 4 TK kỹ thuật NGOÀI Phụ lục II, thêm để ERPNext vận hành (perpetual inventory,
  làm tròn) — JSON chart template không có field description per-node nên ghi chú ở đây:
  * 3389 "Hàng về chưa có hóa đơn" (con 338, account_type "Stock Received But Not
    Billed") — đối ứng hàng đã nhận chưa có hóa đơn khi bật perpetual inventory.
  * 8112 "Chênh lệch kiểm kê kho" (con 811, account_type "Stock Adjustment").
  * 8118 "Chênh lệch làm tròn" (con 811, account_type "Round Off").
  * 8111 "Chi phí khác" (con 811, leaf thường): vì 8112/8118 biến 811 thành group
    nên thêm 8111 để nghiệp vụ chi phí khác vẫn hạch toán được.
- TK loại 0 (ngoài bảng): TT99 đã bỏ, và ERPNext không có khái niệm off-balance
  nên không phát sinh ở v1.

Mọi hàm ở đây PHẢI idempotent.
"""

import json

import frappe
from frappe.utils import getdate

CHART_STANDARD = "TT99/2025"

# Các loại chứng từ mà chỉ cần TỒN TẠI (kể cả draft — tránh dangling link khi xóa
# COA) là KHÔNG được đụng vào hệ thống tài khoản của company nữa.
VOUCHER_DOCTYPES = (
	"Journal Entry",
	"Sales Invoice",
	"Purchase Invoice",
	"Payment Entry",
)

# Company.set_default_accounts đọc các field này (ERPNext v15/v16) — dùng cho tóm tắt.
DEFAULT_ACCOUNT_FIELDS = (
	"default_cash_account",
	"default_bank_account",
	"default_receivable_account",
	"default_payable_account",
	"default_income_account",
	"default_expense_account",
	"default_inventory_account",
	"stock_adjustment_account",
	"stock_received_but_not_billed",
	"round_off_account",
	"accumulated_depreciation_account",
	"depreciation_expense_account",
	"capital_work_in_progress_account",
	"default_deferred_revenue_account",
	"default_deferred_expense_account",
)


def ensure_prerequisites(doc, method=None):
	"""Company before_insert: bảo đảm Warehouse Type "Transit"/"Stores" tồn tại.

	Vá lỗi site chưa chạy setup wizard: erpnext Company.create_default_warehouses
	(source v16 company.py ~dòng 380) gán warehouse_type "Transit" cứng — thiếu
	bản ghi là insert Company nổ LinkValidationError.
	"""
	for warehouse_type in ("Transit", "Stores"):
		if not frappe.db.exists("Warehouse Type", warehouse_type):
			frappe.get_doc(
				{"doctype": "Warehouse Type", "name": warehouse_type}
			).insert(ignore_permissions=True, ignore_if_duplicate=True)


def apply_vn_coa(doc, method=None):
	"""Company on_update: thay COA mặc định ERPNext bằng cây TK TT99/2025.

	Chỉ chạy trên company Vietnam + chuẩn TT99/2025 CHƯA có chứng từ — company
	đang hoạt động (có GL Entry hoặc bất kỳ voucher nào, kể cả draft) tuyệt đối
	không bị đụng tới. Idempotent: đã có TK 911 (đã là COA VN) thì thôi.
	"""
	if doc.country != "Vietnam":
		return
	if frappe.flags.ignore_vn_coa:
		return
	if (doc.get("vn_accounting_standard") or "") != CHART_STANDARD:
		return
	if frappe.db.exists("Account", {"company": doc.name, "account_number": "911"}):
		return  # đã áp COA VN rồi
	if frappe.db.exists("GL Entry", {"company": doc.name}):
		return
	for doctype in VOUCHER_DOCTYPES:
		if frappe.db.exists(doctype, {"company": doc.name}):
			return

	from erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts import (
		create_charts,
	)
	from erpnext.accounts.doctype.chart_of_accounts_importer.chart_of_accounts_importer import (
		unset_existing_data,
	)

	chart_path = frappe.get_app_path(
		"vn_accounting", "vn_accounting", "data", "vn_tt99_coa.json"
	)
	with open(chart_path, encoding="utf-8") as f:
		chart = json.load(f)

	# Xóa COA chuẩn ERPNext vừa sinh lúc insert Company + gỡ các default account
	# đang trỏ vào nó, rồi dựng cây TT99. KHÔNG gán doc.chart_of_accounts tên
	# template ảo — ERPNext v16 sẽ crash ở sync_financial_report_templates.
	unset_existing_data(doc.name)
	create_charts(doc.name, custom_chart=chart["tree"])
	doc.reload()
	doc.set_default_accounts()
	set_party_default_accounts(doc)


def set_party_default_accounts(doc):
	"""Gán default_receivable_account/default_payable_account theo account_type.

	ERPNext v16 chỉ gán 2 field này trong Company.create_default_accounts (lúc
	insert Company với COA chuẩn); unset_existing_data đã xóa chúng còn
	set_default_accounts KHÔNG gán lại — nên tự tra Account theo account_type
	Receivable/Payable (131/331 trong cây TT99). Idempotent: đã có thì giữ nguyên.
	"""
	for fieldname, account_type in (
		("default_receivable_account", "Receivable"),
		("default_payable_account", "Payable"),
	):
		if doc.get(fieldname):
			continue
		account = frappe.db.get_value(
			"Account",
			{"company": doc.name, "account_type": account_type, "is_group": 0},
		)
		if account:
			doc.db_set(fieldname, account)


def provision_site(
	company_name,
	abbr,
	fy_start="2026-01-01",
	fy_end="2026-12-31",
	standard=CHART_STANDARD,
):
	"""Provision 1 company VN trọn gói trên site hiện tại (chạy qua bench console/execute).

	Idempotent: company/fiscal year đã có thì dùng lại. KHÔNG set
	doc.chart_of_accounts — COA do hook apply_vn_coa dựng từ JSON.
	"""
	from erpnext.setup.setup_wizard.operations import install_fixtures

	try:
		install_fixtures.install("Vietnam")
	except Exception:
		frappe.log_error(
			title="vn_accounting.provision.provision_site: install_fixtures",
			message=frappe.get_traceback(),
		)

	fiscal_year = _ensure_fiscal_year(fy_start, fy_end)

	if frappe.db.exists("Company", company_name):
		company = frappe.get_doc("Company", company_name)
	else:
		company = frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": company_name,
				"abbr": abbr,
				"country": "Vietnam",
				"default_currency": "VND",
				"vn_accounting_standard": standard,
			}
		).insert()

	# Vá site đã provision bằng bản cũ (thiếu default receivable/payable) —
	# company mới thì hook apply_vn_coa đã gán rồi, gọi lại vô hại (idempotent).
	company.reload()
	set_party_default_accounts(company)

	frappe.db.commit()

	company.reload()
	default_accounts = {
		fieldname: company.get(fieldname)
		for fieldname in DEFAULT_ACCOUNT_FIELDS
		if company.get(fieldname)
	}
	return {
		"company": company.name,
		"fiscal_year": fiscal_year,
		"accounts_created": frappe.db.count("Account", {"company": company.name}),
		"default_accounts": default_accounts,
	}


def _ensure_fiscal_year(fy_start, fy_end):
	start, end = getdate(fy_start), getdate(fy_end)
	year = str(start.year) if start.year == end.year else "{}-{}".format(start.year, end.year)
	if frappe.db.exists("Fiscal Year", year):
		return year
	frappe.get_doc(
		{
			"doctype": "Fiscal Year",
			"year": year,
			"year_start_date": fy_start,
			"year_end_date": fy_end,
		}
	).insert(ignore_if_duplicate=True)
	return year
