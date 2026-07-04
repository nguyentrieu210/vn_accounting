// Sổ chi tiết phát sinh tài khoản — chỉ phát sinh (không số dư), nhóm tùy chọn theo trục
frappe.query_reports["So Chi Tiet Phat Sinh Tai Khoan"] = {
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
			fieldname: "account",
			label: __("Tài khoản"),
			fieldtype: "Link",
			options: "Account",
			reqd: 1,
			get_query: function () {
				const company = frappe.query_report.get_filter_value("company");
				return { filters: { company: company, is_group: 0 } };
			},
		},
		{
			fieldname: "axis",
			label: __("Nhóm theo"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "cost_center", label: __("Đơn vị") },
				{ value: "expense_item", label: __("Khoản mục chi phí") },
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
