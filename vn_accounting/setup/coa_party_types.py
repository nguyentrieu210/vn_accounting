"""Gắn account_type cho TK công nợ theo đối tượng Nhân viên + seed Employee demo.

Bối cảnh nghiệp vụ (TT99/MISA):
  * TK 141 "Tạm ứng"            → tài sản, theo dõi chi tiết theo NHÂN VIÊN đã tạm ứng.
  * TK 334 "Phải trả người lao động" → nợ phải trả, theo dõi chi tiết theo NHÂN VIÊN.

Journal Entry của ERPNext CHỈ chấp nhận party (party_type/party) trên dòng có
Account.account_type ∈ {"Receivable","Payable"} (xem journal_entry.validate_party).
COA TT99 khi áp vào Company để account_type của 141/334 RỖNG → JE từ chối gắn
party Employee. Hàm ensure_party_account_types() đặt:
      141x → Receivable   (tạm ứng = phải THU lại của nhân viên)
      334x → Payable      (phải TRẢ người lao động)
Nhân viên (party_type='Employee') được ERPNext miễn kiểm tra "account_type của
Party Type phải khớp" (validate_party có ngoại lệ `!= "Employee"`), nên dùng
được cho CẢ Receivable (141) lẫn Payable (334).

CẢNH BÁO (đọc RỦI RO trong tài liệu bàn giao): sau khi set Receivable/Payable,
MỌI dòng JE tới 141/334 sẽ BẮT BUỘC có party (trừ khi flags.party_not_required
— chỉ payroll của HRMS set). Site hiện KHÔNG cài hrms và không có bút toán nào
tự động post 334/141 không party, nên an toàn; nếu về sau cài Payroll thì Salary
Slip đã tự set party_not_required cho dòng 334.

Mọi hàm idempotent: chạy lại nhiều lần không đổi kết quả.
"""

import frappe

# Tiền tố số hiệu TK → account_type cần gắn (MISA/TT99: 141 thu lại, 334 phải trả)
#
# 341 (vay và nợ thuê tài chính): MISA theo dõi chi tiết theo CHỦ NỢ (ngân
# hàng/bên cho vay) — trong hệ này chủ nợ là Supplier (Party Type Supplier có
# account_type='Payable' khớp). Gắn Payable để JE/PE bắt buộc + chấp nhận party
# Supplier trên dòng 341 (UNC loại 2 "Trả các khoản vay", phiếu chi loại 9,
# phiếu thu loại 3 "Thu tiền vay").
#
# CHỦ Ý KHÔNG gắn 338/1388 (audit "cân nhắc"): 3388 đang là TK đối ứng số dư
# mở đầu tồn kho (api/stock.py post KHÔNG party), 3381/1381 là TK chênh lệch
# kiểm kê quỹ (vietnam_cash_count post KHÔNG party) — nếu ép Payable/Receivable
# thì các bút toán hệ thống đó vỡ ngay. GL/JE của ERPNext VẪN cho gắn party
# trên TK account_type rỗng (validate_account_party_type chỉ chặn khi
# account_type có giá trị ngoài Receivable/Payable/Equity), nên frontend gắn
# party "mềm" cho 338x/1388 khi người dùng chọn đối tượng — không cần đổi type.
PARTY_ACCOUNT_TYPES = {
	"141": "Receivable",  # Tạm ứng cho nhân viên
	"334": "Payable",     # Phải trả người lao động
	"341": "Payable",     # Vay và nợ thuê tài chính — chủ nợ (Supplier)
}


def _target_type(account_number):
	"""Trả account_type mong muốn nếu số hiệu bắt đầu bằng 1 tiền tố đã khai báo."""
	s = str(account_number or "").strip()
	for prefix, atype in PARTY_ACCOUNT_TYPES.items():
		if s.startswith(prefix):
			return atype
	return None


@frappe.whitelist()
def ensure_party_account_types():
	"""Gắn account_type Receivable(141)/Payable(334) cho TK leaf ở mọi company VN.

	- Chỉ đụng Account is_group=0 (leaf) có account_number bắt đầu 141/334.
	- Chỉ ghi khi account_type hiện KHÁC giá trị đích (idempotent, không dirty vô ích).
	- Trả dict {company: [name TK vừa set]} — company không có gì để set thì bỏ qua.
	"""
	# Chỉ System Manager mới được chạy (Administrator luôn qua). Tránh user thường
	# tự ý đổi cấu trúc COA.
	if frappe.session.user != "Administrator":
		roles = frappe.get_roles(frappe.session.user)
		if "System Manager" not in roles:
			frappe.throw(
				frappe._("Chỉ System Manager mới được gắn kiểu tài khoản công nợ 141/334"),
				frappe.PermissionError,
			)

	changed = {}
	companies = frappe.get_all(
		"Company", filters={"country": "Vietnam"}, pluck="name"
	)
	for company in companies:
		accounts = frappe.get_all(
			"Account",
			filters={"company": company, "is_group": 0},
			fields=["name", "account_number", "account_type"],
		)
		for acc in accounts:
			target = _target_type(acc.account_number)
			if not target:
				continue
			if (acc.account_type or "") == target:
				continue  # đã đúng — không ghi lại
			frappe.db.set_value(
				"Account", acc.name, "account_type", target, update_modified=False
			)
			changed.setdefault(company, []).append(acc.name)

	if changed:
		frappe.db.commit()
	return changed


# ---------------------------------------------------------------------------
# Seed 1 Employee demo tối thiểu (để phiếu thu/chi TK 141/334 có đối tượng chọn)
# ---------------------------------------------------------------------------

# Các field bắt buộc thật của Employee v16 (đã tra meta): first_name, gender
# (Link→Gender), date_of_birth, date_of_joining, status (default Active),
# company. naming_series 'HR-EMP-' tự set khi new_doc → autoname chạy được.
_DEMO_GENDER = "Male"  # Gender doctype rỗng trên site sạch → seed luôn


def _ensure_gender(gender=_DEMO_GENDER):
	"""Gender là Link bắt buộc của Employee; site sạch có 0 Gender → tạo nếu thiếu."""
	if not frappe.db.exists("Gender", gender):
		frappe.get_doc({"doctype": "Gender", "gender": gender}).insert(
			ignore_permissions=True
		)
	return gender


def ensure_demo_employee(company):
	"""Tạo 1 Employee tối thiểu cho `company` nếu company đó CHƯA có nhân viên nào.

	Idempotent: đã có ≥1 Employee (bất kỳ trạng thái) thì trả về Employee đầu tiên,
	không tạo thêm. Trả về name của Employee (mới tạo hoặc đã có), hoặc None nếu
	company không hợp lệ.
	"""
	if not company or not frappe.db.exists("Company", company):
		return None

	existing = frappe.get_all(
		"Employee", filters={"company": company}, pluck="name", limit=1
	)
	if existing:
		return existing[0]

	_ensure_gender()
	emp = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": "Nhân viên",
			"last_name": "Demo",
			"company": company,
			"gender": _DEMO_GENDER,
			# Ngày cố định (không dùng today) để chạy lại không sinh giá trị khác;
			# joining < today để không vướng validate ngày tương lai.
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01",
			"status": "Active",
		}
	)
	emp.insert(ignore_permissions=True)
	return emp.name


@frappe.whitelist()
def ensure_demo_employees():
	"""Seed Employee demo cho mọi company country=Vietnam. Trả {company: emp_name}."""
	out = {}
	for company in frappe.get_all(
		"Company", filters={"country": "Vietnam"}, pluck="name"
	):
		name = ensure_demo_employee(company)
		if name:
			out[company] = name
	if out:
		frappe.db.commit()
	return out
