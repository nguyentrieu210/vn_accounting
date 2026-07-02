// Copyright (c) 2026, Trieu Nguyen and contributors
// License: MIT. See license.txt

function vn_compute_total(frm) {
	frm.set_value("total_value", flt(frm.doc.quantity) * flt(frm.doc.rate));
}

frappe.ui.form.on("Vietnam Tool and Supplies", {
	setup(frm) {
		["source_account", "expense_account"].forEach((fieldname) => {
			frm.set_query(fieldname, () => ({
				filters: { company: frm.doc.company, is_group: 0 },
			}));
		});
		frm.set_query("cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
		frm.set_query("purchase_reference", () => ({
			filters: { company: frm.doc.company, docstatus: 1 },
		}));
	},

	quantity: vn_compute_total,
	rate: vn_compute_total,
});
