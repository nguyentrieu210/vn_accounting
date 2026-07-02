// Copyright (c) 2026, Trieu Nguyen and contributors
// For license information, please see license.txt

// Client script cho Vietnam Books Closing Setting:
// 2 nút "Khóa sổ" / "Bỏ khóa sổ" — ngày khóa sổ chỉ thay đổi qua 2 nút này.

frappe.ui.form.on("Vietnam Books Closing Setting", {
	refresh(frm) {
		// Company là khóa autoname — không cho đổi sau khi tạo
		frm.set_df_property("company", "read_only", frm.is_new() ? 0 : 1);

		if (frm.is_new()) {
			frm.set_intro(
				__("Chọn công ty và lưu bản ghi, sau đó dùng nút Khóa sổ / Bỏ khóa sổ."),
				"blue"
			);
			return;
		}

		if (frm.doc.closing_date) {
			frm.set_intro(
				__(
					"Sổ kế toán đã khóa đến hết ngày {0}. Chứng từ có ngày hạch toán từ ngày này trở về trước bị chặn thêm/sửa/hủy/xóa.",
					[frappe.datetime.str_to_user(frm.doc.closing_date)]
				),
				"red"
			);
		} else {
			frm.set_intro(__("Chưa khóa sổ — mọi chứng từ đều có thể chỉnh sửa."), "green");
		}

		frm.add_custom_button(__("Khóa sổ"), () => frm.events.show_close_dialog(frm));

		if (frm.doc.closing_date) {
			frm.add_custom_button(__("Bỏ khóa sổ"), () => frm.events.show_unlock_dialog(frm));
		}
	},

	show_close_dialog(frm) {
		frappe.prompt(
			[
				{
					fieldname: "closing_date",
					fieldtype: "Date",
					label: __("Khóa sổ đến hết ngày"),
					reqd: 1,
					default: frm.doc.closing_date || frappe.datetime.get_today(),
					description: __(
						"Sau khi khóa sổ, bạn sẽ không thể thêm/sửa/hủy/xóa các chứng từ được hạch toán kể từ ngày khóa sổ mới trở về trước."
					),
				},
				{
					fieldname: "reason",
					fieldtype: "Small Text",
					label: __("Lý do"),
				},
			],
			(values) => {
				frm.call("set_closing", {
					closing_date: values.closing_date,
					reason: values.reason || "",
				}).then(() => frm.reload_doc());
			},
			__("Khóa sổ kỳ kế toán"),
			__("Thực hiện")
		);
	},

	show_unlock_dialog(frm) {
		frappe.prompt(
			[
				{
					fieldname: "reason",
					fieldtype: "Small Text",
					label: __("Lý do bỏ khóa sổ"),
					reqd: 1,
					description: __(
						"Bắt buộc nhập — lý do được lưu vào nhật ký khóa sổ (Vietnam Books Closing Log) để phục vụ audit."
					),
				},
			],
			(values) => {
				frm.call("unlock", { reason: values.reason }).then(() => frm.reload_doc());
			},
			__("Bỏ khóa sổ kỳ kế toán"),
			__("Thực hiện")
		);
	},
});
