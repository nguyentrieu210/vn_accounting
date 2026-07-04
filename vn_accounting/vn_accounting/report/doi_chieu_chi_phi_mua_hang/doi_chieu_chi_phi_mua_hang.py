# -*- coding: utf-8 -*-
"""Đối chiếu chi phí mua hàng — MISA_Report_Catalog.md mục 5 "chi phí mua hàng 2 chiều".

MISA có cặp báo cáo đối chiếu chứng từ mua hàng ↔ chứng từ chi phí mua hàng
(phí vận chuyển, bốc dỡ... phân bổ vào giá mua). ERPNext: chứng từ chi phí mua
chuẩn là Landed Cost Voucher (LCV — phân bổ chi phí vào Purchase Receipt/Purchase
Invoice); ngoài ra chi phí mua có thể ghi thẳng dòng dịch vụ trên Purchase Invoice
(expense_account 6xx) hoặc bút toán Journal Entry Nợ 6xx.

2 CHIỀU = 2 ENTRY catalog, cùng report này với filter direction (whitelist):
	direction = purchase → mỗi CHỨNG TỪ MUA (Purchase Invoice docstatus 1 trong kỳ):
		giá trị hàng | chi phí LCV được phân bổ (match receipt_document = PI hoặc
		PR mà PI tham chiếu) | chi phí 6xx ghi thẳng trên PI | tổng chi phí | tỉ lệ CP/giá.
	direction = expense → mỗi CHỨNG TỪ CHI PHÍ trong kỳ:
		LCV (docstatus 1) — tổng chi phí + các chứng từ mua nhận phân bổ;
		dòng PI có expense_account 6xx (hóa đơn dịch vụ chi phí mua);
		dòng Journal Entry Nợ TK 6xx (chi phí ghi tay).
		Cột "Chứng từ mua liên quan": chỉ LCV có link chứng từ mua; PI/JE để trống.

GHI CHÚ mức cơ bản: nhận diện "chi phí mua hàng" ngoài LCV theo TK 6xx
(account_number LIKE '6%'), không tách riêng 6xx nào là chi phí thu mua (1562/611...);
JE không có link chứng từ mua nên chiều expense chỉ liệt kê, không phân bổ được.

v16: toàn bộ tổng hợp bằng frappe.db.sql tham số hóa; direction lấy từ whitelist,
KHÔNG nội suy input người dùng vào SQL. TK 6xx giải theo account_number LIKE
(COA TT99 nhiều TK group — xem _leaf_account trong vn_accounting/api/advance.py).
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

DIRECTIONS = ("purchase", "expense")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	if filters.direction == "purchase":
		return get_purchase_columns(), get_purchase_data(filters)
	return get_expense_columns(), get_expense_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("direction"):
		filters.direction = "purchase"
	if filters.direction not in DIRECTIONS:
		frappe.throw(_("Chiều đối chiếu không hợp lệ: {0}").format(frappe.bold(filters.direction)))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def _date_conditions(filters, params, alias):
	conditions = " and {a}.posting_date <= %(to_date)s".format(a=alias)
	params["to_date"] = filters.to_date
	if filters.get("from_date"):
		conditions += " and {a}.posting_date >= %(from_date)s".format(a=alias)
		params["from_date"] = filters.from_date
	return conditions


# ---------------------------------------------------------------------------
# direction = purchase — theo chứng từ mua hàng
# ---------------------------------------------------------------------------
def get_purchase_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "invoice", "label": _("Chứng từ mua"), "fieldtype": "Link", "options": "Purchase Invoice", "width": 170},
		{"fieldname": "supplier", "label": _("Nhà cung cấp"), "fieldtype": "Link", "options": "Supplier", "width": 150},
		{"fieldname": "supplier_name", "label": _("Tên NCC"), "fieldtype": "Data", "width": 180},
		{"fieldname": "gia_tri_hang", "label": _("Giá trị hàng mua"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "cp_lcv", "label": _("CP phân bổ (LCV)"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "cp_6xx", "label": _("CP 6xx trên chứng từ"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "tong_cp", "label": _("Tổng chi phí mua"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "ty_le", "label": _("Tỉ lệ CP/giá (%)"), "fieldtype": "Percent", "width": 110},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_purchase_invoices(filters):
	params = {"company": filters.company}
	conditions = _date_conditions(filters, params, "pi")
	if filters.get("supplier"):
		conditions += " and pi.supplier = %(supplier)s"
		params["supplier"] = filters.supplier
	return frappe.db.sql(
		"""
		select pi.name, pi.posting_date, pi.supplier, pi.supplier_name,
			pi.base_net_total
		from `tabPurchase Invoice` pi
		where pi.docstatus = 1
			and pi.company = %(company)s
			{conditions}
		order by pi.posting_date asc, pi.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_pi_expense_6xx(pi_names):
	"""{pi: tổng base_net_amount các dòng PI có expense_account 6xx}."""
	if not pi_names:
		return {}
	rows = frappe.db.sql(
		"""
		select pii.parent, sum(pii.base_net_amount) as amount
		from `tabPurchase Invoice Item` pii
		inner join `tabAccount` acc on acc.name = pii.expense_account
		where pii.parent in %(pi_names)s
			and acc.account_number like '6%%'
		group by pii.parent
		""",
		{"pi_names": tuple(pi_names)},
		as_dict=1,
	)
	return {r.parent: flt(r.amount) for r in rows}


def get_pi_receipts(pi_names):
	"""{pi: set(purchase_receipt)} — PR mà các dòng PI tham chiếu (PI lập từ PR)."""
	if not pi_names:
		return {}
	rows = frappe.db.sql(
		"""
		select distinct parent, purchase_receipt
		from `tabPurchase Invoice Item`
		where parent in %(pi_names)s
			and ifnull(purchase_receipt, '') != ''
		""",
		{"pi_names": tuple(pi_names)},
		as_dict=1,
	)
	out = {}
	for r in rows:
		out.setdefault(r.parent, set()).add(r.purchase_receipt)
	return out


def get_lcv_allocation(filters):
	"""{receipt_document: tổng applicable_charges} từ Landed Cost Item của LCV đã ghi sổ."""
	if not frappe.db.table_exists("Landed Cost Voucher"):
		# site không dùng Landed Cost Voucher → chỉ còn chiều 6xx cơ bản
		return {}
	rows = frappe.db.sql(
		"""
		select lci.receipt_document, sum(lci.applicable_charges) as charges
		from `tabLanded Cost Item` lci
		inner join `tabLanded Cost Voucher` lcv on lcv.name = lci.parent
		where lcv.docstatus = 1
			and lcv.company = %(company)s
		group by lci.receipt_document
		""",
		{"company": filters.company},
		as_dict=1,
	)
	return {r.receipt_document: flt(r.charges) for r in rows}


def get_purchase_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	invoices = get_purchase_invoices(filters)
	pi_names = [pi.name for pi in invoices]
	expense_6xx = get_pi_expense_6xx(pi_names)
	pi_receipts = get_pi_receipts(pi_names)
	lcv_alloc = get_lcv_allocation(filters)

	data = []
	tot = {"gia_tri_hang": 0.0, "cp_lcv": 0.0, "cp_6xx": 0.0, "tong_cp": 0.0}
	for pi in invoices:
		# LCV phân bổ: match trực tiếp receipt_document = PI, hoặc PR mà PI tham chiếu
		cp_lcv = flt(lcv_alloc.get(pi.name))
		for pr in pi_receipts.get(pi.name) or ():
			cp_lcv += flt(lcv_alloc.get(pr))
		cp_6xx = flt(expense_6xx.get(pi.name))
		gia_tri = flt(pi.base_net_total)
		tong_cp = cp_lcv + cp_6xx
		data.append(
			{
				"posting_date": pi.posting_date,
				"invoice": pi.name,
				"supplier": pi.supplier,
				"supplier_name": pi.supplier_name,
				"gia_tri_hang": gia_tri,
				"cp_lcv": cp_lcv,
				"cp_6xx": cp_6xx,
				"tong_cp": tong_cp,
				"ty_le": (tong_cp / gia_tri * 100.0) if gia_tri else 0.0,
				"currency": currency,
			}
		)
		tot["gia_tri_hang"] += gia_tri
		tot["cp_lcv"] += cp_lcv
		tot["cp_6xx"] += cp_6xx
		tot["tong_cp"] += tong_cp

	if data:
		data.append(
			{
				"supplier_name": _("TỔNG CỘNG"),
				"gia_tri_hang": tot["gia_tri_hang"],
				"cp_lcv": tot["cp_lcv"],
				"cp_6xx": tot["cp_6xx"],
				"tong_cp": tot["tong_cp"],
				"ty_le": (tot["tong_cp"] / tot["gia_tri_hang"] * 100.0) if tot["gia_tri_hang"] else 0.0,
				"currency": currency,
				"bold": 1,
			}
		)
	return data


# ---------------------------------------------------------------------------
# direction = expense — theo chứng từ chi phí
# ---------------------------------------------------------------------------
def get_expense_columns():
	return [
		{"fieldname": "posting_date", "label": _("Ngày"), "fieldtype": "Date", "width": 100},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 150},
		{
			"fieldname": "voucher_no",
			"label": _("Chứng từ chi phí"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 170,
		},
		{"fieldname": "account", "label": _("TK chi phí"), "fieldtype": "Data", "width": 180},
		{"fieldname": "amount", "label": _("Chi phí mua hàng"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "chung_tu_mua", "label": _("Chứng từ mua liên quan"), "fieldtype": "Data", "width": 280},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]


def get_lcv_rows(filters):
	"""Mỗi LCV 1 dòng: tổng chi phí + danh sách chứng từ mua nhận phân bổ."""
	if not frappe.db.table_exists("Landed Cost Voucher"):
		return []
	params = {"company": filters.company}
	conditions = _date_conditions(filters, params, "lcv")
	vouchers = frappe.db.sql(
		"""
		select lcv.name, lcv.posting_date, sum(lct.base_amount) as amount,
			group_concat(distinct lct.expense_account separator ', ') as accounts
		from `tabLanded Cost Voucher` lcv
		inner join `tabLanded Cost Taxes and Charges` lct
			on lct.parent = lcv.name and lct.parenttype = 'Landed Cost Voucher'
		where lcv.docstatus = 1
			and lcv.company = %(company)s
			{conditions}
		group by lcv.name, lcv.posting_date
		order by lcv.posting_date asc, lcv.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)
	if not vouchers:
		return []
	receipts = frappe.db.sql(
		"""
		select parent, group_concat(distinct receipt_document separator ', ') as docs
		from `tabLanded Cost Purchase Receipt`
		where parent in %(names)s and parenttype = 'Landed Cost Voucher'
		group by parent
		""",
		{"names": tuple(v.name for v in vouchers)},
		as_dict=1,
	)
	receipt_map = {r.parent: r.docs for r in receipts}
	return [
		{
			"posting_date": v.posting_date,
			"voucher_type": "Landed Cost Voucher",
			"voucher_no": v.name,
			"account": v.accounts,
			"amount": flt(v.amount),
			"chung_tu_mua": receipt_map.get(v.name) or "",
		}
		for v in vouchers
	]


def get_pi_6xx_rows(filters):
	"""Dòng PI có expense_account 6xx — hóa đơn dịch vụ chi phí mua, gộp theo PI + TK."""
	params = {"company": filters.company}
	conditions = _date_conditions(filters, params, "pi")
	if filters.get("supplier"):
		conditions += " and pi.supplier = %(supplier)s"
		params["supplier"] = filters.supplier
	return frappe.db.sql(
		"""
		select pi.posting_date, 'Purchase Invoice' as voucher_type, pi.name as voucher_no,
			pii.expense_account as account, sum(pii.base_net_amount) as amount,
			'' as chung_tu_mua
		from `tabPurchase Invoice Item` pii
		inner join `tabPurchase Invoice` pi on pi.name = pii.parent
		inner join `tabAccount` acc on acc.name = pii.expense_account
		where pi.docstatus = 1
			and pi.company = %(company)s
			and acc.account_number like '6%%'
			{conditions}
		group by pi.name, pii.expense_account, pi.posting_date
		order by pi.posting_date asc, pi.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_je_6xx_rows(filters):
	"""Dòng Journal Entry Nợ TK 6xx — chi phí mua ghi tay (không link chứng từ mua)."""
	params = {"company": filters.company}
	conditions = _date_conditions(filters, params, "je")
	return frappe.db.sql(
		"""
		select je.posting_date, 'Journal Entry' as voucher_type, je.name as voucher_no,
			jea.account, sum(jea.debit) as amount, '' as chung_tu_mua
		from `tabJournal Entry Account` jea
		inner join `tabJournal Entry` je on je.name = jea.parent
		inner join `tabAccount` acc on acc.name = jea.account
		where je.docstatus = 1
			and je.company = %(company)s
			and acc.account_number like '6%%'
			and jea.debit > 0
			{conditions}
		group by je.name, jea.account, je.posting_date
		order by je.posting_date asc, je.name asc
		""".format(conditions=conditions),
		params,
		as_dict=1,
	)


def get_expense_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	rows = get_lcv_rows(filters) + [dict(r) for r in get_pi_6xx_rows(filters)] + [
		dict(r) for r in get_je_6xx_rows(filters)
	]
	rows.sort(key=lambda r: (str(r.get("posting_date") or ""), str(r.get("voucher_no") or "")))

	data = []
	total = 0.0
	for r in rows:
		r["amount"] = flt(r.get("amount"))
		r["currency"] = currency
		total += r["amount"]
		data.append(r)

	if data:
		data.append(
			{
				"account": _("TỔNG CỘNG"),
				"amount": total,
				"currency": currency,
				"bold": 1,
			}
		)
	return data
