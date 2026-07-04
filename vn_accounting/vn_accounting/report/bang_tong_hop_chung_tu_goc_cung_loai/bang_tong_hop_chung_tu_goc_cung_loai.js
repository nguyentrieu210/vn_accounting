// Bảng tổng hợp chứng từ gốc cùng loại — TK + bên Nợ/Có + loại chứng từ → nhóm TK đối ứng
frappe.query_reports["Bang Tong Hop Chung Tu Goc Cung Loai"] = {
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
			fieldname: "account",
			label: __("Tài khoản"),
			fieldtype: "Link",
			options: "Account",
			reqd: 1,
			get_query: function () {
				const company = frappe.query_report.get_filter_value("company");
				return { filters: { company: company, is_group: 0 } };
			},
		},
		{
			fieldname: "dr_or_cr",
			label: __("Bên phát sinh"),
			fieldtype: "Select",
			options: [
				{ value: "no", label: __("Nợ") },
				{ value: "co", label: __("Có") },
			],
			default: "no",
			reqd: 1,
		},
		{
			fieldname: "voucher_type",
			label: __("Loại chứng từ gốc"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "Journal Entry", label: __("Bút toán tổng hợp") },
				{ value: "Payment Entry", label: __("Thu / chi tiền") },
				{ value: "Sales Invoice", label: __("Hóa đơn bán hàng") },
				{ value: "Purchase Invoice", label: __("Hóa đơn mua hàng") },
				{ value: "Purchase Receipt", label: __("Phiếu nhập mua") },
				{ value: "Delivery Note", label: __("Phiếu xuất bán") },
				{ value: "Stock Entry", label: __("Phiếu kho") },
				{ value: "Expense Claim", label: __("Đề nghị thanh toán") },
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
