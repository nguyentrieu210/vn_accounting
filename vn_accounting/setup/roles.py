"""Các vai trò kế toán VN (MVP ~8 role, theo 08_Implementation_Roadmap.md).

Ma trận 16 role đầy đủ của MISA để giai đoạn mở rộng (cần workshop phân quyền).
"""

import frappe

VN_ROLES = [
	"Vietnam Chief Accountant",     # Kế toán trưởng
	"Vietnam General Accountant",   # Kế toán tổng hợp
	"Vietnam Cash Accountant",      # Kế toán tiền mặt
	"Vietnam Bank Accountant",      # Kế toán tiền gửi/ngân hàng
	"Vietnam Purchase Accountant",  # Kế toán mua hàng
	"Vietnam Sales Accountant",     # Kế toán bán hàng
	"Vietnam Tax Accountant",       # Kế toán thuế (BA 02 — nghiệp vụ tờ khai GTGT)
	"Vietnam Cashier",              # Thủ quỹ
	"Vietnam Storekeeper",          # Thủ kho
]


def create_roles():
	for role in VN_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc(
				{"doctype": "Role", "role_name": role, "desk_access": 1}
			).insert(ignore_permissions=True)
