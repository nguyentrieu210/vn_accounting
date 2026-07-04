// Tổng hợp mua hàng theo trục (engine tham số hóa: mặt hàng / nhóm hàng / NCC / nhóm NCC)
frappe.query_reports["Tong Hop Mua Hang Theo Truc"] = {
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
			fieldname: "axis",
			label: __("Trục tổng hợp"),
			fieldtype: "Select",
			options: [
				{ value: "item", label: __("Mặt hàng") },
				{ value: "item_group", label: __("Nhóm hàng") },
				{ value: "supplier", label: __("Nhà cung cấp") },
				{ value: "supplier_group", label: __("Nhóm NCC") },
			],
			default: "item",
			reqd: 1,
		},
		{
			fieldname: "group_by_second",
			label: __("Trục 2 (tùy chọn)"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "supplier", label: __("Nhà cung cấp") },
				{ value: "item", label: __("Mặt hàng") },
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
