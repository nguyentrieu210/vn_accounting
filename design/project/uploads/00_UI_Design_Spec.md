# UI Design Spec — "MISA-class, nâng đẳng cấp"

> Đặc tả thiết kế giao diện cho bản nhân bản MISA AMIS Kế Toán trên nền ERPNext (backend: app `vn_accounting`).
> Nguồn: khảo sát UI thực tế MISA AMIS trong `C:\Toka\misa-amis-ba\_raw\` + menu map `00_MISA_AMIS_Observed_Menu_Map.md`.
> Triết lý: **giữ nguyên trí nhớ cơ bắp của kế toán VN đã quen MISA, nâng cấp mọi thứ họ đang phải chịu đựng.**

---

## 1. Định vị & nguyên tắc

**Một câu:** Giao diện kế toán Việt Nam chuẩn Thông tư, nhập liệu nhanh bằng bàn phím như MISA, nhưng sạch — hiện đại — không popup rác, chuẩn SaaS quốc tế (đẳng cấp Linear/Stripe).

5 nguyên tắc bất di bất dịch:

1. **Keyboard-first.** Kế toán nhập chứng từ không rời bàn phím: F3 tìm nhanh, F9 thêm nhanh danh mục, Ctrl+V dán nhiều dòng từ Excel vào lưới, Ctrl+K command palette, Enter xuống dòng lưới. Mọi thao tác chuột đều phải có đường bàn phím.
2. **Định khoản luôn nhìn thấy.** TK Nợ/TK Có hiện ngay trên từng dòng chứng từ (có toggle "Hiển thị tài khoản" để ẩn với người nhập liệu không rành kế toán). Không giấu GL như ERP quốc tế.
3. **Không popup chặn.** MISA chặn người dùng bằng modal onboarding lặp lại, popup upsell "Kết nối ngay", popup chặn tính năng. Bản mới: side-panel + trang có URL riêng + empty state có hướng dẫn; modal chỉ dành cho hành động phá hủy (xóa, khóa sổ).
4. **Từ vựng MISA giữ nguyên.** "Cất / Cất và In / Cất và Thêm", "Ghi sổ / Bỏ ghi", "Lập tờ khai", "Lấy lại dữ liệu", tên sổ đúng mã Thông tư (S03a1-DN, 01-TT, B01-DN). Đổi các từ này là mất người dùng.
5. **Số liệu kiểu kế toán VN.** Dấu chấm ngăn nghìn (5.500.000), số âm trong ngoặc đơn `(25.000.000)`, tabular figures căn phải, timestamp "Số liệu tính đến hh:mm" + nút refresh trên mọi widget số.

---

## 2. Design system

### 2.1 Màu (light mode mặc định, dark mode là first-class)

| Token | Giá trị | Dùng cho |
|---|---|---|
| `--primary` | `#1B4DFF` (xanh lam đậm hiện đại) | CTA chính, link, tab active, focus ring |
| `--primary-hover` | `#1440D6` | hover |
| `--surface` | `#FFFFFF` / dark `#111318` | nền card/form |
| `--background` | `#F6F7F9` / dark `#0B0D10` | nền app |
| `--border` | `#E4E7EC` | viền bảng, chia vùng — mảnh 1px, không đổ bóng nặng |
| `--text` | `#101828` | chữ chính |
| `--text-muted` | `#667085` | nhãn phụ, mô tả |
| `--success` | `#12B76A` | Đã ghi sổ, số dương, đã phát hành |
| `--warning` | `#F79009` | Nháp, chờ duyệt, cảnh báo mềm |
| `--danger` | `#F04438` | Đã hủy, quá hạn, chặn cứng, số âm |
| `--locked` | `#7A5AF8` (tím) | chứng từ trong kỳ đã khóa sổ |
| `--ai` | gradient `#7A5AF8 → #1B4DFF` | riêng cho tính năng Trợ lý AI, dùng tiết chế |

### 2.2 Typography

- **Inter** (hỗ trợ tiếng Việt đầy đủ) cho toàn bộ UI; **font-variant-numeric: tabular-nums** cho MỌI cột số.
- Cỡ: 13px body trong bảng (mật độ cao cho kế toán), 14px form, 16/20/24px heading. Tổng tiền trên form: 24px semibold, góc phải header — giữ đúng vị trí MISA.
- Số tiền âm: `(1.234.567)` màu `--danger`.

### 2.3 Component chuẩn

- **Badge trạng thái** (nâng cấp lớn nhất so với MISA — MISA gần như không có badge trên danh sách): pill nhỏ có chấm màu. Bộ trạng thái thống nhất toàn hệ thống: `Nháp` (xám), `Chờ duyệt` (vàng), `Đã ghi sổ` (xanh lá), `Đã hủy` (đỏ, gạch), `Đã khóa sổ` (tím, kèm icon khóa 🔒 trên dòng). Hóa đơn thêm: `Chưa phát hành` (xám), `Đã phát hành` (xanh), `Đã điều chỉnh/thay thế` (cam), `Đã hủy` (đỏ).
- **Data grid** (linh hồn của app): sticky header, cột trái ghim (số chứng từ + ngày), cột phải ghim (badge trạng thái + row actions hiện khi hover), ẩn/hiện cột theo người dùng, resize + lưu layout, virtual scroll, footer tổng cố định. KHÔNG BAO GIỜ để bảng tràn mất cột như MISA.
- **Split-button "Thêm"**: giữ pattern MISA — nút chính + mũi tên dropdown (các loại chứng từ con, "Nhập từ Excel" luôn nằm trong dropdown này). Dùng `<button>` chuẩn + ARIA (MISA dùng Vue pointer-event tự chế, không click nổi bằng automation/screen reader — lỗi accessibility phải tránh).
- **Nút lưu form**: `Hủy` · `Cất` (primary) · dropdown cạnh Cất: `Cất và Thêm`, `Cất và In`, `Cất và Đóng`. Phím tắt Ctrl+S = Cất.
- **Dialog rời form có dữ liệu dở**: 3 nút rõ nghĩa `Cất` / `Bỏ thay đổi` / `Tiếp tục sửa` (thay Có/Không mơ hồ của MISA).
- **Empty state**: illustration nhẹ + 1 câu mô tả + CTA ("Tạo phiếu thu đầu tiên", "Khai báo kho") + link thiết lập còn thiếu. Riêng tab Khai thuế: empty state dạng **to-do pháp lý** — "Tờ khai cần lập tháng này: 01/GTGT [Lập tờ khai]" (giữ pattern tốt nhất của MISA).
- **Toast** góc phải dưới cho kết quả hành động; **inline validation** đỏ dưới field — không alert popup.

### 2.4 Layout khung app

```
┌──────────┬──────────────────────────────────────────────┐
│          │ Topbar: chọn Công ty ▾ · chọn Dữ liệu năm ▾  │
│ Sidebar  │ · Ctrl+K tìm mọi thứ · 🔔 · Avatar           │
│ (icon +  ├──────────────────────────────────────────────┤
│ label,   │ Tab ngang module (≤6 tab, phần thừa vào      │
│ thu gọn  │ "Khác" ▾) + breadcrumb                       │
│ được)    ├──────────────────────────────────────────────┤
│          │ Nội dung: list / form / dashboard            │
└──────────┴──────────────────────────────────────────────┘
```

- **Sidebar** giữ đúng 18 mục thứ tự MISA (Tổng quan → Tiền mặt → Tiền gửi → Mua hàng → Bán hàng → Quản lý hóa đơn → Kho → CCDC → TSCĐ → Tiền lương → Thuế → Giá thành → Tổng hợp → Ngân sách → Báo cáo → Phân tích tài chính → Danh mục → Số dư ban đầu) — người dùng MISA tìm thấy mọi thứ đúng chỗ cũ. Thu gọn về icon-only.
- **Chọn chi nhánh/công ty**: dropdown trên topbar, nhớ lựa chọn — KHÔNG dialog chặn khi vào app như MISA.
- **Command palette Ctrl+K**: nhảy tới màn hình, tạo chứng từ ("phiếu thu"), mở báo cáo theo mã ("S03b"), tìm chứng từ theo số — trả lời luôn cho vấn nạn "chức năng giấu trong dropdown Khác" của MISA.

---

## 3. Các màn hình then chốt

### 3.1 Dashboard Tổng quan
Giữ cấu trúc widget MISA, nâng trình bày:
- **Bộ chọn kỳ toàn cục** trên đầu trang (Tháng này/Quý/Năm/tùy chọn) — widget nào cần kỳ riêng thì override (MISA bắt chọn kỳ từng widget một).
- Hàng KPI: Tổng tiền (mặt + gửi) · Phải thu · Phải trả · Tồn kho — card số lớn kèm sparkline.
- Widget: Doanh thu–Chi phí–Lợi nhuận (combo cột+đường 12 tháng), 2 donut Doanh thu/Chi phí theo khoản mục, aging Nợ phải thu/trả (progress bar Quá hạn đỏ/Trong hạn xanh).
- **Panel Trợ lý AI** (kế thừa AVA): 3 cột nhận định Doanh thu/Chi phí/Lợi nhuận bằng ngôn ngữ tự nhiên + nút "Phân tích chuyên sâu" — nằm im trong dashboard, không bao giờ tự bật popup.
- Onboarding: checklist 6 bước thu gọn ở góc (Thiết lập → Danh mục → Số dư → Chứng từ → Báo cáo → Mobile), đóng là nhớ vĩnh viễn.

### 3.2 Trang "Quy trình" của module (trang chủ module — đặc sản MISA, giữ và làm đẹp)
- Sơ đồ luồng nghiệp vụ vẽ lại bằng node bo tròn hiện đại, **mỗi node sống**: hiện số đếm (VD "Chi tiền — 3 chờ ghi sổ"), click đi thẳng nghiệp vụ.
- Panel phải: shortcut danh mục liên quan + 3 báo cáo hay dùng + link "Tất cả báo cáo".
- Căn cứ pháp lý hiện chân trang ("Quản lý hóa đơn theo NĐ 70/2025/NĐ-CP, 123/2020/NĐ-CP") — chi tiết tạo niềm tin, giữ.
- KHÔNG banner upsell chen giữa luồng làm việc.

### 3.3 Danh sách chứng từ
- Toolbar: split-button `Thu tiền ▾` / `Chi tiền ▾` (dropdown: loại chứng từ + Nhập từ Excel) · nút `Thêm bằng AI` (viền gradient `--ai`) · filter bar (kỳ, trạng thái, đối tượng, loại) · tìm kiếm · xuất Excel · cấu hình cột.
- 3 thẻ chỉ số trên đầu (VD danh sách KH: Tổng phải thu · Quá hạn · Đã thu trong kỳ) kèm "Số liệu tính đến hh:mm ↻".
- Grid theo chuẩn 2.3: badge trạng thái luôn nhìn thấy, icon 🔒 trên dòng thuộc kỳ đã khóa, row action khi hover (Xem/Sửa/Ghi sổ/In/Nhân bản), tick nhiều dòng → **bulk action bar** nổi lên dưới đáy: `Ghi sổ` `Bỏ ghi` `In theo lô` `Xóa`.
- Dòng tổng ghim đáy: tổng thu/chi/số dư.

### 3.4 Form chứng từ (Phiếu thu/chi, UNC, NVK...)
- Mở dạng **trang có URL riêng** (share link được, mở nhiều tab so sánh); từ danh sách có thể peek nhanh bằng side-panel. Không modal đè như MISA.
- Cấu trúc 3 tầng giữ nguyên MISA:
  1. **Header**: Đối tượng (gõ mã → tên/địa chỉ tự điền, nút `+` thêm nhanh inline không rời form), Loại phiếu thu (5)/chi (10) đánh số như MISA — chọn loại tự sinh định khoản mặc định (Thu: Nợ 111; Chi: Có 111; UNC: Có 112), Lý do, Kèm theo … chứng từ gốc, Ngày hạch toán + Ngày chứng từ, Số chứng từ tự sinh (PT00001…) sửa tay được kèm preview.
  2. **Lưới hạch toán**: Diễn giải · TK Nợ · TK Có · Số tiền · Đối tượng · Khoản mục CP…; `Thêm dòng` `Thêm ghi chú` `Xóa hết dòng`; toggle "Hiển thị tài khoản"; dán thẳng nhiều dòng từ Excel; sub-tab khi cần (Hàng tiền/Chi phí/Giá vốn).
  3. **Footer sticky**: Tổng tiền lớn + "Bằng chữ: …" (tự đọc số) + khu đính kèm kéo-thả (nâng giới hạn ≥25MB, chụp từ mobile) + nút lưu.
- Icon lịch sử sửa đổi (audit trail) trên header; badge trạng thái in hoa góc phải trên (`CHƯA PHÁT HÀNH`…).
- Nếu chứng từ thuộc kỳ đã khóa: banner tím khóa sổ trên đầu form, mọi field disable, nút dẫn tới "Bỏ khóa sổ" (đúng quyền mới thấy).

### 3.5 Chứng từ gộp Mua hàng / Bán hàng (điểm khác biệt lớn nhất với ERPNext gốc)
- 1 form với **2 checkbox điều khiển tab**: "Kiêm phiếu xuất" + "Lập kèm hóa đơn" (tích sẵn) → tab `Chứng từ ghi nợ` / `Phiếu xuất` / `Hóa đơn` — nhập 1 lần sinh đủ kho + công nợ + hóa đơn (backend map sang Sales/Purchase Invoice `update_stock`).
- Dropdown loại nghiệp vụ đánh số ngay đầu form (4 loại mua, 4 loại bán như MISA).
- Radio `Chưa thanh toán / Thanh toán ngay` (+ hình thức TM/CK) ngay trên form.
- Tab Hóa đơn: Mẫu số/Ký hiệu/Số HĐ (đầu ra: chỉ sinh sau phát hành; đầu vào: nhập tay + Mã tra cứu HĐĐT + link tra cứu), khối TMĐT (Sàn, Tên shop, Số đơn hàng, Ngày giao thành công).
- Footer tổng **sticky** — không bao giờ bị cắt khỏi viewport như MISA.

### 3.6 Khóa sổ & Kết chuyển (module Tổng hợp)
- **Khóa sổ**: thay dialog chữ dày đặc bằng panel trực quan — timeline ngày khóa hiện tại → ngày khóa mới, preview "N chứng từ sẽ bị khóa", confirm 2 bước, toggle "Khóa tự động" (kỳ + giờ chạy, VD hàng ngày 18:00). Lịch sử Khóa/Bỏ khóa (ai, lúc nào, lý do) ngay bên dưới.
- **Kết chuyển lãi lỗ**: chọn kỳ → `Lấy dữ liệu` → grid minh bạch từng dòng (511→911, 632→911, 911→4212…) cho sửa trước khi Cất — giữ nguyên concept MISA, thêm cột đối chiếu số dư trước/sau.

### 3.7 Trung tâm Báo cáo & Report viewer
- Hub 4 tab: `Tất cả` (nhóm theo ~15 nhóm nghiệp vụ, tên + **mã hiệu Thông tư** S03a1-DN/B01-DN…) / `Đã lưu` / `Lịch gửi định kỳ` / `Trợ lý AI`; khu Yêu thích ⭐; tìm theo tên hoặc mã.
- Viewer: filter bar trên đầu (Công ty, kỳ, TK, đối tượng…), bảng sticky/virtual scroll, drill-down click số → chứng từ gốc, nút Xuất Excel/PDF + In, lưu bộ lọc thành "báo cáo đã lưu".
- Bảng chỉ số tài chính giữ cột **"Tiêu chuẩn"** (khoảng tham chiếu 20≤H≤60…) — công cụ chẩn đoán, kèm chấm màu đạt/lệch chuẩn.

### 3.8 Danh mục, Số dư ban đầu, Import, Phân quyền, Settings
- **Danh mục**: hub 29 danh mục nhóm theo 10 chủ đề như MISA, mỗi danh mục là list + form side-panel; quy tắc đánh số chứng từ quản lý 1 bảng tập trung (Tiền tố/Số/Hậu tố + preview `KH00001`).
- **Số dư ban đầu**: giữ 10 màn theo loại đối tượng + thanh tiến độ khai trình; mỗi màn 3 cách nhập: tay / Excel / lấy từ năm trước; chỉ báo cân Nợ=Có realtime.
- **Import Excel**: wizard 4 bước (Chọn tệp → Ghép cột [AI tự ghép, sửa được] → Kiểm tra [lỗi hiện inline từng ô, sửa ngay trong lưới] → Kết quả [tải file lỗi, undo được]); 2 file mẫu cơ bản/đầy đủ; radio Thêm mới/Cập nhật ghi rõ hành vi.
- **Phân quyền**: 16 vai trò đặt theo chức danh VN (Kế toán trưởng, Thủ quỹ, Thủ kho…); ma trận 7 cột (Toàn quyền/Sử dụng/Thêm/Sửa/Xóa/Xuất Excel/Gộp) nâng cấp thêm: tìm quyền, so sánh 2 role, "Xem với tư cách user X", log thay đổi quyền.
- **Settings**: 1 trang trục dọc + search (gom hết Tùy chọn 7 nhóm, Ngày hạch toán, ký số, email, màu sắc… đang phân mảnh nhiều tầng popup của MISA); cảnh báo nghiệp vụ cấu hình 2 cấp: `Cảnh báo vẫn cho ghi sổ` / `Cảnh báo và không cho Cất`.

### 3.9 Trợ lý AI (kế thừa AVA — làm sang, không làm phiền)
- 1 điểm vào duy nhất: nút gradient trên topbar + trong toolbar danh sách (`Thêm bằng AI`).
- Khả năng: tạo chứng từ từ câu lệnh tự nhiên (hiện bản nháp cho duyệt — không tự Cất), gợi ý định khoản/thuế suất inline dạng ghost-text chấp nhận bằng Tab, chatbot hỏi số liệu ("phải thu quá hạn của KH A?"), nhận định dashboard.
- Nguyên tắc: AI **không bao giờ tự bật popup**, mọi output đều phải người dùng xác nhận trước khi ghi sổ.

---

## 4. Bảng Giữ / Nâng cấp (tóm tắt điều hành)

| # | GIỮ từ MISA (trí nhớ cơ bắp) | NÂNG CẤP (nỗi đau hiện tại) |
|---|---|---|
| 1 | Từ vựng: Cất/Cất và In/Ghi sổ/Bỏ ghi/Lập tờ khai | Bảng tràn mất cột → grid ghim cột, sticky, responsive |
| 2 | Lưới định khoản nhiều dòng + TK hiện trên dòng + toggle Hiển thị TK | Không badge trạng thái → hệ badge màu thống nhất + chỉ báo khóa sổ |
| 3 | Loại phiếu thu 5/chi 10 đánh số → tự định khoản; TK mặc định 111/112/131/331/5111 | Popup onboarding/upsell chặn lặp lại → không popup, checklist góc |
| 4 | Số chứng từ prefix VN (PT/PC/UNC/NK/BH/NVK) tự sinh + sửa tay | Form modal đè danh sách → trang có URL + side-panel peek |
| 5 | Form gộp: Kiêm phiếu xuất + Lập kèm hóa đơn, Thanh toán ngay | Điều hướng 3 tầng + dropdown "Khác" giấu chức năng → IA phẳng + Ctrl+K |
| 6 | Phím tắt F3/F9/Ctrl+V Excel; Cất và Thêm nhập hàng loạt | Thiết lập phân mảnh nhiều tầng popup → 1 trang Settings có search |
| 7 | Trang Quy trình sơ đồ luồng làm trang chủ module | Sơ đồ tĩnh → node sống có số đếm chứng từ chờ xử lý |
| 8 | Mẫu in đa biến thể (01-TT, 2 liên, A5, in cuộn) + in theo lô | Semantic HTML + ARIA đầy đủ (MISA fail click chuẩn/screen reader) |
| 9 | Số âm trong ngoặc, chấm nghìn, "Số liệu tính đến hh:mm" | Empty state "Không có dữ liệu" trơ → empty state có CTA/to-do pháp lý |
| 10 | 16 role chức danh VN + ma trận 7 cột; wizard import 4 bước + AI ghép cột | Phê duyệt phải mua add-on → workflow duyệt tích hợp sẵn (tùy chọn) |
| 11 | Khóa sổ rolling-date + khóa tự động; kết chuyển minh bạch từng dòng | Dialog chữ dày → visual timeline + preview + confirm 2 bước |
| 12 | Empty state Thuế dạng to-do "tờ khai cần lập tháng này"; cột Tiêu chuẩn chỉ số | Đính kèm 5MB → ≥25MB, kéo-thả, chụp mobile |
| 13 | Trợ lý AI tạo chứng từ/gợi ý hạch toán (AVA) | AI spam popup → AI trong dòng chảy, luôn chờ người dùng duyệt |

---

## 5. Ghi chú hiện thực hóa

- **Stack gợi ý**: SPA Vue 3 + frappe-ui (hoặc React + shadcn/ui) gọi REST/RPC của Frappe; backend là ERPNext + app `vn_accounting` đã build (DocType/Report/Print Format có sẵn). Desk mặc định của Frappe chỉ dùng cho admin.
- Print Format (01-TT, 01-VT, UNC…) đã có trong `vn_accounting` — viewer chỉ cần nút In gọi PDF của Frappe.
- Thứ tự làm màn hình theo roadmap MVP: Danh sách + Form tiền mặt → Danh mục → Mua/Bán gộp → Sổ sách/BCTC viewer → Khóa sổ/Kết chuyển → còn lại.
- File prompt sẵn dùng cho design tool: `01_Design_Prompt.md` cùng thư mục.
