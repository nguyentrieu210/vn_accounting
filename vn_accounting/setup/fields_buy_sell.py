"""Custom Field cho Mua hàng / Bán hàng — module buy_sell_stock.

Nguồn BA:
- 02_ERPNext_Data_Model.md mục 2.3 (vòng đời hóa đơn điện tử VN trên Sales/Purchase Invoice)
- _raw/mua-ban-hoadon.md (field HĐĐT khai tay + tích hợp thương mại điện tử)

Nguyên tắc (ARCHITECTURE.md, mặc định thiết kế #4): HĐĐT chỉ là field NỘI BỘ
(mẫu số / ký hiệu / số / trạng thái nhập tay) — việc phát hành pháp lý (ký số,
cấp số qua CQT) thuộc workstream tích hợp nhà cung cấp HĐĐT, ngoài phạm vi app.
"""

EINVOICE_STATUS_OPTIONS = "\n".join(
	[
		"Chưa phát hành",
		"Đã phát hành",
		"Đã điều chỉnh",
		"Đã thay thế",
		"Đã hủy",
	]
)

MARKETPLACE_OPTIONS = "\n".join(
	[
		"",
		"Shopee",
		"Lazada",
		"TikTok Shop",
		"Tiki",
		"Sendo",
		"Website",
		"Khác",
	]
)


def get_custom_fields():
	return {
		"Sales Invoice": [
			# ---------------- Hóa đơn điện tử (VN) ----------------
			{
				"fieldname": "vn_einvoice_section",
				"fieldtype": "Section Break",
				"label": "Hóa đơn điện tử (VN)",
				"insert_after": "remarks",
				"collapsible": 1,
				"description": (
					"Thông tin hóa đơn điện tử ghi nhận NỘI BỘ (nhập tay/đối chiếu). "
					"Phát hành pháp lý (ký số, cấp mã CQT) cần tích hợp nhà cung cấp HĐĐT — ngoài phạm vi app."
				),
			},
			{
				"fieldname": "vn_einvoice_form_no",
				"fieldtype": "Data",
				"label": "Mẫu số",
				"insert_after": "vn_einvoice_section",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": "Mẫu số hóa đơn (ví dụ 1) theo Nghị định 123/2020/NĐ-CP, 70/2025/NĐ-CP.",
			},
			{
				"fieldname": "vn_einvoice_serial",
				"fieldtype": "Data",
				"label": "Ký hiệu",
				"insert_after": "vn_einvoice_form_no",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": "Ký hiệu hóa đơn (ví dụ C26TAA).",
			},
			{
				"fieldname": "vn_einvoice_number",
				"fieldtype": "Data",
				"label": "Số hóa đơn",
				"insert_after": "vn_einvoice_serial",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": "Số hóa đơn do CQT cấp dải số qua nhà cung cấp HĐĐT — nhập tay để đối chiếu, KHÔNG tự sinh.",
			},
			{
				"fieldname": "vn_einvoice_date",
				"fieldtype": "Date",
				"label": "Ngày hóa đơn",
				"insert_after": "vn_einvoice_number",
				"allow_on_submit": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "vn_einvoice_column",
				"fieldtype": "Column Break",
				"insert_after": "vn_einvoice_date",
			},
			{
				"fieldname": "vn_einvoice_status",
				"fieldtype": "Select",
				"label": "Trạng thái hóa đơn điện tử",
				"insert_after": "vn_einvoice_column",
				"options": EINVOICE_STATUS_OPTIONS,
				"default": "Chưa phát hành",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": (
					"Trạng thái theo dõi NỘI BỘ, không có giá trị pháp lý — phát hành thật phải qua "
					"nền tảng HĐĐT được cấp phép (tích hợp giai đoạn sau). "
					"Các giá trị Đã điều chỉnh/Đã thay thế/Đã hủy là [SUY LUẬN] từ tên menu MISA: "
					"DRAFT — cần kế toán trưởng xác nhận."
				),
			},
			{
				"fieldname": "vn_einvoice_lookup_code",
				"fieldtype": "Data",
				"label": "Mã tra cứu",
				"insert_after": "vn_einvoice_status",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": "Mã tra cứu HĐĐT trên cổng tra cứu của nhà cung cấp HĐĐT.",
			},
			{
				"fieldname": "vn_einvoice_lookup_url",
				"fieldtype": "Data",
				"label": "Đường dẫn tra cứu",
				"insert_after": "vn_einvoice_lookup_code",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": "Liên kết tới cổng tra cứu hóa đơn điện tử.",
			},
			# ---------------- Người mua hàng (VN) ----------------
			# MISA/HĐĐT: người mua trực tiếp có thể khác đối tượng công nợ (KH lẻ, cá nhân
			# đại diện). Ghi tên/CMND-CCCD/điện thoại người mua để in trên hóa đơn.
			{
				"fieldname": "vn_buyer_name",
				"fieldtype": "Data",
				"label": "Người mua hàng",
				"insert_after": "vn_einvoice_lookup_url",
				"allow_on_submit": 1,
				"description": "Tên người mua hàng in trên hóa đơn (có thể khác tên đối tượng công nợ — VD khách lẻ).",
			},
			{
				"fieldname": "vn_buyer_id_card",
				"fieldtype": "Data",
				"label": "CMND/CCCD/Hộ chiếu người mua",
				"insert_after": "vn_buyer_name",
				"allow_on_submit": 1,
				"description": "Số CMND/CCCD/hộ chiếu của người mua (khách lẻ cá nhân).",
			},
			{
				"fieldname": "vn_buyer_phone",
				"fieldtype": "Data",
				"label": "Điện thoại người mua",
				"insert_after": "vn_buyer_id_card",
				"allow_on_submit": 1,
			},
			# ---------------- Thương mại điện tử (VN) ----------------
			{
				"fieldname": "vn_ecommerce_section",
				"fieldtype": "Section Break",
				"label": "Thương mại điện tử (VN)",
				"insert_after": "vn_buyer_phone",
				"collapsible": 1,
				"description": "Thông tin đối soát bán hàng online theo sàn TMĐT.",
			},
			{
				"fieldname": "vn_marketplace",
				"fieldtype": "Select",
				"label": "Sàn thương mại điện tử",
				"insert_after": "vn_ecommerce_section",
				"options": MARKETPLACE_OPTIONS,
				"description": (
					"Danh sách sàn là [SUY LUẬN] (BA chỉ quan sát được dropdown, chưa thấy giá trị): "
					"DRAFT — cần kế toán trưởng xác nhận."
				),
			},
			{
				"fieldname": "vn_shop_name",
				"fieldtype": "Data",
				"label": "Tên shop",
				"insert_after": "vn_marketplace",
			},
			{
				"fieldname": "vn_ecommerce_column",
				"fieldtype": "Column Break",
				"insert_after": "vn_shop_name",
			},
			{
				"fieldname": "vn_external_order_no",
				"fieldtype": "Data",
				"label": "Số đơn hàng hệ thống khác",
				"insert_after": "vn_ecommerce_column",
				"description": "Số đơn hàng từ sàn/hệ thống bán hàng khác, phục vụ đối soát.",
			},
			{
				"fieldname": "vn_delivery_success_date",
				"fieldtype": "Date",
				"label": "Ngày giao hàng thành công",
				"insert_after": "vn_external_order_no",
				"allow_on_submit": 1,
			},
		],
		"Purchase Invoice": [
			# ---------------- Hóa đơn đầu vào (VN) ----------------
			{
				"fieldname": "vn_einvoice_section",
				"fieldtype": "Section Break",
				"label": "Hóa đơn đầu vào (VN)",
				"insert_after": "remarks",
				"collapsible": 1,
				"description": "Khai tay thông tin hóa đơn GTGT đầu vào theo hóa đơn giấy/điện tử nhà cung cấp gửi.",
			},
			{
				"fieldname": "vn_einvoice_form_no",
				"fieldtype": "Data",
				"label": "Mẫu số",
				"insert_after": "vn_einvoice_section",
				"allow_on_submit": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "vn_einvoice_serial",
				"fieldtype": "Data",
				"label": "Ký hiệu",
				"insert_after": "vn_einvoice_form_no",
				"allow_on_submit": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "vn_einvoice_number",
				"fieldtype": "Data",
				"label": "Số hóa đơn",
				"insert_after": "vn_einvoice_serial",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": "Số hóa đơn trên hóa đơn nhà cung cấp — hệ thống cảnh báo mềm nếu trùng (cùng NCC + số HĐ + ký hiệu).",
			},
			{
				"fieldname": "vn_einvoice_column",
				"fieldtype": "Column Break",
				"insert_after": "vn_einvoice_number",
			},
			{
				"fieldname": "vn_einvoice_date",
				"fieldtype": "Date",
				"label": "Ngày hóa đơn",
				"insert_after": "vn_einvoice_column",
				"allow_on_submit": 1,
				"no_copy": 1,
			},
			{
				"fieldname": "vn_einvoice_lookup_code",
				"fieldtype": "Data",
				"label": "Mã tra cứu",
				"insert_after": "vn_einvoice_date",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": "Mã tra cứu HĐĐT trên cổng tra cứu của nhà cung cấp HĐĐT bên bán.",
			},
			{
				"fieldname": "vn_einvoice_lookup_url",
				"fieldtype": "Data",
				"label": "Đường dẫn tra cứu",
				"insert_after": "vn_einvoice_lookup_code",
				"allow_on_submit": 1,
				"no_copy": 1,
			},
		],
	}
