// Lãi lỗ theo trục — engine tham số hóa trục (đơn vị / mã thống kê / khoản mục CP)
frappe.query_reports["Lai Lo Theo Truc"] = {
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
			label: __("Lãi lỗ theo"),
			fieldtype: "Select",
			options: [
				{ value: "cost_center", label: __("Đơn vị") },
				{ value: "statistics", label: __("Mã thống kê") },
				{ value: "expense_item", label: __("Khoản mục chi phí") },
			],
			default: "cost_center",
			reqd: 1,
		},
		{
			fieldname: "detail",
			label: __("Chi tiết theo chứng từ"),
			fieldtype: "Check",
			default: 0,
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
