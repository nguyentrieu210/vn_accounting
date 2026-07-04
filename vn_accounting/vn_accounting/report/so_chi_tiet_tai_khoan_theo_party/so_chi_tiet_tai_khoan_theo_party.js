// Sổ chi tiết tài khoản theo đối tượng (party — KH/NCC/NV), nhóm + dư đầu/lũy kế
frappe.query_reports["So Chi Tiet Tai Khoan Theo Party"] = {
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
			fieldname: "party_type",
			label: __("Loại đối tượng"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "Customer", label: __("Khách hàng") },
				{ value: "Supplier", label: __("Nhà cung cấp") },
				{ value: "Employee", label: __("Nhân viên") },
			],
			default: "",
		},
		{
			fieldname: "party",
			label: __("Đối tượng"),
			fieldtype: "Dynamic Link",
			options: "party_type",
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
