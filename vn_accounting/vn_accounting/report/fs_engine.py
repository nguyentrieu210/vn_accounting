"""Engine dùng chung cho báo cáo tài chính data-driven (B01-DN, B02-DN, B03-DN).

Đọc "Vietnam Financial Statement Template" → parse biểu thức từng dòng chỉ tiêu
→ tính giá trị từ GL Entry (is_cancelled = 0) + Account theo company.

Quy ước biểu thức (expression) trên Vietnam Financial Statement Template Line:

1) formula_type = "Số dư TK" — danh sách mã tài khoản cách nhau dấu phẩy,
   match theo TIỀN TỐ của Account.account_number (vd "131" khớp 131, 1311...):
   - Tiền tố "-": trừ giá trị token khỏi tổng của dòng.
   - Hậu tố ":DU_NO": chỉ cộng các dòng số dư (tài khoản + đối tượng) đang dư Nợ.
   - Hậu tố ":DU_CO": chỉ cộng các dòng số dư đang dư Có (trả về số dương).
   - Không hậu tố: dư THUẦN theo tính chất tài khoản — TK đầu 1/2: Nợ - Có;
     TK đầu 3/4: Có - Nợ. Với báo cáo theo kỳ (B02): TK đầu 5/7: phát sinh
     Có - Nợ; còn lại: phát sinh Nợ - Có.
   Ví dụ: "111:DU_NO,112:DU_NO" | "-2291:DU_CO" | "461:DU_CO,-161:DU_NO".

2) formula_type = "Tổng mã số" — danh sách ma_so của các dòng con cách nhau
   dấu phẩy, tiền tố "-" để trừ. Ví dụ: "110,120,130,140,150" | "50,-51,-52".

3) formula_type = "Nhập tay" — engine trả 0, kế toán tự điền khi lập báo cáo.

Phần parse/evaluate là python thuần (test được không cần site Frappe);
phần truy vấn GL Entry nằm ở get_balance_rows / get_period_rows / compute_statement.
"""

try:
	import frappe
	from frappe import _
	from frappe.utils import flt
except ImportError:  # cho phép unit test python thuần, không cần bench/site
	frappe = None

	def _(msg):
		return msg

	def flt(value, precision=None):
		try:
			return float(value or 0)
		except (TypeError, ValueError):
			return 0.0


ACCOUNT_MODES = ("NET", "DU_NO", "DU_CO")

# TK mà bút toán kết chuyển xác định KQKD luôn đi qua (loại trừ khi tính
# phát sinh trong kỳ của B02 để doanh thu/chi phí không bị triệt tiêu)
PNL_CLOSING_ACCOUNT_PREFIX = "911"


# ---------------------------------------------------------------------------
# Parse biểu thức (python thuần)
# ---------------------------------------------------------------------------


def parse_account_tokens(expression):
	"""Parse biểu thức "Số dư TK" → list các token.

	Trả về: [{"code": "131", "negative": False, "mode": "DU_NO"}, ...]
	Raise ValueError nếu biểu thức sai quy ước.
	"""
	tokens = []
	for raw in (expression or "").split(","):
		part = raw.strip()
		if not part:
			continue
		negative = part.startswith("-")
		if negative:
			part = part[1:].strip()
		mode = "NET"
		if ":" in part:
			code, _sep, suffix = part.partition(":")
			code = code.strip()
			mode = suffix.strip().upper()
			if mode not in ("DU_NO", "DU_CO"):
				raise ValueError(
					"Hậu tố không hợp lệ '{0}' trong token '{1}' (chỉ chấp nhận :DU_NO hoặc :DU_CO)".format(
						suffix.strip(), raw.strip()
					)
				)
		else:
			code = part
		if not code or not code.isalnum():
			raise ValueError("Mã tài khoản không hợp lệ trong token '{0}'".format(raw.strip()))
		tokens.append({"code": code, "negative": negative, "mode": mode})
	if not tokens:
		raise ValueError("Biểu thức 'Số dư TK' rỗng")
	return tokens


def parse_maso_tokens(expression):
	"""Parse biểu thức "Tổng mã số" → list các token.

	Trả về: [{"code": "110", "negative": False}, ...]
	Raise ValueError nếu biểu thức sai quy ước.
	"""
	tokens = []
	for raw in (expression or "").split(","):
		part = raw.strip()
		if not part:
			continue
		if ":" in part:
			raise ValueError(
				"Biểu thức 'Tổng mã số' không dùng hậu tố :DU_NO/:DU_CO (token '{0}')".format(part)
			)
		negative = part.startswith("-")
		if negative:
			part = part[1:].strip()
		if not part:
			raise ValueError("Mã số rỗng trong biểu thức 'Tổng mã số'")
		tokens.append({"code": part, "negative": negative})
	if not tokens:
		raise ValueError("Biểu thức 'Tổng mã số' rỗng")
	return tokens


# ---------------------------------------------------------------------------
# Evaluate token trên dữ liệu đã truy vấn (python thuần)
# ---------------------------------------------------------------------------


def _net_sign_balance(code):
	"""Dấu quy đổi dư thuần theo tính chất TK (số dư): loại 3/4 lấy Có - Nợ."""
	return -1.0 if code[:1] in ("3", "4") else 1.0


def _net_sign_period(code):
	"""Dấu quy đổi phát sinh thuần theo tính chất TK (theo kỳ): loại 5/7 lấy Có - Nợ."""
	return -1.0 if code[:1] in ("5", "7") else 1.0


def evaluate_balance_tokens(tokens, balance_rows):
	"""Tính giá trị các token trên snapshot số dư.

	balance_rows: iterable các tuple (account_number, so_du_no_tru_co) — mỗi
	dòng là 1 tổ hợp (tài khoản, đối tượng) để :DU_NO/:DU_CO tách được số dư
	lưỡng tính (131/331...).
	"""
	total = 0.0
	for token in tokens:
		code = token["code"]
		value = 0.0
		for account_number, balance in balance_rows:
			if not account_number or not str(account_number).startswith(code):
				continue
			balance = flt(balance)
			if token["mode"] == "DU_NO":
				if balance > 0:
					value += balance
			elif token["mode"] == "DU_CO":
				if balance < 0:
					value += -balance
			else:
				value += balance * _net_sign_balance(code)
		total += -value if token["negative"] else value
	return total


def evaluate_period_tokens(tokens, period_rows):
	"""Tính giá trị các token trên phát sinh trong kỳ.

	period_rows: iterable các tuple (account_number, phat_sinh_no, phat_sinh_co).
	Quy ước theo kỳ: :DU_NO = Nợ - Có; :DU_CO = Có - Nợ;
	mặc định = phát sinh thuần theo tính chất TK (loại 5/7: Có - Nợ).
	"""
	total = 0.0
	for token in tokens:
		code = token["code"]
		value = 0.0
		for row in period_rows:
			account_number, debit, credit = row[0], flt(row[1]), flt(row[2])
			if not account_number or not str(account_number).startswith(code):
				continue
			if token["mode"] == "DU_NO":
				value += debit - credit
			elif token["mode"] == "DU_CO":
				value += credit - debit
			else:
				value += (debit - credit) * _net_sign_period(code)
		total += -value if token["negative"] else value
	return total


def _apply_sign(value, sign):
	return -value if (sign or "+").strip() == "-" else value


def get_manual_value(company, statement_type, fiscal_year, line_code):
	"""Giá trị nhập tay của 1 chỉ tiêu 'Nhập tay' (Vietnam FS Manual Value).

	Khớp bản ghi theo (company, statement_type, fiscal_year, line_code) — trong đó
	fiscal_year là năm (chuỗi 'YYYY') của ngày cuối kỳ báo cáo (to_date) mà cột
	đang tính. Trả về amount (float); trả 0.0 nếu không có bản ghi, chưa migrate
	DocType, hoặc chạy ngoài Frappe (unit test python thuần).
	"""
	if frappe is None or not (company and statement_type and fiscal_year and line_code):
		return 0.0
	try:
		amount = frappe.db.get_value(
			"Vietnam FS Manual Value",
			{
				"company": company,
				"statement_type": statement_type,
				"fiscal_year": str(fiscal_year),
				"line_code": str(line_code).strip(),
			},
			"amount",
		)
	except Exception:
		# DocType chưa tồn tại (chưa migrate) hoặc lỗi truy vấn — coi như chưa nhập.
		return 0.0
	return flt(amount)


def evaluate_lines(lines, rows, mode="balance", manual_context=None):
	"""Tính giá trị mọi dòng chỉ tiêu → {ma_so: value}.

	lines: iterable object/dict có ma_so, formula_type, expression, sign.
	rows: dữ liệu từ get_balance_rows (mode="balance") hoặc get_period_rows
	(mode="period"). Python thuần — mọi lỗi raise ValueError (caller trong
	Frappe bọc lại bằng frappe.throw, xem compute_statement).

	manual_context: dict tùy chọn {"company", "statement_type", "fiscal_year"}
	để tra Vietnam FS Manual Value cho các dòng formula_type='Nhập tay'
	(khớp thêm line_code = ma_so của dòng). Nếu None (mặc định) hoặc không đủ
	khóa → dòng 'Nhập tay' trả 0.0 y như trước (giữ tương thích ngược).
	"""
	manual_context = manual_context or {}
	m_company = manual_context.get("company")
	m_statement = manual_context.get("statement_type")
	m_fiscal_year = manual_context.get("fiscal_year")
	values, refs, signs = {}, {}, {}
	for line in lines:
		ma_so = (_get(line, "ma_so") or "").strip()
		if not ma_so:
			continue
		signs[ma_so] = (_get(line, "sign") or "+").strip()
		formula_type = _get(line, "formula_type") or "Số dư TK"
		expression = (_get(line, "expression") or "").strip()
		if formula_type == "Nhập tay" or not expression:
			raw = get_manual_value(m_company, m_statement, m_fiscal_year, ma_so)
			values[ma_so] = _apply_sign(raw, signs[ma_so])
		elif formula_type == "Tổng mã số":
			refs[ma_so] = parse_maso_tokens(expression)
		else:
			tokens = parse_account_tokens(expression)
			if mode == "period":
				raw = evaluate_period_tokens(tokens, rows)
			else:
				raw = evaluate_balance_tokens(tokens, rows)
			values[ma_so] = _apply_sign(raw, signs[ma_so])

	resolving = []

	def resolve(ma_so):
		if ma_so in values:
			return values[ma_so]
		if ma_so not in refs:
			raise ValueError(
				_("Mã số {0} được tham chiếu trong 'Tổng mã số' nhưng không tồn tại trong mẫu").format(ma_so)
			)
		if ma_so in resolving:
			raise ValueError(
				_("Tham chiếu vòng giữa các mã số: {0}").format(" → ".join(resolving + [ma_so]))
			)
		resolving.append(ma_so)
		total = 0.0
		for token in refs[ma_so]:
			child = resolve(token["code"])
			total += -child if token["negative"] else child
		resolving.pop()
		values[ma_so] = _apply_sign(total, signs.get(ma_so, "+"))
		return values[ma_so]

	for ma_so in list(refs):
		resolve(ma_so)
	return values


def _get(obj, key):
	if isinstance(obj, dict):
		return obj.get(key)
	return getattr(obj, key, None)


# ---------------------------------------------------------------------------
# Truy vấn GL Entry (cần frappe)
# ---------------------------------------------------------------------------


def get_balance_rows(company, as_of_date):
	"""Snapshot số dư đến hết ngày as_of_date, chi tiết theo (TK, đối tượng).

	Trả về list tuple (account_number, so_du_no_tru_co).
	"""
	return frappe.db.sql(
		"""
		SELECT acc.account_number, SUM(gle.debit - gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date <= %(as_of_date)s
			AND IFNULL(acc.account_number, '') != ''
		GROUP BY acc.account_number, gle.party_type, gle.party
		""",
		{"company": company, "as_of_date": as_of_date},
	)


def get_period_rows(company, from_date, to_date, exclude_pnl_closing=True):
	"""Phát sinh Nợ/Có trong kỳ theo account_number.

	exclude_pnl_closing: loại trừ toàn bộ chứng từ có bút toán chạm TK 911
	(kết chuyển xác định KQKD) để doanh thu/chi phí trong kỳ không bị triệt
	tiêu bởi bút toán kết chuyển cuối kỳ.
	Trả về list tuple (account_number, phat_sinh_no, phat_sinh_co).
	"""
	closing_condition = ""
	params = {"company": company, "from_date": from_date, "to_date": to_date}
	if exclude_pnl_closing:
		closing_condition = """
			AND NOT EXISTS (
				SELECT 1
				FROM `tabGL Entry` g2
				INNER JOIN `tabAccount` a2 ON a2.name = g2.account
				WHERE g2.voucher_type = gle.voucher_type
					AND g2.voucher_no = gle.voucher_no
					AND g2.is_cancelled = 0
					AND a2.account_number LIKE %(pnl_closing)s
			)
		"""
		params["pnl_closing"] = PNL_CLOSING_ACCOUNT_PREFIX + "%"
	return frappe.db.sql(
		"""
		SELECT acc.account_number, SUM(gle.debit), SUM(gle.credit)
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		WHERE gle.company = %(company)s
			AND gle.is_cancelled = 0
			AND gle.posting_date >= %(from_date)s
			AND gle.posting_date <= %(to_date)s
			AND IFNULL(acc.account_number, '') != ''
			{closing_condition}
		GROUP BY acc.account_number
		""".format(closing_condition=closing_condition),
		params,
	)


# Chế độ kế toán của Company (custom field vn_accounting_standard, setup/fields_core)
# → Thông tư áp dụng của mẫu BCTC (Vietnam Financial Statement Template.circular)
CIRCULAR_BY_ACCOUNTING_STANDARD = {
	"TT99/2025": "TT99",
	"TT200/2014": "TT200",
	"TT133/2016": "TT133",
}
DEFAULT_CIRCULAR = "TT200"


def get_circular_for_company(company):
	"""Thông tư áp dụng theo Company.vn_accounting_standard (fallback TT200)."""
	standard = None
	if company:
		try:
			standard = frappe.db.get_value("Company", company, "vn_accounting_standard")
		except Exception:
			# custom field chưa được tạo (app cài từng phần) — dùng mặc định
			standard = None
	return CIRCULAR_BY_ACCOUNTING_STANDARD.get((standard or "").strip(), DEFAULT_CIRCULAR)


def get_default_template(statement_type, company=None):
	"""Lấy tên mẫu mặc định theo loại báo cáo.

	Nếu truyền company: ưu tiên mẫu mặc định của Thông tư mà company áp dụng
	(Company.vn_accounting_standard: TT99/2025 → TT99, TT200/2014 → TT200,
	TT133/2016 → TT133; fallback TT200), sau đó mẫu bất kỳ cùng Thông tư,
	rồi mẫu mặc định cùng loại, cuối cùng mẫu bất kỳ cùng loại.
	"""
	circular = get_circular_for_company(company)
	template = (
		frappe.db.get_value(
			"Vietnam Financial Statement Template",
			{"statement_type": statement_type, "circular": circular, "is_default": 1},
			"name",
		)
		or frappe.db.get_value(
			"Vietnam Financial Statement Template",
			{"statement_type": statement_type, "circular": circular},
			"name",
		)
		or frappe.db.get_value(
			"Vietnam Financial Statement Template",
			{"statement_type": statement_type, "is_default": 1},
			"name",
		)
		or frappe.db.get_value(
			"Vietnam Financial Statement Template", {"statement_type": statement_type}, "name"
		)
	)
	if not template:
		frappe.throw(
			_("Chưa có mẫu báo cáo {0} nào. Vui lòng tạo Vietnam Financial Statement Template.").format(
				statement_type
			)
		)
	return template


def _fiscal_year_key(to_date):
	"""Khóa kỳ (chuỗi 'YYYY') từ ngày cuối kỳ báo cáo để khớp giá trị nhập tay.

	Chấp nhận date/datetime hoặc chuỗi 'YYYY-MM-DD...'. Trả None nếu không suy ra
	được năm (khi đó dòng 'Nhập tay' fallback về 0.0).
	"""
	if to_date is None:
		return None
	year = getattr(to_date, "year", None)
	if year:
		return str(year)
	text = str(to_date).strip()
	if len(text) >= 4 and text[:4].isdigit():
		return text[:4]
	return None


def compute_statement(template_name, company, periods):
	"""Tính toàn bộ mẫu báo cáo cho nhiều kỳ.

	periods: list dict — mỗi kỳ:
	  {"key": "so_cuoi_ky", "mode": "balance", "to_date": ...}
	  {"key": "so_ky_nay", "mode": "period", "from_date": ..., "to_date": ...}

	Trả về list dict theo đúng thứ tự dòng của mẫu:
	  {"ma_so", "chi_tieu", "thuyet_minh", "indent", "is_bold", "<key mỗi kỳ>": value}
	Dòng tiêu đề (không có ma_so) có giá trị None ở các cột kỳ.
	"""
	template = frappe.get_doc("Vietnam Financial Statement Template", template_name)
	statement_type = template.statement_type
	period_values = {}
	for period in periods:
		mode = period.get("mode") or "balance"
		try:
			if mode == "period":
				rows = get_period_rows(company, period["from_date"], period["to_date"])
			else:
				rows = get_balance_rows(company, period["to_date"])
			# Khóa kỳ cho giá trị nhập tay = năm của ngày cuối kỳ (to_date) của cột.
			# Mỗi cột (vd số cuối kỳ vs số đầu năm) có to_date khác năm → tra được
			# giá trị nhập tay riêng cho từng cột.
			manual_context = {
				"company": company,
				"statement_type": statement_type,
				"fiscal_year": _fiscal_year_key(period.get("to_date")),
			}
			period_values[period["key"]] = evaluate_lines(
				template.lines, rows, mode, manual_context=manual_context
			)
		except ValueError as exc:
			frappe.throw(
				_("Mẫu {0} có biểu thức không hợp lệ: {1}").format(template_name, str(exc))
			)

	out = []
	for line in template.lines:
		ma_so = (line.ma_so or "").strip()
		row = {
			"ma_so": ma_so,
			"chi_tieu": line.chi_tieu,
			"thuyet_minh": line.thuyet_minh,
			"indent": line.indent or 0,
			"is_bold": line.is_bold or 0,
		}
		for key, values in period_values.items():
			row[key] = flt(values.get(ma_so)) if ma_so else None
		out.append(row)
	return out
