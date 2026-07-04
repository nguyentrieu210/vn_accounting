# -*- coding: utf-8 -*-
"""Tổng hợp mua hàng theo trục — REPORT ENGINE THAM SỐ HÓA TRỤC cho MUA HÀNG.

Nguồn BA: docs/MISA_Report_Catalog.md mục 5 "Mua hàng" (nhóm "Theo NCC-mặt hàng").
1 report phủ nhiều báo cáo MISA nhờ filter `axis` (+ `group_by_second` tùy chọn):
- axis=item                       → TH mua hàng theo mặt hàng
- axis=item + second=supplier     → TH mua hàng theo mặt hàng + NCC
- axis=supplier                   → TH mua hàng theo NCC
- axis=supplier + second=item     → TH mua theo NCC, chi tiết mặt hàng
- axis=item_group / supplier_group → TH mua theo nhóm hàng / nhóm NCC

Nguồn số liệu: `tabPurchase Invoice Item` join `tabPurchase Invoice` docstatus = 1
trong kỳ from_date..to_date (GỒM hóa đơn trả lại is_return = 1 — qty/amount âm
tự nhiên nên tự trừ khỏi tổng). supplier_group join từ `tabSupplier`.

Cột: <Trục> | (Trục 2) | Số lượng | Giá trị mua (base_net_amount) | Thuế GTGT đầu vào
| Tổng cộng. Dòng TỔNG CỘNG cuối bảng.

LƯU Ý cột "Thuế GTGT đầu vào": ƯỚC THEO TỈ LỆ — phân bổ base_total_taxes_and_charges
của từng hóa đơn theo tỉ trọng base_net_amount của dòng hàng trên base_net_total
(chính xác tuyệt đối khi cả hóa đơn 1 thuế suất; xấp xỉ khi 1 hóa đơn trộn nhiều
thuế suất). Nhất quán với Bang Ke Hoa Don Hang Hoa Mua Vao (coi toàn bộ
taxes_and_charges là thuế GTGT).

SQL tham số hóa: biểu thức trục CHỈ lấy từ whitelist AXES — không bao giờ nối chuỗi
filter của user vào SQL (Frappe v16 chặn aggregate trong fields của get_all nên
dùng frappe.db.sql với %(param)s).
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

# Whitelist trục tổng hợp — key = giá trị filter, expr/name_expr là SQL cố định.
AXES = {
	"item": {
		"expr": "pii.item_code",
		"name_expr": "max(pii.item_name)",
		"label": "Mã hàng",
		"name_label": "Tên hàng",
		"options": "Item",
	},
	"item_group": {
		"expr": "pii.item_group",
		"name_expr": None,
		"label": "Nhóm hàng",
		"options": "Item Group",
	},
	"supplier": {
		"expr": "pi.supplier",
		"name_expr": "max(pi.supplier_name)",
		"label": "Nhà cung cấp",
		"name_label": "Tên NCC",
		"options": "Supplier",
	},
	"supplier_group": {
		"expr": "sup.supplier_group",
		"name_expr": None,
		"label": "Nhóm NCC",
		"options": "Supplier Group",
	},
}

# Trục 2 chỉ cho phép supplier | item (hoặc rỗng)
SECOND_AXES = ("supplier", "item")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(filters), get_data(filters)


def validate_filters(filters):
	if not filters.get("company"):
		frappe.throw(_("Vui lòng chọn Công ty"))
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))

	if not filters.get("axis"):
		filters.axis = "item"
	if filters.axis not in AXES:
		frappe.throw(_("Trục tổng hợp không hợp lệ: {0}").format(frappe.bold(filters.axis)))

	second = filters.get("group_by_second") or ""
	if second and second not in SECOND_AXES:
		frappe.throw(_("Trục 2 không hợp lệ: {0}").format(frappe.bold(second)))
	# Trục 2 trùng trục chính → bỏ qua (vô nghĩa)
	if second == filters.axis:
		second = ""
	filters.group_by_second = second


def get_columns(filters):
	axis = AXES[filters.axis]
	second = AXES.get(filters.group_by_second) if filters.get("group_by_second") else None

	columns = [
		{
			"fieldname": "axis_value",
			"label": _(axis["label"]),
			"fieldtype": "Link",
			"options": axis["options"],
			"width": 180,
		}
	]
	if axis.get("name_expr"):
		columns.append(
			{"fieldname": "axis_name", "label": _(axis["name_label"]), "fieldtype": "Data", "width": 220}
		)
	if second:
		columns.append(
			{
				"fieldname": "second_value",
				"label": _(second["label"]),
				"fieldtype": "Link",
				"options": second["options"],
				"width": 170,
			}
		)
		if second.get("name_expr"):
			columns.append(
				{"fieldname": "second_name", "label": _(second["name_label"]), "fieldtype": "Data", "width": 200}
			)

	columns += [
		{"fieldname": "qty", "label": _("Số lượng"), "fieldtype": "Float", "width": 110},
		{"fieldname": "amount", "label": _("Giá trị mua"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "vat", "label": _("Thuế GTGT đầu vào"), "fieldtype": "Currency", "options": "currency", "width": 140},
		{"fieldname": "total", "label": _("Tổng cộng"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_rows(filters):
	axis = AXES[filters.axis]
	second = AXES.get(filters.group_by_second) if filters.get("group_by_second") else None

	select_parts = ["{expr} as axis_value".format(expr=axis["expr"])]
	group_parts = [axis["expr"]]
	if axis.get("name_expr"):
		select_parts.append("{expr} as axis_name".format(expr=axis["name_expr"]))
	if second:
		select_parts.append("{expr} as second_value".format(expr=second["expr"]))
		group_parts.append(second["expr"])
		if second.get("name_expr"):
			select_parts.append("{expr} as second_name".format(expr=second["name_expr"]))

	select_parts += [
		"sum(pii.qty) as qty",
		"sum(pii.base_net_amount) as amount",
		# Thuế GTGT đầu vào ƯỚC THEO TỈ LỆ thành tiền dòng hàng / tổng hóa đơn
		"""sum(case when ifnull(pi.base_net_total, 0) = 0 then 0
			else pii.base_net_amount * ifnull(pi.base_total_taxes_and_charges, 0) / pi.base_net_total
		end) as vat""",
	]

	params = {"company": filters.company}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and pi.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date
	if filters.get("to_date"):
		conditions += " and pi.posting_date <= %(to_date)s"
		params["to_date"] = filters.to_date

	joins = "inner join `tabPurchase Invoice` pi on pi.name = pii.parent"
	if any(part.startswith("sup.") for part in group_parts):
		joins += " left join `tabSupplier` sup on sup.name = pi.supplier"

	return frappe.db.sql(
		"""
		select {select_parts}
		from `tabPurchase Invoice Item` pii
		{joins}
		where pi.docstatus = 1
			and pi.company = %(company)s
			{conditions}
		group by {group_parts}
		order by axis_value asc{second_order}
		""".format(
			select_parts=", ".join(select_parts),
			joins=joins,
			conditions=conditions,
			group_parts=", ".join(group_parts),
			second_order=", second_value asc" if second else "",
		),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	axis = AXES[filters.axis]
	rows = get_rows(filters)

	data = []
	t_qty = t_amount = t_vat = 0.0
	for row in rows:
		qty = flt(row.qty)
		amount = flt(row.amount)
		vat = flt(row.vat)
		t_qty += qty
		t_amount += amount
		t_vat += vat
		out = {
			"axis_value": row.axis_value,
			"qty": qty,
			"amount": amount,
			"vat": vat,
			"total": amount + vat,
			"currency": currency,
		}
		if "axis_name" in row:
			out["axis_name"] = row.axis_name
		if "second_value" in row:
			out["second_value"] = row.second_value
		if "second_name" in row:
			out["second_name"] = row.second_name
		data.append(out)

	# Dòng tổng cuối — nhãn đặt vào cột Data nếu trục có cột tên, không thì cột trục
	label_field = "axis_name" if axis.get("name_expr") else "axis_value"
	data.append(
		{
			label_field: _("TỔNG CỘNG"),
			"qty": t_qty,
			"amount": t_amount,
			"vat": t_vat,
			"total": t_amount + t_vat,
			"currency": currency,
			"bold": 1,
		}
	)
	return data
