"""Bộ role MISA mở rộng — bù 7 vai trò còn thiếu để đủ ma trận 16 role
"Quản lý người dùng và phân quyền" của MISA AMIS (setup/roles.py mới có 9 role MVP).

Đối chiếu VN_ROLES hiện có (KHÔNG trùng):
	Có sẵn : Chief Accountant, General Accountant, Cash Accountant, Bank Accountant,
	         Purchase Accountant, Sales Accountant, Tax Accountant, Cashier, Storekeeper.
	Bổ sung: Director, Debt Accountant, Inventory Accountant, Asset Accountant,
	         CCDC Accountant, Costing Accountant, Payroll Accountant.

Gọi từ install.ensure_customizations (after_install/after_migrate) — idempotent.
"""

import frappe

from vn_accounting.setup.roles import VN_ROLES

# 7 role bổ sung theo chức danh MISA (comment = tên tiếng Việt trên MISA)
MISA_EXTRA_ROLES = [
	"Vietnam Director",             # Giám đốc (xem báo cáo, duyệt)
	"Vietnam Debt Accountant",      # Kế toán công nợ
	"Vietnam Inventory Accountant", # Kế toán kho
	"Vietnam Asset Accountant",     # Kế toán tài sản cố định
	"Vietnam CCDC Accountant",      # Kế toán công cụ dụng cụ
	"Vietnam Costing Accountant",   # Kế toán giá thành
	"Vietnam Payroll Accountant",   # Kế toán tiền lương
]

# Thứ tự chức danh chuẩn MISA cho màn Quản trị hệ thống (16 role):
# Giám đốc → KT trưởng → KT tổng hợp → các KT phần hành → Thủ quỹ/Thủ kho.
MISA_ROLE_ORDER = [
	"Vietnam Director",
	"Vietnam Chief Accountant",
	"Vietnam General Accountant",
	"Vietnam Cash Accountant",
	"Vietnam Bank Accountant",
	"Vietnam Debt Accountant",
	"Vietnam Purchase Accountant",
	"Vietnam Sales Accountant",
	"Vietnam Inventory Accountant",
	"Vietnam Asset Accountant",
	"Vietnam CCDC Accountant",
	"Vietnam Costing Accountant",
	"Vietnam Payroll Accountant",
	"Vietnam Tax Accountant",
	"Vietnam Cashier",
	"Vietnam Storekeeper",
]


def all_misa_roles():
	"""Đủ 16 role (9 MVP + 7 bổ sung) theo thứ tự chức danh MISA — role nào
	chưa nằm trong MISA_ROLE_ORDER (phòng khi roles.py thêm mới) xếp cuối."""
	known = set(VN_ROLES) | set(MISA_EXTRA_ROLES)
	ordered = [r for r in MISA_ROLE_ORDER if r in known]
	ordered += sorted(known - set(ordered))
	return ordered


def create_misa_roles():
	"""Tạo các role MISA còn thiếu — idempotent, cùng khuôn roles.create_roles()."""
	for role in MISA_EXTRA_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc(
				{"doctype": "Role", "role_name": role, "desk_access": 1}
			).insert(ignore_permissions=True)
