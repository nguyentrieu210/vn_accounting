// Tinh Hinh Phan Bo CPTT — filters
frappe.query_reports["Tinh Hinh Phan Bo CPTT"] = {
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
			fieldname: "view",
			label: __("Chế độ xem"),
			fieldtype: "Select",
			options: [
				{ value: "period", label: __("Theo kỳ") },
				{ value: "year", label: __("Theo năm (12 tháng)") },
			],
			default: "period",
			reqd: 1,
		},
		{
			fieldname: "year",
			label: __("Năm (chế độ theo năm)"),
			fieldtype: "Int",
			default: new Date().getFullYear(),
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
	],

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.bold) {
			value = "<b>" + value + "</b>";
		}
		return value;
	},
};
