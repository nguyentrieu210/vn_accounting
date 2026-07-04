// Tình hình thực hiện đơn hàng (bán/mua) — bộ lọc report
frappe.query_reports["Tinh Hinh Thuc Hien Don Hang"] = {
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
		},
		{
			fieldname: "doc_type",
			label: __("Loại đơn hàng"),
			fieldtype: "Select",
			options: [
				{ value: "Sales Order", label: __("Đơn đặt hàng (bán)") },
				{ value: "Purchase Order", label: __("Đơn mua hàng") },
			],
			default: "Sales Order",
			reqd: 1,
		},
		{
			fieldname: "party",
			label: __("Đối tượng (KH/NCC)"),
			fieldtype: "Dynamic Link",
			get_options: function () {
				const dt = frappe.query_report.get_filter_value("doc_type");
				return dt === "Purchase Order" ? "Supplier" : "Customer";
			},
		},
		{
			fieldname: "detail",
			label: __("Chi tiết theo mặt hàng"),
			fieldtype: "Check",
			default: 1,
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
