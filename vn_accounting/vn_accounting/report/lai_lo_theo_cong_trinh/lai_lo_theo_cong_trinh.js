// Lãi lỗ theo công trình (đối tượng THCP loại Công trình) — ngang/dọc/chi tiết
frappe.query_reports["Lai Lo Theo Cong Trinh"] = {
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
			reqd: 1,
		},
		{
			fieldname: "cost_object",
			label: __("Công trình (đối tượng THCP)"),
			fieldtype: "Link",
			options: "Vietnam Cost Object",
		},
		{
			fieldname: "object_type",
			label: __("Loại đối tượng"),
			fieldtype: "Select",
			options: [
				{ value: "Công trình", label: __("Công trình") },
				{ value: "Đơn hàng", label: __("Đơn hàng") },
				{ value: "Hợp đồng", label: __("Hợp đồng") },
				{ value: "Sản phẩm", label: __("Sản phẩm") },
				{ value: "Phân xưởng", label: __("Phân xưởng") },
				{ value: "Khác", label: __("Khác") },
			],
			default: "Công trình",
			reqd: 1,
		},
		{
			fieldname: "layout",
			label: __("Kiểu trình bày"),
			fieldtype: "Select",
			options: [
				{ value: "ngang", label: __("Ngang (mỗi dòng 1 công trình)") },
				{ value: "doc", label: __("Dọc (mỗi cột 1 công trình)") },
			],
			default: "ngang",
			reqd: 1,
		},
		{
			fieldname: "detail",
			label: __("Chi tiết theo tài khoản (kiểu ngang)"),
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
