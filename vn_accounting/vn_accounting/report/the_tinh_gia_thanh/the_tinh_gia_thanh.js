// Thẻ tính giá thành (S37-DN) — 1 đối tượng THCP, 2 biến thể cột qua filter view
frappe.query_reports["The Tinh Gia Thanh"] = {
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
			fieldname: "cost_object",
			label: __("Đối tượng THCP"),
			fieldtype: "Link",
			options: "Vietnam Cost Object",
			reqd: 1,
		},
		{
			fieldname: "view",
			label: __("Phân tích phát sinh theo"),
			fieldtype: "Select",
			options: [
				{ value: "yeu_to", label: __("Yếu tố chi phí (NVL/NC/SXC)") },
				{ value: "khoan_muc", label: __("Khoản mục chi phí (KMCP)") },
			],
			default: "yeu_to",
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
