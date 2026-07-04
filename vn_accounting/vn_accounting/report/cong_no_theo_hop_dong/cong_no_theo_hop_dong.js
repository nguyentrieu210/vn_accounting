// Công nợ theo hợp đồng (phải thu / phải trả / 2 chiều) — bộ lọc report
frappe.query_reports["Cong No Theo Hop Dong"] = {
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
			fieldname: "side",
			label: __("Chiều công nợ"),
			fieldtype: "Select",
			options: [
				{ value: "receivable", label: __("Phải thu (HĐ bán)") },
				{ value: "payable", label: __("Phải trả (HĐ mua)") },
				{ value: "both", label: __("Tổng hợp 2 chiều") },
			],
			default: "receivable",
			reqd: 1,
		},
		{
			fieldname: "from_date",
			label: __("Từ ngày"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("Đến ngày"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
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
						docstatus: 1,
					},
				};
			},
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
