// Copyright (c) 2026, Trieu Nguyen and contributors
// License: MIT. See license.txt

frappe.ui.form.on("Vietnam Salary Sheet", {
	setup(frm) {
		// Nhân viên đang làm việc của đúng công ty trên bảng lương
		frm.set_query("employee", "lines", () => ({
			filters: { company: frm.doc.company, status: "Active" },
		}));
		// TK chi phí lương: leaf loại Expense của công ty (642/641/627...)
		frm.set_query("salary_expense_account", () => ({
			filters: { company: frm.doc.company, is_group: 0, root_type: "Expense" },
		}));
		frm.set_query("cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
	},
});
