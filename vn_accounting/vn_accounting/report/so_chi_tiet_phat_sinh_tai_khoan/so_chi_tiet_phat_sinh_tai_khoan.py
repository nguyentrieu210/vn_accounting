# -*- coding: utf-8 -*-
"""Sổ chi tiết phát sinh tài khoản — CHỈ PHÁT SINH trong kỳ, KHÔNG số dư.

Tương đương MISA "Sổ chi tiết phát sinh tài khoản" (catalog mục 13 — Sổ sách),
khác Sổ cái/S38 ở chỗ không có dư đầu/dư cuối — chỉ liệt kê bút toán.

Trục nhóm tùy chọn (axis) phủ thêm 2 mẫu MISA "Chi tiết phát sinh TK theo đơn
vị / theo khoản mục chi phí" (catalog mục 13 — Chi phí-lãi lỗ):
	axis = ""            → sổ phẳng, từng bút toán theo thời gian
	axis = cost_center   → nhóm theo Đơn vị (dòng tổng nhóm + bút toán indent)
	axis = expense_item  → nhóm theo Khoản mục chi phí (dimension GL Entry)

Nguồn: GL Entry (is_cancelled = 0) của 1 tài khoản (filter account bắt buộc).
Cột `against` của GL hiển thị làm "TK/đối tượng đối ứng" (chuỗi tham khảo do
ERPNext gộp — không dùng để cộng số).

v16: frappe.db.sql tham số hóa; biểu thức trục lấy từ whitelist AXES — KHÔNG
nội suy input người dùng vào SQL. Trục dimension kiểm has_column trước.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

AXES = {
	"cost_center": {
		"label": "Đơn vị",
		"key_expr": "gle.cost_center",
		"fieldtype": "Link",
		"options": "Cost Center",
		"column": None,
	},
	"expense_item": {
		"label": "Khoản mục chi phí",
		"key_expr": "gle.vietnam_expense_item",
		"fieldtype": "Link",
		"options": "Vietnam Expense Item",
		"column": "vietnam_expense_item",
	},
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("account"):
		frappe.throw(_("Vui lòng chọn Tài khoản"))
	acc_company = frappe.db.get_value("Account", filters.account, "company")
	if not acc_company:
		frappe.throw(_("Tài khoản {0} không tồn tại.").format(frappe.bold(filters.account)))
	if acc_company != filters.company:
		frappe.throw(
			_("Tài khoản {0} không thuộc công ty {1}.").format(
				frappe.bold(filters.account), frappe.bold(filters.company)
			)
		)
	axis = filters.get("axis")
	if axis and axis not in AXES:
		frappe.throw(_("Trục nhóm không hợp lệ: {0}").format(frappe.bold(axis)))
	if axis:
		column = AXES[axis]["column"]
		if column and not frappe.db.has_column("GL Entry", column):
			frappe.throw(
				_(
					"Chiều phân tích {0} chưa được khởi tạo trên sổ cái (Accounting Dimension) — chạy migrate/setup dimensions trước."
				).format(frappe.bold(_(AXES[axis]["label"])))
			)
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def get_columns(filters):
	columns = []
	axis = AXES.get(filters.get("axis"))
	if axis:
		columns.append(
			{
				"fieldname": "axis_key",
				"label": _(axis["label"]),
				"fieldtype": axis["fieldtype"],
				"options": axis["options"],
				"width": 200,
			}
		)
	columns += [
		{"fieldname": "posting_date", "label": _("Ngày hạch toán"), "fieldtype": "Date", "width": 110},
		{"fieldname": "voucher_type", "label": _("Loại chứng từ"), "fieldtype": "Data", "width": 140},
		{
			"fieldname": "voucher_no",
			"label": _("Số chứng từ"),
			"fieldtype": "Dynamic Link",
			"options": "voucher_type",
			"width": 160,
		},
		{"fieldname": "against", "label": _("Đối ứng"), "fieldtype": "Data", "width": 180},
		{"fieldname": "remarks", "label": _("Diễn giải"), "fieldtype": "Data", "width": 220},
		{"fieldname": "ps_no", "label": _("Phát sinh Nợ"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "ps_co", "label": _("Phát sinh Có"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_rows(filters):
	axis = AXES.get(filters.get("axis"))
	select_axis = ""
	order_by = "gle.posting_date, gle.voucher_no"
	if axis:
		select_axis = "{expr} as axis_key,".format(expr=axis["key_expr"])
		order_by = "axis_key, " + order_by

	params = {
		"company": filters.company,
		"account": filters.account,
		"to_date": filters.to_date,
	}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and gle.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date

	return frappe.db.sql(
		"""
		select {select_axis} gle.posting_date, gle.voucher_type, gle.voucher_no,
			gle.against, gle.remarks, gle.debit as ps_no, gle.credit as ps_co
		from `tabGL Entry` gle
		where gle.company = %(company)s
			and gle.account = %(account)s
			and gle.is_cancelled = 0
			and gle.posting_date <= %(to_date)s
			{conditions}
		order by {order_by}
		""".format(select_axis=select_axis, conditions=conditions, order_by=order_by),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	grouped = bool(filters.get("axis"))
	rows = get_rows(filters)

	data = []
	tot_no = tot_co = 0.0

	if not grouped:
		for r in rows:
			data.append(_line(r, currency))
			tot_no += flt(r.ps_no)
			tot_co += flt(r.ps_co)
	else:
		# gom theo giá trị trục — dòng tổng nhóm (bold) + bút toán indent 1
		groups = {}
		order = []
		for r in rows:
			key = r.axis_key
			if key not in groups:
				groups[key] = []
				order.append(key)
			groups[key].append(r)
		for key in order:
			lines = groups[key]
			g_no = sum(flt(r.ps_no) for r in lines)
			g_co = sum(flt(r.ps_co) for r in lines)
			data.append(
				{
					"axis_key": key or _("(Chưa gán)"),
					"ps_no": g_no,
					"ps_co": g_co,
					"currency": currency,
					"bold": 1,
					"indent": 0,
				}
			)
			for r in lines:
				line = _line(r, currency)
				line["indent"] = 1
				data.append(line)
			tot_no += g_no
			tot_co += g_co

	if data:
		total_row = {
			"remarks": _("TỔNG CỘNG"),
			"ps_no": tot_no,
			"ps_co": tot_co,
			"currency": currency,
			"bold": 1,
		}
		data.append(total_row)
	return data


def _line(r, currency):
	return {
		"posting_date": r.posting_date,
		"voucher_type": r.voucher_type,
		"voucher_no": r.voucher_no,
		"against": r.against,
		"remarks": r.remarks,
		"ps_no": flt(r.ps_no) or None,
		"ps_co": flt(r.ps_co) or None,
		"currency": currency,
	}
