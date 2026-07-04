// So sánh dự toán (Budget) vs thực tế (GL) theo công trình/đối tượng/trung tâm chi phí
frappe.query_reports["So Sanh Du Toan Thuc Te Cong Trinh"] = {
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
			fieldname: "fiscal_year",
			label: __("Năm tài chính (dự toán)"),
			fieldtype: "Link",
			options: "Fiscal Year",
			default: frappe.defaults.get_user_default("fiscal_year"),
			reqd: 1,
		},
		{
			fieldname: "axis",
			label: __("Trục so sánh"),
			fieldtype: "Select",
			options: [
				{ value: "project", label: __("Công trình (Project)") },
				{ value: "cost_object", label: __("Đối tượng THCP") },
				{ value: "cost_center", label: __("Trung tâm chi phí") },
			],
			default: "project",
			reqd: 1,
		},
		{
			fieldname: "from_date",
			label: __("Thực tế từ ngày"),
			fieldtype: "Date",
			description: __("Bỏ trống = trọn năm tài chính"),
		},
		{
			fieldname: "to_date",
			label: __("Thực tế đến ngày"),
			fieldtype: "Date",
			description: __("Bỏ trống = trọn năm tài chính"),
		},
		{
			fieldname: "axis_value",
			label: __("Giá trị trục (tùy chọn)"),
			fieldtype: "Data",
			description: __("Mã Project / Đối tượng THCP / Cost Center cần soi riêng"),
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
