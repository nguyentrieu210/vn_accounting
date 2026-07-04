// So sánh bán hàng theo thời gian — SL + doanh số theo kỳ × (KH|NV|mặt hàng)
frappe.query_reports["So Sanh Ban Hang Theo Thoi Gian"] = {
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
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("Đến ngày"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{
			fieldname: "granularity",
			label: __("Chia kỳ theo"),
			fieldtype: "Select",
			options: [
				{ value: "Tháng", label: __("Tháng") },
				{ value: "Quý", label: __("Quý") },
				{ value: "Năm", label: __("Năm") },
			],
			default: "Tháng",
			reqd: 1,
		},
		{
			fieldname: "axis",
			label: __("So sánh theo"),
			fieldtype: "Select",
			options: [
				{ value: "customer", label: __("Khách hàng × mặt hàng") },
				{ value: "sales_person", label: __("Nhân viên bán × mặt hàng") },
				{ value: "item", label: __("Mặt hàng (sản phẩm)") },
			],
			default: "customer",
			reqd: 1,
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
