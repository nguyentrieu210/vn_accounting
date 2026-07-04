// Công nợ phải thu theo trục — bộ lọc report (engine tham số hóa trục)
frappe.query_reports["Cong No Phai Thu Theo Truc"] = {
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
			label: __("Tổng hợp theo"),
			fieldtype: "Select",
			options: [
				{ value: "customer", label: __("Khách hàng") },
				{ value: "customer_group", label: __("Nhóm khách hàng") },
				{ value: "item", label: __("Mặt hàng (phân bổ ~)") },
				{ value: "invoice", label: __("Hóa đơn") },
				{ value: "sales_person", label: __("Nhân viên bán hàng (phân bổ ~)") },
				{ value: "sales_order", label: __("Đơn đặt hàng (phân bổ ~)") },
				{ value: "project", label: __("Công trình") },
				{ value: "territory", label: __("Đơn vị kinh doanh (Territory)") },
			],
			default: "customer",
			reqd: 1,
		},
		{
			fieldname: "customer",
			label: __("Khách hàng (lọc)"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "detail",
			label: __("Chi tiết từng chứng từ"),
			fieldtype: "Check",
			default: 0,
		},
		{
			fieldname: "giam_tru",
			label: __("Chỉ khoản giảm trừ (trả lại/CK 521x)"),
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
