app_name = "vn_accounting"
app_title = "VN Accounting"
app_publisher = "Trieu Nguyen"
app_description = "Kế toán Việt Nam chuẩn Thông tư 99/2025 trên nền ERPNext — tái tạo nghiệp vụ tương đương MISA AMIS Kế Toán"
app_email = "trieu.nt93@gmail.com"
app_license = "MIT"

required_apps = ["erpnext"]

# ------------------------------------------------------------------
# Cài đặt / migrate: tạo Custom Field, Role, Accounting Dimension (idempotent)
# ------------------------------------------------------------------
after_install = ["vn_accounting.install.after_install"]
after_migrate = ["vn_accounting.install.after_migrate"]

# ------------------------------------------------------------------
# Khóa sổ kỳ kế toán kiểu rolling-date (MISA AMIS):
# chặn tạo/sửa/hủy/xóa mọi chứng từ có ngày hạch toán <= Ngày khóa sổ của Company
# ------------------------------------------------------------------
_closing_guard = {
    "validate": "vn_accounting.utils.closing.validate_books_closing",
    "before_cancel": "vn_accounting.utils.closing.validate_books_closing",
    "on_trash": "vn_accounting.utils.closing.validate_books_closing",
}

VN_CLOSED_BOOK_DOCTYPES = [
    "Journal Entry",
    "Payment Entry",
    "Sales Invoice",
    "Purchase Invoice",
    "Stock Entry",
    "Delivery Note",
    "Purchase Receipt",
    "Stock Reconciliation",
    "Landed Cost Voucher",
    "Period Closing Voucher",
    "Invoice Discounting",
    "Vietnam Profit Allocation Voucher",
    "Vietnam Tool Allocation Entry",
    # Ghi tăng CCDC / chi phí trả trước backdate vào kỳ đã khóa cũng bị chặn
    # (Vietnam Prepaid Expense dùng start_date — xem DATE_FIELDS trong utils/closing.py).
    "Vietnam Tool and Supplies",
    "Vietnam Prepaid Expense",
    # Bảng lương có posting_date — backdate vào kỳ đã khóa sổ cũng bị chặn.
    "Vietnam Salary Sheet",
    # DRAFT — cần kế toán trưởng chốt phạm vi cuối cùng (BA 02: "tất cả DocType có
    # posting_date"). Asset/Asset Repair chuẩn ERPNext KHÔNG có posting_date/transaction_date
    # nên chưa đưa vào (guard sẽ là no-op); khấu hao đi qua Journal Entry đã được guard.
]

doc_events = {dt: dict(_closing_guard) for dt in VN_CLOSED_BOOK_DOCTYPES}

# Mua hàng: cảnh báo MỀM trùng hóa đơn đầu vào (msgprint, không chặn lưu) —
# GHÉP THÊM vào closing guard sẵn có trên Purchase Invoice, không thay thế.
doc_events["Purchase Invoice"]["validate"] = [
    "vn_accounting.utils.closing.validate_books_closing",
    "vn_accounting.utils.buy_sell.warn_duplicate_purchase_einvoice",
]

# ------------------------------------------------------------------
# Provision (module provision): Company mới country Vietnam + chế độ TT99/2025
# → tạo Warehouse Type còn thiếu rồi áp COA TT99 (chỉ khi chưa có chứng từ).
# ------------------------------------------------------------------
doc_events["Company"] = {
    "before_insert": "vn_accounting.provision.ensure_prerequisites",
    "on_update": "vn_accounting.provision.apply_vn_coa",
}

# ------------------------------------------------------------------
# Scheduled jobs (điều phối qua tasks.py — import an toàn khi module chưa có)
# ------------------------------------------------------------------
scheduler_events = {
    "daily": ["vn_accounting.tasks.daily"],
    "monthly": ["vn_accounting.tasks.monthly"],
}

# ------------------------------------------------------------------
# SPA frontend tại /kt (Vue 3 + Vite, build vào public/frontend + www/kt.html)
# ------------------------------------------------------------------
website_route_rules = [
    {"from_route": "/kt/<path:app_path>", "to_route": "kt"},
]

# ------------------------------------------------------------------
# Jinja: đọc số tiền thành chữ tiếng Việt cho Print Format
# ------------------------------------------------------------------
jinja = {
    "methods": ["vn_accounting.utils.vn_words.money_in_words_vn"],
}
