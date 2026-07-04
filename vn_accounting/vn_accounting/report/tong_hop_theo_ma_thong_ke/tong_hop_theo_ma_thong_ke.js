// BC tổng hợp theo mã thống kê — PS Nợ/Có theo dimension Vietnam Statistic Code
frappe.query_reports["Tong Hop Theo Ma Thong Ke"] = {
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
			fieldname: "statistic_code",
			label: __("Mã thống kê (tùy chọn)"),
			fieldtype: "Link",
			options: "Vietnam Statistic Code",
		},
		{
			fieldname: "detail",
			label: __("Chi tiết theo tài khoản"),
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
