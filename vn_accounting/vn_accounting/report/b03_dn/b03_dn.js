// Copyright (c) 2026, Trieu Nguyen
// License: MIT

frappe.query_reports["B03 DN"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Công ty"),
			fieldtype: "Link",
			options: "Company",
			reqd: 1,
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "template",
			label: __("Mẫu báo cáo"),
			fieldtype: "Link",
			options: "Vietnam Financial Statement Template",
			get_query: function () {
				return { filters: { statement_type: "B03-DN" } };
			},
		},
		{
			fieldname: "from_date",
			label: __("Từ ngày"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.datetime.month_start(),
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
