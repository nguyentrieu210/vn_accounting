// Bảng kê phiếu nhập, xuất kho theo đối tượng THCP — bộ lọc report
frappe.query_reports["Bang Ke Phieu Nhap Xuat Theo Doi Tuong"] = {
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
			reqd: 1,
		},
		{
			fieldname: "cost_object",
			label: __("Đối tượng THCP"),
			fieldtype: "Link",
			options: "Vietnam Cost Object",
		},
		{
			fieldname: "object_type",
			label: __("Loại đối tượng"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "Sản phẩm", label: __("Sản phẩm") },
				{ value: "Công trình", label: __("Công trình") },
				{ value: "Đơn hàng", label: __("Đơn hàng") },
				{ value: "Hợp đồng", label: __("Hợp đồng") },
				{ value: "Phân xưởng", label: __("Phân xưởng") },
				{ value: "Khác", label: __("Khác") },
			],
			default: "",
		},
		{
			fieldname: "direction",
			label: __("Chiều"),
			fieldtype: "Select",
			options: [
				{ value: "", label: __("Nhập + Xuất") },
				{ value: "nhap", label: __("Chỉ nhập kho") },
				{ value: "xuat", label: __("Chỉ xuất kho") },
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
