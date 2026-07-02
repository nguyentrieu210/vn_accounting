# Design Prompt — dán vào tool design/AI (v0, Lovable, Claude, Figma AI...)

> Cách dùng: copy toàn bộ khối prompt bên dưới. Muốn design từng màn hình thì chạy prompt chính trước để tool nắm hệ thống, sau đó dùng các prompt nối tiếp ở cuối file.

---

## PROMPT CHÍNH

```
Bạn là product designer đẳng cấp thế giới (chuẩn Linear/Stripe/Notion), thiết kế một
web app KẾ TOÁN DOANH NGHIỆP VIỆT NAM. App này nhân bản trải nghiệm của MISA AMIS
Kế Toán (phần mềm kế toán phổ biến nhất VN) để người dùng MISA chuyển sang không phải
học lại, NHƯNG nâng cấp toàn diện về thẩm mỹ và UX lên chuẩn SaaS quốc tế hiện đại.
Toàn bộ text trên UI bằng TIẾNG VIỆT.

## NGƯỜI DÙNG
Kế toán viên Việt Nam dùng 8 tiếng/ngày, nhập liệu chủ yếu bằng bàn phím, quen thuật
ngữ MISA và mẫu biểu Thông tư 200. Họ cần mật độ thông tin cao, không cần "thoáng đãng
kiểu marketing site".

## DESIGN SYSTEM
- Nền sáng #F6F7F9, card trắng, viền mảnh #E4E7EC, KHÔNG đổ bóng nặng. Dark mode có.
- Primary #1B4DFF; success #12B76A; warning #F79009; danger #F04438; màu KHÓA SỔ riêng
  #7A5AF8 (tím). Tính năng AI dùng viền gradient tím→xanh, tiết chế.
- Font Inter, body bảng 13px (mật độ cao), tabular-nums cho mọi cột số.
- Số tiền kiểu VN: chấm ngăn nghìn (5.500.000), số âm trong ngoặc đơn màu đỏ (1.234.567),
  luôn căn phải. Tổng tiền trên form: cỡ 24px semibold, góc phải header.
- Badge trạng thái pill có chấm màu, thống nhất toàn app: Nháp (xám) / Chờ duyệt (vàng) /
  Đã ghi sổ (xanh lá) / Đã hủy (đỏ) / Đã khóa sổ (tím kèm icon khóa). Hóa đơn: Chưa phát
  hành / Đã phát hành / Đã điều chỉnh / Đã thay thế / Đã hủy.
- Nút lưu đặc trưng (giữ đúng từ MISA, không đổi thành "Lưu"): [Hủy] [Cất▾] với dropdown
  "Cất và Thêm / Cất và In / Cất và Đóng".

## KHUNG APP
- Sidebar trái icon+label (thu gọn được), đúng thứ tự 18 mục: Tổng quan, Tiền mặt,
  Tiền gửi, Mua hàng, Bán hàng, Quản lý hóa đơn, Kho, Công cụ dụng cụ, Tài sản cố định,
  Tiền lương, Thuế, Giá thành, Tổng hợp, Ngân sách, Báo cáo, Phân tích tài chính,
  Danh mục, Số dư ban đầu.
- Topbar: dropdown chọn Công ty, dropdown Dữ liệu năm 2026, ô tìm kiếm Ctrl+K (command
  palette mở mọi màn hình/tạo chứng từ/tìm báo cáo theo mã như "S03b"), chuông thông báo,
  avatar. KHÔNG có popup chặn khi vào app.
- Trong module: tối đa 6 tab ngang, tab đầu luôn là "Quy trình", tab cuối "Báo cáo",
  mục phụ gom vào dropdown "Khác".

## QUY TẮC UX BẤT DI BẤT DỊCH
1. Keyboard-first: F3 tìm nhanh trong ô lookup, F9 thêm nhanh danh mục, Ctrl+V dán nhiều
   dòng từ Excel vào lưới, Ctrl+S = Cất, Enter xuống dòng lưới.
2. Grid không bao giờ tràn mất cột: sticky header, ghim cột trái (số CT + ngày) và phải
   (trạng thái + actions), ẩn/hiện cột, footer tổng ghim đáy, virtual scroll.
3. Không popup chặn. Form chứng từ mở thành TRANG có URL riêng; xem nhanh bằng side-panel.
   Modal chỉ dành cho hành động phá hủy. Onboarding = checklist thu nhỏ ở góc, nhớ trạng thái.
4. Lưới định khoản hiện TK Nợ/TK Có ngay trên từng dòng + toggle "Hiển thị tài khoản"
   để ẩn với người không rành kế toán.
5. Empty state luôn có minh họa + CTA hành động, không bao giờ chỉ chữ "Không có dữ liệu".
6. AI ("Trợ lý AI") chỉ xuất hiện ở: nút "Thêm bằng AI" trên toolbar, gợi ý inline dạng
   ghost-text, panel nhận định trên dashboard. AI không bao giờ tự bật popup, mọi thứ AI
   tạo đều là bản nháp chờ người dùng duyệt.

## THIẾT KẾ 6 MÀN HÌNH SAU (mỗi màn 1 frame desktop 1440px)

1) DASHBOARD TỔNG QUAN: bộ chọn kỳ toàn cục; 4 KPI card (Tổng tiền, Phải thu, Phải trả,
   Tồn kho) kèm sparkline; biểu đồ cột+đường 12 tháng Doanh thu-Chi phí-Lợi nhuận; 2 donut
   theo khoản mục; 2 widget aging nợ (progress bar Quá hạn đỏ/Trong hạn xanh); panel
   "Trợ lý AI" 3 cột nhận định Doanh thu/Chi phí/Lợi nhuận bằng tiếng Việt tự nhiên;
   mỗi widget có "Số liệu tính đến 14:32 ↻".

2) DANH SÁCH THU CHI TIỀN MẶT: 3 thẻ chỉ số (Tổng thu kỳ này, Tổng chi kỳ này, Tồn quỹ);
   toolbar: split-button [Thu tiền▾] [Chi tiền▾] (dropdown có loại chứng từ + "Nhập từ
   Excel"), nút [Thêm bằng AI] viền gradient, filter kỳ/trạng thái/đối tượng, tìm kiếm,
   xuất Excel; grid: Số CT (PT00005, PC00012), Ngày, Đối tượng, Diễn giải, Loại lý do,
   Thu, Chi, badge Trạng thái; vài dòng có icon khóa tím (kỳ đã khóa sổ); tick 3 dòng →
   bulk action bar nổi đáy [Ghi sổ][Bỏ ghi][In theo lô][Xóa]; dòng tổng ghim đáy.

3) FORM PHIẾU CHI (trang riêng): breadcrumb; header: Mã NCC (gõ mã → tên+địa chỉ tự
   điền, nút + thêm nhanh), dropdown "Loại phiếu chi" đánh số 1-10 (1. Trả tiền NCC,
   2. Tạm ứng nhân viên, 3. Chi mua ngoài có hóa đơn... 10. Nộp thuế TNDN tạm tính),
   Lý do chi, Kèm theo [2] chứng từ gốc, Ngày hạch toán, Số phiếu PC00013 (auto, sửa
   được); lưới hạch toán: Diễn giải | TK Nợ | TK Có (mặc định 111) | Số tiền | Đối tượng
   | Khoản mục CP, nút Thêm dòng/Thêm ghi chú/Xóa hết dòng, toggle "Hiển thị tài khoản";
   footer sticky: Tổng tiền 15.500.000 + "Bằng chữ: Mười lăm triệu năm trăm nghìn đồng
   chẵn" + khu đính kèm kéo-thả + [Hủy][Cất▾]; icon lịch sử sửa đổi trên header.

4) FORM CHỨNG TỪ BÁN HÀNG GỘP: 2 checkbox tích sẵn "Kiêm phiếu xuất" + "Lập kèm hóa đơn"
   sinh 3 tab [Chứng từ ghi nợ][Phiếu xuất][Hóa đơn]; dropdown loại "1. Bán hàng hóa
   trong nước..."; radio Chưa thu tiền/Thu tiền ngay; lưới hàng hóa: Mã hàng, Tên, Kho,
   TK Nợ 131, TK Có 5111, SL, Đơn giá, Thành tiền, %VAT, Tiền thuế; tab Hóa đơn có khối
   HĐĐT (Mẫu số/Ký hiệu/Số — placeholder "tự sinh sau phát hành", badge CHƯA PHÁT HÀNH)
   + khối TMĐT (Sàn: Shopee, Tên shop, Số đơn hàng, Ngày giao thành công); footer tổng
   sticky: Tổng tiền hàng / Thuế GTGT / Tổng thanh toán.

5) MÀN KHÓA SỔ KỲ KẾ TOÁN (module Tổng hợp): timeline trực quan ngày khóa hiện tại
   31/03/2026 → ngày khóa mới 30/06/2026; preview "247 chứng từ sẽ bị khóa" phân theo
   loại; cảnh báo ngắn gọn về hậu quả; toggle "Khóa sổ tự động" (Hàng ngày, lúc 18:00);
   xác nhận 2 bước; bên dưới là bảng lịch sử Khóa/Bỏ khóa (người thực hiện, thời điểm,
   lý do, badge hành động).

6) TRUNG TÂM BÁO CÁO: 4 tab [Tất cả][Đã lưu][Lịch gửi định kỳ][Trợ lý AI]; khu Yêu thích
   ⭐; danh sách nhóm theo nghiệp vụ, mỗi báo cáo hiện tên + MÃ THÔNG TƯ (S03a1-DN Sổ
   nhật ký thu tiền, S03b-DN Sổ cái, B01-DN Bảng cân đối kế toán, 01-TT Phiếu thu...);
   panel phải preview report viewer: filter bar (Công ty, Kỳ, Tài khoản), bảng số liệu
   căn phải chấm nghìn, số âm trong ngoặc đỏ, nút Xuất Excel/PDF/In.

Phong cách tổng thể: chuyên nghiệp, tối giản có chủ đích, mật độ dữ liệu cao nhưng thở
được nhờ hierarchy rõ; cảm giác "phần mềm tài chính đắt tiền" — KHÔNG dùng ảnh stock,
không gradient lòe loẹt, không bo góc quá tay.
```

---

## PROMPT NỐI TIẾP (chạy sau prompt chính, mỗi lần 1 màn)

- "Thiết kế trang **Quy trình module Tiền mặt**: sơ đồ luồng Thu tiền → Kiểm kê quỹ ← Chi tiền bằng node bo tròn hiện đại, mỗi node hiện số đếm chứng từ chờ xử lý và click được; panel phải gồm shortcut danh mục + 3 báo cáo hay dùng; chân trang ghi căn cứ pháp lý."
- "Thiết kế **wizard Nhập từ Excel 4 bước** (Chọn tệp → Ghép cột có AI tự ghép → Kiểm tra dữ liệu với lỗi inline từng ô sửa ngay trong lưới → Kết quả có undo); stepper trên đầu; 2 nút tải file mẫu cơ bản/đầy đủ; radio Thêm mới/Cập nhật kèm mô tả hành vi."
- "Thiết kế màn **Kết chuyển lãi lỗ**: chọn kỳ → nút Lấy dữ liệu → bảng từng dòng kết chuyển (511→911, 632→911, 911→4212) với số tiền sửa được, tổng Doanh thu/Chi phí/Lãi lỗ, nút Cất sinh chứng từ."
- "Thiết kế **ma trận phân quyền**: 16 vai trò theo chức danh kế toán VN, bảng quyền 7 cột (Toàn quyền/Sử dụng/Thêm/Sửa/Xóa/Xuất Excel/Gộp) nhóm theo Danh mục/Nghiệp vụ/Báo cáo/Tiện ích, có search quyền, so sánh 2 role, nút 'Xem với tư cách user'."
- "Thiết kế màn **Số dư ban đầu**: 10 mục theo loại đối tượng với thanh tiến độ khai trình, mỗi mục 3 cách nhập (Thủ công/Excel/Lấy từ năm trước), chỉ báo cân đối Nợ=Có realtime."
- "Thiết kế **command palette Ctrl+K**: tìm màn hình, hành động nhanh ('Lập phiếu thu'), tìm báo cáo theo mã 'S03b', tìm chứng từ theo số 'PC00012', nhóm kết quả theo loại, hiện phím tắt bên phải."
- "Làm **dark mode** cho màn Danh sách thu chi tiền mặt, giữ nguyên layout, nền #0B0D10, card #111318."
- "Làm bản **mobile** (390px) cho Dashboard và Form phiếu chi: sidebar thành bottom bar 5 mục + menu; lưới hạch toán thành card từng dòng."

---

## Gợi ý quy trình

1. Chạy PROMPT CHÍNH trong v0/Lovable (ra code React/Tailwind) hoặc Claude (ra mockup HTML) — được 6 màn lõi.
2. Chạy dần các prompt nối tiếp cho đủ hệ màn hình.
3. Đối chiếu ngược với `00_UI_Design_Spec.md` mục 4 (bảng Giữ/Nâng cấp) như checklist review design.
4. Khi code thật: map component sang frappe-ui (Vue) hoặc shadcn/ui (React), data từ REST API của ERPNext + app `vn_accounting`.
