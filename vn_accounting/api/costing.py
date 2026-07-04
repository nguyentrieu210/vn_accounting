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

Nghiệp vụ v2 (bổ sung, nhân bản MISA "Phân bổ chi phí" + "Nhập kho thành phẩm"):
- PHÂN BỔ CHI PHÍ CHUNG: chi phí SX chung TK 627* phát sinh KHÔNG gắn đối tượng
  THCP (chi phí chung chưa phân bổ) → phân bổ về từng đối tượng theo tiêu thức
  (mặc định = tỷ lệ CP trực tiếp 154 đã tập hợp; cho phép override % từng đối
  tượng). Ghi sổ: mỗi đối tượng 1 cặp Nợ 154 (gắn dimension) / Có 627 (nguồn).
- NHẬP KHO THÀNH PHẨM: ngoài nghiệm thu vào 632 (dịch vụ/công trình), dòng có
  chế độ "Nhập kho thành phẩm 155" → tạo Stock Entry (Material Receipt) nhập Item
  thành phẩm vào kho với basic_rate = giá thành đơn vị (= giá trị / số lượng),
  TK đối ứng Có = 154 (expense_account của dòng) → GL Nợ 155 / Có 154. (Controller
  Vietnam Costing Period sinh cả JE phân bổ + JE/Stock kết chuyển ở on_submit.)

Endpoint cho FE (màn /module/gia-thanh):
- get_costing_defaults(company): danh mục Vietnam Cost Object + leaf 154/632/155 +
  Item thành phẩm + Warehouse + cost center để dựng form kỳ tính giá thành.
- list_costing_periods(company, limit): danh sách Vietnam Costing Period cho tab.
- preview_costs(company, from_date, to_date): bảng tập hợp chi phí theo đối tượng
  + CP chung 627* phân bổ theo tiêu thức — nút "Tập hợp chi phí" trên modal.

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

#: Tiêu thức phân bổ CP chung 627 (khớp Select overhead_basis trên Vietnam Costing Period).
BASIS_DIRECT = "Tỷ lệ chi phí trực tiếp"
BASIS_621 = "Nguyên vật liệu trực tiếp (621)"
BASIS_622 = "Nhân công trực tiếp (622)"
BASIS_MANUAL = "Nhập tay (%)"
#: Tiêu thức "Định mức (hệ số)": tiêu thức = hệ số phân bổ (he_so_phan_bo) người dùng
#: nhập trên từng đối tượng — phân bổ CP chung theo tỷ trọng hệ số (chỉ phần dương).
BASIS_HESO = "Định mức (hệ số)"

#: Ánh xạ tiêu thức "621"/"622" → tiền tố TK tập hợp làm tiêu thức phân bổ.
_BASIS_PREFIX = {BASIS_621: "621", BASIS_622: "622"}

#: Phương pháp tính giá thành (khớp Select costing_method trên Vietnam Costing Period —
#: nhân bản MISA AMIS; "Phân bước liên tục" để v2).
METHOD_SIMPLE = "Giản đơn"
METHOD_COEFF = "Hệ số, tỷ lệ"
METHOD_ORDER = "Đơn hàng"
METHOD_PROJECT = "Công trình"
METHOD_CONTRACT = "Hợp đồng"

#: Phương pháp → loại đối tượng THCP (Vietnam Cost Object.object_type) được tập hợp.
#: "Giản đơn" / "Hệ số, tỷ lệ" không lọc (mọi loại đối tượng); "Đơn hàng" / "Công
#: trình" / "Hợp đồng" chỉ tập hợp đối tượng đúng loại — engine hạch toán GIỮ
#: NGUYÊN, khác nhau ở filter (object_type "Hợp đồng" đã có sẵn trong Select của
#: Vietnam Cost Object).
_METHOD_OBJECT_TYPES = {
	METHOD_ORDER: ("Đơn hàng",),
	METHOD_PROJECT: ("Công trình",),
	METHOD_CONTRACT: ("Hợp đồng",),
}


def method_object_types(method):
	"""Tuple object_type được phép theo phương pháp tính giá thành — None = không lọc."""
	return _METHOD_OBJECT_TYPES.get((method or "").strip())


def filter_objects_by_type(objects, object_types):
	"""Lọc dict {cost_object: agg} theo Vietnam Cost Object.object_type.

	Dùng cho phương pháp "Đơn hàng"/"Công trình": chỉ giữ đối tượng đúng loại,
	đối tượng loại khác bỏ khỏi kỳ (thuộc kỳ tính giá thành theo phương pháp khác).
	object_types rỗng/None → trả copy nguyên vẹn (Giản đơn / Hệ số, tỷ lệ).
	"""
	if not objects or not object_types:
		return dict(objects or {})
	rows = frappe.get_all(
		"Vietnam Cost Object",
		filters={"name": ("in", list(objects.keys()))},
		fields=["name", "object_type"],
	)
	keep = {r["name"] for r in rows if (r["object_type"] or "").strip() in object_types}
	return {c: objects[c] for c in objects if c in keep}


def compute_coefficient_allocation(total_available, product_lines):
	"""Phân bổ giá thành theo HỆ SỐ QUY ĐỔI (phương pháp "Hệ số, tỷ lệ" — MISA AMIS).

	Tổng chi phí kỳ của NHÓM sản phẩm (total_available = Σ dở dang + tập hợp + CP chung
	của mọi dòng trong kỳ) phân cho TỪNG THÀNH PHẨM theo sản lượng quy đổi:
	phần dòng i = total × (qty_i × hệ số_i) / Σ(qty × hệ số); giá thành đơn vị = phần / qty.

	Args:
		total_available: tổng chi phí khả dụng toàn kỳ (chỉ phân phần dương).
		product_lines: [{"key": <định danh dòng>, "qty": <số lượng>, "he_so": <hệ số quy đổi>}]
			— chỉ dòng qty > 0 VÀ he_so > 0 mới nhận phân bổ (dòng thành phẩm).

	Trả {key: {"amount", "unit_cost", "weight"}}. Tổng amount khớp total_available
	(chênh lệch làm tròn dồn vào dòng cuối — cùng khuôn compute_overhead_allocation).
	"""
	result = {}
	total = max(flt(total_available), 0.0)
	lines = [
		l for l in (product_lines or []) if flt(l.get("qty")) > 0 and flt(l.get("he_so")) > 0
	]
	if not lines or total < 0.005:
		return result
	weights = {}
	for l in lines:
		weights[l["key"]] = flt(l.get("qty")) * flt(l.get("he_so"))
	weight_sum = sum(weights.values())
	if weight_sum <= 0:
		return result
	allocated = 0.0
	last_key = None
	for l in lines:
		key = l["key"]
		amount = flt(total * weights[key] / weight_sum, 2)
		result[key] = {
			"amount": amount,
			"unit_cost": flt(amount / flt(l.get("qty"))),
			"weight": flt(weights[key]),
		}
		allocated += amount
		last_key = key
		last_qty = flt(l.get("qty"))
	# Dồn chênh lệch làm tròn vào dòng cuối để tổng khớp tuyệt đối (JE cân đối)
	if last_key is not None:
		result[last_key]["amount"] = flt(result[last_key]["amount"] + (total - allocated), 2)
		result[last_key]["unit_cost"] = flt(result[last_key]["amount"] / last_qty)
	return result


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


def get_default_fg_account(company):
	"""TK 155 (thành phẩm) leaf đầu tiên của company — None nếu chưa có.

	Chỉ dùng để gợi ý / thông tin; khi nhập kho thành phẩm bằng Stock Entry,
	TK kho thực tế lấy theo cấu hình Item Default / Warehouse của ERPNext.
	"""
	rows = _leaf_accounts(company, "155")
	return rows[0]["name"] if rows else None


def collect_overhead(company, from_date, to_date):
	"""Chi phí sản xuất chung TK 627* CHƯA phân bổ trong kỳ (không gắn đối tượng THCP).

	Chi phí SX chung phát sinh không gắn trực tiếp 1 đối tượng → treo TK 627* KHÔNG
	mang dimension đối tượng THCP. Hàm gom Nợ − Có các TK 627* leaf trong
	[from_date, to_date] mà GL Entry KHÔNG có vietnam_cost_object → tổng CP chung
	cần phân bổ về các đối tượng.

	Trả (total, by_account): total = tổng Nợ − Có 627* chưa phân bổ (thường > 0);
	by_account = {account: Nợ − Có} để sinh JE ghi Có đúng từng TK 627 nguồn.

	Đọc server-side bằng frappe.get_all (né field-permission v16) rồi cộng
	python-side — cùng phong cách collect_costs_by_object.
	"""
	oh_accounts = [row["name"] for row in _leaf_accounts(company, "627")]
	by_account = {}
	if not oh_accounts:
		return 0.0, by_account

	# Khoảng ngày dùng "between" (một key posting_date, list 2 mốc) để không bị
	# trùng key làm mất điều kiện — khác collect_costs_by_object (đọc tới hết to_date).
	entries = frappe.get_all(
		"GL Entry",
		filters={
			"company": company,
			"is_cancelled": 0,
			"account": ("in", oh_accounts),
			"posting_date": ("between", [getdate(from_date), getdate(to_date)]),
		},
		fields=[COST_OBJECT_FIELD, "account", "debit", "credit"],
		limit_page_length=0,
	)
	total = 0.0
	for e in entries:
		if (e.get(COST_OBJECT_FIELD) or "").strip():
			continue  # đã gắn đối tượng → đây là chi phí trực tiếp, không phân bổ lại
		amount = flt(e.get("debit")) - flt(e.get("credit"))
		total += amount
		by_account[e["account"]] = by_account.get(e["account"], 0.0) + amount
	return flt(total), by_account


def collect_basis_by_object(company, from_date, to_date, prefix):
	"""Tiêu thức phân bổ = tổng Nợ − Có TK ``prefix*`` leaf trong kỳ theo dimension đối tượng.

	Dùng cho tiêu thức "Nguyên vật liệu trực tiếp (621)" / "Nhân công trực tiếp (622)":
	gom phát sinh TK 621*/622* CÓ gắn đối tượng THCP trong [from_date, to_date] rồi
	cộng Nợ − Có theo từng đối tượng. Phát sinh KHÔNG gắn đối tượng bỏ qua (không có
	tiêu thức thì không được nhận phân bổ CP chung).

	Trả {cost_object: <Nợ − Có prefix* trong kỳ>} (chỉ đối tượng có tiêu thức khác 0
	mới xuất hiện). Đọc server-side bằng frappe.get_all — cùng khuôn collect_overhead.
	"""
	accounts = [row["name"] for row in _leaf_accounts(company, prefix)]
	by_object = {}
	if not accounts:
		return by_object
	entries = frappe.get_all(
		"GL Entry",
		filters={
			"company": company,
			"is_cancelled": 0,
			"account": ("in", accounts),
			"posting_date": ("between", [getdate(from_date), getdate(to_date)]),
		},
		fields=[COST_OBJECT_FIELD, "debit", "credit"],
		limit_page_length=0,
	)
	for e in entries:
		cost_object = (e.get(COST_OBJECT_FIELD) or "").strip()
		if not cost_object:
			continue  # 621/622 không gắn đối tượng → không làm tiêu thức
		by_object[cost_object] = by_object.get(cost_object, 0.0) + (
			flt(e.get("debit")) - flt(e.get("credit"))
		)
	return by_object


def compute_overhead_allocation(objects, total_overhead, overrides=None, bases=None):
	"""Phân bổ ``total_overhead`` về các đối tượng theo tiêu thức phân bổ.

	Args:
		objects: {cost_object: {"opening", "period"}} — kết quả collect_costs_by_object.
			Tiêu thức mặc định = CP trực tiếp đã tập hợp trên đối tượng = opening + period
			(chỉ tính phần dương; đối tượng dư Có / ≤ 0 không nhận phân bổ).
		total_overhead: tổng CP chung cần phân bổ (đọc từ collect_overhead).
		overrides: {cost_object: ty_le_phan_bo(%)} người dùng nhập tay (tổng nên = 100).
			Nếu có override cho >= 1 đối tượng → dùng % override; đối tượng không có
			override coi như 0%. (Tiêu thức "Nhập tay (%)".)
		bases: {cost_object: <giá trị tiêu thức>} tiêu thức phân bổ tùy biến (vd tổng
			621/622 theo đối tượng — collect_basis_by_object). Nếu truyền, dùng THAY cho
			tiêu thức CP trực tiếp mặc định; chỉ phần dương mới nhận phân bổ. overrides
			(nhập tay) vẫn được ưu tiên hơn bases nếu có.

	Trả {cost_object: {"ty_le": <%>, "cp_chung": <số tiền phân bổ>}}. Tổng cp_chung
	khớp total_overhead (chênh lệch làm tròn dồn vào đối tượng cuối để cân đối JE).
	"""
	overrides = overrides or {}
	codes = list(objects.keys())
	result = {c: {"ty_le": 0.0, "cp_chung": 0.0} for c in codes}
	total_overhead = flt(total_overhead)
	if not codes or abs(total_overhead) < 0.005:
		return result

	use_override = any(flt(v) for v in overrides.values())
	if use_override:
		ratios = {c: flt(overrides.get(c)) for c in codes}
	else:
		# Tiêu thức: bases tùy biến (621/622) nếu truyền, else CP trực tiếp trên 154.
		# Cả hai chỉ tính phần dương của từng đối tượng.
		if bases is not None:
			base_vals = {c: max(flt(bases.get(c)), 0.0) for c in codes}
		else:
			base_vals = {
				c: max(flt(objects[c]["opening"]) + flt(objects[c]["period"]), 0.0) for c in codes
			}
		base_sum = sum(base_vals.values())
		if base_sum < 0.005:
			return result  # không có tiêu thức phân bổ → không phân bổ
		ratios = {c: base_vals[c] / base_sum * 100.0 for c in codes}

	ratio_sum = sum(ratios.values())
	if ratio_sum < 0.005:
		return result

	allocated = 0.0
	last_code = None
	for c in codes:
		if ratios[c] <= 0:
			continue
		amount = flt(total_overhead * ratios[c] / ratio_sum, 2)
		result[c]["ty_le"] = flt(ratios[c], 4)
		result[c]["cp_chung"] = amount
		allocated += amount
		last_code = c
	# Dồn chênh lệch làm tròn vào đối tượng cuối có phân bổ để tổng khớp tuyệt đối
	if last_code is not None:
		result[last_code]["cp_chung"] += flt(total_overhead - allocated, 2)
	return result


def allocate_overhead(
	company, from_date, to_date, active, total_overhead, basis, overrides=None, he_so=None
):
	"""Bọc compute_overhead_allocation theo TIÊU THỨC (overhead_basis) — 1 nguồn logic.

	Dùng chung cho preview_costs + controller (_refresh_costs_from_gl / collect_costs)
	để tiêu thức luôn nhất quán server-side:
	- BASIS_MANUAL: dùng overrides (% người dùng nhập trên từng dòng).
	- BASIS_HESO: tiêu thức = hệ số phân bổ (he_so) người dùng nhập trên từng đối tượng
	  (chỉ phần dương). Tổng hệ số = 0 → fallback CP trực tiếp (bases=None).
	- BASIS_621 / BASIS_622: tiêu thức = tổng Nợ − Có 621*/622* theo đối tượng
	  (collect_basis_by_object).
	- BASIS_DIRECT (mặc định): tiêu thức = CP trực tiếp 154 đã tập hợp (bases=None).
	"""
	overrides = overrides or {}
	basis = basis or BASIS_DIRECT
	if basis == BASIS_MANUAL:
		return compute_overhead_allocation(active, total_overhead, overrides=overrides)
	if basis == BASIS_HESO:
		he_so = he_so or {}
		# Chỉ nhận hệ số dương làm tiêu thức; tổng > 0 → phân theo hệ số, else fallback
		# CP trực tiếp (bases=None) để không "mất" CP chung khi user chưa nhập hệ số.
		bases = {c: max(flt(he_so.get(c)), 0.0) for c in active}
		if sum(bases.values()) < 0.005:
			return compute_overhead_allocation(active, total_overhead)
		return compute_overhead_allocation(active, total_overhead, bases=bases)
	prefix = _BASIS_PREFIX.get(basis)
	if prefix:
		bases = collect_basis_by_object(company, from_date, to_date, prefix)
		return compute_overhead_allocation(active, total_overhead, bases=bases)
	return compute_overhead_allocation(active, total_overhead)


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
	fg_accounts = _leaf_accounts(company, "155")  # TK thành phẩm (chỉ để tham chiếu)
	cost_centers = _cost_centers(company)

	default_cc = frappe.get_cached_value("Company", company, "cost_center")
	cc_names = [c["name"] for c in cost_centers]
	if default_cc not in cc_names:
		default_cc = cc_names[0] if cc_names else None

	# Danh mục nhập kho thành phẩm: Item tồn kho + Warehouse của company (chế độ
	# kết chuyển "Nhập kho thành phẩm 155"). Ưu tiên Item Thành phẩm (vn_item_nature)
	# nhưng vẫn trả mọi item tồn kho để không chặn cứng.
	fg_items = frappe.get_all(
		"Item",
		filters={"is_stock_item": 1, "disabled": 0},
		fields=["item_code", "item_name", "stock_uom"],
		order_by="item_name, item_code",
	)
	warehouses = frappe.get_all(
		"Warehouse",
		filters={"company": company, "is_group": 0, "disabled": 0},
		fields=["name"],
		order_by="name",
	)
	default_wh = None
	if warehouses:
		cfg_wh = frappe.get_cached_value("Company", company, "default_warehouse")
		wh_names = [w["name"] for w in warehouses]
		default_wh = cfg_wh if cfg_wh in wh_names else wh_names[0]

	return {
		"cost_objects": cost_objects,
		"wip_accounts": wip_accounts,
		"cogs_accounts": cogs_accounts,
		"fg_accounts": fg_accounts,
		"cost_centers": cost_centers,
		"fg_items": fg_items,
		"warehouses": warehouses,
		"default_wip_account": wip_accounts[0]["name"] if wip_accounts else None,
		"default_cogs_account": cogs_accounts[0]["name"] if cogs_accounts else None,
		"default_warehouse": default_wh,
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
def preview_costs(company, from_date, to_date, apply_overhead=0, overhead_basis=None, costing_method=None):
	"""Bảng tập hợp chi phí 154 theo đối tượng THCP trong kỳ — nút "Tập hợp chi phí".

	costing_method (tùy chọn — backward-compat: bỏ trống = "Giản đơn", không lọc):
	"Đơn hàng"/"Công trình" chỉ trả đối tượng đúng object_type; "Hệ số, tỷ lệ" không
	lọc — FE tự nhập hệ số SP + SL rồi phân bổ (server tính lại khi Cất).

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
			"total_overhead": 0.0,
		}

	objects, unassigned = collect_costs_by_object(company, from_date, to_date)
	names = _cost_object_names(objects.keys())

	# Chỉ giữ đối tượng còn số dư/phát sinh để làm tiêu thức phân bổ CP chung.
	active = {
		c: objects[c]
		for c in objects
		if abs(flt(objects[c]["opening"])) >= 0.005 or abs(flt(objects[c]["period"])) >= 0.005
	}
	# Lọc đối tượng theo phương pháp tính giá thành ("Đơn hàng"/"Công trình" chỉ giữ
	# đúng loại — Giản đơn / Hệ số, tỷ lệ / bỏ trống không lọc, engine y hệt).
	object_types = method_object_types(costing_method)
	if object_types:
		active = filter_objects_by_type(active, object_types)
	# Luôn tính total_overhead để FE hiển thị "CP chung khả dụng"; chỉ PHÂN BỔ vào
	# đề xuất kết chuyển khi người dùng BẬT apply_overhead (mặc định tắt). Tiêu thức
	# theo overhead_basis (mặc định = tỷ lệ CP trực tiếp). "Nhập tay (%)" ở preview
	# chưa có % người dùng → dùng tiêu thức trực tiếp cho tới khi FE gửi lại tỷ lệ.
	total_overhead, _by_account = collect_overhead(company, from_date, to_date)
	if cint(apply_overhead):
		basis = overhead_basis or BASIS_DIRECT
		if basis in (BASIS_MANUAL, BASIS_HESO):
			# preview chưa có % nhập tay / hệ số người dùng → gợi ý theo CP trực tiếp cho
			# tới khi FE gửi lại tỷ lệ / hệ số rồi Cất lại (server tính đúng khi save).
			basis = BASIS_DIRECT
		allocation = allocate_overhead(company, from_date, to_date, active, total_overhead, basis)
	else:
		allocation = {}

	rows = []
	for cost_object in sorted(active.keys()):
		agg = active[cost_object]
		opening = flt(agg["opening"])
		period = flt(agg["period"])
		alloc = allocation.get(cost_object) or {"ty_le": 0.0, "cp_chung": 0.0}
		overhead_alloc = flt(alloc["cp_chung"])
		rows.append(
			{
				"cost_object": cost_object,
				"cost_object_name": names.get(cost_object) or cost_object,
				"opening_wip": opening,
				"period_cost": period,
				# CP chung phân bổ (mặc định theo tỷ lệ CP trực tiếp) + tỷ lệ %
				"overhead_alloc": overhead_alloc,
				"allocation_ratio": flt(alloc["ty_le"]),
				# Dở dang mới = dở dang đầu kỳ + tập hợp + CP chung phân bổ
				# Đề xuất nghiệm thu toàn bộ dở dang mới (không âm)
				"suggested_acceptance": max(flt(opening + period + overhead_alloc), 0.0),
			}
		)

	return {
		"has_dimension": True,
		"has_wip_account": bool(get_default_wip_account(company)),
		"rows": rows,
		"unassigned_opening": flt(unassigned["opening"]),
		"unassigned_period": flt(unassigned["period"]),
		# Tổng CP chung 627* chưa phân bổ trong kỳ (đối tượng đề xuất chia theo tiêu thức)
		"total_overhead": flt(total_overhead),
	}
