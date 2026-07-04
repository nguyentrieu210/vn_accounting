// Tình hình thực hiện hợp đồng (bán/mua — Blanket Order) — bộ lọc report
frappe.query_reports["Tinh Hinh Thuc Hien Hop Dong"] = {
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
			fieldname: "bo_type",
			label: __("Loại hợp đồng"),
			fieldtype: "Select",
			options: [
				{ value: "Selling", label: __("Hợp đồng bán") },
				{ value: "Purchasing", label: __("Hợp đồng mua") },
			],
			default: "Selling",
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
						blanket_order_type: frappe.query_report.get_filter_value("bo_type"),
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
