# -*- coding: utf-8 -*-
"""Công nợ phải thu theo trục — REPORT ENGINE THAM SỐ HÓA TRỤC cho công nợ KH.

Một Script Report phủ loạt báo cáo MISA nhóm "Công nợ KH" (MISA_Report_Catalog.md
mục 6 — Công nợ KH) + các mẫu công nợ phải thu theo NV bán / ĐĐH / công trình /
đơn vị KD:
	axis = customer        → TH/CT công nợ phải thu theo Khách hàng
	axis = customer_group  → TH công nợ phải thu theo Nhóm khách hàng
	axis = item            → TH/CT công nợ phải thu theo Mặt hàng (phân bổ ~)
	axis = invoice         → TH công nợ phải thu theo Hóa đơn
	axis = sales_person    → TH/CT công nợ theo Nhân viên bán hàng (phân bổ ~)
	axis = sales_order     → TH/CT công nợ theo Đơn đặt hàng (phân bổ ~)
	axis = project         → TH/CT công nợ theo Công trình (project của GL Entry)
	axis = territory       → TH công nợ theo Đơn vị kinh doanh
	                         (GHI CHÚ: dùng Territory làm "đơn vị kinh doanh")

Nguồn: GL Entry (is_cancelled = 0) trên tài khoản Receivable (account_type =
'Receivable'), party_type = 'Customer' — cùng nguồn với Tổng hợp công nợ phải thu.

detail = 0 (Tổng hợp): 1 dòng / 1 giá trị trục — Dư đầu kỳ | PS Nợ | PS Có | Dư cuối kỳ.
detail = 1 (Chi tiết): liệt kê từng chứng từ trong kỳ theo trục, kèm cột riêng
"Giảm trừ" = số Có phát sinh từ hóa đơn TRẢ LẠI (Sales Invoice is_return = 1)
hoặc bút toán Journal Entry có TK 521x (chiết khấu/giảm giá/hàng bán trả lại).

giam_tru = 1 ("Chi tiết công nợ theo khoản giảm trừ"): tự bật detail và CHỈ giữ
các chứng từ giảm trừ nói trên. GHI CHÚ mức cơ bản: nhận diện giảm trừ theo
credit note + JE chạm TK 521x, chưa tách riêng từng khoản 5211/5212/5213.

PHÂN BỔ XẤP XỈ (các trục item / sales_order / sales_person): GL Entry công nợ
ghi theo CẢ chứng từ, không theo dòng hàng. Engine gom GL theo từng hóa đơn
(voucher Sales Invoice hoặc against_voucher Sales Invoice — thanh toán/trả lại
đối trừ hóa đơn nào thì phân bổ theo hóa đơn đó) rồi phân bổ Dư/PS theo TỈ TRỌNG:
	item / sales_order → tỉ trọng base_net_amount từng dòng Sales Invoice Item;
	sales_person       → tỉ trọng allocated_percentage trong Sales Team.
Bút toán không quy được về hóa đơn nào (JE trả trước, số dư đầu nhập tay...)
gom vào dòng "(Chưa phân bổ)". Số liệu các trục này là XẤP XỈ để quản trị,
không dùng đối chiếu sổ sách.

v16 chặn aggregate trong fields của frappe.get_all → toàn bộ tổng hợp dùng
frappe.db.sql tham số hóa; biểu thức trục lấy từ whitelist AXES, KHÔNG BAO GIỜ
nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

UNALLOCATED = "(Chưa phân bổ)"
NO_KEY = "(Chưa gán)"

# key GL → hóa đơn: chứng từ đối trừ hóa đơn nào thì quy về hóa đơn đó
INV_KEY_EXPR = (
	"case when ifnull(gle.against_voucher, '') != '' "
	"and gle.against_voucher_type = 'Sales Invoice' then gle.against_voucher "
	"when gle.voucher_type = 'Sales Invoice' then gle.voucher_no else '' end"
)

# Whitelist trục — key = giá trị filter `axis` (biểu thức SQL cố định, an toàn)
# mode 'gl'    : GROUP BY thẳng trên GL Entry (chính xác sổ sách)
# mode 'alloc' : gom GL theo hóa đơn rồi phân bổ theo tỉ trọng dòng (xấp xỉ)
AXES = {
	"customer": {
		"label": "Khách hàng",
		"name_label": "Tên khách hàng",
		"fieldtype": "Link",
		"options": "Customer",
		"mode": "gl",
		"key_expr": "gle.party",
		"name_expr": "cust.customer_name",
	},
	"customer_group": {
		"label": "Nhóm khách hàng",
		"name_label": None,
		"fieldtype": "Link",
		"options": "Customer Group",
		"mode": "gl",
		"key_expr": "ifnull(cust.customer_group, '')",
		"name_expr": None,
	},
	"territory": {
		# GHI CHÚ: dùng Territory của Khách hàng làm "Đơn vị kinh doanh"
		"label": "Đơn vị kinh doanh (Territory)",
		"name_label": None,
		"fieldtype": "Link",
		"options": "Territory",
		"mode": "gl",
		"key_expr": "ifnull(cust.territory, '')",
		"name_expr": None,
	},
	"project": {
		"label": "Công trình",
		"name_label": None,
		"fieldtype": "Link",
		"options": "Project",
		"mode": "gl",
		"key_expr": "ifnull(nullif(gle.project, ''), '')",
		"name_expr": None,
	},
	"invoice": {
		# Data (không Link): key có thể là voucher không phải Sales Invoice
		"label": "Hóa đơn / chứng từ",
		"name_label": None,
		"fieldtype": "Data",
		"options": None,
		"mode": "gl",
		"key_expr": INV_KEY_EXPR,
		"name_expr": None,
	},
	"item": {
		"label": "Mặt hàng",
		"name_label": "Tên hàng",
		"fieldtype": "Link",
		"options": "Item",
		"mode": "alloc",
	},
	"sales_order": {
		"label": "Đơn đặt hàng",
		"name_label": None,
		"fieldtype": "Link",
		"options": "Sales Order",
		"mode": "alloc",
	},
	"sales_person": {
		"label": "Nhân viên bán hàng",
		"name_label": None,
		"fieldtype": "Link",
		"options": "Sales Person",
		"mode": "alloc",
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
		filters.axis = "customer"
	if filters.axis not in AXES:
		frappe.throw(_("Trục tổng hợp không hợp lệ: {0}").format(frappe.bold(filters.axis)))
	if cint(filters.get("giam_tru")):
		# lọc khoản giảm trừ chỉ có nghĩa ở mức chứng từ → tự bật chi tiết
		filters.detail = 1
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns(filters):
	axis = AXES[filters.axis]
	columns = [
		{
			"fieldname": "axis_key",
			"label": _(axis["label"]),
			"fieldtype": axis["fieldtype"],
			"options": axis["options"],
			"width": 180,
		}
	]
	if axis.get("name_label"):
		columns.append(
			{"fieldname": "axis_name", "label": _(axis["name_label"]), "fieldtype": "Data", "width": 200}
		)

	if cint(filters.get("detail")):
		columns += [
			{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
			{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 130},
			{"fieldname": "voucher_no", "label": _("Số chứng từ"), "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 160},
			{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 150},
			{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
			{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
			{"fieldname": "giam_tru", "label": _("Giảm trừ"), "fieldtype": "Currency", "options": "currency", "width": 120},
			{"fieldname": "dien_giai", "label": _("Diễn giải"), "fieldtype": "Data", "width": 220},
		]
	else:
		columns += [
			{"fieldname": "opening", "label": _("Dư đầu kỳ"), "fieldtype": "Currency", "options": "currency", "width": 130},
			{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 130},
			{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 130},
			{"fieldname": "closing", "label": _("Dư cuối kỳ"), "fieldtype": "Currency", "options": "currency", "width": 130},
		]

	columns.append(
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1}
	)
	return columns


# ---------------------------------------------------------------------------
# Điều kiện chung — GL Entry Receivable / Customer
# ---------------------------------------------------------------------------


def _base_params(filters):
	return {
		"company": filters.company,
		"to_date": filters.to_date,
		# thiếu from_date → coi mọi phát sinh là "trong kỳ" (dư đầu = 0)
		"from_date": filters.get("from_date") or "1900-01-01",
	}


def _conditions(filters, params):
	conditions = ""
	if filters.get("customer"):
		conditions += " and gle.party = %(customer)s"
		params["customer"] = filters.customer
	return conditions


GL_FROM = """
	from `tabGL Entry` gle
	inner join `tabAccount` acc on acc.name = gle.account
	left join `tabCustomer` cust on cust.name = gle.party
	where gle.company = %(company)s
		and gle.is_cancelled = 0
		and gle.party_type = 'Customer'
		and acc.account_type = 'Receivable'
"""


# ---------------------------------------------------------------------------
# Mode 'gl' — group by thẳng biểu thức trục
# ---------------------------------------------------------------------------


def _gl_summary_rows(filters):
	axis = AXES[filters.axis]
	params = _base_params(filters)
	conditions = _conditions(filters, params)
	name_sel = ", max({0}) as axis_name".format(axis["name_expr"]) if axis["name_expr"] else ""
	return frappe.db.sql(
		"""
		select {key} as axis_key{name_sel},
			sum(case when gle.posting_date < %(from_date)s then gle.debit - gle.credit else 0 end) as opening,
			sum(case when gle.posting_date >= %(from_date)s then gle.debit else 0 end) as ps_no,
			sum(case when gle.posting_date >= %(from_date)s then gle.credit else 0 end) as ps_co
		{gl_from}
			and gle.posting_date <= %(to_date)s
			{conditions}
		group by {key}
		order by axis_key
		""".format(key=axis["key_expr"], name_sel=name_sel, gl_from=GL_FROM, conditions=conditions),
		params,
		as_dict=1,
	)


def _gl_detail_rows(filters):
	axis = AXES[filters.axis]
	params = _base_params(filters)
	conditions = _conditions(filters, params)
	name_sel = ", {0} as axis_name".format(axis["name_expr"]) if axis["name_expr"] else ""
	return frappe.db.sql(
		"""
		select {key} as axis_key{name_sel},
			gle.posting_date, gle.voucher_type, gle.voucher_no,
			gle.party as customer, gle.remarks as dien_giai,
			ifnull(gle.debit, 0) as ps_no, ifnull(gle.credit, 0) as ps_co
		{gl_from}
			and gle.posting_date >= %(from_date)s
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by axis_key, gle.posting_date, gle.creation
		""".format(key=axis["key_expr"], name_sel=name_sel, gl_from=GL_FROM, conditions=conditions),
		params,
		as_dict=1,
	)


# ---------------------------------------------------------------------------
# Mode 'alloc' — gom GL theo hóa đơn rồi phân bổ theo tỉ trọng dòng
# ---------------------------------------------------------------------------


def _invoice_summary_rows(filters):
	params = _base_params(filters)
	conditions = _conditions(filters, params)
	return frappe.db.sql(
		"""
		select {inv_key} as inv,
			sum(case when gle.posting_date < %(from_date)s then gle.debit - gle.credit else 0 end) as opening,
			sum(case when gle.posting_date >= %(from_date)s then gle.debit else 0 end) as ps_no,
			sum(case when gle.posting_date >= %(from_date)s then gle.credit else 0 end) as ps_co
		{gl_from}
			and gle.posting_date <= %(to_date)s
			{conditions}
		group by {inv_key}
		""".format(inv_key=INV_KEY_EXPR, gl_from=GL_FROM, conditions=conditions),
		params,
		as_dict=1,
	)


def _invoice_detail_rows(filters):
	params = _base_params(filters)
	conditions = _conditions(filters, params)
	return frappe.db.sql(
		"""
		select {inv_key} as inv,
			gle.posting_date, gle.voucher_type, gle.voucher_no,
			gle.party as customer, gle.remarks as dien_giai,
			ifnull(gle.debit, 0) as ps_no, ifnull(gle.credit, 0) as ps_co
		{gl_from}
			and gle.posting_date >= %(from_date)s
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by gle.posting_date, gle.creation
		""".format(inv_key=INV_KEY_EXPR, gl_from=GL_FROM, conditions=conditions),
		params,
		as_dict=1,
	)


def _weights(axis_key, invoices):
	"""Tỉ trọng phân bổ theo hóa đơn.

	Trả (weights, names):
		weights = {invoice: {axis_member: tỉ_trọng}} (tổng tỉ trọng mỗi HĐ = 1)
		names   = {axis_member: display_name} (chỉ trục item)
	"""
	invoices = [i for i in invoices if i]
	if not invoices:
		return {}, {}

	names = {}
	if axis_key == "sales_person":
		rows = frappe.db.sql(
			"""
			select st.parent, st.sales_person as k,
				sum(ifnull(nullif(st.allocated_percentage, 0), 100)) as amt
			from `tabSales Team` st
			where st.parenttype = 'Sales Invoice' and st.parent in %(invoices)s
			group by st.parent, st.sales_person
			""",
			{"invoices": invoices},
			as_dict=1,
		)
	elif axis_key == "item":
		rows = frappe.db.sql(
			"""
			select sii.parent, sii.item_code as k, max(sii.item_name) as kname,
				sum(sii.base_net_amount) as amt
			from `tabSales Invoice Item` sii
			where sii.parent in %(invoices)s
			group by sii.parent, sii.item_code
			""",
			{"invoices": invoices},
			as_dict=1,
		)
	else:  # sales_order
		rows = frappe.db.sql(
			"""
			select sii.parent, ifnull(nullif(sii.sales_order, ''), '') as k,
				sum(sii.base_net_amount) as amt
			from `tabSales Invoice Item` sii
			where sii.parent in %(invoices)s
			group by sii.parent, ifnull(nullif(sii.sales_order, ''), '')
			""",
			{"invoices": invoices},
			as_dict=1,
		)

	per_inv = {}
	for r in rows:
		key = r.k or NO_KEY
		per_inv.setdefault(r.parent, {})[key] = per_inv.get(r.parent, {}).get(key, 0.0) + flt(r.amt)
		if r.get("kname"):
			names[key] = r.kname

	weights = {}
	for inv, members in per_inv.items():
		total = sum(members.values())
		if abs(total) > 1e-9:
			weights[inv] = {k: amt / total for k, amt in members.items()}
		elif members:
			# tổng 0 (vd HĐ 0 đồng) → chia đều
			share = 1.0 / len(members)
			weights[inv] = {k: share for k in members}
	return weights, names


# ---------------------------------------------------------------------------
# Nhận diện chứng từ GIẢM TRỪ (credit note / JE chạm TK 521x)
# ---------------------------------------------------------------------------


def _reduction_vouchers(rows):
	"""Set (voucher_type, voucher_no) là chứng từ giảm trừ doanh thu."""
	si_names = sorted({r.voucher_no for r in rows if r.voucher_type == "Sales Invoice"})
	je_names = sorted({r.voucher_no for r in rows if r.voucher_type == "Journal Entry"})
	reduction = set()
	if si_names:
		for name in frappe.get_all(
			"Sales Invoice", filters={"name": ["in", si_names], "is_return": 1}, pluck="name"
		):
			reduction.add(("Sales Invoice", name))
	if je_names:
		hits = frappe.db.sql(
			"""
			select distinct gle.voucher_no
			from `tabGL Entry` gle
			inner join `tabAccount` acc on acc.name = gle.account
			where gle.voucher_type = 'Journal Entry'
				and gle.voucher_no in %(je_names)s
				and gle.is_cancelled = 0
				and acc.account_number like '521%%'
			""",
			{"je_names": je_names},
		)
		for (name,) in hits:
			reduction.add(("Journal Entry", name))
	return reduction


# ---------------------------------------------------------------------------
# Lắp dữ liệu
# ---------------------------------------------------------------------------


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	axis = AXES[filters.axis]
	if cint(filters.get("detail")):
		data = _build_detail(filters, axis)
	else:
		data = _build_summary(filters, axis)

	for row in data:
		row["currency"] = currency
	return data


def _display_key(key):
	return key if key else NO_KEY


def _build_summary(filters, axis):
	if axis["mode"] == "gl":
		agg = {}
		names = {}
		for r in _gl_summary_rows(filters):
			key = _display_key(r.axis_key)
			slot = agg.setdefault(key, {"opening": 0.0, "ps_no": 0.0, "ps_co": 0.0})
			slot["opening"] += flt(r.opening)
			slot["ps_no"] += flt(r.ps_no)
			slot["ps_co"] += flt(r.ps_co)
			if r.get("axis_name"):
				names[key] = r.axis_name
	else:
		inv_rows = _invoice_summary_rows(filters)
		weights, names = _weights(filters.axis, [r.inv for r in inv_rows])
		agg = {}
		for r in inv_rows:
			w = weights.get(r.inv) or {UNALLOCATED: 1.0}
			for member, share in w.items():
				slot = agg.setdefault(member, {"opening": 0.0, "ps_no": 0.0, "ps_co": 0.0})
				slot["opening"] += flt(r.opening) * share
				slot["ps_no"] += flt(r.ps_no) * share
				slot["ps_co"] += flt(r.ps_co) * share

	data = []
	tot = {"opening": 0.0, "ps_no": 0.0, "ps_co": 0.0, "closing": 0.0}
	for key in sorted(agg.keys()):
		slot = agg[key]
		closing = slot["opening"] + slot["ps_no"] - slot["ps_co"]
		if not slot["opening"] and not slot["ps_no"] and not slot["ps_co"]:
			continue
		row = {
			"axis_key": key,
			"axis_name": names.get(key),
			"opening": slot["opening"],
			"ps_no": slot["ps_no"],
			"ps_co": slot["ps_co"],
			"closing": closing,
		}
		data.append(row)
		tot["opening"] += slot["opening"]
		tot["ps_no"] += slot["ps_no"]
		tot["ps_co"] += slot["ps_co"]
		tot["closing"] += closing

	if data:
		total_row = dict(tot, bold=1)
		if axis.get("name_label"):
			total_row["axis_name"] = _("TỔNG CỘNG")
		else:
			total_row["axis_key"] = _("TỔNG CỘNG")
		data.append(total_row)
	return data


def _build_detail(filters, axis):
	if axis["mode"] == "gl":
		raw = _gl_detail_rows(filters)
		rows = [
			{
				"axis_key": _display_key(r.axis_key),
				"axis_name": r.get("axis_name"),
				"posting_date": r.posting_date,
				"voucher_type": r.voucher_type,
				"voucher_no": r.voucher_no,
				"customer": r.customer,
				"dien_giai": r.dien_giai,
				"ps_no": flt(r.ps_no),
				"ps_co": flt(r.ps_co),
			}
			for r in raw
		]
	else:
		raw = _invoice_detail_rows(filters)
		weights, names = _weights(filters.axis, [r.inv for r in raw])
		rows = []
		for r in raw:
			w = weights.get(r.inv) or {UNALLOCATED: 1.0}
			for member in sorted(w.keys()):
				share = w[member]
				rows.append(
					{
						"axis_key": member,
						"axis_name": names.get(member),
						"posting_date": r.posting_date,
						"voucher_type": r.voucher_type,
						"voucher_no": r.voucher_no,
						"customer": r.customer,
						"dien_giai": r.dien_giai,
						"ps_no": flt(r.ps_no) * share,
						"ps_co": flt(r.ps_co) * share,
					}
				)
		rows.sort(key=lambda x: (x["axis_key"] or "", str(x["posting_date"] or "")))

	# đánh dấu chứng từ giảm trừ (credit note / JE 521x)
	reduction = (
		_reduction_vouchers([frappe._dict(voucher_type=r["voucher_type"], voucher_no=r["voucher_no"]) for r in rows])
		if rows
		else set()
	)
	for r in rows:
		is_reduction = (r["voucher_type"], r["voucher_no"]) in reduction
		r["giam_tru"] = r["ps_co"] if is_reduction else 0.0
		r["_is_reduction"] = is_reduction

	if cint(filters.get("giam_tru")):
		rows = [r for r in rows if r["_is_reduction"]]
	for r in rows:
		r.pop("_is_reduction", None)

	if rows:
		rows.append(
			{
				"axis_key": _("TỔNG CỘNG") if not axis.get("name_label") else None,
				"axis_name": _("TỔNG CỘNG") if axis.get("name_label") else None,
				"ps_no": sum(flt(r["ps_no"]) for r in rows),
				"ps_co": sum(flt(r["ps_co"]) for r in rows),
				"giam_tru": sum(flt(r["giam_tru"]) for r in rows),
				"bold": 1,
			}
		)
	return rows
