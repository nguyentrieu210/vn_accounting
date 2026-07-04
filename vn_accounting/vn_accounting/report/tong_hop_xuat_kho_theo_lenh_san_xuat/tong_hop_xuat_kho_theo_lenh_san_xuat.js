// Tổng hợp xuất kho theo lệnh sản xuất — bộ lọc report
frappe.query_reports["Tong Hop Xuat Kho Theo Lenh San Xuat"] = {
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
			fieldname: "work_order",
			label: __("Lệnh sản xuất"),
			fieldtype: "Link",
			options: "Work Order",
			get_query: function () {
				return {
					filters: { company: frappe.query_report.get_filter_value("company") },
				};
			},
		},
		{
			fieldname: "flow",
			label: __("Dòng xuất"),
			fieldtype: "Select",
			options: [
				{ value: "consumption", label: __("Tiêu hao cho SX (Manufacture/Consumption)") },
				{ value: "transfer", label: __("Xuất chuyển vào kho SX (Transfer for Manufacture)") },
				{ value: "all", label: __("Cả hai (soát chênh — có thể đếm trùng)") },
			],
			default: "consumption",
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
