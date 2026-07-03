// Copyright (c) 2026, Trieu Nguyen and contributors
// For license information, please see license.txt

frappe.ui.form.on("Vietnam Tax Declaration", {
	refresh(frm) {
		if (frm.doc.docstatus !== 0) {
			return;
		}
		if (frm.doc.declaration_type === "01/GTGT") {
			frm.add_custom_button(__("Lấy dữ liệu hóa đơn trong kỳ"), () => {
				frm.call({
					doc: frm.doc,
					method: "fetch_invoices",
					freeze: true,
					freeze_message: __("Đang tổng hợp hóa đơn mua vào / bán ra..."),
				}).then((r) => {
					frm.refresh_fields();
					frm.dirty();
					if (r && r.message) {
						frappe.show_alert({
							message: __("Đã lấy {0} hóa đơn mua vào, {1} hóa đơn bán ra.", [
								r.message.purchase_lines,
								r.message.sales_lines,
							]),
							indicator: "green",
						});
					}
				});
			});
		} else {
			frm.add_custom_button(__("Lấy dữ liệu từ sổ kế toán"), () => {
				frm.call({
					doc: frm.doc,
					method: "fetch_data",
					freeze: true,
					freeze_message: __("Đang tổng hợp số liệu từ Sổ Cái..."),
				}).then((r) => {
					frm.refresh_fields();
					frm.dirty();
					frappe.show_alert({
						message: __("Đã lấy số liệu từ sổ kế toán (DRAFT — cần đối chiếu Phụ lục gốc)."),
						indicator: "orange",
					});
				});
			});
		}
	},

	declaration_type(frm) {
		frm.refresh();
	},

	period_type(frm) {
		frm.trigger("update_period_hint");
	},

	update_period_hint(frm) {
		const hint =
			frm.doc.period_type === "Quý"
				? __("Theo Quý: nhập 1-4.")
				: __("Theo Tháng: nhập 1-12.");
		frm.set_df_property("period_number", "description", hint);
	},
});
