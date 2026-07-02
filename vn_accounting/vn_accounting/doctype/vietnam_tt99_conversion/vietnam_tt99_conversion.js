// Copyright (c) 2026, Trieu Nguyen and contributors
// License: MIT. See license.txt

// Màu cảnh báo dòng auto=0 (kế toán phải rà soát bản chất và tự chọn TK đích)
const TT99_MANUAL_ROW_BG = "#fff3cd";

function tt99_highlight_manual_lines(frm) {
	const grid = frm.fields_dict.lines && frm.fields_dict.lines.grid;
	if (!grid) return;
	(grid.grid_rows || []).forEach((grid_row) => {
		if (!grid_row.doc) return;
		$(grid_row.row).css(
			"background-color",
			!grid_row.doc.auto ? TT99_MANUAL_ROW_BG : ""
		);
	});
}

frappe.ui.form.on("Vietnam TT99 Conversion", {
	setup(frm) {
		const account_query = () => ({
			filters: {
				company: frm.doc.company,
				is_group: 0,
			},
		});
		frm.set_query("old_account", "lines", account_query);
		frm.set_query("new_account", "lines", account_query);
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Lấy số dư cần chuyển đổi"), () =>
				frm.trigger("get_conversion_lines")
			).addClass("btn-primary");

			const manual_count = (frm.doc.lines || []).filter((d) => !d.auto).length;
			if (manual_count) {
				frm.set_intro(
					__(
						"Có {0} dòng nền vàng (Tự động = 0) — TK bị TT99 bỏ nhưng phải xử lý theo bản chất (vd 161/461) hoặc tách số dư (138/2413/3388): rà soát và tự chọn TK mới trước khi ghi sổ.",
						[manual_count]
					),
					"orange"
				);
			}
		}
		tt99_highlight_manual_lines(frm);
	},

	get_conversion_lines(frm) {
		if (!frm.doc.company || !frm.doc.conversion_date) {
			frappe.msgprint({
				title: __("Thiếu thông tin"),
				message: __(
					"Vui lòng nhập Công ty và Ngày chuyển đổi trước khi lấy số dư."
				),
				indicator: "orange",
			});
			return;
		}
		frm.call({
			method: "get_conversion_lines",
			doc: frm.doc,
			freeze: true,
			freeze_message: __("Đang quét số dư TT200 cần chuyển đổi..."),
			callback(r) {
				if (!r.message) return;
				const data = r.message;

				frm.clear_table("lines");
				(data.lines || []).forEach((line) => {
					const row = frm.add_child("lines");
					Object.assign(row, line);
				});
				frm.refresh_field("lines");
				frm.refresh();

				if (!data.lines || !data.lines.length) {
					frappe.msgprint({
						title: __("Không có số dư cần chuyển"),
						message: __(
							"Không tìm thấy tài khoản TT200 nào còn số dư đến ngày {0} phải chuyển đổi sang TT99.",
							[frappe.datetime.str_to_user(frm.doc.conversion_date)]
						),
						indicator: "green",
					});
					return;
				}

				frappe.msgprint({
					title: __("Đã lấy số dư cần chuyển đổi"),
					message: __(
						"Tổng số dòng: {0}<br>Máy tự chuyển được (Tự động = 1): {1}<br><b>Phải rà soát, tự chọn TK đích (nền vàng): {2}</b>",
						[data.lines.length, data.auto_count, data.manual_count]
					),
					indicator: data.manual_count ? "orange" : "green",
				});
			},
		});
	},
});

frappe.ui.form.on("Vietnam TT99 Conversion Line", {
	// Grid render lại khi mở rộng dòng — tô lại màu cảnh báo
	form_render(frm) {
		tt99_highlight_manual_lines(frm);
	},
	lines_add(frm) {
		tt99_highlight_manual_lines(frm);
	},
	lines_remove(frm) {
		tt99_highlight_manual_lines(frm);
	},
});
