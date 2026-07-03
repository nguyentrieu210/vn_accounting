"""Custom Field: Hóa đơn điều chỉnh / thay thế (VN) trên Sales Invoice.

Nguồn BA: MISA AMIS "Xử lý hóa đơn sai sót" — khi hóa đơn đã phát hành có sai
sót thì lập HĐ điều chỉnh (adjust) hoặc HĐ thay thế (replace), và HĐ mới phải
GIỮ LIÊN KẾT NGƯỢC tới hóa đơn gốc (theo NĐ 123/2020/NĐ-CP, NĐ 70/2025/NĐ-CP,
TT 99/2025). Hai field bổ sung so với khối HĐĐT ở fields_buy_sell.py:

- vn_einvoice_type: phân loại hóa đơn (Gốc / Điều chỉnh / Thay thế / Chiết khấu /
  Thương mại) — mặc định "Gốc";
- vn_original_invoice: Link tới Sales Invoice gốc bị điều chỉnh/thay thế, chỉ
  hiện khi loại khác "Gốc".

Chèn NGAY SAU khối HĐĐT hiện có (vn_einvoice_lookup_url) để nhóm cùng chỗ. Đây
là field NỘI BỘ để theo dõi/đối chiếu — phát hành pháp lý vẫn thuộc tích hợp
nhà cung cấp HĐĐT (ngoài phạm vi app).
"""

EINVOICE_TYPE_OPTIONS = "\n".join(
	[
		"Gốc",
		"Điều chỉnh",
		"Thay thế",
		"Chiết khấu",
		"Thương mại",
	]
)


def get_custom_fields():
	return {
		"Sales Invoice": [
			{
				"fieldname": "vn_einvoice_type",
				"fieldtype": "Select",
				"label": "Loại hóa đơn",
				"insert_after": "vn_einvoice_lookup_url",
				"options": EINVOICE_TYPE_OPTIONS,
				"default": "Gốc",
				"allow_on_submit": 1,
				"no_copy": 1,
				"description": (
					"Phân loại hóa đơn: Gốc / Điều chỉnh / Thay thế / Chiết khấu / "
					"Thương mại. HĐ điều chỉnh/thay thế phải trỏ về hóa đơn gốc."
				),
			},
			{
				"fieldname": "vn_original_invoice",
				"fieldtype": "Link",
				"label": "Hóa đơn gốc",
				"options": "Sales Invoice",
				"insert_after": "vn_einvoice_type",
				"allow_on_submit": 1,
				"no_copy": 1,
				"depends_on": "eval:doc.vn_einvoice_type && doc.vn_einvoice_type!='Gốc'",
				"description": "HĐ gốc bị điều chỉnh/thay thế — giữ liên kết ngược để tra soát chuỗi hóa đơn.",
			},
		],
	}
