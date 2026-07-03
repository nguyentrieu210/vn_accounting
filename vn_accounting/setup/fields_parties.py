"""Custom Field đặc thù VN cho đối tượng Khách hàng / Nhà cung cấp.

Nguồn BA: danh mục đối tượng MISA AMIS có 2 cờ đặc thù không có sẵn trên ERPNext:
- "Là đối tượng nội bộ" (giao dịch nội bộ trong cùng tập đoàn — dùng khi hợp nhất
  báo cáo, loại trừ công nợ/doanh thu nội bộ);
- "Là Tổng công ty / chi nhánh" (phân biệt đơn vị cấp trên/chi nhánh trong hệ thống).

Đặt trên cả Customer lẫn Supplier (một đối tác có thể vừa là KH vừa là NCC). Không
đụng cờ is_internal_customer/is_internal_supplier gốc của ERPNext (dành cho luồng
Inter Company Invoice riêng) để tránh kích hoạt nghiệp vụ liên công ty ngoài ý muốn.
"""


def _party_flags(insert_after):
	return [
		{
			"fieldname": "vn_is_internal_party",
			"fieldtype": "Check",
			"label": "Là đối tượng nội bộ",
			"insert_after": insert_after,
			"description": "Đối tác nội bộ trong cùng tập đoàn — dùng để loại trừ khi hợp nhất BCTC.",
		},
		{
			"fieldname": "vn_is_head_or_branch",
			"fieldtype": "Check",
			"label": "Là Tổng công ty / chi nhánh",
			"insert_after": "vn_is_internal_party",
			"description": "Đánh dấu đơn vị cấp trên (tổng công ty) hoặc chi nhánh trong hệ thống.",
		},
	]


def get_custom_fields():
	return {
		"Customer": _party_flags("tax_id"),
		"Supplier": _party_flags("tax_id"),
	}
