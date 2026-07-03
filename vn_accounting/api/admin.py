# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT

"""API Quản trị hệ thống cho SPA /kt — trang /quan-tri (nhân bản MISA "Tiện ích & thiết lập").

4 nhóm endpoint tương ứng 4 tab:

1. Người dùng & vai trò — list_users / create_user / toggle_user / set_user_roles.
   Chỉ quản lý các ROLE NGHIỆP VỤ của app (Vietnam * — setup/roles.py +
   setup/roles_misa.py); role hệ thống Frappe/ERPNext không hiện, không sửa được
   qua đây (tránh user tự leo thang lên System Manager).
2. Ghi sổ / Bỏ ghi theo lô — get_batch_doctypes / batch_get_vouchers /
   batch_submit / batch_cancel. Từng chứng từ submit/cancel trong savepoint
   riêng: 1 chứng từ lỗi (VD khóa sổ chặn qua hook) KHÔNG kéo cả lô fail —
   trả {ok, failed} chi tiết từng chứng từ.
3. Nhật ký truy cập — get_activity_log: đọc Activity Log + Access Log của
   Frappe server-side (v16 chặn get_list client theo field permission).
4. Phục hồi chứng từ đã xóa — list_deleted_documents / restore_deleted_document:
   đọc DocType 'Deleted Document' chuẩn của Frappe; restore mirror đúng logic
   frappe/core/doctype/deleted_document (không gọi thẳng vì core only_for
   "System Manager" — app cho cả Vietnam Chief Accountant thao tác).

Guard: TẤT CẢ endpoint chỉ dành cho System Manager / Vietnam Chief Accountant
(_require_admin — cùng ngữ nghĩa _VIEWER_ROLES của api/permissions.py).
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, cstr

from vn_accounting.api.guards import require_company_access

# Ai được vào trang Quản trị hệ thống (đồng bộ _VIEWER_ROLES của api/permissions.py)
ADMIN_ROLES = ("System Manager", "Vietnam Chief Accountant")

# Role hệ thống ĐƯỢC PHÉP hiển thị kèm (chỉ đọc — không gán/gỡ qua trang này)
_SYSTEM_ROLES_SHOWN = ("System Manager", "Accounts Manager", "Accounts User")


def _require_admin():
	"""Guard chung mọi endpoint quản trị — throw PermissionError nếu user không
	mang role quản trị (Administrator luôn qua vì có mọi role)."""
	frappe.only_for(ADMIN_ROLES)


# ---------------------------------------------------------------------------
# Tab 1 — Người dùng & vai trò
# ---------------------------------------------------------------------------


def _managed_roles():
	"""Danh sách role nghiệp vụ Vietnam * THẬT trên site (không disabled), giữ
	thứ tự chức danh MISA trong setup/roles_misa.py; role Vietnam * khác (site
	tự thêm) xếp cuối theo ABC — cùng cách sắp của api/permissions._vn_roles."""
	try:
		from vn_accounting.setup.roles_misa import all_misa_roles

		ordered_def = all_misa_roles()
	except ImportError:
		from vn_accounting.setup.roles import VN_ROLES

		ordered_def = list(VN_ROLES)

	rows = frappe.get_all(
		"Role",
		filters={"name": ("like", "Vietnam %"), "disabled": 0},
		pluck="name",
	)
	ordered = [r for r in ordered_def if r in rows]
	ordered += sorted(r for r in rows if r not in ordered_def)
	return ordered


@frappe.whitelist()
def list_users():
	"""Danh sách System User (kèm role nghiệp vụ) cho tab Người dùng & vai trò.

	Returns:
		dict: {
			"users": [{"name" (email), "full_name", "enabled",
			           "roles": [role Vietnam * của user],
			           "system_roles": [role hệ thống được hiển thị]}],
			"available_roles": [role Vietnam * gán được — thứ tự chức danh MISA],
		}
	"""
	_require_admin()

	users = frappe.get_all(
		"User",
		filters={
			"user_type": "System User",
			"name": ("not in", ("Administrator", "Guest")),
		},
		fields=["name", "full_name", "enabled"],
		order_by="creation desc",
		limit_page_length=0,
	)

	# Đọc Has Role server-side 1 lần cho mọi user (tránh N+1)
	role_rows = frappe.get_all(
		"Has Role",
		filters={
			"parenttype": "User",
			"parent": ("in", [u.name for u in users] or [""]),
		},
		fields=["parent", "role"],
		limit_page_length=0,
	)
	vn_by_user = {}
	sys_by_user = {}
	managed = set(_managed_roles())
	for row in role_rows:
		# Lọc bỏ role hệ thống rác (All, Desk User, Guest...) — chỉ giữ role
		# nghiệp vụ Vietnam * + vài role hệ thống có ý nghĩa kế toán (read-only).
		if row.role in managed:
			vn_by_user.setdefault(row.parent, []).append(row.role)
		elif row.role in _SYSTEM_ROLES_SHOWN:
			sys_by_user.setdefault(row.parent, []).append(row.role)

	order = {r: i for i, r in enumerate(_managed_roles())}
	for u in users:
		u["roles"] = sorted(vn_by_user.get(u.name, []), key=lambda r: order.get(r, 999))
		u["system_roles"] = sorted(sys_by_user.get(u.name, []))

	return {"users": users, "available_roles": _managed_roles()}


def _clean_roles_arg(roles):
	"""Parse + whitelist danh sách role từ FE: chỉ nhận role Vietnam * đang có
	trên site (chặn gán System Manager... qua endpoint này)."""
	roles = frappe.parse_json(roles) if isinstance(roles, str) else (roles or [])
	if not isinstance(roles, (list, tuple)):
		frappe.throw(_("Tham số roles phải là danh sách tên vai trò."))
	managed = set(_managed_roles())
	bad = [r for r in roles if r not in managed]
	if bad:
		frappe.throw(
			_("Vai trò không thuộc bộ vai trò nghiệp vụ của app: {0}").format(", ".join(bad))
		)
	return list(dict.fromkeys(roles))  # bỏ trùng, giữ thứ tự


@frappe.whitelist()
def create_user(email, full_name, roles=None):
	"""Tạo System User mới + gán role nghiệp vụ — KHÔNG gửi mail chào mừng
	(site test không có SMTP: send_welcome_email=0 bắt buộc).

	Args:
		email: địa chỉ email làm tên đăng nhập (unique).
		full_name: họ tên hiển thị (ghi vào first_name).
		roles: JSON list role Vietnam * gán ngay khi tạo (tùy chọn).

	Returns:
		dict: {"name", "full_name", "enabled", "roles"} của user vừa tạo.
	"""
	_require_admin()

	email = cstr(email).strip().lower()
	full_name = cstr(full_name).strip()
	if not email or not full_name:
		frappe.throw(_("Nhập đủ email và họ tên người dùng."))
	from frappe.utils import validate_email_address

	validate_email_address(email, throw=True)
	if frappe.db.exists("User", email):
		frappe.throw(_("Người dùng {0} đã tồn tại.").format(email))

	roles = _clean_roles_arg(roles)

	doc = frappe.new_doc("User")
	doc.email = email
	doc.first_name = full_name
	doc.user_type = "System User"
	doc.enabled = 1
	doc.send_welcome_email = 0  # site không có SMTP — tuyệt đối không gửi mail
	for role in roles:
		doc.append("roles", {"role": role})
	# Chief Accountant có thể không có quyền create User chuẩn — endpoint đã
	# guard _require_admin nên chèn ignore_permissions (cùng pattern setup/*).
	doc.flags.no_welcome_mail = True
	doc.insert(ignore_permissions=True)

	return {"name": doc.name, "full_name": doc.full_name, "enabled": 1, "roles": roles}


@frappe.whitelist()
def toggle_user(email, enabled):
	"""Khóa / mở khóa một user (cột Trạng thái trên bảng).

	Chặn tự khóa chính mình và khóa Administrator/Guest.
	"""
	_require_admin()

	email = cstr(email).strip()
	enabled = 1 if cint(enabled) else 0
	if email in ("Administrator", "Guest"):
		frappe.throw(_("Không thao tác được trên tài khoản hệ thống {0}.").format(email))
	if not frappe.db.exists("User", email):
		frappe.throw(_("Người dùng {0} không tồn tại.").format(email))
	if not enabled and email == frappe.session.user:
		frappe.throw(_("Không thể tự khóa tài khoản đang đăng nhập."))

	doc = frappe.get_doc("User", email)
	doc.enabled = enabled
	doc.flags.ignore_permissions = True
	doc.save(ignore_permissions=True)
	return {"name": email, "enabled": enabled}


@frappe.whitelist()
def set_user_roles(email, roles):
	"""Ghi lại TOÀN BỘ role nghiệp vụ Vietnam * của một user theo danh sách tick.

	Role hệ thống (System Manager...) của user GIỮ NGUYÊN — endpoint chỉ đụng
	các role trong _managed_roles().

	Args:
		email: user cần sửa.
		roles: JSON list role Vietnam * user sẽ mang (role Vietnam * ngoài danh
			sách bị gỡ).

	Returns:
		dict: {"name", "roles": danh sách role Vietnam * sau khi ghi}.
	"""
	_require_admin()

	email = cstr(email).strip()
	if email in ("Administrator", "Guest"):
		frappe.throw(_("Không thao tác được trên tài khoản hệ thống {0}.").format(email))
	if not frappe.db.exists("User", email):
		frappe.throw(_("Người dùng {0} không tồn tại.").format(email))

	roles = _clean_roles_arg(roles)
	managed = set(_managed_roles())

	doc = frappe.get_doc("User", email)
	# Gỡ mọi role nghiệp vụ hiện có rồi gắn lại theo danh sách mới (role hệ
	# thống nằm ngoài managed → không đụng)
	doc.set("roles", [r for r in doc.get("roles") if r.role not in managed])
	for role in roles:
		doc.append("roles", {"role": role})
	doc.flags.ignore_permissions = True
	doc.save(ignore_permissions=True)

	return {"name": email, "roles": roles}


# ---------------------------------------------------------------------------
# Tab 2 — Ghi sổ / Bỏ ghi theo lô
# ---------------------------------------------------------------------------

# Phân hệ (label MISA) → DocType submittable được phép thao tác theo lô.
# Chỉ trả về / nhận DocType thật sự tồn tại + submittable trên site.
BATCH_GROUP_DEFS = [
	("Tổng hợp (Chứng từ NVK, thu/chi)", ["Journal Entry"]),
	("Ngân hàng (Ủy nhiệm chi, thu nợ)", ["Payment Entry"]),
	("Bán hàng", ["Sales Invoice"]),
	("Mua hàng", ["Purchase Invoice"]),
	("Kho (Nhập / xuất kho)", ["Stock Entry"]),
	("Tiền lương", ["Vietnam Salary Sheet"]),
	("Giá thành", ["Vietnam Costing Period"]),
	("Công cụ dụng cụ", ["Vietnam Tool and Supplies", "Vietnam Tool Allocation Entry"]),
	("Chi phí trả trước", ["Vietnam Prepaid Expense"]),
	("Thuế", ["Vietnam Tax Declaration"]),
	("Kết chuyển lãi lỗ", ["Vietnam Profit Allocation Voucher"]),
]

#: Trần số chứng từ mỗi lượt ghi sổ / bỏ ghi (giữ request không quá dài)
BATCH_LIMIT = 200


def _allowed_batch_doctypes():
	"""DocType hợp lệ cho thao tác lô: tồn tại trên site + submittable."""
	out = []
	for _label, doctypes in BATCH_GROUP_DEFS:
		for dt in doctypes:
			if dt in out:
				continue
			if not frappe.db.exists("DocType", dt):
				continue
			if not cint(frappe.get_meta(dt).is_submittable):
				continue
			out.append(dt)
	return out


@frappe.whitelist()
def get_batch_doctypes():
	"""Danh sách phân hệ + DocType cho FE render checkbox tab Ghi sổ theo lô.

	Returns:
		list[dict]: [{"label", "doctypes": [dt tồn tại + submittable]}] — phân hệ
		không còn DocType nào trên site bị loại.
	"""
	_require_admin()
	allowed = set(_allowed_batch_doctypes())
	groups = []
	for label, doctypes in BATCH_GROUP_DEFS:
		existing = [dt for dt in doctypes if dt in allowed]
		if existing:
			groups.append({"label": label, "doctypes": existing})
	return groups


def _batch_date_field(dt):
	"""Field ngày dùng lọc kỳ cho từng DocType: posting_date nếu có, không thì
	rơi về creation (VD Vietnam Tax Declaration không có posting_date)."""
	return "posting_date" if frappe.get_meta(dt).has_field("posting_date") else "creation"


@frappe.whitelist()
def batch_get_vouchers(company, from_date, to_date, doctypes, docstatus=0):
	"""Đếm + liệt kê gọn chứng từ theo kỳ cho tab Ghi sổ / Bỏ ghi theo lô.

	Args:
		company: công ty (bắt buộc — guard require_company_access).
		from_date / to_date: kỳ lọc yyyy-mm-dd (theo posting_date; DocType không
			có posting_date lọc theo creation).
		doctypes: JSON list DocType (phải nằm trong _allowed_batch_doctypes).
		docstatus: 0 = nháp (chuẩn bị Ghi sổ) | 1 = đã ghi sổ (chuẩn bị Bỏ ghi).

	Returns:
		dict: {"total", "truncated" (còn CT ngoài trần BATCH_LIMIT),
		       "rows": [{"doctype", "name", "date", "docstatus"}] tối đa 200}.
	"""
	_require_admin()
	require_company_access(company)
	if not from_date or not to_date:
		frappe.throw(_("Chọn đủ kỳ Từ ngày / Đến ngày."))

	doctypes = frappe.parse_json(doctypes) if isinstance(doctypes, str) else (doctypes or [])
	allowed = _allowed_batch_doctypes()
	bad = [dt for dt in doctypes if dt not in allowed]
	if bad:
		frappe.throw(_("DocType không được phép thao tác theo lô: {0}").format(", ".join(bad)))
	docstatus = cint(docstatus)
	if docstatus not in (0, 1):
		frappe.throw(_("docstatus chỉ nhận 0 (nháp) hoặc 1 (đã ghi sổ)."))

	rows = []
	total = 0
	for dt in doctypes:
		date_field = _batch_date_field(dt)
		filters = {"docstatus": docstatus}
		if frappe.get_meta(dt).has_field("company"):
			filters["company"] = company
		if date_field == "creation":
			filters[date_field] = ("between", (from_date, to_date + " 23:59:59"))
		else:
			filters[date_field] = ("between", (from_date, to_date))
		total += frappe.db.count(dt, filters)
		for r in frappe.get_all(
			dt,
			filters=filters,
			fields=["name", f"`{date_field}` as date"],
			order_by=f"{date_field} asc, name asc",
			limit_page_length=BATCH_LIMIT,
		):
			rows.append(
				{
					"doctype": dt,
					"name": r.name,
					"date": cstr(r.date)[:10],
					"docstatus": docstatus,
				}
			)

	rows = rows[:BATCH_LIMIT]
	return {"total": total, "truncated": total > len(rows), "rows": rows}


def _batch_action(vouchers, action):
	"""Lõi chung Ghi sổ / Bỏ ghi theo lô.

	Mỗi chứng từ chạy trong SAVEPOINT riêng: lỗi 1 chứng từ (khóa sổ chặn qua
	hook, thiếu dữ liệu...) chỉ rollback chứng từ đó, các chứng từ khác trong lô
	vẫn ăn — trả kết quả từng dòng, KHÔNG all-or-nothing.
	"""
	vouchers = frappe.parse_json(vouchers) if isinstance(vouchers, str) else (vouchers or [])
	if not isinstance(vouchers, (list, tuple)) or not vouchers:
		frappe.throw(_("Chọn ít nhất một chứng từ."))
	if len(vouchers) > BATCH_LIMIT:
		frappe.throw(_("Tối đa {0} chứng từ mỗi lượt — chia nhỏ kỳ lọc.").format(BATCH_LIMIT))

	allowed = set(_allowed_batch_doctypes())
	ok, failed = [], []
	for i, v in enumerate(vouchers):
		dt = (v or {}).get("doctype")
		name = (v or {}).get("name")
		if dt not in allowed or not name:
			failed.append({"doctype": dt, "name": name, "error": _("Chứng từ không hợp lệ.")})
			continue
		savepoint = f"vn_admin_batch_{i}"
		frappe.db.savepoint(savepoint)
		try:
			doc = frappe.get_doc(dt, name)
			if action == "submit":
				if doc.docstatus != 0:
					frappe.throw(_("Chứng từ không ở trạng thái nháp."))
				doc.submit()
			else:
				if doc.docstatus != 1:
					frappe.throw(_("Chứng từ chưa ghi sổ — không bỏ ghi được."))
				doc.cancel()
			ok.append({"doctype": dt, "name": name})
		except Exception as e:
			# Khóa sổ / validate hook chặn → chỉ chứng từ này fail, lô vẫn chạy tiếp
			frappe.db.rollback(save_point=savepoint)
			frappe.clear_messages()
			failed.append({"doctype": dt, "name": name, "error": cstr(e)[:500]})
	return {"ok": ok, "failed": failed}


@frappe.whitelist()
def batch_submit(vouchers):
	"""Ghi sổ theo lô — vouchers: JSON [{"doctype","name"}], tối đa 200.

	Returns: {"ok": [...], "failed": [{"doctype","name","error"}]}.
	"""
	_require_admin()
	return _batch_action(vouchers, "submit")


@frappe.whitelist()
def batch_cancel(vouchers):
	"""Bỏ ghi (hủy) theo lô — cùng khuôn batch_submit."""
	_require_admin()
	return _batch_action(vouchers, "cancel")


# ---------------------------------------------------------------------------
# Tab 3 — Nhật ký truy cập
# ---------------------------------------------------------------------------


def _log_filters(user, from_date, to_date):
	filters = {}
	if user:
		filters["user"] = user
	if from_date and to_date:
		filters["creation"] = ("between", (from_date, to_date + " 23:59:59"))
	elif from_date:
		filters["creation"] = (">=", from_date)
	elif to_date:
		filters["creation"] = ("<=", to_date + " 23:59:59")
	return filters


@frappe.whitelist()
def get_activity_log(limit=100, user=None, from_date=None, to_date=None):
	"""Nhật ký truy cập gộp từ Activity Log (login/logout/thao tác) + Access Log
	(xuất file / in / báo cáo) của Frappe — đọc server-side, sort mới nhất trước.

	Args:
		limit: số dòng tối đa (mặc định 100, trần 500).
		user / from_date / to_date: filter tùy chọn.

	Returns:
		list[dict]: [{"time", "user", "operation", "subject", "ip"}].
	"""
	_require_admin()
	limit = min(max(cint(limit) or 100, 1), 500)
	filters = _log_filters(cstr(user).strip() or None, from_date, to_date)

	entries = []
	# Activity Log: đăng nhập/đăng xuất + thao tác được Frappe tự ghi
	for r in frappe.get_all(
		"Activity Log",
		filters=filters,
		fields=["creation", "user", "operation", "subject", "ip_address", "status"],
		order_by="creation desc",
		limit_page_length=limit,
	):
		op = cstr(r.operation) or "Hoạt động"
		if cstr(r.status) and cstr(r.status) != "Success":
			op += f" ({r.status})"
		entries.append(
			{
				"time": cstr(r.creation)[:19],
				"user": r.user,
				"operation": op,
				"subject": cstr(r.subject),
				"ip": cstr(r.ip_address),
			}
		)

	# Access Log: xuất Excel/PDF, in, tải báo cáo — field khác nhau giữa version
	# nên đọc phòng thủ theo meta (chỉ lấy field thật sự tồn tại)
	if frappe.db.exists("DocType", "Access Log"):
		meta = frappe.get_meta("Access Log")
		fields = ["creation", "user"]
		for f in ("method", "export_from", "reference_document", "file_type", "report_name"):
			if meta.has_field(f):
				fields.append(f)
		for r in frappe.get_all(
			"Access Log",
			filters=filters,
			fields=fields,
			order_by="creation desc",
			limit_page_length=limit,
		):
			subject = cstr(r.get("reference_document") or r.get("report_name") or r.get("export_from"))
			if r.get("file_type"):
				subject = (subject + " · " + cstr(r.get("file_type"))).strip(" ·")
			entries.append(
				{
					"time": cstr(r.creation)[:19],
					"user": r.user,
					"operation": "Truy xuất dữ liệu" + (f" ({r.get('method')})" if r.get("method") else ""),
					"subject": subject,
					"ip": "",
				}
			)

	entries.sort(key=lambda x: x["time"], reverse=True)
	return entries[:limit]


# ---------------------------------------------------------------------------
# Tab 4 — Phục hồi chứng từ đã xóa
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_deleted_documents(limit=50):
	"""Danh sách bản ghi Deleted Document (Frappe tự lưu khi delete_doc).

	Returns:
		list[dict]: [{"name", "deleted_doctype", "deleted_name", "restored",
		              "new_name", "owner", "creation"}] mới xóa trước.
	"""
	_require_admin()
	limit = min(max(cint(limit) or 50, 1), 200)
	return frappe.get_all(
		"Deleted Document",
		fields=[
			"name",
			"deleted_doctype",
			"deleted_name",
			"restored",
			"new_name",
			"owner",
			"creation",
		],
		order_by="creation desc",
		limit_page_length=limit,
	)


@frappe.whitelist()
def restore_deleted_document(name):
	"""Phục hồi một chứng từ đã xóa từ Deleted Document.

	Mirror đúng logic DeletedDocument.restore của frappe core
	(frappe/core/doctype/deleted_document/deleted_document.py) nhưng KHÔNG gọi
	thẳng vì core khóa cứng only_for("System Manager") — app cho cả Vietnam
	Chief Accountant (đã qua _require_admin) phục hồi.

	Returns:
		dict: {"name": tên Deleted Document, "restored_doctype", "restored_name"}.
	"""
	_require_admin()

	deleted = frappe.get_doc("Deleted Document", name)
	if cint(deleted.restored):
		frappe.throw(
			_("Chứng từ {0} ({1}) đã được phục hồi trước đó thành {2}.").format(
				deleted.deleted_name, deleted.deleted_doctype, deleted.new_name
			)
		)

	restore_doc = frappe.get_doc(json.loads(deleted.data))
	restore_doc.flags.in_restore = True  # cùng cờ với core để hook nhận biết
	restore_doc.docstatus = 0  # phục hồi luôn về trạng thái nháp (insert không nhận docstatus 1/2)
	restore_doc.insert(ignore_permissions=True)

	deleted.new_name = restore_doc.name
	deleted.restored = 1
	deleted.db_update()

	return {
		"name": deleted.name,
		"restored_doctype": restore_doc.doctype,
		"restored_name": restore_doc.name,
	}
