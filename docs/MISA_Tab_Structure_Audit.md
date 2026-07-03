# MISA AMIS — Cấu trúc TAB chuẩn từng phân hệ (SOURCE OF TRUTH)

> Soi trực tiếp actapp.misa.vn (tài khoản TOKA HOLDING, dữ liệu 2026) ngày 03/07/2026.
> Đây là chuẩn 1:1 để app /kt bám theo. Mỗi phân hệ = workspace có thanh tab ngang;
> một số có menu "Khác ▼" (2 cột Nghiệp vụ | Tiện ích) khi tab quá dài.
> Footer màn Quy trình = shortcut danh mục + Tiện ích + Tùy chọn.

## 1. Tiền mặt (CA) — /app/CA
- **Tab:** Quy trình | Thu, chi tiền | Kiểm kê | Dự báo dòng tiền | Báo cáo
- KHÔNG có menu Khác. "Kiểm kê" (không phải "Kiểm kê quỹ").
- Flow: Thu tiền / Chi tiền → Kiểm kê quỹ. Footer: Khách hàng | Nhà cung cấp | Nhân viên | Tùy chọn.
- Báo cáo hay dùng: Bảng kê số dư tiền theo ngày · Dòng tiền · S03a1-DN · Sổ KT chi tiết quỹ TM · S03a2-DN.

## 2. Tiền gửi (BA) — /app/BA
- **Tab:** Quy trình | Thu, chi tiền | Đối chiếu ngân hàng | Dự báo dòng tiền | Ngân hàng điện tử | Khế ước đi vay | Báo cáo | Khế ước cho vay
- Flow: Thu tiền / Chi tiền → Đối chiếu ngân hàng. Footer: Tài khoản ngân hàng | KH | NCC | Nhân viên | Tùy chọn.
- Báo cáo: Bảng kê CT theo khế ước cho vay/đi vay · Bảng kê số dư ngân hàng · số dư tiền theo ngày · TH khế ước cho vay.

## 3. Mua hàng (PU) — /app/PU
- **Tab:** Quy trình | Biểu đồ | Đơn mua hàng | Hợp đồng mua hàng | **Mua hàng** | Nhận hóa đơn | Trả lại hàng mua | **Đối chiếu công nợ (Mới)** | Giảm giá hàng mua | Khác ▼
- Khác ▼ Tiện ích: Đối trừ chứng từ · Đối trừ chứng từ nhiều đối tượng · Bỏ đối trừ · Bỏ đối trừ CT nhiều đối tượng · Bù trừ công nợ · Nhà cung cấp · Hàng hóa, dịch vụ. Nghiệp vụ: Xử lý hóa đơn đầu vào · Đối chiếu công nợ · Biểu đồ (khi tab tràn).
- Flow: Đơn mua hàng → Nhận hàng hóa, dịch vụ → Xử lý hóa đơn đầu vào → Trả tiền theo hóa đơn; nhánh: Hợp đồng mua hàng · Nhận hóa đơn. Footer: NCC | Hàng hóa, dịch vụ | Điều khoản thanh toán | Tiện ích | Tùy chọn.
- Báo cáo: Sổ chi tiết mua hàng · Chi tiết công nợ phải trả NCC · TH mua hàng theo mặt hàng · TH công nợ phải trả NCC · Biên bản đối chiếu & xác nhận công nợ phải trả.

## 4. Bán hàng (SA) — /app/SA
- **Tab:** Quy trình | Biểu đồ | Báo giá | Đơn đặt hàng | Hợp đồng bán hàng | Bán hàng | Hóa đơn | Tự động hạch toán HĐ (Mới) | Trả lại hàng bán | Giảm giá hàng bán | **Công nợ** | Khác ▼
- Flow: Báo giá / Đơn đặt hàng / Hợp đồng bán hàng → Ghi nhận doanh thu → Trả lại hàng bán → Thu tiền theo hóa đơn; dưới: Xuất hóa đơn · Giảm giá hàng bán. Footer: KH | Hàng hóa, dịch vụ | Điều khoản thanh toán | Tiện ích | Tùy chọn.
- Báo cáo: Sổ chi tiết bán hàng · Chi tiết công nợ phải thu KH · TH bán hàng theo mặt hàng · TH công nợ phải thu KH · BC chi tiết lãi lỗ theo đơn hàng.

## 5. Quản lý hóa đơn (IP) — /app/IP
- **Tab:** Quy trình | Kết nối MeInvoice | Hướng dẫn xử lý hóa đơn đã lập sai (+ ghi chú "theo NĐ 70/2025, 123/2020")
- Flow HĐĐT: Đăng ký/Thay đổi thông tin · Khởi tạo mẫu → Xuất và gửi hóa đơn → Thông báo HĐ lập sai / Xử lý HĐ không hợp lệ / Biên bản điều chỉnh-thay thế → Lập HĐ thay thế / Lập HĐ điều chỉnh.
- Footer: Thiết lập Email gửi HĐ | Chữ ký số | Lịch sử truyền nhận với TCT | Tùy chọn.
- Báo cáo: Bảng kê HĐ đã sử dụng · Thống kê SL HĐ đã phát hành · DS HĐ điều chỉnh/thay thế · DS Hủy HĐ.

## 6. Kho (IN) — /app/IN
- **Tab:** Quy trình | Biểu đồ | **Nhập kho | Xuất kho | Chuyển kho** (3 tab riêng) | Lệnh sản xuất | Lắp ráp, tháo dỡ | Kiểm kê | Báo cáo | Hàng hóa, dịch vụ
- Flow: Lệnh sản xuất / Lắp ráp, tháo dỡ → Xuất kho → Chuyển kho → Nhập kho → Tính giá xuất kho → Kiểm kê. Footer: Kho | Vật tư hàng hóa | Đơn vị tính | Tiện ích | Tùy chọn.
- Báo cáo: Sổ chi tiết VTHH · Tổng hợp tồn kho · Đối chiếu giá thành & giá trị nhập kho · Đối chiếu kho và sổ cái · Tiến độ sản xuất.

## 7. Công cụ dụng cụ (SU) — /app/SU
- **Tab:** Quy trình | Sổ theo dõi công cụ dụng cụ | Quản lý công cụ dụng cụ | Chi phí trả trước | Báo cáo
- Flow: Ghi tăng → Điều chuyển · Phân bổ · Điều chỉnh · Ghi giảm · Kiểm kê. Footer: Cơ cấu tổ chức | Loại CCDC | Tùy chọn.
- Báo cáo: Bảng tính phân bổ CP trả trước · phân bổ CCDC (+theo năm) · chi tiết giảm CCDC · đối chiếu sổ CCDC/CPTT và sổ cái.

## 8. Tài sản cố định (FA) — /app/FA
- **Tab:** Quy trình | Sổ tài sản | Ghi tăng | **Tính khấu hao** | Đánh giá lại | Điều chuyển | Ghi giảm | Kiểm kê | Báo cáo
- Flow: Ghi tăng → Điều chuyển → Tính khấu hao → Chuyển TS thuê tài chính thành TS sở hữu; dưới: Đánh giá TS · Ghi giảm · Kiểm kê TS. Footer: Cơ cấu tổ chức | Loại tài sản | Tiện ích.
- Báo cáo: S21-DN · Bảng tính khấu hao TSCĐ theo năm · Đối chiếu sổ TS và sổ cái · Sổ TSCĐ · Thẻ TSCĐ.

## 9. Tiền lương (PA) — /app/PA (PASalaryProcess)
- **Tab:** Quy trình | Chấm công | Tổng hợp chấm công | Tính lương | Hạch toán chi phí | Khấu trừ thuế TNCN | Báo cáo (+ Tùy chọn: nguồn "Tiền lương AMIS Kế toán")
- Flow: Chấm công → Tổng hợp chấm công → Tính lương → Hạch toán chi phí lương → Nộp bảo hiểm → Trả lương. Footer: Nhân viên | Ký hiệu chấm công | Biểu thuế TNCN | Quy định lương | Tùy chọn.
- Báo cáo: Bảng TH thanh toán lương (cố định / thời gian) · TH lương nhân viên.

## 10. Thuế (TA) — /app/TA (TAList)
- **Tab:** Khai thuế | Giấy nộp tiền | Đối chiếu dữ liệu tờ khai với Tổng cục Thuế (Mới) | Danh sách NCC có rủi ro | Báo cáo
- KHÔNG có Quy trình. "Khai thuế" = 1 màn gộp: todo "Tờ khai cần lập tháng này/năm nay" (01/GTGT · 05/QTT-TNCN · 03/TNDN) + danh sách đã lập. Actions: Thiết lập cơ quan thuế/đại lý | Đăng ký tờ khai sử dụng | Thêm bằng AI. Kết nối MISA mTax (external).

## 11. Giá thành (JC) — /app/JC (JCProcessSimple)
- **Tab:** Quy trình | Sản xuất liên tục - Giản đơn | SX liên tục - Hệ số, tỷ lệ | SX liên tục - Phân bước | Công trình | Đơn hàng | Hợp đồng | Báo cáo (tab theo PHƯƠNG PHÁP)
- Quy trình 9 bước: 1 Khai báo NVL+TP · 2 Khai báo đối tượng THCP · 3 CP dở dang đầu kỳ · 4 Xuất kho NVL SX · 5 Hạch toán CP phát sinh (Tính KH TSCĐ / Phân bổ CCDC / Phân bổ CPTT / Hạch toán lương / CP khác) · 6 Nhập kho TP · 7 Xác định kỳ tính giá · 8 Tính giá thành TP · 9 Kết chuyển chi phí. Footer: Khoản mục chi phí | Tiện ích.

## 12. Tổng hợp (GL) — /app/GL
- **Tab:** Quy trình | Chứng từ nghiệp vụ khác | Kết chuyển lãi lỗ | Lập báo cáo tài chính | Báo cáo
- Flow: Quyết toán tạm ứng / Chứng từ nghiệp vụ khác → Kết chuyển lãi lỗ → Khóa sổ kỳ kế toán → Lập báo cáo tài chính. Footer: Hệ thống tài khoản | Mã thống kê | Khoản mục chi phí | Tiện ích | Tùy chọn.
- Báo cáo: Sổ chi tiết các TK · Sổ nhật ký chung · TH công nợ nhân viên · TH công nợ theo đối tượng · B01a-DN giữa niên độ.

---

# GAP so với app /kt (03/07/2026, sau Batch 68)

| Phân hệ | Lệch chính | Mức |
|---|---|---|
| Tiền mặt | Thiếu tab "Dự báo dòng tiền"; "Kiểm kê quỹ"→"Kiểm kê"; Báo cáo phải là TAB (không phải menu Khác); MISA không có menu Khác | FE + BE nhỏ |
| Tiền gửi | Thiếu Dự báo dòng tiền, Khế ước đi vay/cho vay (P2), NH điện tử (external); nhãn "Thu, chi tiền" | FE + BE |
| Mua hàng | Nhãn "Mua hàng" (không phải "Mua hàng hóa, dịch vụ"), "Hợp đồng mua hàng"; thứ tự tab; "Đối chiếu công nợ" là TAB (Mới); Khác gồm cả Xử lý HĐ đầu vào | FE |
| Bán hàng | Thiếu tab "Công nợ"; flow node "Ghi nhận doanh thu"+"Xuất hóa đơn" | FE |
| Kho | Tách tab Nhập/Xuất/Chuyển/Kiểm kê riêng; Lệnh SX + Lắp ráp (P2 placeholder); Báo cáo tab; Hàng hóa dịch vụ tab | FE |
| CCDC | Tab Sổ theo dõi CCDC / Quản lý CCDC / Chi phí trả trước / Báo cáo; nghiệp vụ Điều chuyển·Điều chỉnh·Kiểm kê CCDC chưa có | FE + BE |
| TSCĐ | Tab Sổ tài sản/Ghi tăng/Tính khấu hao/Đánh giá lại/Điều chuyển/Ghi giảm/Kiểm kê/Báo cáo; **Tính khấu hao kỳ chưa nổi thành nghiệp vụ** | FE + BE |
| Tiền lương | Tab Chấm công + TH chấm công (external AMIS→placeholder trung thực), Tính lương, Hạch toán CP, Khấu trừ TNCN, Báo cáo | FE |
| Thuế | Batch 67 tách 4 tab theo loại tờ khai là LỆCH — MISA gộp 1 màn "Khai thuế" + tab "Giấy nộp tiền" riêng + external (Đối chiếu TCT, NCC rủi ro) | FE + BE nhỏ |
| Giá thành | Tab theo phương pháp (Giản đơn/Hệ số/Công trình/Đơn hàng đã có logic; Phân bước/Hợp đồng P2) | FE |
| Tổng hợp | Thiếu tab Quy trình (flowConfig chưa có 'tong-hop') + tab Lập BCTC; thứ tự: Chứng từ NVK trước Kết chuyển | FE |
| Quản lý HĐ | Gần khớp (flow + templates + errors đã có) | — |

## Nghiệp vụ backend mới cần dựng (ưu tiên)
1. **Dự báo dòng tiền** (CA+BA): số dư 111/112 + dòng vào (SI outstanding theo due_date) − dòng ra (PI outstanding) theo tuần/tháng tới.
2. **FA Tính khấu hao kỳ**: chạy khấu hao tháng từ Asset Depreciation Schedule → JE Nợ 6xxx/Có 214 (ERPNext có sẵn engine).
3. **TA Giấy nộp tiền**: nộp thuế từ tờ khai (Nợ 33311/3334/3335/... Có 112) — pay_statutory đã có cho BH, thêm cho thuế.
4. CCDC Điều chuyển/Điều chỉnh/Kiểm kê; SA màn Công nợ (tổng hợp phải thu); PU Đối chiếu công nợ (biên bản).
