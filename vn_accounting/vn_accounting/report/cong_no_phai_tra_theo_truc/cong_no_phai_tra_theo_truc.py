# -*- coding: utf-8 -*-
"""Công nợ phải trả theo trục — REPORT ENGINE THAM SỐ HÓA TRỤC cho CÔNG NỢ NCC.

Đối xứng với engine công nợ phải thu (C2). Một Script Report phủ cả loạt báo cáo
MISA "TH/CT công nợ phải trả theo <trục>" (MISA_Report_Catalog.md mục 5):
	axis = supplier        → theo Nhà cung cấp
	axis = supplier_group  → theo Nhóm nhà cung cấp
	axis = item            → theo Mặt hàng
	axis = invoice         → theo Hóa đơn mua
	axis = purchase_order  → theo Đơn mua hàng
	axis = blanket_order   → theo Hợp đồng mua (PO Item.blanket_order)
	axis = project         → theo Công trình
	axis = owner           → theo Nhân viên mua
Filter detail: 0 = TỔNG HỢP (1 dòng/1 giá trị trục: Dư đầu | PS Nợ | PS Có | Dư cuối)
               1 = CHI TIẾT (Dư đầu kỳ → từng chứng từ → Cộng PS/Dư cuối theo từng trục)

NGUỒN: GL Entry (is_cancelled = 0) trên tài khoản account_type = 'Payable',
party_type = 'Supplier' — khớp tuyệt đối sổ cái TK 331. Quy ước dấu PHẢI TRẢ:
số dư trình bày DƯƠNG khi dư CÓ (dư đầu/cuối = Có − Nợ lũy kế).

GẮN TRỤC CHO TỪNG BÚT TOÁN:
- Hóa đơn gốc: voucher_type = 'Purchase Invoice' → chính nó; chứng từ thanh toán/
  đối trừ (Payment Entry, Journal Entry...) → theo against_voucher (Purchase Invoice).
  Bút toán không gắn được hóa đơn (PE chưa phân bổ, JE tự do...) → dồn vào dòng
  "(Chưa phân bổ)" để tổng mọi trục LUÔN khớp tổng sổ cái 331.
- Trục item / purchase_order / blanket_order / project: PHÂN BỔ số tiền GL của
  hóa đơn theo TỈ TRỌNG base_net_amount từng dòng hàng của Purchase Invoice
  (hóa đơn nhiều mặt hàng → chia theo giá trị dòng; xấp xỉ khi thuế suất lệch nhau).
- Trục owner — GHI CHÚ NGHIỆP VỤ: Purchase Invoice KHÔNG có sales team / trường
  "nhân viên mua" chuẩn, nên "Nhân viên mua" = OWNER (người tạo) của hóa đơn mua.

v16 chặn aggregate trong fields của frappe.get_all → dùng frappe.db.sql tham số hóa;
biểu thức trục chỉ lấy từ whitelist AXES — KHÔNG nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

UNALLOC = "(Chưa phân bổ)"

# Whitelist trục — key = giá trị filter `axis`. distribute=True → phân bổ theo dòng
# hàng của Purchase Invoice; False → 1 bút toán gắn trọn vào 1 giá trị trục.
AXES = {
	"supplier": {
		"label": "Nhà cung cấp",
		"name_label": "Tên nhà cung cấp",
		"fieldtype": "Link",
		"options": "Supplier",
		"distribute": False,
	},
	"supplier_group": {
		"label": "Nhóm nhà cung cấp",
		"name_label": None,
		"fieldtype": "Link",
		"options": "Supplier Group",
		"distribute": False,
	},
	"invoice": {
		"label": "Hóa đơn mua",
		"name_label": "Nhà cung cấp",
		"fieldtype": "Link",
		"options": "Purchase Invoice",
		"distribute": False,
	},
	"purchase_order": {
		"label": "Đơn mua hàng",
		"name_label": "Nhà cung cấp",
		"fieldtype": "Link",
		"options": "Purchase Order",
		"distribute": True,
	},
	"blanket_order": {
		"label": "Hợp đồng mua",
		"name_label": "Nhà cung cấp",
		"fieldtype": "Link",
		"options": "Blanket Order",
		"distribute": True,
	},
	"item": {
		"label": "Mặt hàng",
		"name_label": "Tên hàng",
		"fieldtype": "Link",
		"options": "Item",
		"distribute": True,
	},
	"project": {
		"label": "Công trình",
		"name_label": "Nhà cung cấp",
		"fieldtype": "Link",
		"options": "Project",
		"distribute": True,
	},
	"owner": {
		"label": "Nhân viên mua (người tạo HĐ)",
		"name_label": "Tên nhân viên",
		"fieldtype": "Link",
		"options": "User",
		"distribute": False,
	},
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("axis"):
		filters.axis = "supplier"
	if filters.axis not in AXES:
		frappe.throw(_("Trục tổng hợp không hợp lệ: {0}").format(frappe.bold(filters.axis)))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	filters.detail = 1 if flt(filters.get("detail")) else 0


def get_columns(filters):
	axis = AXES[filters.axis]
	columns = [
		{
			"fieldname": "axis_key",
			"label": _(axis["label"]),
			"fieldtype": axis["fieldtype"],
			"options": axis["options"],
			"width": 190,
		}
	]
	if axis["name_label"]:
		columns.append(
			{"fieldname": "axis_name", "label": _(axis["name_label"]), "fieldtype": "Data", "width": 200}
		)

	if filters.detail:
		columns += [
			{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 105},
			{
				"fieldname": "voucher_no",
				"label": _("Số chứng từ"),
				"fieldtype": "Dynamic Link",
				"options": "voucher_type",
				"width": 170,
			},
			{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 120},
			{"fieldname": "dien_giai", "label": _("Diễn giải"), "fieldtype": "Data", "width": 200},
			{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
			{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
			{"fieldname": "so_du", "label": _("Số dư (Có)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		]
	else:
		columns += [
			{"fieldname": "du_dau", "label": _("Dư đầu kỳ (Có)"), "fieldtype": "Currency", "options": "currency", "width": 140},
			{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
			{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
			{"fieldname": "du_cuoi", "label": _("Dư cuối kỳ (Có)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		]
	columns.append(
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1}
	)
	return columns


def get_gl_rows(filters):
	"""Mọi bút toán 331 (Payable + Supplier) đến hết to_date, kèm hóa đơn gắn được."""
	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("supplier"):
		conditions += " and gle.party = %(supplier)s"
		params["supplier"] = filters.supplier
	return frappe.db.sql(
		"""
		select gle.posting_date, gle.voucher_type, gle.voucher_no, gle.party,
			gle.remarks, gle.creation,
			ifnull(gle.debit, 0) as debit, ifnull(gle.credit, 0) as credit,
			case
				when gle.voucher_type = 'Purchase Invoice' then gle.voucher_no
				when gle.against_voucher_type = 'Purchase Invoice' then gle.against_voucher
				else null
			end as invoice
		from `tabGL Entry` gle
		inner join `tabAccount` acc on acc.name = gle.account
		where gle.company = %(company)s
			and gle.is_cancelled = 0
			and gle.party_type = 'Supplier'
			and ifnull(gle.party, '') != ''
			and acc.account_type = 'Payable'
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by gle.posting_date asc, gle.creation asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def _distribution_map(invoices, axis_key):
	"""{invoice: [(key, weight)]} — phân bổ theo tỉ trọng base_net_amount dòng hàng.

	axis_key ∈ {item, purchase_order, blanket_order, project} (whitelist nội bộ,
	biểu thức SQL cố định — KHÔNG lấy từ input).
	names: map phụ {key: tên hiển thị} (item_name cho trục item).
	"""
	if not invoices:
		return {}, {}
	expr = {
		"item": "pii.item_code",
		"purchase_order": "pii.purchase_order",
		"blanket_order": "poi.blanket_order",
		"project": "ifnull(nullif(pii.project, ''), pi.project)",
	}[axis_key]
	rows = frappe.db.sql(
		"""
		select pii.parent as invoice, {expr} as axis_key,
			max(pii.item_name) as item_name,
			sum(ifnull(pii.base_net_amount, 0)) as amount
		from `tabPurchase Invoice Item` pii
		inner join `tabPurchase Invoice` pi on pi.name = pii.parent
		left join `tabPurchase Order Item` poi on poi.name = pii.po_detail
		where pii.parent in %(invoices)s
		group by pii.parent, {expr}
		""".format(expr=expr),
		{"invoices": tuple(invoices)},
		as_dict=1,
	)
	per_inv = {}
	names = {}
	for r in rows:
		per_inv.setdefault(r.invoice, []).append(r)
		if axis_key == "item" and r.axis_key:
			names.setdefault(r.axis_key, r.item_name)

	dist = {}
	for inv, lines in per_inv.items():
		total = sum(flt(l.amount) for l in lines)
		pairs = {}
		for l in lines:
			key = l.axis_key or UNALLOC
			w = flt(l.amount) / total if total else 1.0 / len(lines)
			pairs[key] = pairs.get(key, 0.0) + w
		dist[inv] = list(pairs.items())
	return dist, names


def _attribute(filters, gl_rows):
	"""Sinh [(key, weight, gl_row)] theo trục + map tên hiển thị {key: name}."""
	axis_key = filters.axis
	axis = AXES[axis_key]
	invoices = sorted({r.invoice for r in gl_rows if r.invoice})

	names = {}
	shards = []
	if axis["distribute"]:
		dist, names = _distribution_map(invoices, axis_key)
		# NCC của từng key (hiển thị phụ cho PO/HĐ/công trình): lấy theo bút toán đầu
		for r in gl_rows:
			if r.invoice and r.invoice in dist:
				for key, w in dist[r.invoice]:
					shards.append((key, w, r))
					if axis_key != "item" and key != UNALLOC and key not in names:
						names[key] = r.party
			else:
				shards.append((UNALLOC, 1.0, r))
	elif axis_key == "supplier":
		for r in gl_rows:
			shards.append((r.party, 1.0, r))
		parties = sorted({r.party for r in gl_rows})
		if parties:
			for s in frappe.get_all(
				"Supplier", filters={"name": ["in", parties]}, fields=["name", "supplier_name"]
			):
				names[s.name] = s.supplier_name
	elif axis_key == "supplier_group":
		parties = sorted({r.party for r in gl_rows})
		group_of = {}
		if parties:
			for s in frappe.get_all(
				"Supplier", filters={"name": ["in", parties]}, fields=["name", "supplier_group"]
			):
				group_of[s.name] = s.supplier_group
		for r in gl_rows:
			shards.append((group_of.get(r.party) or UNALLOC, 1.0, r))
	elif axis_key == "invoice":
		for r in gl_rows:
			shards.append((r.invoice or UNALLOC, 1.0, r))
		for r in gl_rows:
			if r.invoice and r.invoice not in names:
				names[r.invoice] = r.party
	elif axis_key == "owner":
		owner_of = {}
		if invoices:
			for pi in frappe.get_all(
				"Purchase Invoice", filters={"name": ["in", invoices]}, fields=["name", "owner"]
			):
				owner_of[pi.name] = pi.owner
		for r in gl_rows:
			shards.append((owner_of.get(r.invoice) or UNALLOC, 1.0, r))
		owners = sorted({k for k, _w, _r in shards if k != UNALLOC})
		if owners:
			for u in frappe.get_all(
				"User", filters={"name": ["in", owners]}, fields=["name", "full_name"]
			):
				names[u.name] = u.full_name
	return shards, names


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	gl_rows = get_gl_rows(filters)
	shards, names = _attribute(filters, gl_rows)

	from_date = getdate(filters.from_date) if filters.get("from_date") else None

	if filters.detail:
		return _detail_rows(filters, shards, names, from_date, currency)
	return _summary_rows(filters, shards, names, from_date, currency)


def _summary_rows(filters, shards, names, from_date, currency):
	axis = AXES[filters.axis]
	agg = {}
	for key, w, r in shards:
		a = agg.setdefault(key, {"op_no": 0.0, "op_co": 0.0, "ps_no": 0.0, "ps_co": 0.0})
		if from_date and getdate(r.posting_date) < from_date:
			a["op_no"] += flt(r.debit) * w
			a["op_co"] += flt(r.credit) * w
		else:
			a["ps_no"] += flt(r.debit) * w
			a["ps_co"] += flt(r.credit) * w

	data = []
	tot = {"du_dau": 0.0, "ps_no": 0.0, "ps_co": 0.0, "du_cuoi": 0.0}
	for key in sorted(agg.keys(), key=lambda k: (k == UNALLOC, k)):
		a = agg[key]
		du_dau = a["op_co"] - a["op_no"]  # phải trả: dư Có dương
		du_cuoi = du_dau + a["ps_co"] - a["ps_no"]
		if not any(abs(v) > 0.005 for v in (du_dau, a["ps_no"], a["ps_co"], du_cuoi)):
			continue
		data.append(
			{
				"axis_key": key,
				"axis_name": names.get(key),
				"du_dau": du_dau,
				"ps_no": a["ps_no"],
				"ps_co": a["ps_co"],
				"du_cuoi": du_cuoi,
				"currency": currency,
			}
		)
		tot["du_dau"] += du_dau
		tot["ps_no"] += a["ps_no"]
		tot["ps_co"] += a["ps_co"]
		tot["du_cuoi"] += du_cuoi

	if data:
		total_row = dict(tot, currency=currency, bold=1)
		if axis["name_label"]:
			total_row["axis_name"] = _("TỔNG CỘNG")
		else:
			total_row["axis_key"] = _("TỔNG CỘNG")
		data.append(total_row)
	return data


def _detail_rows(filters, shards, names, from_date, currency):
	axis = AXES[filters.axis]
	groups = {}
	for key, w, r in shards:
		groups.setdefault(key, []).append((w, r))

	data = []
	grand_no = grand_co = grand_cuoi = 0.0
	for key in sorted(groups.keys(), key=lambda k: (k == UNALLOC, k)):
		items = groups[key]
		opening = 0.0
		period = []
		for w, r in items:
			if from_date and getdate(r.posting_date) < from_date:
				opening += (flt(r.credit) - flt(r.debit)) * w
			else:
				period.append((w, r))
		if abs(opening) < 0.005 and not period:
			continue

		data.append(
			{
				"axis_key": key,
				"axis_name": names.get(key),
				"dien_giai": _("Dư đầu kỳ"),
				"so_du": opening,
				"currency": currency,
				"bold": 1,
			}
		)
		balance = opening
		sub_no = sub_co = 0.0
		period.sort(key=lambda pair: (getdate(pair[1].posting_date), pair[1].creation))
		for w, r in period:
			no = flt(r.debit) * w
			co = flt(r.credit) * w
			balance += co - no
			sub_no += no
			sub_co += co
			data.append(
				{
					"axis_key": key,
					"axis_name": names.get(key),
					"posting_date": r.posting_date,
					"voucher_type": r.voucher_type,
					"voucher_no": r.voucher_no,
					"dien_giai": r.remarks,
					"ps_no": no or None,
					"ps_co": co or None,
					"so_du": balance,
					"currency": currency,
				}
			)
		data.append(
			{
				"dien_giai": _("Cộng phát sinh — Dư cuối kỳ"),
				"axis_name": names.get(key) if axis["name_label"] else None,
				"ps_no": sub_no,
				"ps_co": sub_co,
				"so_du": balance,
				"currency": currency,
				"bold": 1,
			}
		)
		grand_no += sub_no
		grand_co += sub_co
		grand_cuoi += balance

	if data:
		data.append(
			{
				"dien_giai": _("TỔNG CỘNG"),
				"ps_no": grand_no,
				"ps_co": grand_co,
				"so_du": grand_cuoi,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
