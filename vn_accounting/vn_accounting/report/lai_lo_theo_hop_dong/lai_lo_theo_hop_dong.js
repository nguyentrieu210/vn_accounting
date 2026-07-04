// Lãi lỗ theo hợp đồng (TH + CT) — bộ lọc report
frappe.query_reports["Lai Lo Theo Hop Dong"] = {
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
			default: frappe.datetime.year_start(),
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
						blanket_order_type: "Selling",
						docstatus: 1,
					},
				};
			},
		},
		{
			fieldname: "detail",
			label: __("Chi tiết theo hóa đơn"),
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
