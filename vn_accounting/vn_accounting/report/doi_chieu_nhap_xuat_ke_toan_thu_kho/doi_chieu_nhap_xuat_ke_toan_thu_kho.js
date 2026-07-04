// Đối chiếu nhập xuất giữa kế toán (SLE) và thủ kho (phiếu kho) — bộ lọc report
frappe.query_reports["Doi Chieu Nhap Xuat Ke Toan Thu Kho"] = {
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
			fieldname: "warehouse",
			label: __("Kho"),
			fieldtype: "Link",
			options: "Warehouse",
			get_query: function () {
				return {
					filters: {
						company: frappe.query_report.get_filter_value("company"),
						is_group: 0,
					},
				};
			},
		},
		{
			fieldname: "item_code",
			label: __("Mã hàng"),
			fieldtype: "Link",
			options: "Item",
			get_query: function () {
				return { filters: { is_stock_item: 1 } };
			},
		},
	],

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.bold) {
			value = "<b>" + value + "</b>";
		}
		if (
			data &&
			(column.fieldname === "diff_in" || column.fieldname === "diff_out") &&
			Math.abs(data[column.fieldname] || 0) > 1e-6
		) {
			value = "<span style='color:red'>" + value + "</span>";
		}
		return value;
	},
};
