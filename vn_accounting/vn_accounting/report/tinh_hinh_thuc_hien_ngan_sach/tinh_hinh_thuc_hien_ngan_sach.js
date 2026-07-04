// Tinh Hinh Thuc Hien Ngan Sach — filters
frappe.query_reports["Tinh Hinh Thuc Hien Ngan Sach"] = {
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
			fieldname: "fiscal_year",
			label: __("Năm tài chính"),
			fieldtype: "Link",
			options: "Fiscal Year",
		},
		{
			fieldname: "scope",
			label: __("Phạm vi"),
			fieldtype: "Select",
			options: [
				{ value: "all", label: __("Toàn bộ ngân sách") },
				{ value: "revenue", label: __("Doanh thu so với kế hoạch") },
				{ value: "expense", label: __("Chi phí so với kế hoạch") },
			],
			default: "all",
			reqd: 1,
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
