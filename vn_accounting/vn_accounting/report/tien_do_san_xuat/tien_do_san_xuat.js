// Tiến độ sản xuất (Work Order) — bộ lọc report
frappe.query_reports["Tien Do San Xuat"] = {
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
			label: __("KH bắt đầu từ"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("KH bắt đầu đến"),
			fieldtype: "Date",
		},
		{
			fieldname: "status",
			label: __("Trạng thái"),
			fieldtype: "Select",
			options: [
				{ value: "", label: __("Tất cả") },
				{ value: "Not Started", label: __("Chưa bắt đầu") },
				{ value: "In Process", label: __("Đang sản xuất") },
				{ value: "Completed", label: __("Hoàn thành") },
				{ value: "Stopped", label: __("Tạm dừng") },
				{ value: "Closed", label: __("Đã đóng") },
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
