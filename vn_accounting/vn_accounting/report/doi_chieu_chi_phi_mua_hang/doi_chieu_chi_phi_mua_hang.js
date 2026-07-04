// Đối chiếu chi phí mua hàng — 2 chiều: theo chứng từ mua / theo chứng từ chi phí
frappe.query_reports["Doi Chieu Chi Phi Mua Hang"] = {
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
			fieldname: "direction",
			label: __("Chiều đối chiếu"),
			fieldtype: "Select",
			options: [
				{ value: "purchase", label: __("Theo chứng từ mua hàng") },
				{ value: "expense", label: __("Theo chứng từ chi phí") },
			],
			default: "purchase",
			reqd: 1,
		},
		{
			fieldname: "supplier",
			label: __("Nhà cung cấp"),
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
