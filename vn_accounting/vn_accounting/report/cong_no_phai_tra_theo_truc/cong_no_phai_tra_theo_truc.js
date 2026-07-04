// Công nợ phải trả theo trục — engine tham số hóa trục (đối xứng phải thu)
frappe.query_reports["Cong No Phai Tra Theo Truc"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Công ty"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{
			fieldname: "from_date",
			label: __("Từ ngày"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
		},
		{
			fieldname: "to_date",
			label: __("Đến ngày"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "axis",
			label: __("Theo trục"),
			fieldtype: "Select",
			options: [
				{ value: "supplier", label: __("Nhà cung cấp") },
				{ value: "supplier_group", label: __("Nhóm nhà cung cấp") },
				{ value: "item", label: __("Mặt hàng") },
				{ value: "invoice", label: __("Hóa đơn mua") },
				{ value: "purchase_order", label: __("Đơn mua hàng") },
				{ value: "blanket_order", label: __("Hợp đồng mua") },
				{ value: "project", label: __("Công trình") },
				{ value: "owner", label: __("Nhân viên mua (người tạo HĐ)") },
			],
			default: "supplier",
			reqd: 1,
		},
		{
			fieldname: "detail",
			label: __("Chi tiết chứng từ"),
			fieldtype: "Check",
			default: 0,
		},
		{
			fieldname: "supplier",
			label: __("Nhà cung cấp (lọc)"),
			fieldtype: "Link",
			options: "Supplier",
		},
	],

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.bold) {
			value = "<b>" + value + "</b>";
		}
		return value;
	},
};
