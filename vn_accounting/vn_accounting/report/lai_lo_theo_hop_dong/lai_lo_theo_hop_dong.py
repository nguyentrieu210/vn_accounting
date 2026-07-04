# -*- coding: utf-8 -*-
"""Lãi lỗ theo hợp đồng (TH + CT) — MISA mục 6 "Theo HỢP ĐỒNG: lãi lỗ theo HĐ
(TH+CT)".

Chuỗi chứng từ: Blanket Order (Selling) → Sales Order (dòng gắn blanket_order) →
Sales Invoice (dòng nối về đơn qua so_detail). Cùng engine lãi lỗ của app:
	Doanh thu = sum(Sales Invoice Item.base_net_amount) các dòng thuộc hợp đồng;
	Giá vốn   = GL TK 632 của từng hóa đơn, PHÂN BỔ về hợp đồng theo tỷ trọng
	            doanh thu hợp đồng trong hóa đơn (hóa đơn gộp nhiều HĐ/dòng lẻ
	            vẫn chia đúng phần của hợp đồng);
	Lãi gộp   = Doanh thu − Giá vốn.

Filter ``detail``: 0 = TỔNG HỢP mỗi hợp đồng 1 dòng; 1 = CHI TIẾT từng hóa đơn
của từng hợp đồng.

GHI CHÚ: chỉ tính hóa đơn đi qua chuỗi hợp đồng (SO có blanket_order) — GL không
có dimension hợp đồng nên doanh thu/giá vốn ngoài chuỗi không gắn được về HĐ.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("from_date") and filters.get("to_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	return get_columns(filters), get_data(filters)


def get_columns(filters):
	columns = [
		{"fieldname": "contract", "label": _("Hợp đồng"), "fieldtype": "Link", "options": "Blanket Order", "width": 160},
		{"fieldname": "customer", "label": _("Khách hàng"), "fieldtype": "Link", "options": "Customer", "width": 150},
		{"fieldname": "customer_name", "label": _("Tên khách hàng"), "fieldtype": "Data", "width": 170},
	]
	if cint(filters.get("detail")):
		columns += [
			{"fieldname": "invoice", "label": _("Số hóa đơn"), "fieldtype": "Link", "options": "Sales Invoice", "width": 170},
			{"fieldname": "posting_date", "label": _("Ngày HĐ"), "fieldtype": "Date", "width": 100},
		]
	columns += [
		{"fieldname": "revenue", "label": _("Doanh thu thuần"), "fieldtype": "Currency", "options": "currency", "width": 145},
		{"fieldname": "cogs", "label": _("Giá vốn (632)"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "profit", "label": _("Lãi gộp"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "margin", "label": _("Tỷ suất %"), "fieldtype": "Percent", "width": 90},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def _fetch_pairs(filters):
	"""Doanh thu theo cặp (hợp đồng, hóa đơn) + net hóa đơn để phân bổ 632."""
	params = {"company": filters.company}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and si.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and si.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	if filters.get("blanket_order"):
		conditions += " and soi.blanket_order = %(blanket_order)s"
		params["blanket_order"] = filters.blanket_order

	return frappe.db.sql(
		"""
		select soi.blanket_order as contract, si.name as invoice,
			max(si.posting_date) as posting_date,
			max(bo.customer) as customer,
			max(ifnull(nullif(bo.customer_name, ''), c.customer_name)) as customer_name,
			sum(sii.base_net_amount) as revenue,
			max(ifnull(si.base_net_total, 0)) as si_net
		from `tabSales Invoice Item` sii
		inner join `tabSales Invoice` si on si.name = sii.parent
		inner join `tabSales Order Item` soi on soi.name = sii.so_detail
		inner join `tabBlanket Order` bo on bo.name = soi.blanket_order
		left join `tabCustomer` c on c.name = bo.customer
		where si.docstatus = 1 and si.company = %(company)s
			and ifnull(soi.blanket_order, '') != ''
			{conditions}
		group by soi.blanket_order, si.name
		order by soi.blanket_order, posting_date, si.name
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def _cogs_by_invoice(company, invoices):
	"""Giá vốn 632 theo hóa đơn từ GL Entry đã ghi sổ."""
	out = {}
	for r in frappe.db.sql(
		"""
		select gl.voucher_no as invoice,
			sum(case when acc.account_number like '632%%' then gl.debit - gl.credit else 0 end) as cogs
		from `tabGL Entry` gl
		inner join `tabAccount` acc on acc.name = gl.account
		where gl.voucher_type = 'Sales Invoice' and gl.voucher_no in %(invoices)s
			and gl.is_cancelled = 0 and gl.company = %(company)s
		group by gl.voucher_no
		""",
		{"invoices": invoices, "company": company},
		as_dict=1,
	):
		out[r.invoice] = flt(r.cogs)
	return out


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	pairs = _fetch_pairs(filters)
	if not pairs:
		return []

	cogs_map = _cogs_by_invoice(filters.company, tuple({p.invoice for p in pairs}))
	detail = cint(filters.get("detail"))

	data = []
	t_rev = t_cogs = 0.0

	def _row(base, rev, cogs):
		profit = rev - cogs
		base.update(
			{
				"revenue": rev,
				"cogs": cogs,
				"profit": profit,
				"margin": (profit / rev * 100) if rev else 0.0,
				"currency": currency,
			}
		)
		return base

	if detail:
		for p in pairs:
			rev = flt(p.revenue)
			si_net = flt(p.si_net)
			cogs = cogs_map.get(p.invoice, 0.0) * (rev / si_net if si_net else 0.0)
			t_rev += rev
			t_cogs += cogs
			data.append(
				_row(
					{
						"contract": p.contract,
						"customer": p.customer,
						"customer_name": p.customer_name,
						"invoice": p.invoice,
						"posting_date": p.posting_date,
					},
					rev,
					cogs,
				)
			)
	else:
		agg = {}
		for p in pairs:
			rev = flt(p.revenue)
			si_net = flt(p.si_net)
			cogs = cogs_map.get(p.invoice, 0.0) * (rev / si_net if si_net else 0.0)
			row = agg.setdefault(
				p.contract,
				{"contract": p.contract, "customer": p.customer, "customer_name": p.customer_name, "rev": 0.0, "cogs": 0.0},
			)
			row["rev"] += rev
			row["cogs"] += cogs
		for contract in sorted(agg.keys()):
			vals = agg[contract]
			t_rev += vals["rev"]
			t_cogs += vals["cogs"]
			data.append(
				_row(
					{"contract": contract, "customer": vals["customer"], "customer_name": vals["customer_name"]},
					flt(vals["rev"]),
					flt(vals["cogs"]),
				)
			)

	total_profit = t_rev - t_cogs
	data.append(
		{
			"customer_name": _("TỔNG CỘNG"),
			"revenue": t_rev,
			"cogs": t_cogs,
			"profit": total_profit,
			"margin": (total_profit / t_rev * 100) if t_rev else 0.0,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
