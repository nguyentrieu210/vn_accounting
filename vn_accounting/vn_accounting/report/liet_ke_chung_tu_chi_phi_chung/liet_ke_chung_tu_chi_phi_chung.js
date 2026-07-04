// Liệt kê chứng từ chi phí chung (627 chưa gắn đối tượng THCP) theo kỳ tính giá thành
frappe.query_reports["Liet Ke Chung Tu Chi Phi Chung"] = {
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
			fieldname: "costing_period",
			label: __("Kỳ tính giá thành"),
			fieldtype: "Link",
			options: "Vietnam Costing Period",
			description: __("Chọn kỳ → tự lấy Từ ngày/Đến ngày của kỳ (ghi đè 2 ô dưới)"),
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
	],

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.bold) {
			value = "<b>" + value + "</b>";
		}
		return value;
	},
};
