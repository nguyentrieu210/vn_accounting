"""Sinh dữ liệu demo cho app vn_accounting — đủ để mọi màn SPA /kt có số liệu thật.

Chạy trên server:
	bench --site <site> execute vn_accounting.demo.make_demo_data \\
		--kwargs "{'company': 'Tên Company', 'year': 2026}"

Idempotent: marker là Customer "KH-DEMO-001" — nếu đã tồn tại thì bỏ qua toàn bộ.

Sinh ra:
- 8 Customer (KH-DEMO-001..008), 6 Supplier (NCC-DEMO-001..006),
  10 Item (VT-DEMO-001..010, non-stock để ghi sổ đơn giản) + UOM "Cái"
  + Item Group "Hàng hóa Demo VN", 2 Warehouse demo.
- ~70 chứng từ rải đều 12 tháng của `year`: mỗi tháng 2-4 Sales Invoice (submit,
  gắn taxes VAT 8/10% nếu site có Sales Taxes and Charges Template), 1-3 Purchase
  Invoice, 2-3 Journal Entry Phiếu thu/Phiếu chi (vn_voucher_kind +
  vn_voucher_purpose + naming series PT-/PC-), 1-2 Payment Entry thu nợ.
- Số tiền "ngẫu-nhiên-cố-định": công thức tất định theo index (nhân Knuth
  2654435761, KHÔNG dùng module random) → chạy lại luôn ra cùng bộ số, 5-300tr.
- posting_date rải ngày 5/12/20 mỗi tháng; due_date lệch 10/35/65/95 ngày và chỉ
  ~1/2 hóa đơn được thu nợ → báo cáo tuổi nợ có đủ 4 bucket.

Chống khóa sổ: hook validate_books_closing đọc doc.flags nên từng doc được set
doc.flags.ignore_vn_books_closing = True (đồng thời set frappe.flags cùng tên để
phòng guard cấp site) — seed được cả khi Company đang khóa sổ.

Mỗi chứng từ bọc try/except riêng: lỗi được gom vào summary["errors"] và chạy
tiếp, không rollback cả batch. Cuối hàm trả dict tổng kết số lượng đã tạo.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

from vn_accounting.setup.fields_cash_bank import (
	PAYMENT_PURPOSES,
	RECEIPT_PURPOSES,
	ensure_naming_series,
)

MARKER = "KH-DEMO-001"

ITEM_GROUP = "Hàng hóa Demo VN"
UOM_VI = "Cái"
WAREHOUSES = ["Kho Demo Chính", "Kho Demo Phụ"]

CUSTOMERS = [
	("KH-DEMO-001", "Công ty TNHH Thương mại An Phát"),
	("KH-DEMO-002", "Công ty CP Xây dựng Hòa Bình Xanh"),
	("KH-DEMO-003", "Công ty TNHH Sản xuất Minh Long"),
	("KH-DEMO-004", "Công ty CP Dịch vụ Sao Việt"),
	("KH-DEMO-005", "Công ty TNHH Điện máy Đại Nam"),
	("KH-DEMO-006", "Hộ kinh doanh Nguyễn Văn Bình"),
	("KH-DEMO-007", "Công ty CP Logistics Tân Cảng Mê Kông"),
	("KH-DEMO-008", "Công ty TNHH Nội thất Phú Gia"),
]

SUPPLIERS = [
	("NCC-DEMO-001", "Công ty TNHH Vật tư Trường Thịnh"),
	("NCC-DEMO-002", "Công ty CP Thép Miền Nam Demo"),
	("NCC-DEMO-003", "Công ty TNHH Văn phòng phẩm Hồng Hà Demo"),
	("NCC-DEMO-004", "Công ty CP Vận tải Thành Công Demo"),
	("NCC-DEMO-005", "Công ty TNHH Hóa chất Việt Trì Demo"),
	("NCC-DEMO-006", "Công ty TNHH Bao bì Tân Tiến Demo"),
]

ITEMS = [
	("VT-DEMO-001", "Máy tính xách tay văn phòng 14 inch"),
	("VT-DEMO-002", "Bàn làm việc gỗ công nghiệp 1m4"),
	("VT-DEMO-003", "Ghế xoay lưới cao cấp"),
	("VT-DEMO-004", "Máy in laser đa năng A4"),
	("VT-DEMO-005", "Dịch vụ tư vấn triển khai phần mềm"),
	("VT-DEMO-006", "Dịch vụ bảo trì hệ thống (tháng)"),
	("VT-DEMO-007", "Tủ tài liệu sắt 2 cánh"),
	("VT-DEMO-008", "Màn hình LCD 27 inch"),
	("VT-DEMO-009", "Bộ lưu điện UPS 1000VA"),
	("VT-DEMO-010", "Dịch vụ đào tạo kế toán máy"),
]

# Tên người nộp/nhận tiền cho Phiếu thu/Phiếu chi
COUNTERPARTIES = [
	"Nguyễn Thị Thu Hà",
	"Trần Văn Long",
	"Lê Hoàng Nam",
	"Phạm Minh Tuấn",
	"Vũ Thị Lan Anh",
]

# posting_date rải 3 ngày cố định mỗi tháng; due_date lệch để aging đủ 4 bucket
POSTING_DAYS = (5, 12, 20)
DUE_OFFSETS = (10, 35, 65, 95)


def _det(i, lo, hi):
	"""Số "ngẫu-nhiên-cố-định" tất định theo index: lo <= kết quả <= hi.

	Dùng hằng nhân Knuth 2654435761 (golden-ratio hashing) — KHÔNG dùng module
	random để hai lần chạy (hoặc hai site) cho cùng một bộ số.
	"""
	return lo + (i * 2654435761 + 40503) % (hi - lo + 1)


def _amount_vnd(i, lo_trieu=5, hi_trieu=300):
	"""Số tiền 5-300 triệu VND, tròn trăm nghìn, tất định theo index."""
	trieu = _det(i, lo_trieu, hi_trieu)
	return trieu * 1_000_000 + _det(i * 7 + 3, 0, 9) * 100_000


def _mark_ignore_closing(doc):
	"""Set cờ bỏ qua guard khóa sổ trên chính doc (hook đọc doc.flags)."""
	doc.flags.ignore_vn_books_closing = True
	return doc


def _first_account(company, **filters):
	"""Tài khoản non-group đầu tiên của company khớp bộ lọc, None nếu không có."""
	rows = frappe.get_all(
		"Account",
		filters=dict(filters, company=company, is_group=0, disabled=0),
		pluck="name",
		order_by="name",
		limit=1,
	)
	return rows[0] if rows else None


def _resolve_accounts(company):
	"""Gom các tài khoản mặc định cần cho JE/SI/PI (ưu tiên default của Company)."""
	get = lambda field: frappe.get_cached_value("Company", company, field)  # noqa: E731
	return {
		"cash": get("default_cash_account") or _first_account(company, account_type="Cash"),
		"income": get("default_income_account") or _first_account(company, root_type="Income"),
		"expense": get("default_expense_account")
		or _first_account(company, root_type="Expense", account_type=("!=", "Tax")),
		"cost_center": get("cost_center"),
	}


def _tax_templates(company, tax_doctype):
	"""Tìm template VAT 8%/10% của company. Trả (tmpl_8, tmpl_10) — có thể None."""
	rows = frappe.get_all(
		tax_doctype,
		filters={"company": company, "disabled": 0},
		fields=["name", "title"],
		order_by="name",
	)
	t8 = next((r.name for r in rows if "8" in (r.title or r.name)), None)
	t10 = next((r.name for r in rows if "10" in (r.title or r.name)), None)
	default = rows[0].name if rows else None
	return t8 or default, t10 or default


def _apply_tax_template(doc, tax_doctype, template_name):
	"""Copy dòng thuế từ template vào chứng từ (server không tự fetch)."""
	if not template_name:
		return
	tmpl = frappe.get_cached_doc(tax_doctype, template_name)
	doc.taxes_and_charges = template_name
	for row in tmpl.taxes:
		doc.append(
			"taxes",
			{
				"charge_type": row.charge_type,
				"account_head": row.account_head,
				"description": row.description,
				"rate": row.rate,
				"included_in_print_rate": cint(getattr(row, "included_in_print_rate", 0)),
				"cost_center": getattr(row, "cost_center", None),
			},
		)


def _ensure_fiscal_year(year, errors):
	"""Bảo đảm Fiscal Year bao trọn năm demo tồn tại (tạo 01/01-31/12 nếu thiếu)."""
	exists = frappe.get_all(
		"Fiscal Year",
		filters={
			"year_start_date": ("<=", f"{year}-01-01"),
			"year_end_date": (">=", f"{year}-12-31"),
		},
		limit=1,
	)
	if exists:
		return
	try:
		frappe.get_doc(
			{
				"doctype": "Fiscal Year",
				"year": str(year),
				"year_start_date": f"{year}-01-01",
				"year_end_date": f"{year}-12-31",
			}
		).insert(ignore_permissions=True)
	except Exception as e:
		errors.append(f"Fiscal Year {year}: {e}")


def _ensure_currency_and_pricelists(company, errors):
	"""Bảo đảm tiền tệ hệ thống = VND và có Price List bán/mua (idempotent).

	Site mới tạo qua wizard có thể để default currency khác (vd INR) và chưa có
	Price List -> Sales/Purchase Invoice demo sẽ lỗi 'currency ... vs VND' hoặc
	thiếu selling_price_list. Hàm này set các tiền đề đó để demo chạy trên site
	sạch mà không cần thao tác tay.
	"""
	# 1. Bật VND + đặt làm tiền tệ mặc định hệ thống.
	try:
		if frappe.db.exists("Currency", "VND"):
			frappe.db.set_value("Currency", "VND", "enabled", 1)
		gd = frappe.get_single("Global Defaults")
		if gd.default_currency != "VND":
			gd.default_currency = "VND"
			gd.save(ignore_permissions=True)  # on_update set system default currency
	except Exception as e:
		errors.append(f"currency VND: {e}")

	# 2. Price List bán/mua VND + đặt mặc định trong Selling/Buying Settings.
	for pl_name, flag, settings_dt, settings_field in (
		("Standard Selling", "selling", "Selling Settings", "selling_price_list"),
		("Standard Buying", "buying", "Buying Settings", "buying_price_list"),
	):
		try:
			if not frappe.db.exists("Price List", pl_name):
				frappe.get_doc(
					{
						"doctype": "Price List",
						"price_list_name": pl_name,
						flag: 1,
						"currency": "VND",
						"enabled": 1,
					}
				).insert(ignore_permissions=True)
			else:
				frappe.db.set_value("Price List", pl_name, "enabled", 1)
			settings = frappe.get_single(settings_dt)
			if getattr(settings, settings_field, None) != pl_name:
				setattr(settings, settings_field, pl_name)
				settings.save(ignore_permissions=True)
		except Exception as e:
			errors.append(f"Price List {pl_name}: {e}")


def _ensure_masters(company, summary):
	"""Tạo UOM/Item Group/Customer/Supplier/Item/Warehouse demo (idempotent từng cái)."""
	errors = summary["errors"]

	try:
		ensure_naming_series()  # bảo đảm series PT-/PC-/UNC- có trên site
	except Exception as e:
		errors.append(f"ensure_naming_series: {e}")

	if not frappe.db.exists("UOM", UOM_VI):
		try:
			frappe.get_doc({"doctype": "UOM", "uom_name": UOM_VI}).insert(
				ignore_permissions=True
			)
		except Exception as e:
			errors.append(f"UOM {UOM_VI}: {e}")

	root_item_group = frappe.db.get_value(
		"Item Group", {"is_group": 1, "parent_item_group": ("in", ("", None))}, "name"
	)
	if not frappe.db.exists("Item Group", ITEM_GROUP):
		try:
			frappe.get_doc(
				{
					"doctype": "Item Group",
					"item_group_name": ITEM_GROUP,
					"parent_item_group": root_item_group,
					"is_group": 0,
				}
			).insert(ignore_permissions=True)
		except Exception as e:
			errors.append(f"Item Group {ITEM_GROUP}: {e}")

	customer_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
	territory = (
		"All Territories"
		if frappe.db.exists("Territory", "All Territories")
		else frappe.db.get_value("Territory", {}, "name")
	)
	for code, customer_name in CUSTOMERS:
		if frappe.db.exists("Customer", code):
			continue
		try:
			doc = frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": customer_name,
					"customer_type": "Company",
					"customer_group": customer_group,
					"territory": territory,
				}
			)
			doc.insert(ignore_permissions=True, set_name=code)
			summary["customers"] += 1
		except Exception as e:
			errors.append(f"Customer {code}: {e}")

	supplier_group = frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
	for code, supplier_name in SUPPLIERS:
		if frappe.db.exists("Supplier", code):
			continue
		try:
			doc = frappe.get_doc(
				{
					"doctype": "Supplier",
					"supplier_name": supplier_name,
					"supplier_type": "Company",
					"supplier_group": supplier_group,
				}
			)
			doc.insert(ignore_permissions=True, set_name=code)
			summary["suppliers"] += 1
		except Exception as e:
			errors.append(f"Supplier {code}: {e}")

	for idx, (code, item_name) in enumerate(ITEMS):
		if frappe.db.exists("Item", code):
			continue
		try:
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": code,
					"item_name": item_name,
					"item_group": ITEM_GROUP
					if frappe.db.exists("Item Group", ITEM_GROUP)
					else root_item_group,
					"stock_uom": UOM_VI if frappe.db.exists("UOM", UOM_VI) else "Nos",
					# non-stock: ghi sổ SI/PI không kéo theo sổ kho — demo kế toán gọn
					"is_stock_item": 0,
					"is_sales_item": 1,
					"is_purchase_item": 1,
					"standard_rate": _amount_vnd(idx + 1, 1, 40),
				}
			).insert(ignore_permissions=True)
			summary["items"] += 1
		except Exception as e:
			errors.append(f"Item {code}: {e}")

	for wh_name in WAREHOUSES:
		if frappe.db.exists("Warehouse", {"warehouse_name": wh_name, "company": company}):
			continue
		try:
			frappe.get_doc(
				{"doctype": "Warehouse", "warehouse_name": wh_name, "company": company}
			).insert(ignore_permissions=True)
			summary["warehouses"] += 1
		except Exception as e:
			errors.append(f"Warehouse {wh_name}: {e}")


def _make_sales_invoice(company, accounts, year, month, seq, si_tmpl):
	"""Dựng + submit 1 Sales Invoice demo, trả về tên chứng từ."""
	posting = getdate(f"{year}-{month:02d}-{POSTING_DAYS[seq % len(POSTING_DAYS)]:02d}")
	amount = _amount_vnd(seq)
	qty = 1 + _det(seq, 0, 4)
	rate = int(amount / qty)
	code, _name = ITEMS[seq % len(ITEMS)]
	item_row = {"item_code": code, "qty": qty, "rate": rate, "uom": UOM_VI}
	if accounts.get("income"):
		item_row["income_account"] = accounts["income"]
	if accounts.get("cost_center"):
		item_row["cost_center"] = accounts["cost_center"]

	si = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"company": company,
			"customer": CUSTOMERS[seq % len(CUSTOMERS)][0],
			"posting_date": posting,
			"set_posting_time": 1,
			"due_date": add_days(posting, DUE_OFFSETS[seq % len(DUE_OFFSETS)]),
			"items": [item_row],
			"remarks": f"Chứng từ demo tháng {month:02d}/{year}",
		}
	)
	# VAT 8%/10% xen kẽ nếu site có template
	_apply_tax_template(
		si, "Sales Taxes and Charges Template", si_tmpl[0] if seq % 3 == 0 else si_tmpl[1]
	)
	_mark_ignore_closing(si)
	si.insert(ignore_permissions=True)
	si.submit()
	return si.name


def _make_purchase_invoice(company, accounts, year, month, seq, pi_tmpl):
	"""Dựng + submit 1 Purchase Invoice demo, trả về tên chứng từ."""
	posting = getdate(f"{year}-{month:02d}-{POSTING_DAYS[seq % len(POSTING_DAYS)]:02d}")
	amount = _amount_vnd(seq * 3 + 1, 5, 200)
	qty = 1 + _det(seq + 11, 0, 4)
	rate = int(amount / qty)
	code, _name = ITEMS[(seq + 4) % len(ITEMS)]
	item_row = {"item_code": code, "qty": qty, "rate": rate, "uom": UOM_VI}
	if accounts.get("expense"):
		item_row["expense_account"] = accounts["expense"]
	if accounts.get("cost_center"):
		item_row["cost_center"] = accounts["cost_center"]

	pi = frappe.get_doc(
		{
			"doctype": "Purchase Invoice",
			"company": company,
			"supplier": SUPPLIERS[seq % len(SUPPLIERS)][0],
			"posting_date": posting,
			"set_posting_time": 1,
			"due_date": add_days(posting, DUE_OFFSETS[(seq + 1) % len(DUE_OFFSETS)]),
			"bill_no": f"HD-DEMO-{year}{month:02d}-{seq:03d}",
			"bill_date": posting,
			"items": [item_row],
			"remarks": f"Hóa đơn mua demo tháng {month:02d}/{year}",
		}
	)
	_apply_tax_template(
		pi,
		"Purchase Taxes and Charges Template",
		pi_tmpl[0] if seq % 3 == 0 else pi_tmpl[1],
	)
	_mark_ignore_closing(pi)
	pi.insert(ignore_permissions=True)
	pi.submit()
	return pi.name


def _make_cash_voucher(company, accounts, year, month, seq, kind):
	"""Dựng + submit 1 Journal Entry Phiếu thu (PT-) hoặc Phiếu chi (PC-)."""
	posting = getdate(f"{year}-{month:02d}-{POSTING_DAYS[seq % len(POSTING_DAYS)]:02d}")
	amount = _amount_vnd(seq * 5 + 2, 5, 80)
	if kind == "Phiếu thu":
		series = "PT-.#####"
		purpose = RECEIPT_PURPOSES[seq % len(RECEIPT_PURPOSES)]
		rows = [
			{"account": accounts["cash"], "debit_in_account_currency": amount},
			{"account": accounts["income"], "credit_in_account_currency": amount},
		]
	else:
		series = "PC-.#####"
		purpose = PAYMENT_PURPOSES[seq % len(PAYMENT_PURPOSES)]
		rows = [
			{"account": accounts["expense"], "debit_in_account_currency": amount},
			{"account": accounts["cash"], "credit_in_account_currency": amount},
		]
	if accounts.get("cost_center"):
		for r in rows:
			r["cost_center"] = accounts["cost_center"]

	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"company": company,
			"voucher_type": "Cash Entry",
			"naming_series": series,
			"posting_date": posting,
			"vn_voucher_kind": kind,
			"vn_voucher_purpose": purpose,
			"vn_counterparty_name": COUNTERPARTIES[seq % len(COUNTERPARTIES)],
			"user_remark": f"{kind} demo — {purpose} (tháng {month:02d}/{year})",
			"accounts": rows,
		}
	)
	_mark_ignore_closing(je)
	je.insert(ignore_permissions=True)
	je.submit()
	return je.name


def _make_payment_entry(company, si_name, year, month, seq):
	"""Payment Entry thu nợ (Receive) cho 1 Sales Invoice còn dư nợ."""
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	posting = getdate(f"{year}-{month:02d}-{POSTING_DAYS[(seq + 1) % len(POSTING_DAYS)]:02d}")
	pe = get_payment_entry("Sales Invoice", si_name)
	if flt(pe.paid_amount) <= 0:
		return None
	pe.posting_date = posting
	pe.reference_no = f"UNC-DEMO-{year}{month:02d}-{seq:03d}"
	pe.reference_date = posting
	_mark_ignore_closing(pe)
	pe.insert(ignore_permissions=True)
	pe.submit()
	return pe.name


@frappe.whitelist()
def make_demo_data(company, year=2026):
	"""Sinh toàn bộ dữ liệu demo cho một Company (xem docstring module).

	Args:
		company: tên Company nhận chứng từ demo (bắt buộc, phải tồn tại).
		year: năm rải chứng từ, mặc định 2026.

	Returns:
		dict tổng kết: số master/chứng từ đã tạo theo loại, danh sách lỗi
		(mỗi chứng từ lỗi được ghi nhận và bỏ qua, không dừng batch),
		hoặc {"skipped": True} nếu marker KH-DEMO-001 đã tồn tại.
	"""
	frappe.only_for("System Manager")
	year = cint(year) or 2026
	if not company or not frappe.db.exists("Company", company):
		frappe.throw(_("Company không tồn tại: {0}").format(company))

	if frappe.db.exists("Customer", MARKER):
		return {
			"skipped": True,
			"message": f"Đã có dữ liệu demo (marker Customer {MARKER}) — không tạo lại.",
		}

	# Company có thể đang khóa sổ — cờ này + doc.flags từng chứng từ bỏ qua guard
	frappe.flags.ignore_vn_books_closing = True

	summary = {
		"company": company,
		"year": year,
		"customers": 0,
		"suppliers": 0,
		"items": 0,
		"warehouses": 0,
		"sales_invoices": 0,
		"purchase_invoices": 0,
		"journal_entries": 0,
		"payment_entries": 0,
		"errors": [],
	}
	errors = summary["errors"]

	_ensure_fiscal_year(year, errors)
	_ensure_currency_and_pricelists(company, errors)
	_ensure_masters(company, summary)
	frappe.db.commit()

	accounts = _resolve_accounts(company)
	for key in ("cash", "income", "expense"):
		if not accounts.get(key):
			errors.append(
				f"Không tìm được tài khoản '{key}' của {company} — Phiếu thu/chi có thể lỗi."
			)

	si_tmpl = _tax_templates(company, "Sales Taxes and Charges Template")
	pi_tmpl = _tax_templates(company, "Purchase Taxes and Charges Template")

	seq = 0  # index tất định chạy xuyên 12 tháng
	unpaid_pool = []  # SI chờ thu nợ (chỉ 1/2 số SI vào pool → aging đủ bucket)

	for month in range(1, 13):
		n_si = 2 + _det(month * 7, 0, 2)  # 2-4 hóa đơn bán
		n_pi = 1 + _det(month * 5 + 1, 0, 2)  # 1-3 hóa đơn mua
		n_je = 2 + _det(month * 3 + 2, 0, 1)  # 2-3 phiếu thu/chi
		n_pe = 1 + _det(month * 11 + 3, 0, 1)  # 1-2 thu nợ

		for _i in range(n_si):
			seq += 1
			try:
				name = _make_sales_invoice(company, accounts, year, month, seq, si_tmpl)
				summary["sales_invoices"] += 1
				if seq % 2 == 0:  # nửa số hóa đơn được thu nợ về sau
					unpaid_pool.append(name)
			except Exception as e:
				errors.append(f"Sales Invoice T{month:02d} #{seq}: {e}")

		for _i in range(n_pi):
			seq += 1
			try:
				_make_purchase_invoice(company, accounts, year, month, seq, pi_tmpl)
				summary["purchase_invoices"] += 1
			except Exception as e:
				errors.append(f"Purchase Invoice T{month:02d} #{seq}: {e}")

		for j in range(n_je):
			seq += 1
			kind = "Phiếu thu" if j % 2 == 0 else "Phiếu chi"
			if not (accounts.get("cash") and accounts.get("income") and accounts.get("expense")):
				continue
			try:
				_make_cash_voucher(company, accounts, year, month, seq, kind)
				summary["journal_entries"] += 1
			except Exception as e:
				errors.append(f"Journal Entry T{month:02d} #{seq}: {e}")

		for _i in range(n_pe):
			if not unpaid_pool:
				break
			seq += 1
			si_name = unpaid_pool.pop(0)
			try:
				if _make_payment_entry(company, si_name, year, month, seq):
					summary["payment_entries"] += 1
			except Exception as e:
				errors.append(f"Payment Entry T{month:02d} cho {si_name}: {e}")

		frappe.db.commit()  # chốt từng tháng — lỗi tháng sau không mất tháng trước

	summary["total_vouchers"] = (
		summary["sales_invoices"]
		+ summary["purchase_invoices"]
		+ summary["journal_entries"]
		+ summary["payment_entries"]
	)
	return summary
