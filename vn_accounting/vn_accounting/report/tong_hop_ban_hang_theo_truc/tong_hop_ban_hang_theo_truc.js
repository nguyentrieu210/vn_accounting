// Tổng hợp bán hàng theo trục — bộ lọc report (engine tham số hóa trục)
frappe.query_reports["Tong Hop Ban Hang Theo Truc"] = {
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
			label: __("Tổng hợp theo"),
			fieldtype: "Select",
			options: [
				{ value: "item", label: __("Mặt hàng") },
				{ value: "item_group", label: __("Nhóm hàng") },
				{ value: "customer", label: __("Khách hàng") },
				{ value: "customer_group", label: __("Nhóm khách hàng") },
				{ value: "territory", label: __("Địa phương") },
				{ value: "sales_person", label: __("Nhân viên bán hàng") },
				{ value: "sales_order", label: __("Đơn hàng") },
				{ value: "project", label: __("Công trình") },
				{ value: "marketplace", label: __("Sàn TMĐT") },
				{ value: "statistics", label: __("Mã thống kê") },
			],
			default: "item",
			reqd: 1,
		},
		{
			fieldname: "group_by_second",
			label: __("Trục phụ"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "customer", label: __("Khách hàng") },
				{ value: "item", label: __("Mặt hàng") },
			],
			default: "",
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
