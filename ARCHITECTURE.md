# vn_accounting — Kiến trúc & Quy ước

App Frappe/ERPNext tái tạo nghiệp vụ kế toán VN tương đương MISA AMIS Kế Toán.
**Nguồn spec:** bộ BA tại `C:\Toka\misa-amis-ba\` (00–09 + `_raw`). App độc lập, không gắn cứng TOKA — dùng được cho bất kỳ site ERPNext nào.

## Cấu trúc

```
vn_accounting/                    # repo root
  pyproject.toml
  vn_accounting/                  # python package
    hooks.py                      # doc_events khóa sổ, scheduler, jinja — CHỈ sửa qua integration
    install.py                    # after_install/after_migrate → setup/*
    tasks.py                      # điểm vào scheduler (import guarded)
    utils/
      closing.py                  # validate khóa sổ rolling-date (hook mọi chứng từ)
      vn_words.py                 # số tiền → chữ tiếng Việt (jinja method)
    setup/
      custom_fields.py            # bộ gộp — CHỈ sửa qua integration
      fields_core.py              # Company: vn_closing_date, chữ ký 5 chức danh   [module books_closing]
      fields_cash_bank.py         # JE/PE: loại lý do thu/chi, người nộp/nhận...   [module cash_bank]
      fields_buy_sell.py          # SI/PI: HĐĐT nội bộ, sàn TMĐT...               [module buy_sell_stock]
      fields_stock.py             # Stock Entry: loại phiếu kế toán VN            [module buy_sell_stock]
      fields_asset.py             # Asset: khấu hao theo luật thuế TNDN           [module ccdc_prepaid]
      roles.py                    # 9 role "Vietnam *" (MVP)
      dimensions.py               # 3 Accounting Dimension VN
    vn_accounting/                # module Frappe duy nhất: "VN Accounting"
      doctype/<scrub_name>/       # __init__.py + <scrub>.json + <scrub>.py (+ .js)
      report/<scrub_name>/        # Script/Query Report chuẩn app
      print_format/<scrub_name>/  # Print Format standard=Yes, Jinja
```

## Thành phần ↔ nguồn BA

| Thành phần | DocType/Artifact | Nguồn BA |
|---|---|---|
| Khóa sổ rolling-date | Vietnam Books Closing Setting, Vietnam Books Closing Log + `utils/closing.py` + auto-close daily | 02, 08 rủi ro #1, 09 N3.2 |
| Kết chuyển lãi lỗ | Vietnam Profit Allocation Voucher (+ Line) → sinh Journal Entry minh bạch từng dòng, KHÔNG dùng Period Closing Voucher | 02, 04, 08 rủi ro #2 |
| Thuế GTGT | Vietnam Tax Declaration + bảng kê mua vào/bán ra (child), chỉ tiêu [21]–[43], KHÔNG sinh bút toán | 02, 05 |
| CCDC + CP trả trước | Vietnam Tool and Supplies, Vietnam Tool Allocation Entry, Vietnam Prepaid Expense | 02, 04, `_raw/tscd-ccdc` |
| BCTC + sổ sách | Vietnam Financial Statement Template (+ Line, mapping data-driven đổi được khi đổi Thông tư) + report B01/B02-DN, Bảng cân đối TK, Sổ nhật ký chung, Sổ cái | 02, 05, 08 rủi ro #3 |
| Tiền mặt/tiền gửi | Custom Field trên Journal Entry/Payment Entry + Print Format 01-TT/02-TT/UNC + Sổ quỹ | 02, 04, 06 |
| Mua/bán/kho | Custom Field SI/PI/Stock Entry + Print Format 01-VT/02-VT/Hóa đơn nội bộ | 02, 06 |
| Danh mục dimension | Vietnam Expense Item, Vietnam Cost Object, Vietnam Statistic Code | 02 |

## Quy ước code

- Module Frappe duy nhất: **"VN Accounting"**. DocType đặt tên tiếng Anh tiền tố `Vietnam `, label/description tiếng Việt có dấu, fieldname ASCII snake_case tiền tố `vn_` (với custom field trên DocType chuẩn).
- Tên Report/Print Format: ASCII không dấu (vd "Phieu Thu 01-TT", "Bang Can Doi Tai Khoan").
- Mọi hàm setup idempotent. Mọi thao tác ghi sổ đi qua DocType chuẩn (Journal Entry/GL Entry), không insert thẳng vào bảng GL.
- Permission mặc định trên DocType custom: System Manager (full) + Vietnam Chief Accountant (full) + Vietnam General Accountant (read/write/submit) — module nào hẹp hơn thì tự thu.
- Artifact xây từ spec [SUY LUẬN] của BA phải ghi "DRAFT — cần kế toán trưởng xác nhận" trong description.

## Mặc định thiết kế khi BA còn bỏ ngỏ (09 Nhóm A — đổi được sau workshop)

1. Chế độ kế toán mặc định **TT99/2025** (field `vn_accounting_standard` trên Company, `provision.py` áp COA TT99; đổi được theo từng Company sang TT200/2014 · TT133/2016 cho dữ liệu lịch sử — mapping BCTC data-driven nên đổi Thông tư không phải viết lại code).
2. Phiếu thu/chi = **Journal Entry + custom field** (không tạo DocType wrapper); UNC = Payment Entry.
3. Tính giá xuất kho **Moving Average** (Bình quân cuối kỳ để giai đoạn sau nếu bắt buộc).
4. HĐĐT: chỉ field **nội bộ chưa pháp lý** (mẫu số/ký hiệu/số/trạng thái nhập tay); tích hợp nhà cung cấp HĐĐT là workstream riêng.
5. Chưa bật workflow phê duyệt (MISA lõi cũng không có) — Frappe Workflow bổ sung sau nếu cần.
6. Consolidation 3 công ty: ngoài phạm vi app này ở MVP; chỉ chuẩn bị Internal Customer/Supplier qua cấu hình site.

## Triển khai

```bash
# trên server (bench)
cd ~/frappe-bench
bench get-app https://<git-remote>/vn_accounting.git   # hoặc copy thư mục vào apps/ rồi: bench setup requirements
bench --site <site> install-app vn_accounting
bench --site <site> migrate
```
