// Thông báo công nợ / Giấy đề nghị thanh toán — mẫu in cho 1 khách hàng
frappe.query_reports["Thong Bao Cong No"] = {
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
			fieldname: "customer",
			label: __("Khách hàng"),
			fieldtype: "Link",
			options: "Customer",
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("Đến ngày"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "mau",
			label: __("Mẫu"),
			fieldtype: "Select",
			options: [
				{ value: "thong_bao", label: __("Thông báo công nợ") },
				{ value: "thong_bao_2", label: __("Thông báo công nợ (Mẫu 2)") },
				{ value: "de_nghi", label: __("Giấy đề nghị thanh toán công nợ") },
			],
			default: "thong_bao",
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
