# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API phân hệ GIÁ THÀNH (Vietnam Costing Period) — kỳ tính giá thành theo
"Đối tượng tập hợp chi phí" (Vietnam Cost Object, Accounting Dimension trên GL).

Nghiệp vụ v1 (tối giản, nhân bản MISA "Kỳ tính giá thành công trình"):
- Chi phí sản xuất/công trình treo TK 154* và GẮN dimension "Đối tượng tập hợp
  chi phí" ngay khi lập chứng từ chi phí (JE, mua hàng...).
- Kỳ tính giá thành tập hợp Nợ − Có TK 154* trong kỳ theo từng đối tượng, cộng
  lũy kế dở dang đầu kỳ (trước from_date), rồi NGHIỆM THU: Nợ 632 / Có 154
  (số nghiệm thu từng đối tượng, gắn dimension trên cả 2 dòng JE).

Ba endpoint cho FE (màn /module/gia-thanh):
- get_costing_defaults(company): danh mục Vietnam Cost Object + leaf 154/632 +
  cost center để dựng form kỳ tính giá thành.
- list_costing_periods(company, limit): danh sách Vietnam Costing Period cho tab.
- preview_costs(company, from_date, to_date): bảng tập hợp chi phí theo đối tượng
  (chưa tạo chứng từ) — nút "Tập hợp chi phí" trên modal.

Mọi endpoint guard require_accounting_read; đọc GL Entry bằng frappe.get_all
server-side rồi TỰ CỘNG python-side (v16 chặn aggregate trong fields — cùng lý do
gmLoaders.js sumBy phía client). Helper leaf account tái dùng từ api/asset_ccdc.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from vn_accounting.api.asset_ccdc import _cost_centers, _leaf_accounts
from vn_accounting.api.guards import require_accounting_read
from vn_accounting.setup.dimensions import DIMENSIONS

#: fieldname ASCII của dimension "Đối tượng tập hợp chi phí" trên GL Entry /
#: Journal Entry Account — lấy TỪ setup/dimensions.py để không bao giờ lệch nhau.
COST_OBJECT_FIELD = next(
	fieldname for doctype, _label, fieldname in DIMENSIONS if doctype == "Vietnam Cost Object"
)


def has_cost_object_dimension():
	"""Custom field dimension đối tượng THCP đã tồn tại trên GL Entry + dòng JE chưa.

	Site chưa chạy setup/dimensions.create_accounting_dimensions → field chưa có,
	mọi tính năng giá thành phải chặn kèm hướng dẫn (không lỗi SQL khó hiểu).
	"""
	return frappe.get_meta("GL Entry").has_field(COST_OBJECT_FIELD) and frappe.get_meta(
		"Journal Entry Account"
	).has_field(COST_OBJECT_FIELD)


def get_default_wip_account(company):
	"""TK 154 (chi phí SXKD dở dang) leaf đầu tiên của company — None nếu chưa có."""
	rows = _leaf_accounts(company, "154")
	return rows[0]["name"] if rows else None


def get_default_cogs_account(company):
	"""TK 632 (giá vốn hàng bán) leaf đầu tiên của company — None nếu chưa có."""
	rows = _leaf_accounts(company, "632")
	return rows[0]["name"] if rows else None


def collect_costs_by_object(company, from_date, to_date):
	"""Tập hợp GL Entry TK 154* của company theo dimension đối tượng THCP.

	Trả (objects, unassigned):
	- objects: {cost_object: {"opening": Nợ−Có trước from_date,
	  "period": Nợ−Có trong [from_date, to_date]}}
	- unassigned: {"opening", "period"} — phát sinh 154 KHÔNG gắn đối tượng
	  (để FE cảnh báo người dùng gắn dimension khi lập chứng từ chi phí).

	Đọc 1 lần mọi GL Entry đến hết to_date bằng frappe.get_all (server-side, né
	field-permission v16) rồi chia đầu kỳ / trong kỳ + cộng dồn python-side.
	"""
	wip_accounts = [row["name"] for row in _leaf_accounts(company, "154")]
	objects = {}
	unassigned = {"opening": 0.0, "period": 0.0}
	if not wip_accounts:
		return objects, unassigned

	from_date = getdate(from_date)
	entries = frappe.get_all(
		"GL Entry",
		filters={
			"company": company,
			"is_cancelled": 0,
			"account": ("in", wip_accounts),
			"posting_date": ("<=", getdate(to_date)),
		},
		fields=[COST_OBJECT_FIELD, "posting_date", "debit", "credit"],
		limit_page_length=0,
	)
	for e in entries:
		amount = flt(e.get("debit")) - flt(e.get("credit"))
		bucket = "opening" if getdate(e.get("posting_date")) < from_date else "period"
		cost_object = (e.get(COST_OBJECT_FIELD) or "").strip()
		if not cost_object:
			unassigned[bucket] += amount
			continue
		agg = objects.setdefault(cost_object, {"opening": 0.0, "period": 0.0})
		agg[bucket] += amount

	return objects, unassigned


def _cost_object_names(codes):
	"""{code: object_name} của các Vietnam Cost Object truyền vào."""
	if not codes:
		return {}
	rows = frappe.get_all(
		"Vietnam Cost Object",
		filters={"name": ("in", list(codes))},
		fields=["name", "object_name"],
	)
	return {r["name"]: r["object_name"] or r["name"] for r in rows}


@frappe.whitelist()
def get_costing_defaults(company):
	"""Danh mục để FE dựng modal Kỳ tính giá thành.

	Returns:
		{
			cost_objects:  [{name, object_name, object_type}],           # đối tượng THCP
			wip_accounts:  [{name, account_number, account_name}],       # 154 leaf
			cogs_accounts: [{name, account_number, account_name}],       # 632 leaf
			cost_centers:  [{name}],
			default_wip_account:  <name|None>,
			default_cogs_account: <name|None>,
			default_cost_center:  <name|None>,
			has_dimension: <bool>,   # dimension đối tượng THCP đã cài trên GL chưa
		}
	"""
	require_accounting_read(company)

	# Đối tượng THCP dùng chung (company trống) + của riêng company
	cost_objects = [
		{"name": r["name"], "object_name": r["object_name"], "object_type": r["object_type"]}
		for r in frappe.get_all(
			"Vietnam Cost Object",
			filters={"disabled": 0},
			fields=["name", "object_name", "object_type", "company"],
			order_by="name",
		)
		if not r.get("company") or r.get("company") == company
	]

	wip_accounts = _leaf_accounts(company, "154")
	cogs_accounts = _leaf_accounts(company, "632")
	cost_centers = _cost_centers(company)

	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	return {
		"cost_objects": cost_objects,
		"wip_accounts": wip_accounts,
		"cogs_accounts": cogs_accounts,
		"cost_centers": cost_centers,
		"default_wip_account": wip_accounts[0]["name"] if wip_accounts else None,
		"default_cogs_account": cogs_accounts[0]["name"] if cogs_accounts else None,
		"default_cost_center": default_cc,
		"has_dimension": has_cost_object_dimension(),
	}


@frappe.whitelist()
def list_costing_periods(company=None, limit=50):
	"""Danh sách Vietnam Costing Period gần đây cho tab "Kỳ tính giá thành".

	company bỏ trống → không lọc (user permission trên Company vẫn chặn từ guard
	khi truyền company; loader màn module gọi không company — cùng khuôn
	misc.get_asset_summary). Trả {docs: [{name, from_date, to_date, posting_date,
	line_count, total_period_cost, total_acceptance, status, journal_entry,
	docstatus}]} sắp posting_date giảm dần.
	"""
	require_accounting_read(company) if company else require_accounting_read()
	limit = min(max(cint(limit) or 50, 1), 500)
	base = {"company": company} if company else {}

	docs = frappe.get_all(
		"Vietnam Costing Period",
		filters={**base, "docstatus": ("<", 2)},
		fields=[
			"name",
			"company",
			"from_date",
			"to_date",
			"posting_date",
			"total_period_cost",
			"total_acceptance",
			"status",
			"journal_entry",
			"docstatus",
		],
		order_by="posting_date desc, creation desc",
		limit=limit,
	)

	# Số đối tượng mỗi kỳ = đếm dòng child — 1 query, cộng python-side
	line_counts = {}
	names = [d["name"] for d in docs]
	if names:
		for row in frappe.get_all(
			"Vietnam Costing Period Line",
			filters={"parenttype": "Vietnam Costing Period", "parent": ("in", names)},
			fields=["parent"],
			limit_page_length=0,
		):
			line_counts[row["parent"]] = line_counts.get(row["parent"], 0) + 1

	for d in docs:
		d["line_count"] = line_counts.get(d["name"], 0)
		d["total_period_cost"] = flt(d.get("total_period_cost"))
		d["total_acceptance"] = flt(d.get("total_acceptance"))
	return {"docs": docs}


@frappe.whitelist()
def preview_costs(company, from_date, to_date):
	"""Bảng tập hợp chi phí 154 theo đối tượng THCP trong kỳ — nút "Tập hợp chi phí".

	Returns:
		{
			has_dimension: <bool>,       # False → FE hiện hướng dẫn cài dimension
			has_wip_account: <bool>,     # False → company chưa có TK 154 leaf
			rows: [{cost_object, cost_object_name, opening_wip, period_cost,
				suggested_acceptance}],  # đề xuất nghiệm thu = dở dang + tập hợp (>=0)
			unassigned_opening / unassigned_period: <float>,  # 154 chưa gắn đối tượng
		}
	"""
	require_accounting_read(company)
	if not (from_date and to_date):
		frappe.throw(_("Vui lòng nhập đầy đủ Từ ngày và Đến ngày."))
	if getdate(from_date) > getdate(to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày."))

	if not has_cost_object_dimension():
		return {
			"has_dimension": False,
			"has_wip_account": bool(get_default_wip_account(company)),
			"rows": [],
			"unassigned_opening": 0.0,
			"unassigned_period": 0.0,
		}

	objects, unassigned = collect_costs_by_object(company, from_date, to_date)
	names = _cost_object_names(objects.keys())

	rows = []
	for cost_object in sorted(objects.keys()):
		agg = objects[cost_object]
		opening = flt(agg["opening"])
		period = flt(agg["period"])
		if abs(opening) < 0.005 and abs(period) < 0.005:
			continue  # đối tượng không còn số dư/phát sinh — bỏ qua
		rows.append(
			{
				"cost_object": cost_object,
				"cost_object_name": names.get(cost_object) or cost_object,
				"opening_wip": opening,
				"period_cost": period,
				# Đề xuất nghiệm thu toàn bộ dở dang + tập hợp (không âm)
				"suggested_acceptance": max(flt(opening + period), 0.0),
			}
		)

	return {
		"has_dimension": True,
		"has_wip_account": bool(get_default_wip_account(company)),
		"rows": rows,
		"unassigned_opening": flt(unassigned["opening"]),
		"unassigned_period": flt(unassigned["period"]),
	}
