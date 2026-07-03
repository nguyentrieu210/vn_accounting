"""Custom Field cho Kho — module buy_sell_stock.

Nguồn BA: _raw/kho.md — danh sách loại phiếu quan sát TRỰC TIẾP trên MISA AMIS:
- Phiếu nhập kho: 1. Thành phẩm sản xuất / 2. Hàng bán bị trả lại / 3. Khác (NVL thừa, HH thuê gia công,...)
- Phiếu xuất kho: 1. Bán hàng / 2. Sản xuất / 3. Xuất hàng cho chi nhánh khác / 4. Khác (Xuất sử dụng, góp vốn,...)
- Phiếu chuyển kho: Xuất kho kiêm vận chuyển nội bộ / Xuất kho gửi bán đại lý / Xuất chuyển kho nội bộ

ERPNext Stock Entry không có sẵn khái niệm "Loại phiếu nhập/xuất" theo phân loại
kế toán VN (02_ERPNext_Data_Model.md) — bổ sung Custom Field Select, tiền tố nhóm
"Nhập kho/Xuất kho/Chuyển kho" để phân biệt chiều vì Stock Entry dùng chung cho cả hai.
"""

STOCK_VOUCHER_TYPE_OPTIONS = "\n".join(
	[
		"",
		# Phiếu nhập kho (MISA: loại 1/2/3)
		"Nhập kho thành phẩm sản xuất",
		"Nhập kho hàng bán bị trả lại",
		"Nhập kho khác",
		# Phiếu xuất kho (MISA: loại 1/2/3/4)
		"Xuất kho bán hàng",
		"Xuất kho sản xuất",
		"Xuất kho cho chi nhánh khác",
		"Xuất kho khác",
		# Phiếu chuyển kho (MISA: 3 loại)
		"Xuất kho kiêm vận chuyển nội bộ",
		"Xuất kho gửi bán đại lý",
		"Xuất chuyển kho nội bộ",
	]
)


# Tính chất mặt hàng (MISA AMIS: Hàng hóa/Dịch vụ/NVL/Thành phẩm/CCDC) — quyết định
# TK kho ngầm định (156/—/152/155/153) và cách hạch toán; ERPNext không có sẵn khái niệm này.
ITEM_NATURE_OPTIONS = "\n".join(
	[
		"",
		"Hàng hóa",
		"Dịch vụ",
		"Nguyên vật liệu",
		"Thành phẩm",
		"Công cụ dụng cụ",
	]
)


def get_custom_fields():
	return {
		"Item": [
			{
				"fieldname": "vn_vat_rate",
				"fieldtype": "Percent",
				"label": "Thuế suất GTGT (%)",
				"insert_after": "vn_item_nature",
				"non_negative": 1,
				"description": (
					"Thuế suất GTGT riêng theo mặt hàng (MISA AMIS: 0/5/8/10%) — "
					"gợi ý thuế suất khi lập hóa đơn mua/bán có mặt hàng này. "
					"Để trống nếu dùng thuế suất theo nhóm thuế chung."
				),
			},
			{
				"fieldname": "vn_item_nature",
				"fieldtype": "Select",
				"label": "Tính chất",
				"insert_after": "item_group",
				"options": ITEM_NATURE_OPTIONS,
				"in_standard_filter": 1,
				"in_list_view": 1,
				"description": (
					"Tính chất mặt hàng theo MISA AMIS: Hàng hóa (156) / Dịch vụ / "
					"Nguyên vật liệu (152) / Thành phẩm (155) / Công cụ dụng cụ (153). "
					"Dùng để lọc danh mục và gợi ý TK kho khi lập chứng từ."
				),
			},
		],
		# TK ngầm định theo Item×Company: ERPNext v16 Item Default đã có sẵn TK kho/
		# doanh thu/giá vốn/chi phí/chiết khấu — chỉ thiếu 2 TK đặc thù VN dưới đây
		# (api/masters.py ghi/đọc; side-panel Hàng hóa của SPA /kt nhập theo số hiệu).
		"Item Default": [
			{
				"fieldname": "vn_sales_return_account",
				"fieldtype": "Link",
				"label": "TK hàng bán trả lại",
				"options": "Account",
				"insert_after": "income_account",
				"description": "TK ngầm định hạch toán hàng bán bị trả lại của mặt hàng (VD 5212/521).",
			},
			{
				"fieldname": "vn_sales_allowance_account",
				"fieldtype": "Link",
				"label": "TK giảm giá hàng bán",
				"options": "Account",
				"insert_after": "vn_sales_return_account",
				"description": "TK ngầm định hạch toán giảm giá hàng bán của mặt hàng (VD 5213/521).",
			},
		],
		"Stock Entry": [
			{
				"fieldname": "vn_stock_voucher_type",
				"fieldtype": "Select",
				"label": "Loại phiếu (kế toán VN)",
				"insert_after": "stock_entry_type",
				"options": STOCK_VOUCHER_TYPE_OPTIONS,
				"in_standard_filter": 1,
				"description": (
					"Phân loại phiếu nhập/xuất/chuyển kho theo nghiệp vụ kế toán VN (MISA AMIS): "
					"Nhập kho — thành phẩm sản xuất / hàng bán bị trả lại / khác; "
					"Xuất kho — bán hàng / sản xuất / cho chi nhánh khác / khác; "
					"Chuyển kho — kiêm vận chuyển nội bộ / gửi bán đại lý / nội bộ. "
					"Dùng làm Lý do xuất kho trên mẫu in 01-VT/02-VT."
				),
			},
			{
				"fieldname": "vn_counterparty_name",
				"fieldtype": "Data",
				"label": "Người giao/nhận hàng",
				"insert_after": "vn_stock_voucher_type",
				"description": "Họ tên người giao hàng (phiếu nhập) hoặc người nhận hàng (phiếu xuất) — in trên mẫu 01-VT/02-VT.",
			},
			{
				"fieldname": "vn_attached_docs_count",
				"fieldtype": "Int",
				"label": "Kèm theo (số chứng từ gốc)",
				"insert_after": "vn_counterparty_name",
				"non_negative": 1,
				"description": "Số lượng chứng từ gốc kèm theo phiếu.",
			},
		],
		"Delivery Note": [
			{
				"fieldname": "vn_counterparty_name",
				"fieldtype": "Data",
				"label": "Người nhận hàng",
				"insert_after": "set_posting_time",
				"description": "Họ tên người nhận hàng — in trên mẫu phiếu xuất kho.",
			},
			{
				"fieldname": "vn_attached_docs_count",
				"fieldtype": "Int",
				"label": "Kèm theo (số chứng từ gốc)",
				"insert_after": "vn_counterparty_name",
				"non_negative": 1,
				"description": "Số lượng chứng từ gốc kèm theo phiếu.",
			},
		],
		"Purchase Receipt": [
			{
				"fieldname": "vn_counterparty_name",
				"fieldtype": "Data",
				"label": "Người giao hàng",
				"insert_after": "set_posting_time",
				"description": "Họ tên người giao hàng — in trên mẫu phiếu nhập kho.",
			},
			{
				"fieldname": "vn_attached_docs_count",
				"fieldtype": "Int",
				"label": "Kèm theo (số chứng từ gốc)",
				"insert_after": "vn_counterparty_name",
				"non_negative": 1,
				"description": "Số lượng chứng từ gốc kèm theo phiếu.",
			},
		],
	}
