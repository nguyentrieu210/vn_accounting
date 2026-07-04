# -*- coding: utf-8 -*-
"""Tổng hợp bán hàng theo trục — REPORT ENGINE THAM SỐ HÓA TRỤC cho phân hệ Bán hàng.

Một Script Report phủ cả loạt báo cáo MISA "Tổng hợp bán hàng theo <trục>"
(MISA_Report_Catalog.md mục 6 — Theo KH-mặt hàng):
	axis = item            → TH bán hàng theo Mặt hàng
	axis = item_group      → TH bán hàng theo Nhóm hàng
	axis = customer        → TH bán hàng theo Khách hàng
	axis = customer_group  → TH bán hàng theo Nhóm khách hàng
	axis = territory       → TH bán hàng theo Địa phương
	axis = sales_person    → TH bán hàng theo Nhân viên bán hàng
	axis = sales_order     → TH bán hàng theo Đơn hàng (SI Item.sales_order;
	                          hóa đơn bán không qua ĐĐH gom vào nhóm khóa rỗng)
	axis = project         → TH bán hàng theo Công trình (ưu tiên SI Item.project,
	                          fallback SI.project — cả 2 là field chuẩn ERPNext)
	axis = marketplace     → TH bán hàng theo Sàn TMĐT (SI.vn_marketplace — custom
	                          field Select do setup/fields_buy_sell.py tạo)
	axis = statistics      → TH bán hàng theo Mã thống kê (dimension Vietnam
	                          Statistic Code, fieldname vietnam_statistic_code do
	                          setup/dimensions.py tạo trên SI Item + SI; ưu tiên
	                          dòng hàng, fallback header)
Trục marketplace/statistics dựa trên CUSTOM FIELD — khai báo "requires" (doctype,
column) trong AXES; validate_filters kiểm tra cột tồn tại trước khi chạy SQL để
site chưa cài custom field nhận lỗi rõ ràng thay vì lỗi SQL thô.
Trục phụ group_by_second = customer | item cho mẫu "theo mặt hàng VÀ khách hàng"
(hoặc "theo khách hàng VÀ mặt hàng"); trùng trục chính thì bỏ qua.

Nguồn: `tabSales Invoice Item` join `tabSales Invoice` (docstatus = 1, company,
posting_date trong kỳ). Hóa đơn TRẢ LẠI (is_return = 1) được bao gồm — qty/amount
âm nên tự làm GIẢM doanh thu, không cần xử lý riêng.

Cột đo lường (quy về đồng tiền sổ sách — base currency):
	Số lượng        = sum(qty)
	Chiết khấu      = sum(discount_amount × qty × conversion_rate)
	                  (discount_amount của ERPNext là chiết khấu TRÊN MỖI ĐƠN VỊ,
	                  rate = price_list_rate − discount_amount)
	Doanh thu thuần = sum(base_amount) — sau chiết khấu dòng, đã gồm âm trả hàng
	Doanh số        = Doanh thu thuần + Chiết khấu (doanh số trước chiết khấu dòng)
	Thuế GTGT       = phân bổ thuế cả hóa đơn theo tỉ lệ base_amount/base_net_total.
	                  GHI CHÚ đơn giản hóa: hóa đơn nhiều mức thuế suất thì số thuế
	                  từng trục là số PHÂN BỔ theo doanh thu, không phải thuế đích
	                  danh của từng dòng hàng.

Trục sales_person: join bảng con `tabSales Team` (parenttype = 'Sales Invoice');
hóa đơn KHÔNG gán sales team bị bỏ qua (inner join); số liệu nhân theo
allocated_percentage của từng nhân viên (mặc định 100 nếu bỏ trống).

Trục territory: ưu tiên territory ghi trên hóa đơn, fallback territory của Customer.

v16 chặn aggregate trong fields của frappe.get_all → toàn bộ tổng hợp dùng
frappe.db.sql tham số hóa; biểu thức trục lấy từ whitelist AXES/SECOND_AXES,
KHÔNG BAO GIỜ nội suy input người dùng vào SQL.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

# Whitelist trục chính — key = giá trị filter `axis` (biểu thức SQL cố định, an toàn)
AXES = {
	"item": {
		"label": "Mặt hàng",
		"name_label": "Tên hàng",
		"key_expr": "sii.item_code",
		"name_expr": "sii.item_name",
		"fieldtype": "Link",
		"options": "Item",
	},
	"item_group": {
		"label": "Nhóm hàng",
		"name_label": None,
		"key_expr": "sii.item_group",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Item Group",
	},
	"customer": {
		"label": "Khách hàng",
		"name_label": "Tên khách hàng",
		"key_expr": "si.customer",
		"name_expr": "si.customer_name",
		"fieldtype": "Link",
		"options": "Customer",
	},
	"customer_group": {
		"label": "Nhóm khách hàng",
		"name_label": None,
		"key_expr": "cust.customer_group",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Customer Group",
	},
	"territory": {
		"label": "Địa phương",
		"name_label": None,
		"key_expr": "ifnull(nullif(si.territory, ''), cust.territory)",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Territory",
	},
	"sales_person": {
		"label": "Nhân viên bán hàng",
		"name_label": None,
		"key_expr": "st.sales_person",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Sales Person",
	},
	"sales_order": {
		"label": "Đơn hàng",
		"name_label": None,
		"key_expr": "sii.sales_order",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Sales Order",
	},
	"project": {
		"label": "Công trình",
		"name_label": None,
		# SI Item.project (field chuẩn ERPNext trên dòng hàng) ưu tiên, fallback SI.project
		"key_expr": "ifnull(nullif(sii.project, ''), si.project)",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Project",
	},
	"marketplace": {
		"label": "Sàn TMĐT",
		"name_label": None,
		"key_expr": "si.vn_marketplace",
		"name_expr": None,
		"fieldtype": "Data",
		"options": None,
		# custom field — kiểm tra cột tồn tại trước khi chạy SQL
		"requires": [("Sales Invoice", "vn_marketplace")],
	},
	"statistics": {
		"label": "Mã thống kê",
		"name_label": None,
		# dimension Vietnam Statistic Code trên dòng hàng ưu tiên, fallback header
		"key_expr": "ifnull(nullif(sii.vietnam_statistic_code, ''), si.vietnam_statistic_code)",
		"name_expr": None,
		"fieldtype": "Link",
		"options": "Vietnam Statistic Code",
		"requires": [
			("Sales Invoice Item", "vietnam_statistic_code"),
			("Sales Invoice", "vietnam_statistic_code"),
		],
	},
}

# Whitelist trục phụ (group_by_second)
SECOND_AXES = {
	"customer": {
		"label": "Khách hàng",
		"name_label": "Tên khách hàng",
		"key_expr": "si.customer",
		"name_expr": "si.customer_name",
		"fieldtype": "Link",
		"options": "Customer",
	},
	"item": {
		"label": "Mặt hàng",
		"name_label": "Tên hàng",
		"key_expr": "sii.item_code",
		"name_expr": "sii.item_name",
		"fieldtype": "Link",
		"options": "Item",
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
		filters.axis = "item"
	if filters.axis not in AXES:
		frappe.throw(_("Trục tổng hợp không hợp lệ: {0}").format(frappe.bold(filters.axis)))
	# Trục dựa trên custom field (marketplace/statistics) — site chưa cài field
	# thì báo lỗi rõ ràng thay vì lỗi SQL "unknown column"
	for doctype, column in AXES[filters.axis].get("requires") or []:
		if not frappe.db.has_column(doctype, column):
			frappe.throw(
				_("Trục {0} cần custom field {1}.{2} — chạy lại thiết lập app (bench migrate) trước.").format(
					frappe.bold(AXES[filters.axis]["label"]), doctype, column
				)
			)
	second = filters.get("group_by_second")
	if second and second not in SECOND_AXES:
		frappe.throw(_("Trục phụ không hợp lệ: {0}").format(frappe.bold(second)))
	if second == filters.axis:
		# trùng trục chính → vô nghĩa, bỏ qua trục phụ
		filters.group_by_second = None
	if not filters.get("to_date"):
		filters.to_date = nowdate()
	if filters.get("from_date") and getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("Từ ngày không được lớn hơn Đến ngày"))


def _second_axis(filters):
	second = filters.get("group_by_second")
	return SECOND_AXES.get(second) if second else None


def get_columns(filters):
	axis = AXES[filters.axis]
	second = _second_axis(filters)

	axis_col = {
		"fieldname": "axis_key",
		"label": _(axis["label"]),
		"fieldtype": axis["fieldtype"],
		"width": 180,
	}
	if axis["options"]:
		# trục marketplace là Select/Data — không có options Link
		axis_col["options"] = axis["options"]
	columns = [axis_col]
	if axis["name_expr"]:
		columns.append(
			{"fieldname": "axis_name", "label": _(axis["name_label"]), "fieldtype": "Data", "width": 200}
		)
	if second:
		columns.append(
			{
				"fieldname": "axis2_key",
				"label": _(second["label"]),
				"fieldtype": second["fieldtype"],
				"options": second["options"],
				"width": 180,
			}
		)
		if second["name_expr"]:
			columns.append(
				{"fieldname": "axis2_name", "label": _(second["name_label"]), "fieldtype": "Data", "width": 200}
			)

	columns += [
		{"fieldname": "qty", "label": _("Số lượng"), "fieldtype": "Float", "width": 100},
		{"fieldname": "doanh_so", "label": _("Doanh số"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "chiet_khau", "label": _("Chiết khấu"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "thue", "label": _("Thuế GTGT"), "fieldtype": "Currency", "options": "currency", "width": 130},
		{"fieldname": "doanh_thu_thuan", "label": _("Doanh thu thuần"), "fieldtype": "Currency", "options": "currency", "width": 150},
		{"fieldname": "currency", "label": _("Tiền tệ"), "fieldtype": "Link", "options": "Currency", "width": 70, "hidden": 1},
	]
	return columns


def get_rows(filters):
	"""Query tổng hợp — GROUP BY theo biểu thức trục (whitelist), tham số hóa giá trị."""
	axis = AXES[filters.axis]
	second = _second_axis(filters)

	joins = [
		"inner join `tabSales Invoice` si on si.name = sii.parent",
		# Customer luôn join: nhóm KH + fallback địa phương lấy từ danh mục Khách hàng
		"left join `tabCustomer` cust on cust.name = si.customer",
	]
	weight = "1"
	if filters.axis == "sales_person":
		joins.append(
			"inner join `tabSales Team` st on st.parent = si.name and st.parenttype = 'Sales Invoice'"
		)
		# phân bổ số liệu theo % của từng NV; hóa đơn không có sales team đã bị inner join loại
		weight = "(ifnull(nullif(st.allocated_percentage, 0), 100) / 100)"

	select_parts = ["{key} as axis_key".format(key=axis["key_expr"])]
	group_by = [axis["key_expr"]]
	order_by = ["axis_key"]
	if axis["name_expr"]:
		select_parts.append("max({name}) as axis_name".format(name=axis["name_expr"]))
	if second:
		select_parts.append("{key} as axis2_key".format(key=second["key_expr"]))
		group_by.append(second["key_expr"])
		order_by.append("axis2_key")
		if second["name_expr"]:
			select_parts.append("max({name}) as axis2_name".format(name=second["name_expr"]))

	select_parts += [
		"sum(sii.qty * {w}) as qty".format(w=weight),
		"sum(sii.base_amount * {w}) as net_amount".format(w=weight),
		"sum(ifnull(sii.discount_amount, 0) * sii.qty * ifnull(si.conversion_rate, 1) * {w}) as discount".format(w=weight),
		# thuế phân bổ theo tỉ trọng doanh thu dòng / net hóa đơn (nullif né chia 0)
		"sum(sii.base_amount / nullif(si.base_net_total, 0) * ifnull(si.base_total_taxes_and_charges, 0) * {w}) as tax".format(w=weight),
	]

	params = {"company": filters.company, "to_date": filters.to_date}
	conditions = ""
	if filters.get("from_date"):
		conditions += " and si.posting_date >= %(from_date)s"
		params["from_date"] = filters.from_date

	return frappe.db.sql(
		"""
		select {select_parts}
		from `tabSales Invoice Item` sii
		{joins}
		where si.docstatus = 1
			and si.company = %(company)s
			and si.posting_date <= %(to_date)s
			{conditions}
		group by {group_by}
		order by {order_by}
		""".format(
			select_parts=", ".join(select_parts),
			joins="\n\t\t".join(joins),
			conditions=conditions,
			group_by=", ".join(group_by),
			order_by=", ".join(order_by),
		),
		params,
		as_dict=1,
	)


def get_data(filters):
	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	axis = AXES[filters.axis]
	rows = get_rows(filters)

	data = []
	tot = {"qty": 0.0, "doanh_so": 0.0, "chiet_khau": 0.0, "thue": 0.0, "doanh_thu_thuan": 0.0}
	for r in rows:
		net = flt(r.net_amount)
		discount = flt(r.discount)
		tax = flt(r.tax)
		row = {
			"axis_key": r.axis_key,
			"axis_name": r.get("axis_name"),
			"axis2_key": r.get("axis2_key"),
			"axis2_name": r.get("axis2_name"),
			"qty": flt(r.qty),
			"doanh_so": net + discount,
			"chiet_khau": discount,
			"thue": tax,
			"doanh_thu_thuan": net,
			"currency": currency,
		}
		data.append(row)
		tot["qty"] += row["qty"]
		tot["doanh_so"] += row["doanh_so"]
		tot["chiet_khau"] += discount
		tot["thue"] += tax
		tot["doanh_thu_thuan"] += net

	if data:
		total_row = {
			"qty": tot["qty"],
			"doanh_so": tot["doanh_so"],
			"chiet_khau": tot["chiet_khau"],
			"thue": tot["thue"],
			"doanh_thu_thuan": tot["doanh_thu_thuan"],
			"currency": currency,
			"bold": 1,
		}
		# nhãn tổng đặt vào cột tên (Data) nếu có, không thì vào cột trục
		if axis["name_expr"]:
			total_row["axis_name"] = _("TỔNG CỘNG")
		else:
			total_row["axis_key"] = _("TỔNG CỘNG")
		data.append(total_row)
	return data
