"""Custom Field trên Asset (TSCĐ): khấu hao theo luật thuế TNDN.

MISA tách riêng khấu hao kế toán và khấu hao được trừ theo luật thuế TNDN
(giới hạn giá trị tính khấu hao, ví dụ xe ô tô dưới 9 chỗ trên 1,6 tỷ đồng).
Các field này chỉ ghi nhận thông tin phục vụ quyết toán thuế — KHÔNG can thiệp
Depreciation Schedule chuẩn của ERPNext.

Nguồn BA: 02_ERPNext_Data_Model.md mục 2.6 [SUY LUẬN],
_raw/tscd-ccdc-giathanh-tonghop.md phần TSCĐ.
DRAFT — cần kế toán trưởng xác nhận.

Được gộp tự động qua setup/custom_fields.py (FIELD_MODULES đã khai báo sẵn
"vn_accounting.setup.fields_asset").
"""

DRAFT_NOTE = "DRAFT — cần kế toán trưởng xác nhận"


def get_custom_fields():
	return {
		"Asset": [
			{
				"fieldname": "vn_tax_depreciation_section",
				"fieldtype": "Section Break",
				"label": "Khấu hao theo luật thuế TNDN",
				"insert_after": "calculate_depreciation",
				"collapsible": 1,
				"description": DRAFT_NOTE,
			},
			{
				"fieldname": "vn_tax_depreciation_limited",
				"fieldtype": "Check",
				"label": "Giới hạn giá trị tính KH theo luật thuế TNDN",
				"insert_after": "vn_tax_depreciation_section",
				"description": f"Tích khi giá trị tính khấu hao được trừ theo luật thuế TNDN"
				f" nhỏ hơn nguyên giá kế toán. {DRAFT_NOTE}",
			},
			{
				"fieldname": "vn_tax_depreciation_rate",
				"fieldtype": "Percent",
				"label": "Tỷ lệ tính KH theo luật thuế TNDN (%)",
				"insert_after": "vn_tax_depreciation_limited",
				"depends_on": "vn_tax_depreciation_limited",
				"description": f"Tỷ lệ khấu hao năm được trừ khi quyết toán thuế TNDN. {DRAFT_NOTE}",
			},
			{
				"fieldname": "vn_tax_depreciation_note",
				"fieldtype": "Small Text",
				"label": "Ghi chú khấu hao theo luật thuế TNDN",
				"insert_after": "vn_tax_depreciation_rate",
				"description": f"Căn cứ pháp lý / cách xác định phần chênh lệch khấu hao"
				f" kế toán và thuế. {DRAFT_NOTE}",
			},
		]
	}
