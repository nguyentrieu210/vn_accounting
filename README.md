# VN Accounting

App Frappe/ERPNext **tái tạo nghiệp vụ kế toán Việt Nam tương đương MISA AMIS Kế Toán** trên nền ERPNext — **chuẩn Thông tư 99/2025/TT-BTC** (chế độ kế toán DN áp dụng từ năm tài chính 2026, thay TT200/2014; hỗ trợ TT200 cho dữ liệu lịch sử). Không phụ thuộc doanh nghiệp cụ thể — cài được cho bất kỳ site ERPNext v15/v16 nào.

## Chuẩn TT99/2025

- **COA TT99 đầy đủ**: 184 tài khoản theo Phụ lục II (71 cấp 1 + 101 cấp 2 + 10 cấp 3 + 2 cấp 4) — tạo Company Việt Nam là tự có, kèm default accounts tự dò (`provision.py`).
- **Provision 1 lệnh**: `bench execute vn_accounting.provision.provision_site` → công ty + năm tài chính + COA TT99 + role + naming series, dùng được ngay.
- **BCTC TT99 data-driven**: B01-DN "Báo cáo tình hình tài chính" (126 chỉ tiêu), B02-DN (khung mã mới 01→71) — template sửa được trên UI, report tự chọn mẫu theo chế độ kế toán của từng Company. B03-DN trực tiếp: template + engine sẵn sàng, report page theo lộ trình (xem [ROADMAP.md](ROADMAP.md)).
- **Tool chuyển đổi TT200 → TT99**: DocType `Vietnam TT99 Conversion` quét TK bị bỏ + số dư, gợi ý TK đích theo bảng mapping (441→4118, 2413→2414, cổ tức→332...), sinh Journal Entry chuyển đổi.
- **Audit trail** (TT99 bắt buộc): track_changes bật cho toàn bộ chứng từ, lịch sử sửa chữa xem trong Version log.
- **Chế độ kế toán đặt theo từng Company** (field `vn_accounting_standard`: TT99/2025 mặc định · TT200/2014 · TT133/2016); nhãn "Ban hành theo Thông tư..." trên mẫu in tự đổi theo.

> ⚠️ Mapping BCTC/COA xây từ nguồn thứ cấp đã đối chiếu chéo (ketoanthienung, MISA, Fast, phanmemtl...) — các artifact đánh dấu `DRAFT` cần kế toán trưởng đối chiếu Phụ lục gốc TT99 trước khi nộp báo cáo thật.

## Phạm vi nền (P0 skeleton)

- **Khóa sổ rolling-date** kiểu MISA: 1 ngày khóa sổ/công ty, chặn thêm/sửa/hủy/xóa chứng từ ≤ ngày khóa, có log Khóa/Bỏ khóa + khóa tự động theo lịch.
- **Kết chuyển lãi lỗ** minh bạch từng dòng (5/6/7/8 → 911 → 4212) qua DocType riêng, sinh Journal Entry.
- **Tờ khai 01/GTGT** + 2 bảng kê mua vào/bán ra tổng hợp từ hóa đơn.
- **CCDC & chi phí trả trước**: ghi tăng, phân bổ theo số kỳ (TK 242 → 627/641/642).
- **BCTC & sổ sách VN**: B01-DN, B02-DN, Bảng cân đối tài khoản, Sổ nhật ký chung, Sổ cái — mapping chỉ tiêu ↔ TK dạng data-driven (đổi Thông tư không phải sửa code).
- **Chứng từ tiền**: Phiếu thu/chi theo loại lý do (5 thu/10 chi) trên Journal Entry, UNC trên Payment Entry, mẫu in 01-TT/02-TT/UNC, Sổ quỹ tiền mặt, đọc số tiền thành chữ tiếng Việt.
- **Mua/bán/kho**: field HĐĐT nội bộ + sàn TMĐT trên hóa đơn, loại phiếu nhập/xuất kho VN, mẫu in 01-VT/02-VT.
- **Nền tảng**: 9 role kế toán VN, 3 Accounting Dimension (Khoản mục CP, Đối tượng THCP, Mã thống kê).

Chi tiết kiến trúc + quy ước: xem [ARCHITECTURE.md](ARCHITECTURE.md). Nguồn đặc tả: bộ BA khảo sát MISA AMIS (`C:\Toka\misa-amis-ba\`).

## Cài đặt

```bash
cd ~/frappe-bench
bench get-app <git-url-hoặc-đường-dẫn-thư-mục-app>
bench --site <tên-site> install-app vn_accounting
bench --site <tên-site> migrate
```

## Lưu ý quan trọng

- Các mapping báo cáo/mẫu in xây từ spec khảo sát **chưa đối chiếu bản in thật của MISA** — mọi artifact đánh dấu `DRAFT` cần kế toán trưởng xác nhận trước khi dùng thật.
- App mặc định **TT99/2025** (`provision.py`, field `vn_accounting_standard` trên Company mặc định "TT99/2025"); đổi được theo từng Company sang TT200/2014 · TT133/2016 cho dữ liệu lịch sử — mapping BCTC data-driven nên đổi Thông tư không phải sửa code.
- Phát hành hóa đơn điện tử **pháp lý** (ký số, truyền nhận CQT) chưa nằm trong app — cần tích hợp nhà cung cấp HĐĐT được cấp phép.
