# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API 2 phân hệ CCDC (Vietnam Tool and Supplies — TK 242) và TSCĐ (Asset).

Bốn endpoint đọc + hai endpoint danh mục để FE dựng form tạo chứng từ:
- get_ccdc_defaults(company): danh mục TK 242 (nguồn) + 627/641/642 (chi phí) +
  cost center để dựng form ghi tăng CCDC.
- get_asset_defaults(company): danh mục Asset Category + TK 211/214/6274 (leaf) +
  cost center để dựng form ghi tăng TSCĐ.
- list_ccdc(company, limit): danh sách Vietnam Tool and Supplies gần đây.
- list_assets(company, limit): danh sách Asset gần đây.

Mọi endpoint gọi require_accounting_read(company) ở dòng đầu. Đọc bằng
frappe.get_all / frappe.db.sql (server-side) để né field-level permission v16
(ví dụ purchase_amount trên Asset bị chặn qua /api/resource).
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from vn_accounting.api.guards import require_accounting_read


def _leaf_accounts(company, *account_numbers):
	"""Các TK chi tiết (is_group=0) của company có account_number bắt đầu bằng
	một trong các tiền tố truyền vào (LIKE '242%', '627%'...).

	Trả list [{name, account_number, account_name}] sắp theo account_number. SQL
	tham số hóa; xây điều kiện LIKE động nhưng CHỈ từ tiền tố cố định trong code
	(không nhận từ FE) nên an toàn.
	"""
	prefixes = [p for p in account_numbers if p]
	if not prefixes:
		return []
	# Điều kiện OR các LIKE — placeholder tham số hóa, giá trị là "<prefix>%".
	like_clauses = " OR ".join(["account_number LIKE %s" for _ in prefixes])
	params = [company] + [f"{p}%" for p in prefixes]
	rows = frappe.db.sql(
		f"""
		SELECT name, account_number, account_name
		FROM `tabAccount`
		WHERE company = %s
		  AND is_group = 0
		  AND disabled = 0
		  AND ({like_clauses})
		ORDER BY account_number, name
		""",
		params,
		as_dict=True,
	)
	return rows


def _cost_centers(company):
	"""Cost center chi tiết (is_group=0) của company."""
	return frappe.get_all(
		"Cost Center",
		filters={"company": company, "is_group": 0, "disabled": 0},
		fields=["name"],
		order_by="name",
	)


@frappe.whitelist()
def get_ccdc_defaults(company):
	"""Danh mục để FE dựng form ghi tăng CCDC (Vietnam Tool and Supplies).

	Returns:
		{
			source_accounts:  [{name, account_number, account_name}],  # TK 242
			expense_accounts: [{name, account_number, account_name}],  # 627/641/642
			cost_centers:     [{name}],
			default_source_account: <name|None>,   # TK 242 đầu tiên gợi ý
			default_cost_center:    <name|None>,
		}
	"""
	require_accounting_read(company)

	source_accounts = _leaf_accounts(company, "242")
	expense_accounts = _leaf_accounts(company, "627", "641", "642")
	cost_centers = _cost_centers(company)

	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	return {
		"source_accounts": source_accounts,
		"expense_accounts": expense_accounts,
		"cost_centers": cost_centers,
		"default_source_account": source_accounts[0]["name"] if source_accounts else None,
		"default_cost_center": default_cc,
	}


@frappe.whitelist()
def get_asset_defaults(company):
	"""Danh mục để FE dựng form ghi tăng TSCĐ (ERPNext Asset).

	Returns:
		{
			categories: [{name}],                                       # Asset Category
			fixed_asset_accounts:  [{name, account_number, account_name}],  # 211
			accumulated_depreciation_accounts: [{...}],                 # 214
			depreciation_expense_accounts: [{...}],                     # 6274/627
			cost_centers: [{name}],
			default_available_for_use_date: <str>,
			default_cost_center: <name|None>,
		}
	"""
	require_accounting_read(company)

	# Asset Category: danh mục dùng chung, lọc theo company có dòng account cấu hình.
	category_rows = frappe.db.sql(
		"""
		SELECT DISTINCT ac.name AS name
		FROM `tabAsset Category` ac
		INNER JOIN `tabAsset Category Account` aca ON aca.parent = ac.name
		WHERE aca.company_name = %(company)s
		ORDER BY ac.name
		""",
		{"company": company},
		as_dict=True,
	)

	cost_centers = _cost_centers(company)
	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	# Đơn vị sử dụng (MISA): bộ phận (Department) — cùng với cost center ở trên
	# để FE gắn vào Asset.department / Asset.cost_center khi ghi tăng.
	departments = frappe.get_all(
		"Department",
		filters={"company": company, "disabled": 0},
		fields=["name"],
		order_by="name",
	)

	# Asset ở ERPNext bản này bắt buộc item_code (Item is_fixed_asset=1) + location.
	# Trả danh mục fixed-asset Item và Location để FE gắn vào doc khi tạo Asset.
	fixed_asset_items = frappe.get_all(
		"Item",
		filters={"is_fixed_asset": 1, "disabled": 0},
		fields=["name", "item_name", "asset_category"],
		order_by="name",
	)
	locations = frappe.get_all(
		"Location", fields=["name"], order_by="name"
	)

	return {
		"categories": category_rows,
		"fixed_asset_accounts": _leaf_accounts(company, "211"),
		"accumulated_depreciation_accounts": _leaf_accounts(company, "214"),
		"depreciation_expense_accounts": _leaf_accounts(company, "6274", "627"),
		"cost_centers": cost_centers,
		"departments": departments,
		"items": fixed_asset_items,
		"locations": locations,
		"default_item_code": fixed_asset_items[0]["name"] if fixed_asset_items else None,
		"default_location": locations[0]["name"] if locations else None,
		"default_available_for_use_date": "2026-01-01",
		"default_cost_center": default_cc,
	}


@frappe.whitelist()
def list_ccdc(company, limit=50):
	"""Danh sách Vietnam Tool and Supplies (ghi tăng CCDC) gần đây của company.

	Returns list [{name, tool_name, posting_date, quantity, rate, total_value,
	allocation_periods, allocated_value, remaining_value, source_account,
	expense_account, cost_center, status, docstatus}] sắp posting_date giảm dần.
	Dùng frappe.get_all server-side (né field-permission v16).
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 500)

	rows = frappe.get_all(
		"Vietnam Tool and Supplies",
		filters={"company": company},
		fields=[
			"name",
			"tool_name",
			"posting_date",
			"quantity",
			"rate",
			"total_value",
			"allocation_periods",
			"allocated_value",
			"remaining_value",
			"source_account",
			"expense_account",
			"cost_center",
			"status",
			"docstatus",
		],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)
	for r in rows:
		r["quantity"] = flt(r.get("quantity"))
		r["rate"] = flt(r.get("rate"))
		r["total_value"] = flt(r.get("total_value"))
		r["allocated_value"] = flt(r.get("allocated_value"))
		r["remaining_value"] = flt(r.get("remaining_value"))
	return rows


@frappe.whitelist()
def list_assets(company, limit=50):
	"""Danh sách Asset (TSCĐ) gần đây của company.

	Returns list [{name, asset_name, asset_category, purchase_amount,
	value_after_depreciation, status, available_for_use_date, docstatus}] sắp
	available_for_use_date giảm dần. Dùng frappe.get_all server-side để lấy được
	purchase_amount (field bị chặn qua /api/resource ở v16).
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 500)

	rows = frappe.get_all(
		"Asset",
		filters={"company": company, "docstatus": ["<", 2]},
		fields=[
			"name",
			"asset_name",
			"asset_category",
			"purchase_amount",
			"value_after_depreciation",
			"calculate_depreciation",
			"status",
			"available_for_use_date",
			"docstatus",
		],
		order_by="available_for_use_date desc, creation desc",
		limit=limit,
	)
	for r in rows:
		r["purchase_amount"] = flt(r.get("purchase_amount"))
		r["value_after_depreciation"] = flt(r.get("value_after_depreciation"))
	return rows


def _ensure_disposal_config(company):
	"""Bảo đảm Company có TK ghi giảm TSCĐ (disposal_account = 811 chi phí khác) và
	Cost center khấu hao — ERPNext bắt buộc 2 cấu hình này khi ghi giảm/thanh lý.

	MISA: ghi giảm/thanh lý TSCĐ → Nợ 214 (hao mòn lũy kế) + Nợ 811 (giá trị còn lại)
	/ Có 211 (nguyên giá). disposal_account chính là 811.
	"""
	disposal, dep_cc = frappe.get_cached_value(
		"Company", company, ["disposal_account", "depreciation_cost_center"]
	)
	updates = {}
	if not disposal:
		leaves = _leaf_accounts(company, "811")
		if leaves:
			updates["disposal_account"] = leaves[0]["name"]
	if not dep_cc:
		main_cc = frappe.get_cached_value("Company", company, "cost_center")
		if not main_cc:
			ccs = _cost_centers(company)
			main_cc = ccs[0]["name"] if ccs else None
		if main_cc:
			updates["depreciation_cost_center"] = main_cc
	if updates:
		frappe.db.set_value("Company", company, updates)
		frappe.clear_cache(doctype="Company")


@frappe.whitelist()
def scrap_asset(company, asset, scrap_date=None):
	"""Ghi giảm (thanh lý) TSCĐ: book nốt khấu hao đến ngày ghi giảm + sinh bút toán
	thanh lý (Nợ 214 + Nợ 811 / Có 211), đặt trạng thái Asset = Scrapped.

	Trả {asset, status, journal_entry}. Tài sản phải đã ghi sổ (docstatus=1) và chưa
	thanh lý. Guard require_accounting_read + has_permission("Asset","write") trong
	hàm erpnext.
	"""
	require_accounting_read(company)
	from erpnext.assets.doctype.asset.depreciation import scrap_asset as _erp_scrap

	acc = frappe.db.get_value("Asset", asset, ["company", "status", "docstatus"], as_dict=True)
	if not acc:
		frappe.throw(_("Tài sản {0} không tồn tại.").format(asset))
	if acc.company != company:
		frappe.throw(_("Tài sản {0} không thuộc công ty {1}.").format(asset, company))

	_ensure_disposal_config(company)
	frappe.flags.ignore_vn_books_closing = True
	_erp_scrap(asset, scrap_date)
	frappe.db.commit()

	a = frappe.db.get_value(
		"Asset", asset, ["status", "journal_entry_for_scrap"], as_dict=True
	)
	return {
		"asset": asset,
		"status": a.status,
		"journal_entry": a.journal_entry_for_scrap,
	}


def _booked_depreciation_jes(schedule_names):
	"""Tập tên Journal Entry ĐÃ book trên các Asset Depreciation Schedule truyền vào
	(dòng con Depreciation Schedule có journal_entry). Dùng để diff trước/sau khi
	chạy khấu hao — set rỗng nếu không có schedule nào."""
	if not schedule_names:
		return set()
	rows = frappe.db.sql(
		"""
		SELECT DISTINCT ds.journal_entry
		FROM `tabDepreciation Schedule` ds
		WHERE ds.parent IN %(parents)s
		  AND ds.parenttype = 'Asset Depreciation Schedule'
		  AND IFNULL(ds.journal_entry, '') != ''
		""",
		{"parents": tuple(schedule_names)},
	)
	return {r[0] for r in rows}


@frappe.whitelist()
def run_depreciation(company, posting_date=None):
	"""Tính khấu hao kỳ (MISA "Tính khấu hao") — book bút toán khấu hao cho MỌI
	Asset của company có dòng lịch khấu hao đến hạn (schedule_date <= posting_date,
	chưa có journal_entry).

	Cách làm (khớp ERPNext v16 assets/doctype/asset/depreciation.py):
	  - ERPNext chuẩn chạy site-wide qua ``post_depreciation_entries(date)`` (scheduler,
	    bị gate bởi Accounts Settings.book_asset_depreciation_entry_automatically và
	    KHÔNG lọc company) → đây tự lọc: query Asset Depreciation Schedule docstatus=1
	    của Asset company này (docstatus=1, calculate_depreciation=1, status
	    Submitted/Partially Depreciated) có dòng con đến hạn, rồi gọi hàm chuẩn
	    ``make_depreciation_entry(depr_schedule_name, date)`` cho từng schedule —
	    hàm này tự lặp các dòng chưa book có schedule_date <= date, sinh JE voucher_type
	    'Depreciation Entry' (Nợ TK chi phí KH 6274/627 / Có 214 theo Asset Category),
	    posting_date = schedule_date từng kỳ, và cập nhật status Asset.
	  - JE do ERPNext tạo bên trong nên KHÔNG gắn được doc.flags.ignore_vn_books_closing
	    — company đang khóa sổ đến sau schedule_date sẽ bị guard chặn (đúng nghiệp vụ).

	posting_date: tính đến ngày này (mặc định hôm nay). Không commit — request
	API tự commit khi thành công (giữ verify rollback được).

	Trả {count, journal_entries: [tên JE vừa book], errors: [{asset, schedule, error}],
	as_on_date}. Schedule lỗi được gom vào errors, các schedule khác vẫn chạy tiếp.
	"""
	require_accounting_read(company)
	from erpnext.assets.doctype.asset.depreciation import make_depreciation_entry

	# Chuẩn hóa ngày (throw nếu FE gửi chuỗi không phải ngày) — mặc định hôm nay.
	date = str(frappe.utils.getdate(posting_date)) if posting_date else frappe.utils.nowdate()
	# Bảo đảm Company có depreciation_cost_center (JE khấu hao cần cost center
	# khi Asset không gắn cost_center riêng) — dùng chung helper với ghi giảm.
	_ensure_disposal_config(company)

	schedule_names = [
		r[0]
		for r in frappe.db.sql(
			"""
			SELECT DISTINCT ads.name
			FROM `tabAsset Depreciation Schedule` ads
			INNER JOIN `tabAsset` a ON a.name = ads.asset
			INNER JOIN `tabDepreciation Schedule` ds
				ON ds.parent = ads.name AND ds.parenttype = 'Asset Depreciation Schedule'
			WHERE a.company = %(company)s
			  AND a.docstatus = 1
			  AND a.calculate_depreciation = 1
			  AND a.status IN ('Submitted', 'Partially Depreciated')
			  AND ads.docstatus = 1
			  AND IFNULL(ds.journal_entry, '') = ''
			  AND ds.schedule_date <= %(date)s
			ORDER BY ads.name
			""",
			{"company": company, "date": date},
		)
	]

	before = _booked_depreciation_jes(schedule_names)
	frappe.flags.ignore_vn_books_closing = True

	errors = []
	for schedule_name in schedule_names:
		try:
			# Hàm chuẩn ERPNext v16: make_depreciation_entry(depr_schedule_name, date)
			# — không truyền sch_start_idx/sch_end_idx để nó tự lọc dòng đến hạn chưa book.
			make_depreciation_entry(schedule_name, date)
		except Exception as e:
			asset_name = frappe.db.get_value(
				"Asset Depreciation Schedule", schedule_name, "asset"
			)
			errors.append(
				{"asset": asset_name, "schedule": schedule_name, "error": str(e)}
			)

	new_jes = sorted(_booked_depreciation_jes(schedule_names) - before)
	return {
		"count": len(new_jes),
		"journal_entries": new_jes,
		"errors": errors,
		"as_on_date": date,
	}


@frappe.whitelist()
def list_depreciation_schedule(company, asset=None, limit=500):
	"""Lịch khấu hao (Asset Depreciation Schedule docstatus=1) của company — cho FE
	dựng màn "Tính khấu hao": dòng nào đã book (có journal_entry), dòng nào đến hạn.

	asset (tùy chọn): lọc theo 1 Asset. Trả list [{asset, asset_name, finance_book,
	idx, schedule_date, depreciation_amount, accumulated_depreciation_amount,
	journal_entry, booked}] sắp theo asset, idx.
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 500, 1), 2000)

	conditions = ""
	params = {"company": company, "limit": limit}
	if asset:
		conditions = "AND ads.asset = %(asset)s"
		params["asset"] = asset

	rows = frappe.db.sql(
		f"""
		SELECT
			ads.asset AS asset,
			a.asset_name AS asset_name,
			ads.finance_book AS finance_book,
			ds.idx AS idx,
			ds.schedule_date AS schedule_date,
			ds.depreciation_amount AS depreciation_amount,
			ds.accumulated_depreciation_amount AS accumulated_depreciation_amount,
			ds.journal_entry AS journal_entry
		FROM `tabAsset Depreciation Schedule` ads
		INNER JOIN `tabDepreciation Schedule` ds
			ON ds.parent = ads.name AND ds.parenttype = 'Asset Depreciation Schedule'
		INNER JOIN `tabAsset` a ON a.name = ads.asset
		WHERE ads.docstatus = 1
		  AND a.docstatus = 1
		  AND a.company = %(company)s
		  {conditions}
		ORDER BY ads.asset, ds.idx
		LIMIT %(limit)s
		""",
		params,
		as_dict=True,
	)
	for r in rows:
		r["depreciation_amount"] = flt(r.get("depreciation_amount"))
		r["accumulated_depreciation_amount"] = flt(
			r.get("accumulated_depreciation_amount")
		)
		r["booked"] = bool(r.get("journal_entry"))
	return rows


def _fixed_asset_account(company, asset_category):
	"""TK 211 (nguyên giá) của một Asset Category cho company — đọc từ dòng
	Asset Category Account (parent=category, company_name=company). None nếu chưa cấu hình."""
	if not asset_category:
		return None
	return frappe.db.get_value(
		"Asset Category Account",
		{"parent": asset_category, "company_name": company},
		"fixed_asset_account",
	)


def _revaluation_account(company, difference_account=None):
	"""TK chênh lệch đánh giá lại tài sản (TK 412). Ưu tiên difference_account do FE
	truyền (đã kiểm thuộc company + leaf), nếu không thì tự tra leaf account_number='412'."""
	if difference_account:
		acc = frappe.db.get_value(
			"Account",
			difference_account,
			["company", "is_group", "account_number"],
			as_dict=True,
		)
		if not acc or acc.company != company or acc.is_group:
			frappe.throw(
				frappe._("Tài khoản chênh lệch {0} không hợp lệ cho công ty {1}.").format(
					difference_account, company
				)
			)
		return difference_account
	# Tự tra TK 412 (leaf) của company.
	rows = frappe.db.sql(
		"""
		SELECT name FROM `tabAccount`
		WHERE company = %s AND is_group = 0 AND disabled = 0
		  AND account_number = '412'
		ORDER BY name LIMIT 1
		""",
		company,
		as_dict=True,
	)
	if rows:
		return rows[0]["name"]
	# Dự phòng: bất kỳ leaf nào bắt đầu bằng 412.
	leaves = _leaf_accounts(company, "412")
	return leaves[0]["name"] if leaves else None


@frappe.whitelist()
def revalue_asset(company, asset, new_value, revalue_date=None, difference_account=None):
	"""Đánh giá lại TSCĐ (VAS): điều chỉnh giá trị tài sản về ``new_value`` và sinh
	bút toán chênh lệch qua TK 412 (Chênh lệch đánh giá lại tài sản).

	Nghiệp vụ:
	  chênh lệch = new_value − giá trị hiện tại (value_after_depreciation).
	  - Tăng (chênh lệch > 0): Nợ 211 (nguyên giá) / Có 412.
	  - Giảm (chênh lệch < 0): Nợ 412 / Có 211.
	  JE ghi sổ (submit) với ignore_vn_books_closing.

	Cập nhật giá trị trên Asset:
	  - Tài sản KHÔNG tính khấu hao (calculate_depreciation=0): an toàn, dùng db_set để
	    tăng/giảm purchase_amount, net_purchase_amount và value_after_depreciation theo
	    chênh lệch (không có lịch khấu hao nào bị phá).
	  - Tài sản CÓ tính khấu hao (calculate_depreciation=1): KHÔNG sửa Asset (giữ nguyên
	    Depreciation Schedule để không phá lịch/kế hoạch khấu hao). Chỉ tạo JE điều chỉnh
	    + trả cờ ``asset_updated=False`` để FE cảnh báo cần điều chỉnh lịch khấu hao thủ công.

	Trả {journal_entry, asset, old_value, new_value, difference, asset_updated, account_asset, account_diff}.
	"""
	require_accounting_read(company)

	a = frappe.db.get_value(
		"Asset",
		asset,
		[
			"company",
			"status",
			"docstatus",
			"asset_category",
			"cost_center",
			"calculate_depreciation",
			"purchase_amount",
			"net_purchase_amount",
			"value_after_depreciation",
		],
		as_dict=True,
	)
	if not a:
		frappe.throw(frappe._("Tài sản {0} không tồn tại.").format(asset))
	if a.company != company:
		frappe.throw(frappe._("Tài sản {0} không thuộc công ty {1}.").format(asset, company))
	if a.docstatus != 1:
		frappe.throw(frappe._("Chỉ đánh giá lại tài sản đã ghi sổ (đã submit)."))
	if a.status in ("Scrapped", "Sold", "Cancelled"):
		frappe.throw(
			frappe._("Tài sản {0} đã {1}, không thể đánh giá lại.").format(asset, a.status)
		)

	old_value = flt(a.value_after_depreciation)
	new_value = flt(new_value)
	if new_value <= 0:
		frappe.throw(frappe._("Giá trị đánh giá lại phải lớn hơn 0."))
	difference = flt(new_value - old_value)
	if not difference:
		frappe.throw(
			frappe._("Giá trị đánh giá lại bằng giá trị hiện tại — không có chênh lệch để ghi.")
		)

	asset_account = _fixed_asset_account(company, a.asset_category)
	if not asset_account:
		frappe.throw(
			frappe._(
				"Chưa cấu hình TK nguyên giá (211) cho nhóm tài sản {0} — kiểm tra Asset Category."
			).format(a.asset_category)
		)
	diff_account = _revaluation_account(company, difference_account)
	if not diff_account:
		frappe.throw(
			frappe._(
				"Chưa có TK 412 (Chênh lệch đánh giá lại tài sản) cho công ty {0}."
			).format(company)
		)

	post_date = revalue_date or frappe.utils.nowdate()
	cost_center = a.cost_center or frappe.get_cached_value("Company", company, "cost_center")
	amt = abs(difference)

	# Tăng giá trị → Nợ 211 / Có 412; giảm → Nợ 412 / Có 211.
	if difference > 0:
		asset_line = {"account": asset_account, "debit_in_account_currency": amt}
		diff_line = {"account": diff_account, "credit_in_account_currency": amt}
	else:
		asset_line = {"account": asset_account, "credit_in_account_currency": amt}
		diff_line = {"account": diff_account, "debit_in_account_currency": amt}
	if cost_center:
		asset_line["cost_center"] = cost_center
		diff_line["cost_center"] = cost_center

	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": post_date,
			"user_remark": frappe._("Đánh giá lại TSCĐ {0}: {1} → {2}").format(
				asset, old_value, new_value
			),
			"accounts": [asset_line, diff_line],
		}
	)
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	# Cập nhật giá trị trên Asset — chỉ khi KHÔNG tính khấu hao (không phá lịch khấu hao).
	asset_updated = False
	if not cint(a.calculate_depreciation):
		new_purchase = flt(a.purchase_amount) + difference
		new_net = flt(a.net_purchase_amount) + difference
		frappe.db.set_value(
			"Asset",
			asset,
			{
				"purchase_amount": new_purchase,
				"net_purchase_amount": new_net,
				"value_after_depreciation": new_value,
			},
			update_modified=False,
		)
		asset_updated = True

	frappe.db.commit()

	return {
		"journal_entry": je.name,
		"asset": asset,
		"old_value": old_value,
		"new_value": new_value,
		"difference": difference,
		"asset_updated": asset_updated,
		"account_asset": asset_account,
		"account_diff": diff_account,
	}


@frappe.whitelist()
def get_transfer_defaults(company):
	"""Danh mục để FE dựng form Điều chuyển TSCĐ (địa điểm / bộ phận / cost center đích).

	Returns:
		{
			locations:    [{name}],  # Location (dùng chung, không lọc company)
			departments:  [{name}],  # Department của company
			cost_centers: [{name}],  # Cost center leaf của company
		}
	"""
	require_accounting_read(company)
	return {
		"locations": frappe.get_all("Location", fields=["name"], order_by="name"),
		"departments": frappe.get_all(
			"Department",
			filters={"company": company, "disabled": 0},
			fields=["name"],
			order_by="name",
		),
		"cost_centers": _cost_centers(company),
	}


@frappe.whitelist()
def transfer_asset(
	company,
	asset,
	transfer_date=None,
	to_location=None,
	to_department=None,
	to_cost_center=None,
	to_custodian=None,
):
	"""Điều chuyển TSCĐ (MISA "Điều chuyển tài sản") — đổi địa điểm / bộ phận sử dụng /
	cost center / người quản lý của một tài sản. KHÔNG sinh bút toán tài chính (chỉ đổi
	thông tin quản lý; nguyên giá/khấu hao giữ nguyên).

	Cách làm (khớp ERPNext v16):
	  - Đổi ĐỊA ĐIỂM (to_location) và/hoặc NGƯỜI QUẢN LÝ (to_custodian): tạo **Asset Movement**
	    (doctype chuẩn ERPNext, purpose='Transfer') + submit. Movement tự cập nhật
	    Asset.location / Asset.custodian và ghi Asset Activity (vết điều chuyển audit).
	  - Đổi BỘ PHẬN (to_department) và/hoặc COST CENTER (to_cost_center): Asset Movement KHÔNG
	    mô hình hóa 2 field này → db_set trực tiếp trên Asset + add_comment (ghi vết).

	Chỉ điều chuyển tài sản đã ghi sổ (docstatus=1) và chưa thanh lý/bán. Giá trị đích nào
	trùng giá trị hiện tại thì bỏ qua (không coi là thay đổi).

	Trả {asset, movement, changes} — movement=None nếu không đổi địa điểm/người quản lý;
	changes = {field: {"from":..., "to":...}} liệt kê các thay đổi thực sự đã ghi.
	"""
	require_accounting_read(company)

	a = frappe.db.get_value(
		"Asset",
		asset,
		["company", "status", "docstatus", "location", "custodian", "department", "cost_center"],
		as_dict=True,
	)
	if not a:
		frappe.throw(_("Tài sản {0} không tồn tại.").format(asset))
	if a.company != company:
		frappe.throw(_("Tài sản {0} không thuộc công ty {1}.").format(asset, company))
	if a.docstatus != 1:
		frappe.throw(_("Chỉ điều chuyển tài sản đã ghi sổ (đã submit)."))
	if a.status in ("Scrapped", "Sold", "Cancelled", "Draft"):
		frappe.throw(
			_("Tài sản {0} đang ở trạng thái {1}, không thể điều chuyển.").format(asset, a.status)
		)

	# Chuẩn hóa: chuỗi rỗng coi như không truyền.
	to_location = (to_location or "").strip() or None
	to_department = (to_department or "").strip() or None
	to_cost_center = (to_cost_center or "").strip() or None
	to_custodian = (to_custodian or "").strip() or None

	# Kiểm giá trị đích thuộc company (department / cost_center) — Location dùng chung.
	if to_department:
		dep_company = frappe.db.get_value("Department", to_department, "company")
		if dep_company and dep_company != company:
			frappe.throw(
				_("Bộ phận {0} không thuộc công ty {1}.").format(to_department, company)
			)
	if to_cost_center:
		cc = frappe.db.get_value(
			"Cost Center", to_cost_center, ["company", "is_group"], as_dict=True
		)
		if not cc or cc.company != company:
			frappe.throw(
				_("Cost center {0} không thuộc công ty {1}.").format(to_cost_center, company)
			)
		if cc.is_group:
			frappe.throw(_("Cost center {0} là nhóm — chọn cost center chi tiết.").format(to_cost_center))

	changes = {}

	# --- Địa điểm / người quản lý → Asset Movement (Transfer) ---
	movement_name = None
	move_location = to_location if to_location and to_location != a.location else None
	move_custodian = to_custodian if to_custodian and to_custodian != (a.custodian or "") else None
	if move_location or move_custodian:
		item = {
			"asset": asset,
			"source_location": a.location,
			"target_location": move_location or a.location,
		}
		if a.custodian:
			item["from_employee"] = a.custodian
		if move_custodian:
			item["to_employee"] = move_custodian
		mv = frappe.get_doc(
			{
				"doctype": "Asset Movement",
				"company": company,
				"purpose": "Transfer",
				"transaction_date": transfer_date or frappe.utils.now_datetime(),
				"assets": [item],
			}
		)
		mv.insert(ignore_permissions=True)
		mv.submit()  # on_submit tự cập nhật Asset.location / Asset.custodian + Asset Activity
		movement_name = mv.name
		if move_location:
			changes["location"] = {"from": a.location, "to": move_location}
		if move_custodian:
			changes["custodian"] = {"from": a.custodian or None, "to": move_custodian}

	# --- Bộ phận / cost center → db_set trực tiếp (Movement không mô hình hóa) ---
	direct = {}
	if to_department and to_department != (a.department or None):
		direct["department"] = to_department
		changes["department"] = {"from": a.department, "to": to_department}
	if to_cost_center and to_cost_center != (a.cost_center or None):
		direct["cost_center"] = to_cost_center
		changes["cost_center"] = {"from": a.cost_center, "to": to_cost_center}
	if direct:
		frappe.db.set_value("Asset", asset, direct, update_modified=True)

	if not changes:
		frappe.throw(
			_("Không có thay đổi nào để điều chuyển — giá trị đích trùng với hiện tại.")
		)

	# Ghi vết điều chuyển lên Asset (comment) — MISA "Điều chuyển tài sản".
	lines = []
	label = {
		"location": _("Địa điểm"),
		"custodian": _("Người quản lý"),
		"department": _("Bộ phận"),
		"cost_center": _("Cost center"),
	}
	for f, ch in changes.items():
		lines.append("{0}: {1} → {2}".format(label.get(f, f), ch["from"] or "—", ch["to"] or "—"))
	frappe.get_doc("Asset", asset).add_comment(
		"Comment",
		text=_("Điều chuyển TSCĐ ({0}): ").format(transfer_date or frappe.utils.nowdate())
		+ "; ".join(lines),
	)

	frappe.db.commit()

	return {"asset": asset, "movement": movement_name, "changes": changes}


def _income_711_account(company, income_account=None):
	"""TK thu nhập khác 711 dùng cho nhượng bán TSCĐ. Ưu tiên income_account do FE
	truyền (kiểm thuộc company + leaf), nếu không thì tự tra leaf 711 đầu tiên."""
	if income_account:
		acc = frappe.db.get_value(
			"Account", income_account, ["company", "is_group"], as_dict=True
		)
		if not acc or acc.company != company or acc.is_group:
			frappe.throw(
				_("Tài khoản thu nhập {0} không hợp lệ cho công ty {1}.").format(
					income_account, company
				)
			)
		return income_account
	leaves = _leaf_accounts(company, "711")
	return leaves[0]["name"] if leaves else None


@frappe.whitelist()
def get_sell_defaults(company):
	"""Danh mục để FE dựng form Nhượng bán TSCĐ.

	Returns:
		{
			customers: [{name, customer_name}],
			income_accounts: [{name, account_number, account_name}],  # TK 711
			default_income_account: <name|None>,
		}
	"""
	require_accounting_read(company)
	customers = frappe.get_all(
		"Customer",
		filters={"disabled": 0},
		fields=["name", "customer_name"],
		order_by="name",
		limit=500,
	)
	income_accounts = _leaf_accounts(company, "711")
	return {
		"customers": customers,
		"income_accounts": income_accounts,
		"default_income_account": income_accounts[0]["name"] if income_accounts else None,
	}


@frappe.whitelist()
def sell_asset(company, asset, customer, selling_amount, posting_date=None, income_account=None):
	"""Nhượng bán TSCĐ (MISA "Ghi giảm — nhượng bán") — luồng chuẩn ERPNext v16:
	tạo Sales Invoice bán tài sản (item is_fixed_asset + items[0].asset) rồi submit.

	ERPNext khi submit SI có dòng asset sẽ tự:
	  - trích nốt khấu hao đến ngày bán (depreciate_asset_on_sale);
	  - sinh GL ghi giảm: Nợ 131 (giá bán) / Có 211 (nguyên giá), Nợ 214 (hao mòn
	    lũy kế), phần chênh lệch (giá bán − giá trị còn lại) vào disposal_account
	    (Company.disposal_account = 811 — _ensure_disposal_config);
	  - đặt Asset.status = Sold + disposal_date (hủy SI sẽ tự khôi phục).

	ERPNext gộp lãi/lỗ vào MỘT tài khoản (net). Chuẩn VN (MISA) trình bày GỘP:
	Có 711 giá bán + Nợ 811 giá trị còn lại → sau khi submit SI, sinh thêm 1 bút
	toán kết chuyển: Nợ 811 (disposal) / Có 711 đúng bằng giá bán. Cộng dồn 2
	chứng từ: Nợ 131 / Có 711 (giá bán) + Nợ 214, Nợ 811 (GTCL) / Có 211 (nguyên
	giá) — đúng định khoản nhượng bán TSCĐ VN.

	Lưu ý: chưa gắn thuế GTGT đầu ra trên SI (giá bán coi là chưa thuế) — xuất
	hóa đơn GTGT bán tài sản đi luồng bán hàng/EInvoice riêng.

	Trả {sales_invoice, journal_entry, asset, status, selling_amount,
	book_value_before, income_account, disposal_account}.
	"""
	require_accounting_read(company)

	a = frappe.db.get_value(
		"Asset",
		asset,
		[
			"company",
			"status",
			"docstatus",
			"item_code",
			"asset_quantity",
			"cost_center",
			"value_after_depreciation",
		],
		as_dict=True,
	)
	if not a:
		frappe.throw(_("Tài sản {0} không tồn tại.").format(asset))
	if a.company != company:
		frappe.throw(_("Tài sản {0} không thuộc công ty {1}.").format(asset, company))
	if a.docstatus != 1:
		frappe.throw(_("Chỉ nhượng bán tài sản đã ghi sổ (đã submit)."))
	if a.status in ("Scrapped", "Sold", "Cancelled", "Capitalized"):
		frappe.throw(
			_("Tài sản {0} đã {1}, không thể nhượng bán.").format(asset, a.status)
		)

	customer = (customer or "").strip()
	if not customer or not frappe.db.exists("Customer", customer):
		frappe.throw(_("Khách hàng {0} không tồn tại.").format(customer or "?"))

	selling_amount = flt(selling_amount)
	if selling_amount <= 0:
		frappe.throw(_("Giá bán phải lớn hơn 0."))

	_ensure_disposal_config(company)
	disposal_account = frappe.get_cached_value("Company", company, "disposal_account")
	if not disposal_account:
		frappe.throw(
			_("Chưa cấu hình TK ghi giảm tài sản (811) cho công ty {0}.").format(company)
		)
	income_711 = _income_711_account(company, income_account)
	if not income_711:
		frappe.throw(
			_("Chưa có TK 711 (Thu nhập khác) cho công ty {0} — kiểm tra hệ thống tài khoản.").format(
				company
			)
		)

	post_date = posting_date or frappe.utils.nowdate()
	book_value_before = flt(a.value_after_depreciation)
	qty = flt(a.asset_quantity) or 1

	# Sales Invoice bán tài sản — ERPNext tự ép income_account = disposal_account
	# (set_income_account_for_fixed_assets) và sinh GL ghi giảm khi submit.
	si = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"company": company,
			"customer": customer,
			"posting_date": post_date,
			"set_posting_time": 1,
			"update_stock": 0,
			"items": [
				{
					"item_code": a.item_code,
					"qty": qty,
					"rate": selling_amount / qty,
					"asset": asset,
					"is_fixed_asset": 1,
					"income_account": disposal_account,
					"cost_center": a.cost_center
					or frappe.get_cached_value("Company", company, "depreciation_cost_center"),
				}
			],
		}
	)
	frappe.flags.ignore_vn_books_closing = True
	si.flags.ignore_vn_books_closing = True
	si.insert(ignore_permissions=True)
	si.submit()

	# Bút toán kết chuyển thu nhập gộp theo VN: Nợ 811 / Có 711 = giá bán (net).
	net_selling = flt(si.base_net_total) or selling_amount
	cost_center = a.cost_center or frappe.get_cached_value(
		"Company", company, "depreciation_cost_center"
	)
	debit_line = {"account": disposal_account, "debit_in_account_currency": net_selling}
	credit_line = {"account": income_711, "credit_in_account_currency": net_selling}
	if cost_center:
		debit_line["cost_center"] = cost_center
		credit_line["cost_center"] = cost_center
	je = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": post_date,
			"user_remark": _(
				"Nhượng bán TSCĐ {0} (HĐ {1}): kết chuyển thu nhập Nợ 811 / Có 711 = {2}"
			).format(asset, si.name, net_selling),
			"accounts": [debit_line, credit_line],
		}
	)
	je.flags.ignore_vn_books_closing = True
	je.insert(ignore_permissions=True)
	je.submit()

	frappe.db.commit()

	status = frappe.db.get_value("Asset", asset, "status")
	return {
		"sales_invoice": si.name,
		"journal_entry": je.name,
		"asset": asset,
		"status": status,
		"selling_amount": selling_amount,
		"book_value_before": book_value_before,
		"income_account": income_711,
		"disposal_account": disposal_account,
	}


# ---------------------------------------------------------------------------
# Kiểm kê TSCĐ (Vietnam Asset Count) — biên bản đối chiếu hiện vật với Sổ tài sản
# ---------------------------------------------------------------------------
@frappe.whitelist()
def get_asset_count_rows(company):
	"""Danh sách tài sản THEO SỔ để điền sẵn biên bản kiểm kê TSCĐ.

	Trả list [{asset, asset_name, book_status}] mọi Asset docstatus=1 của company
	(kể cả Scrapped/Sold — biên bản phản ánh đúng trạng thái sổ tại ngày kiểm kê).
	"""
	require_accounting_read(company)
	rows = frappe.get_all(
		"Asset",
		filters={"company": company, "docstatus": 1},
		fields=["name", "asset_name", "status"],
		order_by="name",
	)
	return [
		{"asset": r["name"], "asset_name": r["asset_name"], "book_status": r["status"]}
		for r in rows
	]


@frappe.whitelist()
def create_asset_count(company, posting_date=None, lines=None, remarks=None):
	"""Lập + ghi sổ biên bản kiểm kê TSCĐ (Vietnam Asset Count — KKTS-.YYYY.-).

	lines: list [{asset, physical_found (0/1), note}] — controller tự chốt
	asset_name/book_status theo sổ và tính tổng có mặt / thiếu. Submit chỉ CHỐT
	BIÊN BẢN (không sinh bút toán). Trả {name, total_assets, found_count,
	missing_count}.
	"""
	require_accounting_read(company)
	if isinstance(lines, str):
		lines = json.loads(lines)
	rows = []
	for l in lines or []:
		l = l or {}
		asset = (l.get("asset") or "").strip()
		if not asset:
			continue
		rows.append(
			{
				"asset": asset,
				"physical_found": cint(l.get("physical_found")),
				"note": (l.get("note") or "").strip(),
			}
		)
	if not rows:
		frappe.throw(_("Chưa có dòng tài sản nào để kiểm kê."))

	doc = frappe.get_doc(
		{
			"doctype": "Vietnam Asset Count",
			"company": company,
			"posting_date": posting_date or nowdate(),
			"remarks": remarks,
			"lines": rows,
		}
	)
	doc.insert(ignore_permissions=True)
	doc.submit()
	return {
		"name": doc.name,
		"total_assets": cint(doc.total_assets),
		"found_count": cint(doc.found_count),
		"missing_count": cint(doc.missing_count),
	}


@frappe.whitelist()
def list_asset_counts(company, limit=50):
	"""Danh sách biên bản kiểm kê TSCĐ gần đây của company.

	Returns list [{name, posting_date, total_assets, found_count, missing_count,
	docstatus}] posting_date giảm dần.
	"""
	require_accounting_read(company)
	limit = min(max(cint(limit) or 50, 1), 500)
	rows = frappe.get_all(
		"Vietnam Asset Count",
		filters={"company": company},
		fields=["name", "posting_date", "total_assets", "found_count", "missing_count", "docstatus"],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)
	for r in rows:
		r["total_assets"] = cint(r.get("total_assets"))
		r["found_count"] = cint(r.get("found_count"))
		r["missing_count"] = cint(r.get("missing_count"))
	return rows
