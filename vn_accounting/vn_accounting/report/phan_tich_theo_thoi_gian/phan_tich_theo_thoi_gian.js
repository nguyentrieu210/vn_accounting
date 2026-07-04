// Phân tích theo thời gian — engine period-series (mỗi kỳ 1 cột, view whitelist)
frappe.query_reports["Phan Tich Theo Thoi Gian"] = {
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
			fieldname: "granularity",
			label: __("Chia kỳ theo"),
			fieldtype: "Select",
			options: [
				{ value: "Tháng", label: __("Tháng") },
				{ value: "Quý", label: __("Quý") },
				{ value: "Năm", label: __("Năm") },
			],
			default: "Tháng",
			reqd: 1,
		},
		{
			fieldname: "view",
			label: __("Nội dung phân tích"),
			fieldtype: "Select",
			options: [
				{ value: "bcdtk", label: __("BCĐTK theo thời gian") },
				{ value: "kqkd", label: __("KQKD theo thời gian") },
				{ value: "kqkd_tyle", label: __("KQKD so sánh tỷ lệ trên DT") },
				{ value: "doanh_thu_chitiet", label: __("Chi tiết doanh thu theo kỳ") },
				{ value: "chi_phi_chitiet", label: __("Chi tiết chi phí theo kỳ") },
				{ value: "tang_truong_bcdkt", label: __("Tăng trưởng chỉ tiêu BCĐKT") },
				{ value: "tang_truong_bcdkt_tomluoc", label: __("Tăng trưởng BCĐKT (tóm lược)") },
				{ value: "co_cau_ts_nv", label: __("Cơ cấu tài sản - nguồn vốn") },
				{ value: "tang_truong_kqkd", label: __("Tăng trưởng KQKD") },
				{ value: "kha_nang_tao_tien", label: __("Khả năng tạo tiền từng hoạt động") },
				{ value: "lctt_theo_thoi_gian", label: __("LCTT theo thời gian") },
			],
			default: "kqkd",
			reqd: 1,
		},
		{
			// chỉ áp cho view chi tiết doanh thu / chi phí (KQKD theo đơn vị)
			fieldname: "cost_center",
			label: __("Đơn vị (Cost Center)"),
			fieldtype: "Link",
			options: "Cost Center",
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
