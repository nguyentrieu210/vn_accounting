// Lich Tra No Khe Uoc — filters
frappe.query_reports["Lich Tra No Khe Uoc"] = {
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
			fieldname: "loan_type",
			label: __("Loại khế ước"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "Đi vay", label: __("Đi vay") },
				{ value: "Cho vay", label: __("Cho vay") },
			],
			default: "",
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
			fieldname: "only_unpaid",
			label: __("Chỉ kỳ chưa trả"),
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
