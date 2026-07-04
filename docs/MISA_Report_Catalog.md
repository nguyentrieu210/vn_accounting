# MISA AMIS — Catalog "Tất cả báo cáo" (SOURCE OF TRUTH, soi 04/07/2026)

> Soi trực tiếp actapp.misa.vn/app/RP/ReportList (TOKA HOLDING). ~200 báo cáo / 15 nhóm.
> Dùng làm chuẩn parity cho reportCatalog.js. Đánh dấu ✅ = app /kt đã có (tương đương).
> **TRẠNG THÁI 04/07/2026 — PARITY 200/200 ✅ (Batch 72).** Toàn bộ 15 nhóm đã có report
> tương ứng chạy được trong app (227 entry trong reportCatalog.js, 119 Script Report —
> phần lớn qua các ENGINE THAM SỐ HÓA TRỤC + presetFilters). Một số mẫu là xấp xỉ có ghi
> chú trung thực trong docstring report (thuế phân bổ theo tỉ trọng, NV mua = người lập,
> đơn vị KD = territory, "nhiều chi nhánh" = multi-company). Mục AVA (AI) là external.
> Verify: 13 script cụm C1-C11+N2+vietnamize PASS + regression 41/41 PASS.


## 1. Báo cáo tài chính
- ✅ B01-DN: Báo cáo tình hình tài chính · ✅ B01a-DN giữa niên độ (đầy đủ)
- ✅ B02-DN: KQKD · ✅ B02a-DN giữa niên độ
- ✅ B03-DN: LCTT (PP trực tiếp) · ✅ B03a-DN giữa niên độ · ✅ B03-DN-GT (PP GIÁN TIẾP) · ✅ B03a-DN-GT
- ✅ B09-DN: Thuyết minh báo cáo tài chính
- ✅ Bảng cân đối tài khoản (Mẫu quản trị)
- ✅ Tình hình thực hiện nghĩa vụ với nhà nước
- (AVA phân tích BCTC theo kỳ — AI, external)

## 2. Báo cáo phân tích (app: AnalysisPage đã có 1 phần chỉ số)
Nhiều CHI NHÁNH: ✅ Phân tích DT/CP/TS giữa chi nhánh · ✅ BCĐTK nhiều chi nhánh · ✅ BCĐKT nhiều chi nhánh · ✅ KQKD (2 mẫu) nhiều chi nhánh · ✅ chi tiết DT / CP nhiều chi nhánh.
Phân tích BCTC: ✅ BCĐTK theo thời gian · ✅ KQKD so sánh tỷ lệ trên DT · ✅ chi tiết DT / CP nhiều kỳ · ✅ tăng trưởng chỉ tiêu BCĐKT (+tóm lược) · ✅ cơ cấu TS-NV · ✅ KQKD chi tiết DT+CP nhiều kỳ / theo đơn vị · ✅ khả năng tạo tiền từng hoạt động · ✅ tăng trưởng KQKD · ✅ LCTT theo thời gian.

## 3. Tiền mặt
- ✅ S03a1-DN Sổ NK thu tiền · ✅ S03a2-DN Sổ NK chi tiền · ✅ Sổ kế toán chi tiết quỹ tiền mặt (S07-DN)
- ✅ Dòng tiền · ✅ Bảng kê số dư tiền theo ngày (BKSD-NGAY)

## 4. Tiền gửi
- ✅ Sổ tiền gửi ngân hàng (S08) · ✅ Sổ chi tiết chuyển tiền nội bộ (S-CTNB) · ✅ Báo cáo tiền gửi · ✅ Bảng kê số dư ngân hàng · ✅ Bảng kê số dư tiền theo ngày (BKSD-NGAY)
- KHẾ ƯỚC (chưa có phân hệ): ✅ BC khế ước đi vay · ✅ TH tình hình khế ước vay · ✅ S34-DN Sổ chi tiết tiền vay · ✅ Bảng kê CT theo khế ước vay · ✅ TH lịch trả nợ khế ước vay · ✅ BC khế ước cho vay ×2 · ✅ Bảng kê CT khế ước cho vay

## 5. Mua hàng (34 báo cáo / 7 nhóm con)
Theo NCC-mặt hàng: ✅ Sổ chi tiết mua hàng · ✅ TH mua hàng theo mặt hàng · ✅ TH theo mặt hàng+NCC (THMH-MHNCC engine trục) · ✅ TH theo NCC (THMH-NCC) · ✅ Sổ nhật ký mua hàng (S03a3-DN).
Công nợ NCC: ✅ TH công nợ phải trả (THCN-PTR) · ✅ Chi tiết công nợ phải trả (S32-DN) · ✅ Phân tích theo tuổi nợ (CNPTR-TN) · ✅ chi tiết theo mặt hàng (2 mẫu) · ✅ theo hóa đơn · ✅ chi tiết theo tuổi nợ · ✅ Biên bản đối chiếu & xác nhận công nợ phải trả · ✅ Thông báo công nợ với NCC.
Theo NHÂN VIÊN mua: ✅ TH mua theo mặt hàng+NV · ✅ TH/CT công nợ phải trả theo NV.
Theo ĐƠN MUA: ✅ Tình hình thực hiện đơn mua · ✅ CT/TH công nợ theo đơn mua.
Theo HỢP ĐỒNG mua: ✅ TH công nợ theo HĐ mua · ✅ tình hình thực hiện HĐ mua · ✅ CT công nợ theo HĐ mua.
Theo CÔNG TRÌNH: ✅ TH mua theo NCC+CT · ✅ CT/TH công nợ theo công trình.
Đối chiếu: ✅ CT công nợ phải trả vs CT thanh toán · ✅ chi phí mua hàng 2 chiều.

## 6. Bán hàng (65 báo cáo / 8 nhóm con)
Theo KH-mặt hàng (17): ✅ Sổ chi tiết bán hàng (S02-DN≈S35-DN) · ✅ TH bán theo mặt hàng · ✅ S35-DN · ✅ TH theo KH / nhóm KH / mặt hàng+KH / nhóm mặt hàng / địa phương (engine trục THBH-*) · ✅ mã thống kê+mặt hàng / sàn TMĐT · ✅ so sánh SL-DS theo thời gian (KH×MH, NV×MH) · ✅ phân tích DT sản phẩm theo thời gian · ✅ TH xuất kho bán hàng · ✅ Sổ NK bán hàng (S03a4-DN) · ✅ Sổ theo dõi bảo hành.
Công nợ KH (17): ✅ TH công nợ phải thu (THCN-PT?) · ✅ CT công nợ phải thu (S31-DN) · ✅ tuổi nợ (CNPT-TN) · ✅ theo nhóm KH · ✅ theo mặt hàng (2) · ✅ chi tiết theo các khoản giảm trừ (2) · ✅ Biên bản đối chiếu & xác nhận công nợ · ✅ Thông báo công nợ (2 mẫu) · ✅ ngày thanh toán theo KH · ✅ TH thanh toán công nợ KH · ✅ CT theo tuổi nợ / theo hóa đơn · ✅ Giấy đề nghị thanh toán công nợ.
Theo NV bán (10): ✅ đủ bộ TH/CT bán + công nợ + thanh toán theo NV.
Theo ĐƠN VỊ KD (4): ✅ TH bán / công nợ theo đơn vị.
Theo ĐƠN HÀNG (8): ✅ tình hình thực hiện ĐĐH (2) · ✅ lãi lỗ theo đơn hàng (LL-HD ≈) · ✅ TH lãi lỗ theo đơn · ✅ công nợ theo ĐĐH (2) · ✅ thống kê tồn + đặt chưa giao.
Theo HỢP ĐỒNG (12): ✅ tình hình thực hiện HĐ bán · ✅ doanh số mặt hàng theo HĐ · ✅ thanh toán theo đợt · ✅ lãi lỗ theo HĐ (TH+CT) · ✅ chi theo HĐ · ✅ CP HĐ theo khoản mục · ✅ doanh số HĐ theo đơn vị · ✅ sổ chi tiết TK theo HĐ+KMCP · ✅ công nợ phải thu theo HĐ · ✅ TH phải thu-phải trả theo HĐ.
Công trình (2): ✅ CT/TH công nợ phải thu theo công trình.
Đối chiếu: ✅ CT công nợ phải thu vs CT thanh toán.

## 7. Kho
TH tồn kho: ✅ Tổng hợp tồn kho (THTK) · ✅ tồn trên nhiều kho (bảng chéo) · ✅ tồn theo nhiều ĐVT · ✅ NXT trên nhiều kho · ✅ tồn theo nhóm VTHH · ✅ tồn theo CT nhập chưa chuyển kho.
Chi tiết: ✅ Sổ chi tiết VTHH (S10-DN) · ✅ Sổ chuyển kho nội bộ.
Sản xuất: ✅ tiến độ SX · ✅ TH xuất kho theo lệnh SX.
Đối chiếu: ✅ đối chiếu kho và sổ cái (≈) · ✅ NXK giữa chi nhánh · ✅ lắp ráp/tháo dỡ · ✅ NX giữa kế toán và thủ kho · ✅ giá thành vs giá trị nhập kho (≈).

## 8. CCDC
✅ Bảng tính phân bổ CCDC · ✅ Sổ theo dõi CCDC · ✅ phân bổ CCDC theo năm · ✅ chi tiết giảm CCDC · ✅ sổ theo dõi theo đơn vị sử dụng.
CPTT: ✅ tình hình phân bổ CPTT (+theo năm) · ✅ bảng tính phân bổ CPTT (≈).
Đối chiếu: ✅ sổ CCDC/CPTT vs sổ cái.

## 9. TSCĐ
✅ S21-DN Sổ TSCĐ · ✅ Thẻ TSCĐ · ✅ Sổ TSCĐ (mẫu 2) · ✅ Bảng tính khấu hao TSCĐ theo năm (BKH-NAM) · ✅ đối chiếu sổ TS vs sổ cái.

## 10. Tiền lương
✅ Bảng TH thanh toán tiền lương (Bảng lương cố định) · ✅ (Bảng lương thời gian) · ✅ BC tổng hợp lương nhân viên.

## 11. Thuế
✅ Bảng kê mua vào (BKHD-MV ≈ mẫu quản trị) · ✅ Bảng kê bán ra (BKHD-BR) · ✅ TH quyết toán thuế GTGT năm · ✅ 02/TNDN bảng kê thu mua không hóa đơn · ✅ đối chiếu bảng kê thuế vs sổ cái · ✅ đối chiếu HĐ bảng kê mua vào vs chứng từ.

## 12. Giá thành (43 báo cáo / 5 nhóm)
SX liên tục: ✅ S36-DN sổ CPSXKD · ✅ TH CPSXKD theo ĐTTHCP · ✅ bảng kê PN/PX theo ĐTTHCP · ✅ sổ CT TK theo ĐTTHCP (+KMCP) · ✅ S37-DN thẻ tính giá thành (yếu tố CP / khoản mục CP) · ✅ Bảng tính giá thành · ✅ TH chi phí theo ĐTTHCP · ✅ TH NXK theo ĐTTHCP.
Công trình (15): ✅ S36/S37 theo công trình · ✅ lãi lỗ công trình (ngang/dọc/TH) · ✅ TH chi phí công trình theo KMCP · ✅ so sánh định mức dự toán vật tư · ✅ so sánh CP dự toán vs thực tế · ✅ công nợ NV theo công trình (TH+CT) · ✅ sổ CT TK theo công trình (+KMCP) · ✅ bảng kê PN/PX + TH NXK + TH CPSXKD theo công trình.
Đơn hàng (6): ✅ đủ bộ S36 + TH CP + bảng kê PN/PX + sổ CT TK + TH NXK theo đơn hàng.
Hợp đồng (6): ✅ đủ bộ tương tự theo hợp đồng.
Đối chiếu: ✅ liệt kê CT chi phí chung theo kỳ tính giá · ✅ đối chiếu giá thành vs giá trị nhập kho (≈).

## 13. Tổng hợp
Sổ sách: ✅ Sổ chi tiết các TK (S38-DN) · ✅ S03b-DN Sổ cái NKC · ✅ Sổ nhật ký chung (S03a-DN) · ✅ sổ chi tiết phát sinh TK (chỉ phát sinh) · ✅ bảng TH chứng từ gốc cùng loại (Nợ/Có) · ✅ BC phát sinh theo cặp định khoản · ✅ BC tổng hợp theo TK · ✅ Bảng TH phát sinh TK (S06-DN ≈) · ✅ theo mã thống kê.
Chi phí-lãi lỗ: ✅ lãi lỗ theo mã thống kê (TH+CT) · ✅ CP không hợp lý · ✅ CP theo đơn vị / khoản mục (+kết hợp) · ✅ lãi lỗ theo đơn vị (TH+CT) · ✅ CT phát sinh TK theo đơn vị/KMCP.
Công nợ: ✅ TH công nợ nhân viên (S-TU ≈ tạm ứng) · ✅ sổ CT TK theo đối tượng · ✅ công nợ NV theo hợp đồng (TH+CT) · ✅ TH công nợ theo đối tượng (≈) · ✅ tình hình quyết toán tạm ứng NV theo chứng từ.

## 14. Ngân sách
✅ Tình hình thực hiện doanh thu so với kế hoạch · ✅ Tình hình thực hiện ngân sách · ✅ Tình hình chi phí thực tế so với kế hoạch. (App: Budget đã có metrics — chưa có 3 report này.)

## 15. Báo cáo đối chiếu (nhóm gộp 14 báo cáo cross-module — dùng đối chiếu nội bộ trước khi khóa sổ)
Đối chiếu công nợ phải thu/trả vs chứng từ thanh toán · nhập xuất kho giữa chi nhánh · lắp ráp tháo dỡ · CCDC/CPTT vs sổ cái · sổ TS vs sổ cái · bảng kê thuế vs sổ cái · HĐ mua vào vs chứng từ · kho vs sổ cái · CP mua hàng 2 chiều · NX kế toán vs thủ kho · giá thành vs nhập kho · CT chi phí chung theo kỳ.

---
## Nhận xét kiến trúc (học từ MISA)
1. Mỗi phân hệ có nhóm "Báo cáo đối chiếu" — đối chiếu chéo sổ phụ ↔ sổ cái là nghiệp vụ hạng nhất (app mới có 2).
2. Chiều phân tích lặp lại có hệ thống: mỗi trục (mặt hàng/KH/NCC/nhân viên/đơn vị/đơn hàng/hợp đồng/công trình/mã thống kê/KMCP) × (TH + chi tiết) — gợi ý làm REPORT ENGINE tham số hóa trục thay vì viết từng report.
3. Màn danh sách chứng từ: toolbar chuẩn (Thực hiện hàng loạt | Lọc | kỳ | tìm | Excel | ⚙cột | Tiện ích | Thêm ▼ | Thêm bằng AI) + master-detail "Chi tiết" DƯỚI bảng.
4. Nút "Thêm ▼" tách LOẠI chứng từ (Bán hàng: Chứng từ bán hàng / bán DỊCH VỤ / Thu tiền theo HĐ / Thu tiền nhiều KH / HĐ thay thế).
