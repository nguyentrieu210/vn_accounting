"""Custom Field module Provision + COA TT99 (provision).

Company:
- vn_accounting_standard: chế độ kế toán VN áp cho company. Hook
  vn_accounting.provision.apply_vn_coa đọc field này — chỉ giá trị "TT99/2025"
  mới kích hoạt áp COA tự động, và chỉ trên Company MỚI chưa có chứng từ.

Được gộp bởi vn_accounting.setup.custom_fields.create_all_custom_fields (idempotent).
"""


def get_custom_fields():
	return {
		"Company": [
			{
				"fieldname": "vn_accounting_standard",
				"fieldtype": "Select",
				"label": "Chế độ kế toán (VN)",
				"options": "\nTT99/2025\nTT200/2014\nTT133/2016",
				"default": "TT99/2025",
				"insert_after": "country",
				"description": (
					"Chế độ kế toán Việt Nam áp dụng cho công ty. Hệ thống tài khoản"
					" tương ứng CHỈ được áp tự động khi tạo Company mới (country"
					" Vietnam) chưa có chứng từ/bút toán nào — đổi giá trị trên"
					" company đang hoạt động sẽ KHÔNG đổi hệ thống tài khoản."
				),
			},
		]
	}
