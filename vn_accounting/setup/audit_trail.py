# Copyright (c) 2026, TOKA and contributors
# License: MIT
"""Audit trail theo TT99/2025 (module audit_trail).

TT99/2025 yeu cau phan mem ke toan phai luu dau vet moi sua chua
noi dung da ghi so. Frappe co san co che Version log khi DocType
bat track_changes — module nay bat track_changes=1 (qua Property
Setter, khong sua JSON goc) cho cac chung tu/danh muc ke toan.
"""

import frappe

# DocType chuan cua ERPNext can luu dau vet sua chua
STANDARD_DOCTYPES = [
    "Journal Entry",
    "Payment Entry",
    "Sales Invoice",
    "Purchase Invoice",
    "Stock Entry",
    "Delivery Note",
    "Purchase Receipt",
    "Stock Reconciliation",
    "Asset",
    "Company",
    "Account",
    "Customer",
    "Supplier",
    "Item",
]

# DocType cua app vn_accounting (bat qua Property Setter,
# an toan hon sua truc tiep file JSON)
APP_DOCTYPES = [
    "Vietnam Profit Allocation Voucher",
    "Vietnam Tax Declaration",
    "Vietnam Tool and Supplies",
    "Vietnam Prepaid Expense",
    "Vietnam Tool Allocation Entry",
    "Vietnam Books Closing Setting",
    "Vietnam TT99 Conversion",
]

AUDIT_DOCTYPES = STANDARD_DOCTYPES + APP_DOCTYPES


def enable_audit_trail():
    """Bat track_changes=1 cho cac DocType ke toan (idempotent).

    - Chi tao Property Setter khi chua ton tai (check truoc khi tao).
    - DocType chua duoc cai tren site thi bo qua.
    - Khong bat track_seen (khong can theo TT99).
    """
    for doctype in AUDIT_DOCTYPES:
        if not frappe.db.exists("DocType", doctype):
            continue

        existing = frappe.db.exists(
            "Property Setter",
            {
                "doc_type": doctype,
                "property": "track_changes",
                "doctype_or_field": "DocType",
            },
        )
        if existing:
            # idempotent: dam bao gia tri dung, khong tao trung
            frappe.db.set_value("Property Setter", existing, "value", "1")
            continue

        frappe.make_property_setter(
            {
                "doctype": doctype,
                "doctype_or_field": "DocType",
                "property": "track_changes",
                "value": "1",
                "property_type": "Check",
            },
            is_system_generated=True,
        )

        frappe.clear_cache(doctype=doctype)


def get_audit_trail_report_note():
    """Huong dan xem dau vet sua chua (Version log) — dung cho docs/UI."""
    return (
        "Dấu vết sửa chữa nội dung đã ghi sổ (TT99/2025) được lưu tự động "
        "trong Version log của Frappe. Cách xem: mở chứng từ → thanh bên "
        "(sidebar) → mục 'Nhật ký thay đổi' (Activity/Versions), hoặc vào "
        "danh sách DocType 'Version' và lọc theo Ref DocType + Ref Name. "
        "Mỗi bản ghi Version lưu người sửa, thời điểm và nội dung "
        "trước/sau của từng trường. DRAFT — cần kế toán trưởng xác nhận."
    )
