"""Custom Field lõi trên DocType chuẩn — module Khóa sổ kỳ kế toán (books_closing).

Company:
- vn_closing_date: ngày khóa sổ rolling-date, đồng bộ từ Vietnam Books Closing Setting,
  được vn_accounting.utils.closing.validate_books_closing đọc để chặn chứng từ.
  Nguồn BA: 02_ERPNext_Data_Model.md mục 2.8; 08_Implementation_Roadmap.md rủi ro #1.
- 5 chức danh ký chứng từ (Giám đốc / Kế toán trưởng / Thủ quỹ / Thủ kho / Người lập phiếu)
  dùng cho các Print Format 01-TT/02-TT/UNC/01-VT/02-VT...
  Nguồn BA: 08_Implementation_Roadmap.md GĐ0 (Company Info) + _raw/thietlap-phanquyen-import-in.md.

Được gộp bởi vn_accounting.setup.custom_fields.create_all_custom_fields (idempotent).
"""


def get_custom_fields():
	return {
		"Company": [
			{
				"fieldname": "vn_books_closing_section",
				"fieldtype": "Section Break",
				"label": "Khóa sổ kế toán (VN)",
				"insert_after": "country",
				"collapsible": 1,
			},
			{
				"fieldname": "vn_closing_date",
				"fieldtype": "Date",
				"label": "Ngày khóa sổ (VN)",
				"insert_after": "vn_books_closing_section",
				"read_only": 1,
				"no_copy": 1,
				"allow_on_submit": 0,
				"description": (
					"Ngày khóa sổ kỳ kế toán hiện hành (rolling-date). Chứng từ có ngày hạch toán"
					" nhỏ hơn hoặc bằng ngày này bị chặn thêm/sửa/hủy/xóa."
					" Quản lý qua Vietnam Books Closing Setting (nút Khóa sổ / Bỏ khóa sổ)"
					" — KHÔNG sửa tay trực tiếp trên Company."
				),
			},
			{
				"fieldname": "vn_signature_section",
				"fieldtype": "Section Break",
				"label": "Chữ ký chứng từ (VN)",
				"insert_after": "vn_closing_date",
				"collapsible": 1,
			},
			{
				"fieldname": "vn_signatory_director",
				"fieldtype": "Data",
				"label": "Giám đốc",
				"insert_after": "vn_signature_section",
				"description": "Họ tên in dưới chữ ký Giám đốc trên các Print Format chứng từ VN.",
			},
			{
				"fieldname": "vn_signatory_chief_accountant",
				"fieldtype": "Data",
				"label": "Kế toán trưởng",
				"insert_after": "vn_signatory_director",
				"description": "Họ tên in dưới chữ ký Kế toán trưởng trên các Print Format chứng từ VN.",
			},
			{
				"fieldname": "vn_signatory_cashier",
				"fieldtype": "Data",
				"label": "Thủ quỹ",
				"insert_after": "vn_signatory_chief_accountant",
				"description": "Họ tên in dưới chữ ký Thủ quỹ trên Phiếu thu/Phiếu chi, Sổ quỹ.",
			},
			{
				"fieldname": "vn_signatory_storekeeper",
				"fieldtype": "Data",
				"label": "Thủ kho",
				"insert_after": "vn_signatory_cashier",
				"description": "Họ tên in dưới chữ ký Thủ kho trên Phiếu nhập kho/Phiếu xuất kho.",
			},
			{
				"fieldname": "vn_signatory_preparer",
				"fieldtype": "Data",
				"label": "Người lập phiếu",
				"insert_after": "vn_signatory_storekeeper",
				"description": "Họ tên mặc định in dưới chữ ký Người lập phiếu (có thể ghi đè theo từng chứng từ).",
			},
		]
	}
