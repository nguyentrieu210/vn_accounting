"""Đọc số tiền thành chữ tiếng Việt — dùng trong Print Format qua Jinja.

Đăng ký trong hooks.py: jinja method ``money_in_words_vn``.

Quy tắc áp dụng (chuẩn đọc số kế toán VN, mẫu chứng từ Thông tư 200):
- Chia nhóm 3 chữ số: nghìn / triệu / tỷ / nghìn tỷ / triệu tỷ / tỷ tỷ...
- "mốt" cho chữ số 1 ở hàng đơn vị khi hàng chục >= 2 (21 → hai mươi mốt);
- "tư"  cho chữ số 4 ở hàng đơn vị khi hàng chục >= 2 (24 → hai mươi tư);
- "lăm" cho chữ số 5 ở hàng đơn vị khi hàng chục >= 1 (15 → mười lăm, 25 → hai mươi lăm);
- "linh" khi hàng chục = 0 mà hàng đơn vị > 0 (101 → một trăm linh một);
- "không trăm" cho nhóm sau nhóm cao nhất khi nhóm < 100
  (1005 → một nghìn không trăm linh năm);
- Viết hoa chữ cái đầu; VND kết thúc "đồng chẵn" (số nguyên) hoặc "đồng";
- Số âm thêm "Âm"; phần thập phân của VND bị bỏ qua (VND không có hào/xu).

Module này KHÔNG import frappe — thuật toán thuần Python để unit test độc lập
(xem vn_accounting/tests/test_vn_words.py).
"""

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]

# Tên bậc theo chỉ số nhóm 3 chữ số (từ phải sang): i % 3 → "", nghìn, triệu; mỗi i // 3 thêm " tỷ"
_SMALL_SCALES = ["", "nghìn", "triệu"]

# Đơn vị tiền tệ: mã → (tên đơn vị chính, tên đơn vị phụ hay None)
CURRENCY_UNITS = {
	"VND": ("đồng", None),
	"USD": ("đô la Mỹ", "xu"),
	"EUR": ("euro", "xu"),
	"JPY": ("yên Nhật", None),
}


def _scale_name(group_index):
	"""Tên bậc của nhóm 3 chữ số thứ ``group_index`` (0 = hàng đơn vị)."""
	name = _SMALL_SCALES[group_index % 3]
	ty = " ".join(["tỷ"] * (group_index // 3))
	if name and ty:
		return name + " " + ty
	return name or ty


def _read_group(n, full=False):
	"""Đọc 1 nhóm 3 chữ số (0 < n < 1000).

	``full=True`` khi nhóm đứng SAU nhóm cao nhất — phải đọc "không trăm"
	nếu thiếu hàng trăm (quy tắc chứng từ kế toán).
	"""
	hundreds, rem = divmod(n, 100)
	tens, units = divmod(rem, 10)
	parts = []

	if hundreds > 0:
		parts.append(DIGITS[hundreds] + " trăm")
	elif full and rem > 0:
		parts.append("không trăm")

	if tens >= 2:
		parts.append(DIGITS[tens] + " mươi")
		if units == 1:
			parts.append("mốt")
		elif units == 4:
			parts.append("tư")
		elif units == 5:
			parts.append("lăm")
		elif units > 0:
			parts.append(DIGITS[units])
	elif tens == 1:
		parts.append("mười")
		if units == 5:
			parts.append("lăm")
		elif units > 0:
			parts.append(DIGITS[units])
	else:  # tens == 0
		if units > 0:
			if hundreds > 0 or (full and rem > 0):
				parts.append("linh")
			parts.append(DIGITS[units])

	return " ".join(parts)


def _num_to_words(n):
	"""Đọc số nguyên không âm thành chữ tiếng Việt (không kèm đơn vị tiền).

	Thuần Python, không phụ thuộc frappe — dùng trực tiếp trong unit test.
	"""
	n = int(n)
	if n < 0:
		raise ValueError("_num_to_words chỉ nhận số không âm")
	if n == 0:
		return "không"

	# Tách nhóm 3 chữ số từ phải sang trái
	groups = []
	while n > 0:
		groups.append(n % 1000)
		n //= 1000

	parts = []
	highest = len(groups) - 1
	for i in range(highest, -1, -1):
		value = groups[i]
		if value == 0:
			continue
		words = _read_group(value, full=(i != highest))
		scale = _scale_name(i)
		parts.append((words + " " + scale).strip())

	return " ".join(parts)


def money_in_words_vn(amount, currency="VND"):
	"""Đọc số tiền thành chữ tiếng Việt.

	Ví dụ: money_in_words_vn(1500000) → "Một triệu năm trăm nghìn đồng chẵn".
	Giữ nguyên chữ ký hàm — được đăng ký làm Jinja method trong hooks.py.
	"""
	if amount is None or amount == "":
		amount = 0
	try:
		value = float(amount)
	except (TypeError, ValueError):
		return ""

	negative = value < 0
	value = abs(value)
	currency = (currency or "VND").strip().upper()
	unit, sub_unit = CURRENCY_UNITS.get(currency, (currency, None))

	int_part = int(value)
	fraction = value - int_part

	if currency == "VND":
		# VND không có đơn vị lẻ — bỏ qua phần thập phân
		out = _num_to_words(int_part) + " " + unit
		if int_part > 0 and fraction < 1e-9:
			out += " chẵn"
	else:
		frac_units = int(round(fraction * 100))
		if frac_units >= 100:
			int_part += 1
			frac_units -= 100
		out = _num_to_words(int_part) + " " + unit
		if frac_units > 0 and sub_unit:
			out += " và " + _num_to_words(frac_units) + " " + sub_unit
		elif frac_units == 0 and int_part > 0:
			out += " chẵn"

	if negative:
		out = "âm " + out

	return out[0].upper() + out[1:]
