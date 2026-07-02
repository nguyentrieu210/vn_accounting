"""API phân quyền cho SPA /kt — màn "Phân quyền người dùng" (ma trận 7 cột).

Đọc/ghi quyền THẬT của Frappe (Custom DocPerm ưu tiên, fallback DocPerm chuẩn,
permlevel 0) cho các DocType của app + DocType chuẩn liên quan nghiệp vụ kế toán.

Mapping 7 cột trên design (Toàn quyền / Sử dụng / Thêm / Sửa / Xóa / Xuất Excel / Gộp)
→ ptype thật của Frappe:

| Cột design  | ptype Frappe                                              |
|-------------|-----------------------------------------------------------|
| Toàn quyền  | read + write + create + delete + submit + cancel + export (bật/tắt tất cả) |
| Sử dụng     | read + submit (xem và ghi sổ chứng từ; DocType không submittable → chỉ read) |
| Thêm        | create                                                     |
| Sửa         | write                                                      |
| Xóa         | delete + cancel (hủy chứng từ đã ghi sổ tính là "Xóa")     |
| Xuất Excel  | export                                                     |
| Gộp         | KHÔNG có ptype Frappe tương ứng (nghiệp vụ gộp chứng từ trùng
|             | của MISA) → perms trả `"merge": null` để FE disable cột kèm tooltip |

Lưu ý kỹ thuật: khi một DocType chưa có Custom DocPerm nào, Frappe dùng DocPerm
chuẩn; ngay khi có >=1 Custom DocPerm thì TOÀN BỘ DocPerm chuẩn bị bỏ qua.
Vì vậy set_perm() luôn copy đủ bộ DocPerm chuẩn sang Custom DocPerm trước khi
sửa (giống Role Permission Manager của desk) để không làm mất quyền role khác.
"""

import frappe
from frappe import _
from frappe.utils import cint

from vn_accounting.setup.roles import VN_ROLES

# 7 ptype permlevel-0 mà ma trận quản lý (thứ tự cố định cho FE)
PTYPES = ("read", "write", "create", "delete", "submit", "cancel", "export")

# Ai được XEM ma trận / danh sách user theo role
_VIEWER_ROLES = ("System Manager", "Vietnam Chief Accountant")

# Metadata 7 cột design → ptype (FE render tooltip từ đây, khỏi hardcode)
COLUMNS = [
	{"key": "toan_quyen", "label": "Toàn quyền", "ptypes": list(PTYPES)},
	{"key": "su_dung", "label": "Sử dụng", "ptypes": ["read", "submit"]},
	{"key": "them", "label": "Thêm", "ptypes": ["create"]},
	{"key": "sua", "label": "Sửa", "ptypes": ["write"]},
	{"key": "xoa", "label": "Xóa", "ptypes": ["delete", "cancel"]},
	{"key": "xuat_excel", "label": "Xuất Excel", "ptypes": ["export"]},
	{
		"key": "gop",
		"label": "Gộp",
		"ptypes": None,
		"note": (
			"Không có ptype Frappe tương ứng nghiệp vụ 'Gộp chứng từ trùng' của MISA"
			" — cột bị disable, quyền gộp sẽ gắn vào API gộp riêng khi xây."
		),
	},
]

# Nhóm chức năng (đúng 4 nhóm của design) → (DocType, label tiếng Việt).
# Chỉ trả về DocType thật sự tồn tại trên site (frappe.db.exists).
GROUP_DEFS = [
	(
		"Danh mục",
		[
			("Customer", "Khách hàng"),
			("Supplier", "Nhà cung cấp"),
			("Item", "Hàng hóa, dịch vụ"),
			("Account", "Hệ thống tài khoản"),
			("Warehouse", "Kho hàng"),
			("Vietnam Expense Item", "Khoản mục chi phí"),
			("Vietnam Cost Object", "Đối tượng tập hợp chi phí"),
			("Vietnam Statistic Code", "Mã thống kê"),
		],
	),
	(
		"Nghiệp vụ",
		[
			("Journal Entry", "Phiếu thu / Phiếu chi / Chứng từ NVK"),
			("Payment Entry", "Ủy nhiệm chi / Thu nợ"),
			("Sales Invoice", "Chứng từ bán hàng"),
			("Purchase Invoice", "Chứng từ mua hàng"),
			("Stock Entry", "Phiếu nhập / xuất kho"),
			("Vietnam Profit Allocation Voucher", "Kết chuyển lãi lỗ"),
			("Vietnam Tax Declaration", "Tờ khai thuế GTGT"),
			("Vietnam Tool and Supplies", "Ghi tăng CCDC"),
			("Vietnam Tool Allocation Entry", "Phân bổ CCDC"),
			("Vietnam Prepaid Expense", "Chi phí trả trước"),
		],
	),
	(
		"Báo cáo",
		[
			("Vietnam Financial Statement Template", "Mẫu báo cáo tài chính (B01/B02-DN)"),
			("Vietnam Books Closing Log", "Nhật ký khóa sổ"),
		],
	),
	(
		"Tiện ích",
		[
			("Vietnam Books Closing Setting", "Khóa sổ / Bỏ khóa sổ"),
			("Vietnam TT99 Conversion", "Chuyển đổi số dư TT99"),
		],
	),
]


def _managed_doctypes():
	"""Danh sách phẳng mọi DocType mà ma trận quản lý (whitelist cho set_perm)."""
	return [dt for _group, items in GROUP_DEFS for dt, _label in items]


def _vn_roles():
	"""9 role 'Vietnam *' THẬT từ tabRole (không disabled), giữ thứ tự chức danh
	trong setup/roles.py; role Vietnam khác (nếu site tự thêm) xếp cuối theo ABC."""
	rows = frappe.get_all(
		"Role",
		filters={"name": ("like", "Vietnam %"), "disabled": 0},
		pluck="name",
	)
	ordered = [r for r in VN_ROLES if r in rows]
	ordered += sorted(r for r in rows if r not in VN_ROLES)
	return ordered


def _perm_rows(doctype):
	"""Đọc bộ perm hiệu lực permlevel 0 của một DocType.

	Custom DocPerm (nếu có bất kỳ dòng nào) thay thế toàn bộ DocPerm chuẩn —
	đúng ngữ nghĩa get_valid_perms của Frappe.
	"""
	fields = ["role", *PTYPES]
	rows = frappe.get_all(
		"Custom DocPerm",
		filters={"parent": doctype, "permlevel": 0},
		fields=fields,
	)
	if rows:
		return rows, "Custom DocPerm"
	rows = frappe.get_all(
		"DocPerm",
		filters={"parent": doctype, "permlevel": 0},
		fields=fields,
	)
	return rows, "DocPerm"


@frappe.whitelist()
def get_matrix():
	"""Trả toàn bộ dữ liệu màn Phân quyền cho SPA /kt.

	Returns:
		dict: {
			"roles": [9 role Vietnam * thật từ tabRole],
			"columns": COLUMNS (mapping 7 cột design → ptype, cột Gộp ptypes=null),
			"groups": [{"group": "Danh mục|Nghiệp vụ|Báo cáo|Tiện ích",
			            "items": [{"doctype", "label_vi", "is_submittable"}]}],
			"perms": {role: {doctype: {read, write, create, delete, submit,
			                           cancel, export, merge: null}}},
			"sources": {doctype: "Custom DocPerm" | "DocPerm"},
		}

	DocType không submittable → submit/cancel trả null (FE hiển thị ô mờ),
	cột "Gộp" luôn null (xem docstring module).
	"""
	frappe.only_for(_VIEWER_ROLES)

	roles = _vn_roles()
	groups = []
	doctypes = []
	submittable = {}
	for group, items in GROUP_DEFS:
		existing = []
		for dt, label_vi in items:
			if not frappe.db.exists("DocType", dt):
				continue
			is_submittable = cint(frappe.get_meta(dt).is_submittable)
			submittable[dt] = is_submittable
			existing.append(
				{"doctype": dt, "label_vi": label_vi, "is_submittable": is_submittable}
			)
		if existing:
			groups.append({"group": group, "items": existing})
			doctypes += [i["doctype"] for i in existing]

	perms = {role: {} for role in roles}
	sources = {}
	for dt in doctypes:
		rows, source = _perm_rows(dt)
		sources[dt] = source
		by_role = {}
		for row in rows:
			agg = by_role.setdefault(row.role, dict.fromkeys(PTYPES, 0))
			for p in PTYPES:
				agg[p] = agg[p] or cint(row.get(p))
		for role in roles:
			cell = dict(by_role.get(role) or dict.fromkeys(PTYPES, 0))
			if not submittable[dt]:
				# DocType không submittable — submit/cancel vô nghĩa → null để FE mờ ô
				cell["submit"] = None
				cell["cancel"] = None
			cell["merge"] = None  # cột "Gộp" — không có ptype tương ứng
			perms[role][dt] = cell

	return {
		"roles": roles,
		"columns": COLUMNS,
		"groups": groups,
		"perms": perms,
		"sources": sources,
	}


def _ensure_custom_perms(doctype):
	"""Copy đủ bộ DocPerm chuẩn → Custom DocPerm nếu DocType chưa từng bị tùy
	biến quyền (tránh mất quyền của role khác khi thêm dòng custom đầu tiên)."""
	if frappe.db.exists("Custom DocPerm", {"parent": doctype}):
		return
	try:
		# Dùng chính helper của Role Permission Manager nếu có (v13→v16 đều có)
		from frappe.core.page.permission_manager.permission_manager import (
			setup_custom_perms,
		)

		setup_custom_perms(doctype)
	except ImportError:
		for perm in frappe.get_all("DocPerm", fields=["*"], filters={"parent": doctype}):
			doc = frappe.new_doc("Custom DocPerm")
			doc.update(perm)
			doc.name = None
			doc.insert(ignore_permissions=True)


@frappe.whitelist()
def set_perm(role, doctype, ptype, value):
	"""Bật/tắt MỘT ptype (permlevel 0) cho một role trên một DocType.

	Chỉ System Manager được gọi. Cột gộp của design ("Toàn quyền" = 7 ptype,
	"Sử dụng" = read+submit, "Xóa" = delete+cancel) do FE tách thành nhiều lời
	gọi set_perm tuần tự theo COLUMNS[i].ptypes.

	Args:
		role: tên Role (phải tồn tại, không phải Administrator).
		doctype: DocType nằm trong ma trận GROUP_DEFS (chặn sửa DocType ngoài phạm vi).
		ptype: một trong read/write/create/delete/submit/cancel/export.
		value: 0/1.

	Returns:
		dict: {"role", "doctype", "ptype", "value", "perms": ô perm mới của role}.
	"""
	frappe.only_for("System Manager")

	value = 1 if cint(value) else 0
	if ptype not in PTYPES:
		frappe.throw(
			_("ptype không hợp lệ: {0}. Cho phép: {1}").format(ptype, ", ".join(PTYPES))
		)
	if doctype not in _managed_doctypes():
		frappe.throw(_("DocType {0} không thuộc ma trận phân quyền của app").format(doctype))
	if not frappe.db.exists("DocType", doctype):
		frappe.throw(_("DocType {0} không tồn tại trên site").format(doctype))
	if role == "Administrator" or not frappe.db.exists("Role", role):
		frappe.throw(_("Vai trò không hợp lệ: {0}").format(role))
	if cint(frappe.get_meta(doctype).is_submittable) == 0 and ptype in ("submit", "cancel"):
		frappe.throw(
			_("DocType {0} không submittable — không có quyền {1}").format(doctype, ptype)
		)

	from frappe.permissions import add_permission, update_permission_property

	_ensure_custom_perms(doctype)
	if not frappe.db.exists(
		"Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}
	):
		add_permission(doctype, role, permlevel=0)
	update_permission_property(doctype, role, 0, ptype, value)
	frappe.clear_cache(doctype=doctype)

	rows, _source = _perm_rows(doctype)
	cell = dict.fromkeys(PTYPES, 0)
	for row in rows:
		if row.role == role:
			for p in PTYPES:
				cell[p] = cell[p] or cint(row.get(p))
	cell["merge"] = None
	return {"role": role, "doctype": doctype, "ptype": ptype, "value": value, "perms": cell}


@frappe.whitelist()
def get_users_by_role(role):
	"""Danh sách user (đang enabled, không phải Administrator/Guest) mang một role
	— phục vụ nút "Xem với tư cách…" và đếm user mỗi vai trò trên sidebar.

	Args:
		role: tên Role.

	Returns:
		list[dict]: [{"user", "full_name", "user_image"}] sắp theo full_name.
	"""
	frappe.only_for(_VIEWER_ROLES)
	if not frappe.db.exists("Role", role):
		frappe.throw(_("Vai trò không tồn tại: {0}").format(role))

	return frappe.db.sql(
		"""
		select u.name as user, u.full_name, u.user_image
		from `tabUser` u
		inner join `tabHas Role` hr
			on hr.parent = u.name and hr.parenttype = 'User'
		where hr.role = %(role)s
			and u.enabled = 1
			and u.name not in ('Administrator', 'Guest')
		order by u.full_name
		""",
		{"role": role},
		as_dict=True,
	)
