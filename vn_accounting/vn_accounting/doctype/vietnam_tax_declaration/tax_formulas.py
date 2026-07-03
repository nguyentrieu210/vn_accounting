# Copyright (c) 2026, Trieu Nguyen and contributors
# For license information, please see license.txt

"""Công thức tính chỉ tiêu cốt lõi cho các mẫu tờ khai — logic thuần Python.

Tách khỏi vietnam_tax_declaration.py để test được KHÔNG cần site Frappe.
Mọi hàm ở đây chỉ nhận số/dict và trả về dict chỉ tiêu — không đụng frappe,
không query DB, không sinh bút toán.

DRAFT — cần kế toán trưởng đối chiếu Phụ lục gốc (mẫu 03/TNDN, 05/QTT-TNCN
Thông tư 80/2021/TT-BTC). BA MISA chưa quan sát được cấu trúc form 2 mẫu này
(xem _raw/thue-luong-ngansach.md mục "CHƯA ĐỦ DỮ LIỆU"), nên chỉ lấy các chỉ
tiêu chính có công thức pháp lý công khai rõ ràng.
"""


def _flt(value):
	"""Ép về float an toàn (None/"" -> 0.0)."""
	if value is None or value == "":
		return 0.0
	try:
		return float(value)
	except (TypeError, ValueError):
		return 0.0


# ----------------------------------------------------------------------
# 01/GTGT — Chỉ tiêu [25] Thuế GTGT mua vào ĐƯỢC KHẤU TRỪ kỳ này
# ----------------------------------------------------------------------
# Nhãn nhóm mục đích sử dụng (khớp options field usage_purpose trên
# Vietnam VAT Purchase Register Line). Hàng "Dự án đầu tư" KHÔNG đưa vào [25]
# của hoạt động SXKD (kê riêng ở phụ lục dự án) — chỉ [SXKD chịu thuế] khấu trừ
# 100% và [Dùng chung] khấu trừ theo tỷ lệ phân bổ.
USAGE_TAXABLE = "SXKD chịu thuế"
USAGE_SHARED = "Dùng chung"
USAGE_PROJECT = "Dự án đầu tư"


def compute_ct25(purchase_lines, taxable_revenue, total_revenue, fallback_ct24):
	"""Tính chỉ tiêu [25] Thuế GTGT mua vào được khấu trừ theo mục đích sử dụng.

	purchase_lines: iterable các dict/obj có .get('usage_purpose'), .get('exclude'),
	                .get('vat_amount') (dòng ĐÃ loại các hóa đơn exclude thì bỏ qua).
	taxable_revenue: tổng doanh thu CHỊU thuế trong kỳ (chỉ tiêu [27] SXKD chịu thuế).
	total_revenue:   tổng doanh thu bán ra [34] = [26](không chịu thuế) + [27](chịu thuế).
	fallback_ct24:   giá trị [24] tổng thuế mua vào — dùng khi KHÔNG có dữ liệu phân loại.

	Quy tắc (TT80/2021, Điều 14 Luật thuế GTGT — phân bổ khấu trừ):
	  [25] = Σ thuế nhóm 'SXKD chịu thuế' (khấu trừ 100%)
	       + Σ thuế nhóm 'Dùng chung' × (doanh thu chịu thuế / tổng doanh thu)
	  Nhóm 'Dự án đầu tư' KHÔNG cộng vào [25] SXKD.

	AN TOÀN: Nếu KHÔNG có bất kỳ dòng nào được phân loại 'Dùng chung' hoặc
	'Dự án đầu tư' (toàn bộ là mặc định 'SXKD chịu thuế' hoặc trống) → GIỮ hành vi
	cũ [25] = [24] (khấu trừ 100%) để không làm sai khi thiếu dữ liệu phân loại.

	Trả về dict {ct25, allocation_ratio, has_shared, vat_taxable, vat_shared, vat_project}.
	"""
	vat_taxable = 0.0  # thuế nhóm SXKD chịu thuế (kể cả dòng trống/chưa phân loại)
	vat_shared = 0.0  # thuế nhóm dùng chung
	vat_project = 0.0  # thuế nhóm dự án đầu tư
	has_classified = False  # có dòng nào được phân loại 'Dùng chung'/'Dự án đầu tư' không

	for line in purchase_lines:
		if _line_get(line, "exclude"):
			continue
		purpose = (_line_get(line, "usage_purpose") or "").strip()
		vat = _flt(_line_get(line, "vat_amount"))
		if purpose == USAGE_SHARED:
			vat_shared += vat
			has_classified = True
		elif purpose == USAGE_PROJECT:
			vat_project += vat
			has_classified = True
		else:
			# 'SXKD chịu thuế' hoặc trống/chưa phân loại → khấu trừ 100%
			vat_taxable += vat

	# Thiếu dữ liệu phân loại → giữ hành vi cũ (khấu trừ 100% = [24]).
	if not has_classified:
		return {
			"ct25": _flt(fallback_ct24),
			"allocation_ratio": 1.0,
			"has_shared": False,
			"vat_taxable": vat_taxable,
			"vat_shared": 0.0,
			"vat_project": 0.0,
		}

	# Tỷ lệ phân bổ = doanh thu chịu thuế / tổng doanh thu bán ra.
	# Tổng doanh thu = 0 (chưa có bán ra) → tỷ lệ 0 để tránh chia 0 (an toàn, không
	# khấu trừ phần dùng chung khi chưa xác định được tỷ lệ). 100% chịu thuế → 1.0.
	total = _flt(total_revenue)
	ratio = (_flt(taxable_revenue) / total) if total > 0 else 0.0
	if ratio < 0:
		ratio = 0.0
	elif ratio > 1:
		ratio = 1.0

	ct25 = vat_taxable + vat_shared * ratio
	return {
		"ct25": ct25,
		"allocation_ratio": ratio,
		"has_shared": vat_shared > 0,
		"vat_taxable": vat_taxable,
		"vat_shared": vat_shared,
		"vat_project": vat_project,
	}


def _line_get(line, key):
	"""Đọc thuộc tính từ dict hoặc object (child Document) an toàn."""
	if isinstance(line, dict):
		return line.get(key)
	return getattr(line, key, None)


# ----------------------------------------------------------------------
# 03/TNDN — Tờ khai quyết toán thuế TNDN (Phụ lục 03-1A/TNDN + tờ khai chính)
# ----------------------------------------------------------------------
# Thuế suất phổ thông TNDN 2025 = 20% (Luật Thuế TNDN). Doanh nghiệp ưu đãi/
# đặc thù có thể khác — để field nhập tay tndn_tax_rate, mặc định 20.
TNDN_DEFAULT_TAX_RATE = 20.0


def compute_tndn(data):
	"""Tính các chỉ tiêu chính của tờ khai 03/TNDN từ số liệu kỳ.

	data: dict với các khóa (giá trị số):
	  revenue_sales      [A1] Doanh thu bán hàng, cung cấp dịch vụ (TK 511)
	  revenue_financial  Doanh thu hoạt động tài chính (TK 515)
	  revenue_other      [B13] Thu nhập khác (TK 711)
	  cogs               Giá vốn hàng bán (TK 632)
	  expense_financial  Chi phí tài chính (TK 635)
	  expense_selling    Chi phí bán hàng (TK 641)
	  expense_admin      Chi phí quản lý doanh nghiệp (TK 642)
	  expense_other      Chi phí khác (TK 811)
	  adjust_increase    [B1..] Điều chỉnh tăng tổng lợi nhuận trước thuế (nhập tay)
	  adjust_decrease    [B9..] Điều chỉnh giảm (nhập tay)
	  loss_carried       [C3a] Lỗ từ các năm trước được chuyển (nhập tay, ≥ 0)
	  tax_rate           [C9]  Thuế suất TNDN (%) — mặc định 20
	  tax_incentive      [C11] Thuế TNDN được miễn, giảm (nhập tay, ≥ 0)
	  tax_paid_abroad    Thuế đã nộp ở nước ngoài được trừ (nhập tay, ≥ 0)
	  tax_provisional    Thuế TNDN tạm nộp các quý trong năm (nhập tay, ≥ 0)

	Trả về dict {maso: giá trị} theo số hiệu chỉ tiêu mẫu 03/TNDN.
	Quy ước maso ASCII: a1, b_total (Tổng LN kế toán trước thuế), c1 (TN chịu thuế),
	c3 (TN tính thuế), c4 (TNDN phải nộp), c17 (còn phải nộp/nộp thừa).
	"""
	revenue_sales = _flt(data.get("revenue_sales"))
	revenue_financial = _flt(data.get("revenue_financial"))
	revenue_other = _flt(data.get("revenue_other"))
	cogs = _flt(data.get("cogs"))
	expense_financial = _flt(data.get("expense_financial"))
	expense_selling = _flt(data.get("expense_selling"))
	expense_admin = _flt(data.get("expense_admin"))
	expense_other = _flt(data.get("expense_other"))

	total_revenue = revenue_sales + revenue_financial + revenue_other
	total_expense = (
		cogs + expense_financial + expense_selling + expense_admin + expense_other
	)

	# [A1] Tổng lợi nhuận kế toán trước thuế TNDN = tổng thu nhập − tổng chi phí
	a1 = total_revenue - total_expense

	# Điều chỉnh theo pháp luật thuế (Phụ lục 03-1A): [B] = [A1] + tăng − giảm
	adjust_increase = _flt(data.get("adjust_increase"))
	adjust_decrease = _flt(data.get("adjust_decrease"))
	b_total = a1 + adjust_increase - adjust_decrease

	# [C1] Thu nhập chịu thuế (giả định = [B] khi không tách thu nhập miễn thuế) — DRAFT
	c1 = b_total

	# [C3] Thu nhập tính thuế = TN chịu thuế − lỗ được chuyển (không âm)
	loss_carried = min(_flt(data.get("loss_carried")), max(c1, 0.0))
	c3 = max(c1 - loss_carried, 0.0)

	# [C4] Thuế TNDN phải nộp = [C3] × thuế suất − miễn/giảm − nộp ở nước ngoài
	tax_rate = _flt(data.get("tax_rate")) or TNDN_DEFAULT_TAX_RATE
	tax_before_incentive = c3 * tax_rate / 100.0
	tax_incentive = _flt(data.get("tax_incentive"))
	tax_paid_abroad = _flt(data.get("tax_paid_abroad"))
	c4 = max(tax_before_incentive - tax_incentive - tax_paid_abroad, 0.0)

	# [C17] Chênh lệch = thuế phải nộp − thuế tạm nộp trong năm
	tax_provisional = _flt(data.get("tax_provisional"))
	c17 = c4 - tax_provisional

	return {
		"tndn_total_revenue": total_revenue,
		"tndn_total_expense": total_expense,
		"a1": a1,
		"b_total": b_total,
		"c1": c1,
		"loss_carried": loss_carried,
		"c3": c3,
		"tax_rate": tax_rate,
		"c4": c4,
		"c17_payable": max(c17, 0.0),
		"c17_overpaid": max(-c17, 0.0),
	}


# ----------------------------------------------------------------------
# 05/QTT-TNCN — Tờ khai quyết toán thuế thu nhập cá nhân
# ----------------------------------------------------------------------
def compute_tncn(data):
	"""Tính các chỉ tiêu chính của tờ khai 05/QTT-TNCN.

	data: dict với các khóa:
	  total_individuals     [16] Tổng số cá nhân đã khấu trừ thuế trong năm
	  total_income          [17] Tổng thu nhập chịu thuế trả cho cá nhân (TK 334)
	  total_tax_withheld    [20] Tổng số thuế TNCN đã khấu trừ (TK 3335)
	  tax_declared_paid     Số thuế TNCN đã khai/nộp trong năm (nhập tay, ≥ 0)

	[21] chênh lệch = [20] − đã nộp:
	  > 0 → còn phải nộp thêm (nộp thừa nếu < 0 → đề nghị hoàn/bù trừ).
	DRAFT — cần kế toán trưởng đối chiếu Phụ lục 05-1/BK-QTT-TNCN gốc.
	"""
	total_individuals = int(_flt(data.get("total_individuals")))
	total_income = _flt(data.get("total_income"))
	total_tax_withheld = _flt(data.get("total_tax_withheld"))
	tax_declared_paid = _flt(data.get("tax_declared_paid"))

	diff = total_tax_withheld - tax_declared_paid
	return {
		"tncn_total_individuals": total_individuals,
		"tncn_total_income": total_income,
		"tncn_total_tax_withheld": total_tax_withheld,
		"tncn_still_payable": max(diff, 0.0),
		"tncn_overpaid": max(-diff, 0.0),
	}
