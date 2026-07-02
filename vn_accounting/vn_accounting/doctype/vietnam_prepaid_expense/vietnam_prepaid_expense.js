// Copyright (c) 2026, Trieu Nguyen and contributors
// License: MIT. See license.txt

frappe.ui.form.on("Vietnam Prepaid Expense", {
	setup(frm) {
		["source_account", "expense_account"].forEach((fieldname) => {
			frm.set_query(fieldname, () => ({
				filters: { company: frm.doc.company, is_group: 0 },
			}));
		});
		frm.set_query("cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
	},
});
