// Copyright (c) 2026, Trieu Nguyen and contributors
// License: MIT. See license.txt

const VN_SOURCE_TYPE_DOCTYPE_MAP = {
	CCDC: "Vietnam Tool and Supplies",
	"Chi phí trả trước": "Vietnam Prepaid Expense",
};

frappe.ui.form.on("Vietnam Tool Allocation Entry", {
	setup(frm) {
		["debit_account", "credit_account"].forEach((fieldname) => {
			frm.set_query(fieldname, "allocations", () => ({
				filters: { company: frm.doc.company, is_group: 0 },
			}));
		});
		frm.set_query("cost_center", "allocations", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
		frm.set_query("source_document", "allocations", () => ({
			filters: {
				company: frm.doc.company,
				docstatus: 1,
				status: "Đang sử dụng",
			},
		}));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Lấy khoản chờ phân bổ"), () => {
				if (!frm.doc.company) {
					frappe.msgprint(__("Vui lòng chọn Công ty trước."));
					return;
				}
				frappe.call({
					method:
						"vn_accounting.vn_accounting.doctype.vietnam_tool_allocation_entry.vietnam_tool_allocation_entry.get_pending_allocations",
					args: {
						company: frm.doc.company,
						posting_date: frm.doc.posting_date,
					},
					freeze: true,
					freeze_message: __("Đang gom các khoản chờ phân bổ..."),
					callback(r) {
						const rows = r.message || [];
						if (!rows.length) {
							frappe.msgprint(
								__("Không có CCDC / chi phí trả trước nào chờ phân bổ.")
							);
							return;
						}
						frm.clear_table("allocations");
						rows.forEach((row) => frm.add_child("allocations", row));
						frm.refresh_field("allocations");
						frm.set_value(
							"total_amount",
							rows.reduce((sum, row) => sum + flt(row.amount), 0)
						);
					},
				});
			});
		}
		if (frm.doc.docstatus === 1 && frm.doc.journal_entry) {
			frm.add_custom_button(__("Xem bút toán"), () => {
				frappe.set_route("Form", "Journal Entry", frm.doc.journal_entry);
			});
		}
	},

	posting_date(frm) {
		if (frm.doc.posting_date) {
			const d = frappe.datetime.str_to_obj(frm.doc.posting_date);
			frm.set_value("month", d.getMonth() + 1);
			frm.set_value("year", d.getFullYear());
		}
	},
});

frappe.ui.form.on("Vietnam Tool Allocation Line", {
	source_type(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(
			cdt,
			cdn,
			"source_doctype",
			VN_SOURCE_TYPE_DOCTYPE_MAP[row.source_type] || null
		);
		frappe.model.set_value(cdt, cdn, "source_document", null);
	},
});
