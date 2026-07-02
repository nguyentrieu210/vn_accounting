# -*- coding: utf-8 -*-
"""Phân tích lệnh tiếng Việt tạo nhanh Phiếu thu/Phiếu chi — RULE-BASED, không LLM.

Ví dụ:
	"chi 5tr tiền điện cho Điện lực"  → Phiếu chi, 5.000.000, party "Điện lực"
	"thu 12.500.000 của ABC"          → Phiếu thu, 12.500.000, party "ABC"

Cách hiểu số tiền: "5tr" / "5 triệu" / "5m" → 5.000.000; "250k" / "250 nghìn"
→ 250.000; "2 tỷ" → 2.000.000.000; "12.500.000" / "12,500,000" → 12.500.000;
"1,5 triệu" → 1.500.000 (phẩy/chấm 1–2 chữ số sau = thập phân).

confidence: 0.4 (loại phiếu) + 0.4 (số tiền) + 0.2 (đối tượng) — dưới 0.5 coi
như "không chắc", frontend phải bắt người dùng kiểm tra lại trước khi Cất.

Thuật toán thuần Python (regex) — chạy unit test KHÔNG cần bench:
	cd C:/Toka/vn_accounting
	python -m unittest vn_accounting.tests.test_ai_parse -v

Import frappe được guard để test thuần chạy ngoài bench; trong bench,
parse_voucher_command vẫn là hàm @frappe.whitelist() bình thường.
"""

import re

try:
	import frappe

	_whitelist = frappe.whitelist()
except ImportError:  # unit test thuần ngoài bench — không có frappe
	frappe = None

	def _whitelist(fn):
		return fn


# guards.py tự guard import frappe — import được cả khi chạy unit test thuần
from vn_accounting.api.guards import require_accounting_read  # noqa: E402


# --- Nhận diện loại phiếu -------------------------------------------------
# Động từ mở đầu câu (có dấu + không dấu) hoặc cụm "phiếu thu"/"phiếu chi".
_KIND_THU_RE = re.compile(
	r"^\s*(thu|nhận|nhan)\b|phiếu\s*thu|phieu\s*thu", re.IGNORECASE
)
_KIND_CHI_RE = re.compile(
	r"^\s*(chi|trả|tra|thanh\s*toán|thanh\s*toan|nộp|nop|chuyển\s*khoản|chuyen\s*khoan|"
	r"chuyển|chuyen|tạm\s*ứng|tam\s*ung|mua)\b|phiếu\s*chi|phieu\s*chi",
	re.IGNORECASE,
)

# --- Nhận diện số tiền ----------------------------------------------------
# 1) Số + đơn vị: 5tr, 5 triệu, 1,5tr, 2 tỷ, 250k, 500 nghìn, 5m...
_UNIT_AMOUNT_RE = re.compile(
	r"(\d+(?:[.,]\d+)?)\s*"
	r"(tỷ|tỉ|ty|ti|triệu|trieu|tr|nghìn|nghin|ngàn|ngan|k|m)\b",
	re.IGNORECASE,
)
_UNIT_MULTIPLIER = {
	"tỷ": 1_000_000_000, "tỉ": 1_000_000_000, "ty": 1_000_000_000, "ti": 1_000_000_000,
	"triệu": 1_000_000, "trieu": 1_000_000, "tr": 1_000_000, "m": 1_000_000,
	"nghìn": 1_000, "nghin": 1_000, "ngàn": 1_000, "ngan": 1_000, "k": 1_000,
}
# 2) Số có phân tách hàng nghìn: 12.500.000 / 12,500,000
_GROUPED_AMOUNT_RE = re.compile(r"\d{1,3}(?:[.,]\d{3})+")
# 3) Số trơn >= 4 chữ số: 3000000 (1–3 chữ số trơn quá mơ hồ — bỏ qua)
_PLAIN_AMOUNT_RE = re.compile(r"\d{4,}")

# --- Nhận diện đối tượng ---------------------------------------------------
# Sau giới từ "cho / của / từ / tới / đến": phần còn lại tới dấu câu hoặc hết chuỗi.
_PARTY_RE = re.compile(
	r"\b(cho|của|cua|từ|tu|tới|toi|đến|den)\s+([^,;.]+)", re.IGNORECASE
)


def _parse_number(raw, unit=None):
	"""Đổi chuỗi số tiếng Việt thành float.

	"12.500.000"/"12,500,000" → 12500000 (phân tách nghìn — nhóm 3 chữ số);
	"1,5"/"1.5" → 1.5 (thập phân — 1–2 chữ số sau dấu); kèm ``unit`` thì nhân
	hệ số (tr/triệu/m, k/nghìn/ngàn, tỷ).
	"""
	raw = raw.strip()
	if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw):
		value = float(re.sub(r"[.,]", "", raw))
	else:
		value = float(raw.replace(",", "."))
	if unit:
		value *= _UNIT_MULTIPLIER[unit.lower()]
	return value


def _extract_amount(text):
	"""Tìm số tiền trong câu lệnh.

	Trả về (amount, match) — match dùng để cắt phần số tiền khỏi diễn giải;
	(None, None) khi không thấy. Ưu tiên: số + đơn vị → số có phân tách nghìn
	→ số trơn >= 4 chữ số.
	"""
	m = _UNIT_AMOUNT_RE.search(text)
	if m:
		return _parse_number(m.group(1), m.group(2)), m
	m = _GROUPED_AMOUNT_RE.search(text)
	if m:
		return _parse_number(m.group(0)), m
	m = _PLAIN_AMOUNT_RE.search(text)
	if m:
		return float(m.group(0)), m
	return None, None


def _extract_kind(text):
	"""Đoán loại phiếu từ động từ mở đầu / cụm "phiếu thu|chi". None nếu mù mờ."""
	if _KIND_THU_RE.search(text):
		return "Phiếu thu"
	if _KIND_CHI_RE.search(text):
		return "Phiếu chi"
	return None


def parse_voucher_command_core(text):
	"""Lõi phân tích thuần Python — không đụng frappe, unit test trực tiếp.

	Trả về dict: {voucher_kind, amount, party_guess, remark, confidence, text}.
	"""
	original = (text or "").strip()
	if not original:
		return {
			"voucher_kind": None, "amount": None, "party_guess": None,
			"remark": None, "confidence": 0.0, "text": "",
		}

	kind = _extract_kind(original)
	amount, amount_match = _extract_amount(original)

	party = None
	party_match = _PARTY_RE.search(original)
	if party_match:
		party = party_match.group(2).strip(" .,;:-")
		# Đối tượng dính số tiền ("thu của ABC 5tr") — cắt phần số tiền ra
		if amount_match and amount_match.group(0) in party:
			party = party.replace(amount_match.group(0), "").strip(" .,;:-")
		party = re.sub(r"\s+", " ", party) or None

	# Diễn giải = câu lệnh bỏ (động từ mở đầu + số tiền + cụm đối tượng)
	remark_src = original
	if party_match:
		remark_src = remark_src.replace(party_match.group(0), " ")
	if amount_match:
		remark_src = remark_src.replace(amount_match.group(0), " ")
	remark_src = re.sub(
		r"^\s*(thu|nhận|nhan|chi|trả|tra|thanh\s*toán|thanh\s*toan|nộp|nop|"
		r"chuyển\s*khoản|chuyen\s*khoan|chuyển|chuyen|tạm\s*ứng|tam\s*ung)\b",
		" ",
		remark_src,
		flags=re.IGNORECASE,
	)
	remark = re.sub(r"\s+", " ", remark_src).strip(" .,;:-") or None

	confidence = 0.0
	if kind:
		confidence += 0.4
	if amount is not None:
		confidence += 0.4
	if party:
		confidence += 0.2

	return {
		"voucher_kind": kind,
		"amount": amount,
		"party_guess": party,
		"remark": remark,
		"confidence": round(confidence, 2),
		"text": original,
	}


@_whitelist
def parse_voucher_command(text):
	"""Phân tích lệnh tiếng Việt thành bản nháp Phiếu thu/Phiếu chi (rule-based).

	Endpoint cho ô "Thêm bằng AI" trên SPA /kt. Ví dụ:
	"chi 5tr tiền điện cho Điện lực" →
	{voucher_kind: "Phiếu chi", amount: 5000000, party_guess: "Điện lực",
	 remark: "tiền điện", confidence: 1.0}.

	confidence < 0.5 nghĩa là KHÔNG chắc — frontend phải hiện cảnh báo và bắt
	người dùng tự kiểm tra trước khi Cất. Hàm chỉ phân tích chuỗi, không tạo
	chứng từ, không đọc/ghi database — guard role nhẹ cho nhất quán với các
	endpoint kế toán khác (trong unit test thuần frappe=None thì bỏ qua).
	"""
	if frappe:
		require_accounting_read()
	return parse_voucher_command_core(text)
