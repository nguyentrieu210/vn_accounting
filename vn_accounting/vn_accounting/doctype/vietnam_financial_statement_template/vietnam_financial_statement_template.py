# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""Vietnam Financial Statement Template — mẫu BCTC data-driven.

Kèm build_default_templates(): tạo idempotent 2 mẫu mặc định TT200
("B01-DN TT200", "B02-DN TT200") + 3 mẫu TT99/2025 đọc từ
data/vn_tt99_fs_templates.json ("B01-DN TT99" — Báo cáo tình hình tài chính,
"B02-DN TT99", "B03-DN TT99 Truc Tiep"). Mỗi cặp (loại báo cáo, thông tư)
có 1 mẫu mặc định. Mapping chỉ tiêu ↔ TK là [SUY LUẬN theo quy định công
khai] của BA / nguồn thứ cấp — DRAFT, cần kế toán trưởng xác nhận trước khi
dùng nộp báo cáo chính thức.
"""

import json
from pathlib import Path

import frappe
from frappe import _
from frappe.model.document import Document

from vn_accounting.vn_accounting.report.fs_engine import (
	parse_account_tokens,
	parse_maso_tokens,
)

DRAFT_NOTE = "DRAFT — cần kế toán trưởng xác nhận"

# 3 mẫu TT99/2025 (B01/B02/B03-DN) — data-driven, sinh từ nguồn thứ cấp
TT99_TEMPLATES_PATH = Path(__file__).resolve().parents[2] / "data" / "vn_tt99_fs_templates.json"


class VietnamFinancialStatementTemplate(Document):
	def validate(self):
		self.validate_lines()
		self.ensure_single_default()

	def validate_lines(self):
		seen = set()
		for line in self.lines:
			ma_so = (line.ma_so or "").strip()
			if ma_so:
				if ma_so in seen:
					frappe.throw(_("Dòng {0}: Mã số {1} bị trùng trong mẫu").format(line.idx, ma_so))
				seen.add(ma_so)
			elif line.formula_type != "Nhập tay":
				frappe.throw(
					_("Dòng {0}: thiếu Mã số (chỉ dòng tiêu đề 'Nhập tay' được để trống Mã số)").format(
						line.idx
					)
				)
			expression = (line.expression or "").strip()
			if line.formula_type == "Nhập tay" or not expression:
				continue
			try:
				if line.formula_type == "Tổng mã số":
					parse_maso_tokens(expression)
				else:
					parse_account_tokens(expression)
			except ValueError as exc:
				frappe.throw(_("Dòng {0} (mã số {1}): {2}").format(line.idx, ma_so or "?", str(exc)))

		# Mọi tham chiếu "Tổng mã số" phải trỏ tới mã số tồn tại trong mẫu
		for line in self.lines:
			if line.formula_type != "Tổng mã số" or not (line.expression or "").strip():
				continue
			for token in parse_maso_tokens(line.expression):
				if token["code"] not in seen:
					frappe.throw(
						_("Dòng {0} (mã số {1}): tham chiếu tới mã số {2} không tồn tại trong mẫu").format(
							line.idx, line.ma_so, token["code"]
						)
					)

	def ensure_single_default(self):
		"""Mỗi cặp (loại báo cáo, thông tư) chỉ có 1 mẫu mặc định."""
		if not self.is_default:
			return
		others = frappe.get_all(
			"Vietnam Financial Statement Template",
			filters={
				"statement_type": self.statement_type,
				"circular": self.circular,
				"is_default": 1,
				"name": ["!=", self.name],
			},
			pluck="name",
		)
		for name in others:
			frappe.db.set_value("Vietnam Financial Statement Template", name, "is_default", 0)


# ---------------------------------------------------------------------------
# Mẫu mặc định TT200 (DRAFT — cần kế toán trưởng xác nhận)
# Mỗi dòng: (ma_so, chi_tieu, thuyet_minh, formula_type, expression, indent, is_bold)
# ---------------------------------------------------------------------------

B01_DN_TT200_LINES = [
	("", "TÀI SẢN", "", "Nhập tay", "", 0, 1),
	("100", "A. TÀI SẢN NGẮN HẠN", "", "Tổng mã số", "110,120,130,140,150", 0, 1),
	("110", "I. Tiền và các khoản tương đương tiền", "", "Tổng mã số", "111,112", 1, 1),
	("111", "1. Tiền", "", "Số dư TK", "111:DU_NO,112:DU_NO,113:DU_NO", 2, 0),
	("112", "2. Các khoản tương đương tiền", "", "Nhập tay", "", 2, 0),
	("120", "II. Đầu tư tài chính ngắn hạn", "", "Tổng mã số", "121,122,123", 1, 1),
	("121", "1. Chứng khoán kinh doanh", "", "Số dư TK", "121:DU_NO", 2, 0),
	("122", "2. Dự phòng giảm giá chứng khoán kinh doanh (*)", "", "Số dư TK", "-2291:DU_CO", 2, 0),
	("123", "3. Đầu tư nắm giữ đến ngày đáo hạn", "", "Số dư TK", "1281:DU_NO,1282:DU_NO,1288:DU_NO", 2, 0),
	("130", "III. Các khoản phải thu ngắn hạn", "", "Tổng mã số", "131,132,133,134,135,136,137,139", 1, 1),
	("131", "1. Phải thu ngắn hạn của khách hàng", "", "Số dư TK", "131:DU_NO", 2, 0),
	("132", "2. Trả trước cho người bán ngắn hạn", "", "Số dư TK", "331:DU_NO", 2, 0),
	("133", "3. Phải thu nội bộ ngắn hạn", "", "Số dư TK", "1362:DU_NO,1363:DU_NO,1368:DU_NO", 2, 0),
	("134", "4. Phải thu theo tiến độ kế hoạch hợp đồng xây dựng", "", "Số dư TK", "337:DU_NO", 2, 0),
	("135", "5. Phải thu về cho vay ngắn hạn", "", "Số dư TK", "1283:DU_NO", 2, 0),
	(
		"136",
		"6. Phải thu ngắn hạn khác",
		"",
		"Số dư TK",
		"1385:DU_NO,1388:DU_NO,334:DU_NO,338:DU_NO,141:DU_NO,244:DU_NO",
		2,
		0,
	),
	("137", "7. Dự phòng phải thu ngắn hạn khó đòi (*)", "", "Số dư TK", "-2293:DU_CO", 2, 0),
	("139", "8. Tài sản thiếu chờ xử lý", "", "Số dư TK", "1381:DU_NO", 2, 0),
	("140", "IV. Hàng tồn kho", "", "Tổng mã số", "141,149", 1, 1),
	(
		"141",
		"1. Hàng tồn kho",
		"",
		"Số dư TK",
		"151:DU_NO,152:DU_NO,153:DU_NO,154:DU_NO,155:DU_NO,156:DU_NO,157:DU_NO,158:DU_NO",
		2,
		0,
	),
	("149", "2. Dự phòng giảm giá hàng tồn kho (*)", "", "Số dư TK", "-2294:DU_CO", 2, 0),
	("150", "V. Tài sản ngắn hạn khác", "", "Tổng mã số", "151,152,153,154", 1, 1),
	("151", "1. Chi phí trả trước ngắn hạn", "", "Số dư TK", "242:DU_NO", 2, 0),
	("152", "2. Thuế giá trị gia tăng được khấu trừ", "", "Số dư TK", "133:DU_NO", 2, 0),
	("153", "3. Thuế và các khoản khác phải thu Nhà nước", "", "Số dư TK", "333:DU_NO", 2, 0),
	("154", "4. Giao dịch mua bán lại trái phiếu Chính phủ", "", "Số dư TK", "171:DU_NO", 2, 0),
	("200", "B. TÀI SẢN DÀI HẠN", "", "Tổng mã số", "210,220,230,240,250,260", 0, 1),
	("210", "I. Các khoản phải thu dài hạn", "", "Tổng mã số", "211,212,213,214,215,216,219", 1, 1),
	("211", "1. Phải thu dài hạn của khách hàng", "", "Nhập tay", "", 2, 0),
	("212", "2. Trả trước cho người bán dài hạn", "", "Nhập tay", "", 2, 0),
	("213", "3. Vốn kinh doanh ở đơn vị trực thuộc", "", "Số dư TK", "1361:DU_NO", 2, 0),
	("214", "4. Phải thu nội bộ dài hạn", "", "Nhập tay", "", 2, 0),
	("215", "5. Phải thu về cho vay dài hạn", "", "Nhập tay", "", 2, 0),
	("216", "6. Phải thu dài hạn khác", "", "Nhập tay", "", 2, 0),
	("219", "7. Dự phòng phải thu dài hạn khó đòi (*)", "", "Nhập tay", "", 2, 0),
	("220", "II. Tài sản cố định", "", "Tổng mã số", "221,224,227", 1, 1),
	("221", "1. Tài sản cố định hữu hình", "", "Tổng mã số", "222,223", 2, 0),
	("222", "- Nguyên giá", "", "Số dư TK", "211:DU_NO", 3, 0),
	("223", "- Giá trị hao mòn lũy kế (*)", "", "Số dư TK", "-2141:DU_CO", 3, 0),
	("224", "2. Tài sản cố định thuê tài chính", "", "Tổng mã số", "225,226", 2, 0),
	("225", "- Nguyên giá", "", "Số dư TK", "212:DU_NO", 3, 0),
	("226", "- Giá trị hao mòn lũy kế (*)", "", "Số dư TK", "-2142:DU_CO", 3, 0),
	("227", "3. Tài sản cố định vô hình", "", "Tổng mã số", "228,229", 2, 0),
	("228", "- Nguyên giá", "", "Số dư TK", "213:DU_NO", 3, 0),
	("229", "- Giá trị hao mòn lũy kế (*)", "", "Số dư TK", "-2143:DU_CO", 3, 0),
	("230", "III. Bất động sản đầu tư", "", "Tổng mã số", "231,232", 1, 1),
	("231", "- Nguyên giá", "", "Số dư TK", "217:DU_NO", 2, 0),
	("232", "- Giá trị hao mòn lũy kế (*)", "", "Số dư TK", "-2147:DU_CO", 2, 0),
	("240", "IV. Tài sản dở dang dài hạn", "", "Tổng mã số", "241,242", 1, 1),
	("241", "1. Chi phí sản xuất, kinh doanh dở dang dài hạn", "", "Nhập tay", "", 2, 0),
	("242", "2. Chi phí xây dựng cơ bản dở dang", "", "Số dư TK", "241:DU_NO", 2, 0),
	("250", "V. Đầu tư tài chính dài hạn", "", "Tổng mã số", "251,252,253,254,255", 1, 1),
	("251", "1. Đầu tư vào công ty con", "", "Số dư TK", "221:DU_NO", 2, 0),
	("252", "2. Đầu tư vào công ty liên doanh, liên kết", "", "Số dư TK", "222:DU_NO", 2, 0),
	("253", "3. Đầu tư góp vốn vào đơn vị khác", "", "Số dư TK", "2281:DU_NO", 2, 0),
	("254", "4. Dự phòng đầu tư tài chính dài hạn (*)", "", "Số dư TK", "-2292:DU_CO", 2, 0),
	("255", "5. Đầu tư nắm giữ đến ngày đáo hạn (dài hạn)", "", "Nhập tay", "", 2, 0),
	("260", "VI. Tài sản dài hạn khác", "", "Tổng mã số", "261,262,268", 1, 1),
	("261", "1. Chi phí trả trước dài hạn", "", "Nhập tay", "", 2, 0),
	("262", "2. Tài sản thuế thu nhập hoãn lại", "", "Số dư TK", "243:DU_NO", 2, 0),
	("268", "3. Tài sản dài hạn khác", "", "Nhập tay", "", 2, 0),
	("270", "TỔNG CỘNG TÀI SẢN (270 = 100 + 200)", "", "Tổng mã số", "100,200", 0, 1),
	("", "NGUỒN VỐN", "", "Nhập tay", "", 0, 1),
	("300", "C. NỢ PHẢI TRẢ", "", "Tổng mã số", "310,330", 0, 1),
	(
		"310",
		"I. Nợ ngắn hạn",
		"",
		"Tổng mã số",
		"311,312,313,314,315,316,317,318,319,320,321,322,323,324",
		1,
		1,
	),
	("311", "1. Phải trả người bán ngắn hạn", "", "Số dư TK", "331:DU_CO", 2, 0),
	("312", "2. Người mua trả tiền trước ngắn hạn", "", "Số dư TK", "131:DU_CO", 2, 0),
	("313", "3. Thuế và các khoản phải nộp Nhà nước", "", "Số dư TK", "333:DU_CO", 2, 0),
	("314", "4. Phải trả người lao động", "", "Số dư TK", "334:DU_CO", 2, 0),
	("315", "5. Chi phí phải trả ngắn hạn", "", "Số dư TK", "335:DU_CO", 2, 0),
	("316", "6. Phải trả nội bộ ngắn hạn", "", "Số dư TK", "3362:DU_CO,3363:DU_CO,3368:DU_CO", 2, 0),
	("317", "7. Phải trả theo tiến độ kế hoạch hợp đồng xây dựng", "", "Số dư TK", "337:DU_CO", 2, 0),
	("318", "8. Doanh thu chưa thực hiện ngắn hạn", "", "Số dư TK", "3387:DU_CO", 2, 0),
	(
		"319",
		"9. Phải trả ngắn hạn khác",
		"",
		"Số dư TK",
		"3381:DU_CO,3382:DU_CO,3383:DU_CO,3384:DU_CO,3385:DU_CO,3386:DU_CO,3388:DU_CO,1388:DU_CO,344:DU_CO",
		2,
		0,
	),
	("320", "10. Vay và nợ thuê tài chính ngắn hạn", "", "Số dư TK", "341:DU_CO", 2, 0),
	("321", "11. Dự phòng phải trả ngắn hạn", "", "Số dư TK", "352:DU_CO", 2, 0),
	("322", "12. Quỹ khen thưởng, phúc lợi", "", "Số dư TK", "353:DU_CO", 2, 0),
	("323", "13. Quỹ bình ổn giá", "", "Số dư TK", "357:DU_CO", 2, 0),
	("324", "14. Giao dịch mua bán lại trái phiếu Chính phủ", "", "Số dư TK", "171:DU_CO", 2, 0),
	(
		"330",
		"II. Nợ dài hạn",
		"",
		"Tổng mã số",
		"331,332,333,334,335,336,337,338,339,340,341,342,343",
		1,
		1,
	),
	("331", "1. Phải trả người bán dài hạn", "", "Nhập tay", "", 2, 0),
	("332", "2. Người mua trả tiền trước dài hạn", "", "Nhập tay", "", 2, 0),
	("333", "3. Chi phí phải trả dài hạn", "", "Nhập tay", "", 2, 0),
	("334", "4. Phải trả nội bộ về vốn kinh doanh", "", "Số dư TK", "3361:DU_CO", 2, 0),
	("335", "5. Phải trả nội bộ dài hạn", "", "Nhập tay", "", 2, 0),
	("336", "6. Doanh thu chưa thực hiện dài hạn", "", "Nhập tay", "", 2, 0),
	("337", "7. Phải trả dài hạn khác", "", "Nhập tay", "", 2, 0),
	("338", "8. Vay và nợ thuê tài chính dài hạn", "", "Nhập tay", "", 2, 0),
	("339", "9. Trái phiếu chuyển đổi", "", "Số dư TK", "3432:DU_CO", 2, 0),
	("340", "10. Cổ phiếu ưu đãi", "", "Nhập tay", "", 2, 0),
	("341", "11. Thuế thu nhập hoãn lại phải trả", "", "Số dư TK", "347:DU_CO", 2, 0),
	("342", "12. Dự phòng phải trả dài hạn", "", "Nhập tay", "", 2, 0),
	("343", "13. Quỹ phát triển khoa học và công nghệ", "", "Số dư TK", "356:DU_CO", 2, 0),
	("400", "D. VỐN CHỦ SỞ HỮU", "", "Tổng mã số", "410,430", 0, 1),
	(
		"410",
		"I. Vốn chủ sở hữu",
		"",
		"Tổng mã số",
		"411,412,413,414,415,416,417,418,419,420,421,422",
		1,
		1,
	),
	("411", "1. Vốn góp của chủ sở hữu", "", "Số dư TK", "4111", 2, 0),
	("412", "2. Thặng dư vốn cổ phần", "", "Số dư TK", "4112", 2, 0),
	("413", "3. Quyền chọn chuyển đổi trái phiếu", "", "Số dư TK", "4113", 2, 0),
	("414", "4. Vốn khác của chủ sở hữu", "", "Số dư TK", "4118", 2, 0),
	("415", "5. Cổ phiếu quỹ (*)", "", "Số dư TK", "-419:DU_NO", 2, 0),
	("416", "6. Chênh lệch đánh giá lại tài sản", "", "Số dư TK", "412", 2, 0),
	("417", "7. Chênh lệch tỷ giá hối đoái", "", "Số dư TK", "413", 2, 0),
	("418", "8. Quỹ đầu tư phát triển", "", "Số dư TK", "414", 2, 0),
	("419", "9. Quỹ hỗ trợ sắp xếp doanh nghiệp", "", "Số dư TK", "417", 2, 0),
	("420", "10. Quỹ khác thuộc vốn chủ sở hữu", "", "Số dư TK", "418", 2, 0),
	("421", "11. Lợi nhuận sau thuế chưa phân phối", "", "Tổng mã số", "421a,421b", 2, 0),
	("421a", "- LNST chưa phân phối lũy kế đến cuối kỳ trước", "", "Số dư TK", "4211", 3, 0),
	# Gộp số dư loại 5-9 chưa kết chuyển để LNST kỳ này phản ánh lãi/lỗ ngay cả khi
	# chưa chạy bút toán kết chuyển 911→4212 → Bảng CĐKT luôn cân (270=440), giống mẫu
	# TT99. Dấu do _net_sign_balance xử lý (DT loại 5,7 dư Có → cộng lãi; CP loại 6,8,9
	# dư Nợ → trừ ra). Sau khi kết chuyển, 5-9 = 0 nên còn đúng 4212.
	("421b", "- LNST chưa phân phối kỳ này", "", "Số dư TK", "4212,-5,-6,-7,-8,-9", 3, 0),
	("422", "12. Nguồn vốn đầu tư xây dựng cơ bản", "", "Số dư TK", "441", 2, 0),
	("430", "II. Nguồn kinh phí và quỹ khác", "", "Tổng mã số", "431,432", 1, 1),
	("431", "1. Nguồn kinh phí", "", "Số dư TK", "461:DU_CO,-161:DU_NO", 2, 0),
	("432", "2. Nguồn kinh phí đã hình thành TSCĐ", "", "Số dư TK", "466:DU_CO", 2, 0),
	("440", "TỔNG CỘNG NGUỒN VỐN (440 = 300 + 400)", "", "Tổng mã số", "300,400", 0, 1),
]

B02_DN_TT200_LINES = [
	("01", "1. Doanh thu bán hàng và cung cấp dịch vụ", "", "Số dư TK", "511:DU_CO", 0, 0),
	("02", "2. Các khoản giảm trừ doanh thu", "", "Số dư TK", "521:DU_NO", 0, 0),
	(
		"10",
		"3. Doanh thu thuần về bán hàng và cung cấp dịch vụ (10 = 01 - 02)",
		"",
		"Tổng mã số",
		"01,-02",
		0,
		1,
	),
	("11", "4. Giá vốn hàng bán", "", "Số dư TK", "632:DU_NO", 0, 0),
	(
		"20",
		"5. Lợi nhuận gộp về bán hàng và cung cấp dịch vụ (20 = 10 - 11)",
		"",
		"Tổng mã số",
		"10,-11",
		0,
		1,
	),
	("21", "6. Doanh thu hoạt động tài chính", "", "Số dư TK", "515:DU_CO", 0, 0),
	("22", "7. Chi phí tài chính", "", "Số dư TK", "635:DU_NO", 0, 0),
	("23", "- Trong đó: Chi phí lãi vay", "", "Nhập tay", "", 1, 0),
	("25", "8. Chi phí bán hàng", "", "Số dư TK", "641:DU_NO", 0, 0),
	("26", "9. Chi phí quản lý doanh nghiệp", "", "Số dư TK", "642:DU_NO", 0, 0),
	(
		"30",
		"10. Lợi nhuận thuần từ hoạt động kinh doanh (30 = 20 + (21 - 22) - 25 - 26)",
		"",
		"Tổng mã số",
		"20,21,-22,-25,-26",
		0,
		1,
	),
	("31", "11. Thu nhập khác", "", "Số dư TK", "711:DU_CO", 0, 0),
	("32", "12. Chi phí khác", "", "Số dư TK", "811:DU_NO", 0, 0),
	("40", "13. Lợi nhuận khác (40 = 31 - 32)", "", "Tổng mã số", "31,-32", 0, 1),
	(
		"50",
		"14. Tổng lợi nhuận kế toán trước thuế (50 = 30 + 40)",
		"",
		"Tổng mã số",
		"30,40",
		0,
		1,
	),
	("51", "15. Chi phí thuế TNDN hiện hành", "", "Số dư TK", "8211:DU_NO", 0, 0),
	("52", "16. Chi phí thuế TNDN hoãn lại", "", "Số dư TK", "8212:DU_NO", 0, 0),
	(
		"60",
		"17. Lợi nhuận sau thuế thu nhập doanh nghiệp (60 = 50 - 51 - 52)",
		"",
		"Tổng mã số",
		"50,-51,-52",
		0,
		1,
	),
	("70", "18. Lãi cơ bản trên cổ phiếu (*)", "", "Nhập tay", "", 0, 0),
	("71", "19. Lãi suy giảm trên cổ phiếu (*)", "", "Nhập tay", "", 0, 0),
]


def build_default_templates():
	"""Tạo (idempotent) các mẫu BCTC mặc định: 2 mẫu TT200 + 3 mẫu TT99/2025.

	Gọi từ install.ensure_customizations. Mỗi cặp (statement_type, circular)
	có 1 mẫu mặc định — mẫu TT200 hiện có giữ nguyên, mẫu TT99 là mặc định
	của circular TT99.
	"""
	if not frappe.db.exists("DocType", "Vietnam Financial Statement Template"):
		return
	_ensure_template(
		template_name="B01-DN TT200",
		statement_type="B01-DN",
		circular="TT200",
		lines=B01_DN_TT200_LINES,
		description=(
			"Bảng cân đối kế toán theo Thông tư 200/2014/TT-BTC, mapping chỉ tiêu ↔ TK "
			"mặc định do app sinh. Các chỉ tiêu phân loại ngắn hạn/dài hạn (211-216, 241, "
			"255, 261, 331-338...) để 'Nhập tay' vì không tách được từ số dư TK thuần túy. "
			+ DRAFT_NOTE
		),
	)
	_ensure_template(
		template_name="B02-DN TT200",
		statement_type="B02-DN",
		circular="TT200",
		lines=B02_DN_TT200_LINES,
		description=(
			"Báo cáo kết quả hoạt động kinh doanh theo Thông tư 200/2014/TT-BTC, mapping "
			"mặc định do app sinh (phát sinh trong kỳ, loại trừ chứng từ kết chuyển qua TK 911). "
			+ DRAFT_NOTE
		),
	)
	for tpl in load_tt99_fs_templates():
		_ensure_template(
			template_name=tpl["template_name"],
			statement_type=tpl["statement_type"],
			circular=tpl.get("circular") or "TT99",
			lines=tpl["lines"],
			description=tpl["description"],
		)


def load_tt99_fs_templates():
	"""Đọc 3 mẫu TT99 từ data/vn_tt99_fs_templates.json → list dict template."""
	with open(TT99_TEMPLATES_PATH, encoding="utf-8") as f:
		return json.load(f)["templates"]


def _ensure_template(template_name, statement_type, lines, description, circular="TT200"):
	"""Tạo mẫu nếu chưa có. lines: tuple 7 phần tử (mẫu TT200 hard-code) hoặc
	dict theo fieldname của Vietnam Financial Statement Template Line (mẫu từ JSON)."""
	if frappe.db.exists("Vietnam Financial Statement Template", template_name):
		return
	doc = frappe.new_doc("Vietnam Financial Statement Template")
	doc.template_name = template_name
	doc.statement_type = statement_type
	doc.circular = circular
	doc.description = description
	doc.is_default = (
		0
		if frappe.db.exists(
			"Vietnam Financial Statement Template",
			{"statement_type": statement_type, "circular": circular, "is_default": 1},
		)
		else 1
	)
	for line in lines:
		if not isinstance(line, dict):
			ma_so, chi_tieu, thuyet_minh, formula_type, expression, indent, is_bold = line
			line = {
				"ma_so": ma_so,
				"chi_tieu": chi_tieu,
				"thuyet_minh": thuyet_minh,
				"formula_type": formula_type,
				"expression": expression,
				"sign": "+",
				"indent": indent,
				"is_bold": is_bold,
			}
		doc.append(
			"lines",
			{
				"ma_so": line.get("ma_so") or "",
				"chi_tieu": line.get("chi_tieu"),
				"thuyet_minh": line.get("thuyet_minh") or "",
				"formula_type": line.get("formula_type") or "Số dư TK",
				"expression": line.get("expression") or "",
				"sign": line.get("sign") or "+",
				"indent": line.get("indent") or 0,
				"is_bold": line.get("is_bold") or 0,
			},
		)
	doc.insert(ignore_permissions=True)
