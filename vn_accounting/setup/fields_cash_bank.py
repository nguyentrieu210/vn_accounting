"""Custom Field cho module Chứng từ tiền mặt / tiền gửi (Phiếu thu, Phiếu chi, UNC).

Nguồn BA: 02_ERPNext_Data_Model.md (mục Custom Field Journal Entry/Payment Entry),
_raw/tong-quan-tien.md (danh sách 5 loại lý do thu + 10 loại lý do chi của MISA).

Thiết kế đã chốt (ARCHITECTURE.md, mặc định #2): Phiếu thu/Phiếu chi = Journal Entry
+ custom field; Ủy nhiệm chi (UNC) = Payment Entry + custom field.
"""

import frappe

# Naming series theo BA 02: Phiếu thu PT-, Phiếu chi PC- (Journal Entry),
# Ủy nhiệm chi UNC- (Payment Entry). Chỉ BỔ SUNG option — không đổi series
# mặc định của ERPNext, người dùng tự chọn series khi lập chứng từ.
NAMING_SERIES_ADDITIONS = {
	"Journal Entry": ["PT-.#####", "PC-.#####"],
	"Payment Entry": ["UNC-.#####"],
}


def ensure_naming_series():
	"""Bổ sung (idempotent, qua Property Setter) series PT-/PC-/UNC- vào field
	naming_series của Journal Entry/Payment Entry. Gọi từ install.ensure_customizations."""
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	for doctype, additions in NAMING_SERIES_ADDITIONS.items():
		if not frappe.db.exists("DocType", doctype):
			continue
		field = frappe.get_meta(doctype).get_field("naming_series")
		if not field:
			continue
		options = (field.options or "").split("\n")
		missing = [series for series in additions if series not in options]
		if not missing:
			continue
		make_property_setter(
			doctype,
			"naming_series",
			"options",
			"\n".join(options + missing),
			"Text",
			validate_fields_for_doctype=False,
		)

# 5 loại lý do THU — ĐÚNG NGUYÊN VĂN design SPA /kt
# (design/project/Toka Kế Toán.dc.html, dropdown "Loại phiếu thu", ~dòng 3245)
RECEIPT_PURPOSES = [
	"1. Thu tiền khách hàng",
	"2. Thu hoàn tạm ứng",
	"3. Thu tiền vay",
	"4. Rút tiền gửi về quỹ",
	"5. Thu khác",
]

# 10 loại lý do CHI — ĐÚNG NGUYÊN VĂN design SPA /kt
# (design/project/Toka Kế Toán.dc.html, dropdown "Loại phiếu chi", ~dòng 3246/3360)
PAYMENT_PURPOSES = [
	"1. Trả tiền nhà cung cấp",
	"2. Tạm ứng cho nhân viên",
	"3. Chi mua ngoài có hóa đơn",
	"4. Chi mua ngoài không có hóa đơn",
	"5. Trả lương nhân viên",
	"6. Nộp bảo hiểm xã hội",
	"7. Nộp thuế GTGT",
	"8. Nộp thuế khác",
	"9. Trả nợ vay",
	"10. Nộp thuế TNDN tạm tính",
]

# 10 loại lý do chi của UNC (chứng từ TIỀN GỬI — Payment Entry) — NGUYÊN VĂN
# MISA (_raw/tong-quan-tien.md dòng 211, form UNC): cấu trúc giống Phiếu chi
# nhưng thứ tự khác và thêm "Trả các khoản vay"/"Chuyển tiền cho chi nhánh
# khác"/"Chi cho vay". Bảng map loại→TK Nợ nằm ở frontend
# (bank/bankVoucherStore.js UNC_RULES — 1:331, 2:341, 3:141, 7:1368/136, 8:1288...).
UNC_PAYMENT_PURPOSES = [
	"1. Trả tiền nhà cung cấp (không theo hóa đơn)",
	"2. Trả các khoản vay",
	"3. Tạm ứng cho nhân viên",
	"4. Chi mua ngoài có hóa đơn",
	"5. Trả lương tạm ứng cho nhân viên",
	"6. Trả lương nhân viên",
	"7. Chuyển tiền cho chi nhánh khác",
	"8. Chi cho vay",
	"9. Chi khác",
	"10. Nộp thuế TNDN tạm tính",
]

# Loại lý do THU tiền gửi (Báo có — Payment Entry Receive) — theo audit
# MISA_Parity_Audit.md (gap UNC/Báo có): Thu KH / hoàn ứng / thu vay / thu khác.
# Đối xứng 5 loại lý do thu tiền mặt nhưng BỎ "Rút tiền gửi về quỹ" (nghiệp vụ
# đó thuộc chiều tiền mặt/chuyển nội bộ, không phải Báo có).
BANK_RECEIPT_PURPOSES = [
	"1. Thu tiền khách hàng",
	"2. Thu hoàn tạm ứng",
	"3. Thu tiền vay",
	"4. Thu khác",
]

# Options Select cho Payment Entry.vn_voucher_purpose: dòng rỗng + 10 CHI (UNC)
# + 4 THU (Báo có). Frontend tách 2 nhóm theo chỗ số thứ tự reset về 1
# (bankVoucherStore.loadBankPurposeOptions — cùng thuật toán voucherFormStore).
BANK_PURPOSE_OPTIONS = "\n".join([""] + UNC_PAYMENT_PURPOSES + BANK_RECEIPT_PURPOSES)

# Backward-compat: bộ option cũ theo tên MISA quan sát trong
# misa-amis-ba/_raw/tong-quan-tien.md (form PT00005/PC00001) — GIỮ trong list
# để chứng từ đã lập với giá trị cũ không bị mất giá trị Select khi migrate.
LEGACY_RECEIPT_PURPOSES = [
	"Thu tiền khách hàng (không theo hóa đơn)",
	"Thu hoàn ứng nhân viên",
	"Rút tiền gửi về nhập quỹ",
	"Thu hồi các khoản cho vay",
	"Thu khác",
]

LEGACY_PAYMENT_PURPOSES = [
	"Trả tiền nhà cung cấp (không theo hóa đơn)",
	"Tạm ứng cho nhân viên",
	"Chi mua ngoài có hóa đơn",
	"Trả lương tạm ứng cho nhân viên",
	"Trả lương nhân viên",
	"Chuyển tiền cho chi nhánh khác",
	"Gửi tiền vào ngân hàng",
	"Chi cho vay",
	"Chi khác",
	"Nộp thuế TNDN tạm tính",
]


def _build_purpose_options():
	"""Ghép options Select: dòng rỗng + 5 Thu + 10 Chi (nguyên văn design),
	rồi nối các option cũ (MISA text) chưa trùng — backward-compat dữ liệu cũ."""
	options = [""] + RECEIPT_PURPOSES + PAYMENT_PURPOSES
	for legacy in LEGACY_RECEIPT_PURPOSES + LEGACY_PAYMENT_PURPOSES:
		if legacy not in options:
			options.append(legacy)
	return "\n".join(options)


VOUCHER_PURPOSE_OPTIONS = _build_purpose_options()


def get_custom_fields():
	return {
		"Journal Entry": [
			{
				"fieldname": "vn_cash_voucher_section",
				"fieldtype": "Section Break",
				"label": "Chứng từ tiền (VN)",
				"insert_after": "cheque_date",
				"collapsible": 1,
				"description": (
					"Thông tin Phiếu thu/Phiếu chi tiền mặt theo mẫu 01-TT/02-TT "
					"(Thông tư 200/2014/TT-BTC)."
				),
			},
			{
				"fieldname": "vn_voucher_kind",
				"fieldtype": "Select",
				"label": "Loại chứng từ tiền",
				"options": "\nPhiếu thu\nPhiếu chi",
				"insert_after": "vn_cash_voucher_section",
				"in_standard_filter": 1,
				"description": "Phiếu thu (mẫu 01-TT) hoặc Phiếu chi (mẫu 02-TT) — dùng cho mẫu in và Sổ quỹ.",
				"translatable": 0,
			},
			{
				"fieldname": "vn_voucher_purpose",
				"fieldtype": "Select",
				"label": "Loại lý do thu/chi",
				"options": VOUCHER_PURPOSE_OPTIONS,
				"insert_after": "vn_voucher_kind",
				"in_standard_filter": 1,
				"description": (
					"Danh mục lý do theo design SPA /kt (tương đương MISA AMIS): "
					"5 loại lý do thu (Phiếu thu) + 10 loại lý do chi (Phiếu chi); "
					"kèm các option cũ giữ lại cho chứng từ đã lập."
				),
				"translatable": 0,
			},
			{
				"fieldname": "vn_cash_voucher_column_break",
				"fieldtype": "Column Break",
				"insert_after": "vn_voucher_purpose",
			},
			{
				"fieldname": "vn_counterparty_name",
				"fieldtype": "Data",
				"label": "Người nộp/nhận tiền",
				"insert_after": "vn_cash_voucher_column_break",
				"description": "Họ tên người nộp tiền (Phiếu thu) / người nhận tiền (Phiếu chi) — tách riêng với Tên đối tượng.",
				"translatable": 0,
			},
			{
				"fieldname": "vn_counterparty_address",
				"fieldtype": "Data",
				"label": "Địa chỉ",
				"insert_after": "vn_counterparty_name",
				"description": "Địa chỉ người nộp/nhận tiền in trên mẫu 01-TT/02-TT.",
				"translatable": 0,
			},
			{
				"fieldname": "vn_attached_docs_count",
				"fieldtype": "Int",
				"label": "Kèm theo ... chứng từ gốc",
				"insert_after": "vn_counterparty_address",
				"description": "Số lượng chứng từ gốc kèm theo, in trên dòng 'Kèm theo ... chứng từ gốc'.",
			},
		],
		"Payment Entry": [
			{
				"fieldname": "vn_payment_method",
				"fieldtype": "Select",
				"label": "Phương thức thanh toán",
				"options": "Ủy nhiệm chi\nSéc\nTiền mặt\nKhác",
				"default": "Ủy nhiệm chi",
				"insert_after": "mode_of_payment",
				"in_standard_filter": 1,
				"description": (
					"Phương thức thanh toán trên chứng từ ngân hàng (UNC = Ủy nhiệm chi). "
					"DRAFT — cần kế toán trưởng xác nhận (BA chỉ quan sát được giá trị 'Ủy nhiệm chi', "
					"các giá trị khác là suy luận)."
				),
				"translatable": 0,
			},
			{
				"fieldname": "vn_voucher_purpose",
				"fieldtype": "Select",
				"label": "Loại lý do chi",
				"options": BANK_PURPOSE_OPTIONS,
				"insert_after": "vn_payment_method",
				"in_standard_filter": 1,
				"description": (
					"Danh mục lý do chứng từ tiền gửi theo MISA: 10 loại lý do chi (UNC) "
					"+ 4 loại lý do thu (Báo có). Bảng map loại→TK đối ứng nằm ở form "
					"Tiền gửi của SPA /kt (bankVoucherStore)."
				),
				"translatable": 0,
			},
			{
				"fieldname": "vn_counterparty_name",
				"fieldtype": "Data",
				"label": "Người nộp/nhận tiền",
				"insert_after": "vn_voucher_purpose",
				"description": "Họ tên người nộp/nhận tiền in trên chứng từ (tách riêng với Tên đối tượng).",
				"translatable": 0,
			},
			{
				"fieldname": "vn_counterparty_address",
				"fieldtype": "Data",
				"label": "Địa chỉ",
				"insert_after": "vn_counterparty_name",
				"description": "Địa chỉ đơn vị/người nhận tiền in trên Ủy nhiệm chi.",
				"translatable": 0,
			},
			{
				"fieldname": "vn_attached_docs_count",
				"fieldtype": "Int",
				"label": "Kèm theo ... chứng từ gốc",
				"insert_after": "vn_counterparty_address",
				"description": "Số lượng chứng từ gốc kèm theo.",
			},
		],
	}
