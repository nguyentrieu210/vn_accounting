// Đối chiếu chứng từ công nợ vs chứng từ thanh toán — chung phải thu/phải trả
frappe.query_reports["Doi Chieu Cong No Thanh Toan"] = {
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
			fieldname: "party_type",
			label: __("Loại đối tượng"),
			fieldtype: "Select",
			options: [
				{ value: "Supplier", label: __("Nhà cung cấp (phải trả)") },
				{ value: "Customer", label: __("Khách hàng (phải thu)") },
			],
			default: "Supplier",
			reqd: 1,
			on_change: function () {
				// đổi loại đối tượng → xóa party đã chọn (Link đổi doctype)
				frappe.query_report.set_filter_value("party", "");
				frappe.query_report.refresh();
			},
		},
		{
			fieldname: "party",
			label: __("Đối tượng"),
			fieldtype: "Link",
			get_options: function () {
				return frappe.query_report.get_filter_value("party_type") || "Supplier";
			},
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
