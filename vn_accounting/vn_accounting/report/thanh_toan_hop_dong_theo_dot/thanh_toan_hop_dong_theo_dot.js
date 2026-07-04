// Thanh toán hợp đồng theo đợt — bộ lọc report
frappe.query_reports["Thanh Toan Hop Dong Theo Dot"] = {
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
			fieldname: "blanket_order",
			label: __("Hợp đồng"),
			fieldtype: "Link",
			options: "Blanket Order",
			get_query: function () {
				return {
					filters: {
						company: frappe.query_report.get_filter_value("company"),
						blanket_order_type: "Selling",
						docstatus: 1,
					},
				};
			},
		},
		{
			fieldname: "from_date",
			label: __("Hạn thu từ ngày"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("Hạn thu đến ngày"),
			fieldtype: "Date",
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
