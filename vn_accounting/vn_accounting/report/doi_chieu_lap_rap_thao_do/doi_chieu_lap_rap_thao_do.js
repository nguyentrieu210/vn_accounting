// Đối chiếu lắp ráp / tháo dỡ (Stock Entry Repack / Disassemble) — bộ lọc report
frappe.query_reports["Doi Chieu Lap Rap Thao Do"] = {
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
			fieldname: "purpose",
			label: __("Loại phiếu"),
			fieldtype: "Select",
			options: [
				{ value: "", label: __("Tất cả (lắp ráp + tháo dỡ)") },
				{ value: "Repack", label: __("Lắp ráp / đóng gói (Repack)") },
				{ value: "Disassemble", label: __("Tháo dỡ (Disassemble)") },
			],
			default: "",
		},
	],

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.bold) {
			value = "<b>" + value + "</b>";
		}
		if (data && column.fieldname === "abnormal" && Math.abs(data.abnormal || 0) > 1) {
			value = "<span style='color:red'>" + value + "</span>";
		}
		return value;
	},
};
