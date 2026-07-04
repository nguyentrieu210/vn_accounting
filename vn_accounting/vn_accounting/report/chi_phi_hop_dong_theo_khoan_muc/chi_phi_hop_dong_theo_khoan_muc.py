# -*- coding: utf-8 -*-
"""Chi phí hợp đồng theo khoản mục — MISA mục 6 "Theo HỢP ĐỒNG: CP HĐ theo
khoản mục" (+ "chi theo HĐ").

GHI CHÚ NGUỒN DỮ LIỆU (quan trọng): app KHÔNG có Accounting Dimension "Hợp đồng"
trên GL (setup/dimensions.py chỉ có Khoản mục chi phí / Đối tượng THCP / Mã thống
kê) → chi phí gắn về hợp đồng qua CHUỖI CHỨNG TỪ Blanket Order:
	- HĐ bán:  Sales Order Item.blanket_order → Sales Invoice (so_detail);
	- HĐ mua:  Purchase Order Item.blanket_order → Purchase Invoice (po_detail).
Chi phí = GL Entry các TK loại 6 (account_number like '6%' — gồm 632 giá vốn,
641/6421 bán hàng, 642/6422 QLDN, 635...) của các voucher trong chuỗi, nhóm theo
(hợp đồng × Khoản mục chi phí — dimension vietnam_expense_item trên GL Entry).

Voucher gộp nhiều hợp đồng/dòng ngoài hợp đồng → chi phí PHÂN BỔ theo tỷ trọng
giá trị (base_net_amount phần hợp đồng / base_net_total voucher).

Chi phí KHÔNG đi qua chuỗi (Journal Entry lương, khấu hao, chi phí chung...)
không gắn được hợp đồng nên KHÔNG có trong báo cáo — đây là giới hạn khi chưa có
dimension hợp đồng trên GL.

Site chưa migrate dimension (GL Entry thiếu cột vietnam_expense_item) → nhóm
toàn bộ vào "(Chưa gán khoản mục)" thay vì nổ SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if filters.get("from_date") and filters.get("to_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "contract", "label": _("Hợp đồng"), "fieldtype": "Link", "options": "Blanket Order", "width": 160},
		{"fieldname": "bo_type", "label": _("Loại HĐ"), "fieldtype": "Data", "width": 100},
		{"fieldname": "expense_item", "label": _("Khoản mục chi phí"), "fieldtype": "Link", "options": "Vietnam Expense Item", "width": 180},
		{"fieldname": "expense_item_label", "label": _("Tên khoản mục"), "fieldtype": "Data", "width": 180},
		{"fieldname": "chi_phi", "label": _("Chi phí (TK loại 6)"), "fieldtype": "Currency", "options": "currency", "width": 160},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def _voucher_weights(filters):
	"""Map (voucher_type, voucher_no) → list[(contract, bo_type_label, weight)].

	weight = tỷ trọng giá trị hợp đồng trong voucher (base_net_amount phần HĐ /
	base_net_total voucher) — dùng phân bổ chi phí GL của voucher về hợp đồng.
	"""
	params = {"company": filters.company}
	date_cond = ""
	if filters.get("from_date"):
		date_cond += " and inv.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		date_cond += " and inv.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date
	bo_cond = ""
	if filters.get("blanket_order"):
		bo_cond = " and oi.blanket_order = %(blanket_order)s"
		params["blanket_order"] = filters.blanket_order

	weights = {}

	def _collect(sql, voucher_type, bo_label):
		for r in frappe.db.sql(sql.format(date_cond=date_cond, bo_cond=bo_cond), params, as_dict=1):
			net = flt(r.voucher_net)
			w = (flt(r.amount) / net) if net else 0.0
			weights.setdefault((voucher_type, r.voucher_no), []).append((r.contract, bo_label, w))

	# HĐ bán — Sales Invoice trong chuỗi
	_collect(
		"""
		select oi.blanket_order as contract, inv.name as voucher_no,
			sum(ii.base_net_amount) as amount, max(ifnull(inv.base_net_total, 0)) as voucher_net
		from `tabSales Invoice Item` ii
		inner join `tabSales Invoice` inv on inv.name = ii.parent
		inner join `tabSales Order Item` oi on oi.name = ii.so_detail
		where inv.docstatus = 1 and inv.company = %(company)s
			and ifnull(oi.blanket_order, '') != '' {date_cond} {bo_cond}
		group by oi.blanket_order, inv.name
		""",
		"Sales Invoice",
		_("Bán"),
	)
	# HĐ mua — Purchase Invoice trong chuỗi
	_collect(
		"""
		select oi.blanket_order as contract, inv.name as voucher_no,
			sum(ii.base_net_amount) as amount, max(ifnull(inv.base_net_total, 0)) as voucher_net
		from `tabPurchase Invoice Item` ii
		inner join `tabPurchase Invoice` inv on inv.name = ii.parent
		inner join `tabPurchase Order Item` oi on oi.name = ii.po_detail
		where inv.docstatus = 1 and inv.company = %(company)s
			and ifnull(oi.blanket_order, '') != '' {date_cond} {bo_cond}
		group by oi.blanket_order, inv.name
		""",
		"Purchase Invoice",
		_("Mua"),
	)
	return weights


def _expense_rows(company, voucher_type, vouchers):
	"""GL chi phí (TK loại 6) theo voucher × khoản mục chi phí (dimension KMCP)."""
	# Cột dimension là Custom Field do Accounting Dimension tạo — site chưa migrate
	# thì fallback NULL (nhóm 'Chưa gán khoản mục') thay vì nổ Unknown column.
	kmcp_expr = (
		"gl.vietnam_expense_item"
		if frappe.db.has_column("GL Entry", "vietnam_expense_item")
		else "NULL"
	)
	return frappe.db.sql(
		"""
		select gl.voucher_no as voucher_no, {kmcp} as expense_item,
			sum(gl.debit - gl.credit) as amount
		from `tabGL Entry` gl
		inner join `tabAccount` acc on acc.name = gl.account
		where gl.voucher_type = %(voucher_type)s and gl.voucher_no in %(vouchers)s
			and gl.is_cancelled = 0 and gl.company = %(company)s
			and acc.account_number like '6%%'
		group by gl.voucher_no, expense_item
		""".format(kmcp=kmcp_expr),
		{"voucher_type": voucher_type, "vouchers": vouchers, "company": company},
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	weights = _voucher_weights(filters)
	if not weights:
		return []

	# Gom voucher theo loại để query GL 1 lần / loại
	by_type = {}
	for (vtype, vno) in weights:
		by_type.setdefault(vtype, []).append(vno)

	# (contract, bo_label, expense_item) → chi phí phân bổ
	agg = {}
	for vtype, vouchers in by_type.items():
		for r in _expense_rows(filters.company, vtype, tuple(vouchers)):
			for contract, bo_label, w in weights.get((vtype, r.voucher_no), []):
				key = (contract, bo_label, r.expense_item or None)
				agg[key] = agg.get(key, 0.0) + flt(r.amount) * w

	data = []
	total = 0.0
	for (contract, bo_label, expense_item) in sorted(agg.keys(), key=lambda k: (k[0], k[2] or "")):
		amount = agg[(contract, bo_label, expense_item)]
		if abs(amount) < 0.005:
			continue
		data.append(
			{
				"contract": contract,
				"bo_type": bo_label,
				"expense_item": expense_item,
				"expense_item_label": expense_item or _("(Chưa gán khoản mục)"),
				"chi_phi": amount,
				"currency": currency,
			}
		)
		total += amount

	if data:
		data.append(
			{
				"expense_item_label": _("TỔNG CỘNG"),
				"chi_phi": total,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
