// Thống kê tồn kho và đơn đặt hàng chưa giao — bộ lọc report
frappe.query_reports["Ton Kho Va Dat Hang Chua Giao"] = {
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
			fieldname: "warehouse",
			label: __("Kho"),
			fieldtype: "Link",
			options: "Warehouse",
			get_query: function () {
				return {
					filters: { company: frappe.query_report.get_filter_value("company") },
				};
			},
		},
		{
			fieldname: "item_group",
			label: __("Nhóm hàng"),
			fieldtype: "Link",
			options: "Item Group",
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
