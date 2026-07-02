// Copyright (c) 2026, Trieu Nguyen and contributors
// License: MIT. See license.txt

frappe.ui.form.on("Vietnam Profit Allocation Voucher", {
	setup(frm) {
		const account_query = () => ({
			filters: {
				company: frm.doc.company,
				is_group: 0,
			},
		});
		frm.set_query("account", "allocations", account_query);
		frm.set_query("debit_account", "allocations", account_query);
		frm.set_query("credit_account", "allocations", account_query);
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Lấy số liệu kết chuyển"), () =>
				frm.trigger("get_allocation_lines")
			).addClass("btn-primary");
		}
	},

	to_date(frm) {
		// Ngày hạch toán mặc định bằng "Đến ngày"
		if (frm.doc.to_date && !frm.doc.posting_date) {
			frm.set_value("posting_date", frm.doc.to_date);
		}
	},

	get_allocation_lines(frm) {
		if (!frm.doc.company || !frm.doc.from_date || !frm.doc.to_date) {
			frappe.msgprint({
				title: __("Thiếu thông tin"),
				message: __("Vui lòng nhập Công ty, Từ ngày và Đến ngày trước khi lấy số liệu."),
				indicator: "orange",
			});
			return;
		}
		frm.call({
			method: "get_allocation_lines",
			doc: frm.doc,
			freeze: true,
			freeze_message: __("Đang tổng hợp số liệu kết chuyển..."),
			callback(r) {
				if (!r.message) return;
				const data = r.message;

				frm.clear_table("allocations");
				(data.lines || []).forEach((line) => {
					const row = frm.add_child("allocations");
					Object.assign(row, line);
				});
				frm.set_value("total_income", data.total_income);
				frm.set_value("total_expense", data.total_expense);
				frm.set_value("profit_amount", data.profit_amount);
				frm.refresh_field("allocations");

				if (!data.lines || !data.lines.length) {
					frappe.msgprint({
						title: __("Không có số liệu"),
						message: __(
							"Không có tài khoản đầu 5/6/7/8 nào phát sinh trong kỳ {0} — {1}.",
							[
								frappe.datetime.str_to_user(frm.doc.from_date),
								frappe.datetime.str_to_user(frm.doc.to_date),
							]
						),
						indicator: "orange",
					});
					return;
				}

				const currency =
					typeof erpnext !== "undefined" && erpnext.get_currency
						? erpnext.get_currency(frm.doc.company)
						: undefined;
				const fmt = (v) => format_currency(v, currency);
				const label =
					data.profit_amount >= 0 ? __("Lãi trong kỳ") : __("Lỗ trong kỳ");
				frappe.msgprint({
					title: __("Đã lấy số liệu kết chuyển"),
					message: __(
						"Số dòng kết chuyển: {0}<br>Tổng doanh thu, thu nhập: {1}<br>Tổng chi phí: {2}<br><b>{3}: {4}</b>",
						[
							data.lines.length,
							fmt(data.total_income),
							fmt(data.total_expense),
							label,
							fmt(Math.abs(data.profit_amount)),
						]
					),
					indicator: data.profit_amount >= 0 ? "green" : "red",
				});
			},
		});
	},
});
