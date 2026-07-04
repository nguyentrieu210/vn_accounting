// Copyright (c) 2026, Trieu Nguyen
// License: MIT

frappe.query_reports["Bctc Nhieu Chi Nhanh"] = {
	filters: [
		{
			fieldname: "companies",
			label: __("Chi nhánh (Công ty) — trống = tất cả"),
			fieldtype: "MultiSelectList",
			get_data: function (txt) {
				return frappe.db.get_link_options("Company", txt);
			},
		},
		{
			fieldname: "view",
			label: __("Loại báo cáo"),
			fieldtype: "Select",
			reqd: 1,
			default: "bcdtk",
			options: [
				{ value: "bcdtk", label: __("Bảng cân đối tài khoản nhiều chi nhánh") },
				{ value: "bcdkt", label: __("Bảng cân đối kế toán (B01) nhiều chi nhánh") },
				{ value: "kqkd", label: __("KQKD (B02) nhiều chi nhánh") },
				{ value: "kqkd_chitiet", label: __("KQKD chi tiết theo TK nhiều chi nhánh") },
				{ value: "doanh_thu", label: __("Chi tiết doanh thu theo chi nhánh") },
				{ value: "chi_phi", label: __("Chi tiết chi phí theo chi nhánh") },
				{ value: "phan_tich", label: __("Phân tích DT/CP/TS giữa chi nhánh") },
			],
		},
		{
			fieldname: "from_date",
			label: __("Từ ngày"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.datetime.year_start(),
		},
		{
			fieldname: "to_date",
			label: __("Đến ngày"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.datetime.get_today(),
		},
	],
};
