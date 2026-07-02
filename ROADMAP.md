# ROADMAP — Mục tiêu: 100% nghiệp vụ MISA + hơn MISA, product-grade

> Lập 02/07/2026 từ gap-analysis toàn diện: code hiện tại vs bộ BA `C:\Toka\misa-amis-ba\` (12 tài liệu).
> Mức parity tổng thể hiện tại ước lượng **~40–45%**. Hố lớn nhất: sổ sách/báo cáo (6 report vs ~135 của MISA) và HĐĐT pháp lý.

## 1. Bảng parity theo phân hệ

| Phân hệ MISA | % hiện tại | Thiếu chính |
|---|---|---|
| Tổng quan (Dashboard) | 60% | Fix bug v16 aggregate (KPI hiện 0), đủ widget MISA (nợ theo hạn, DT-CP-LN 12 tháng) |
| Tiền mặt | 70% | Kiểm kê quỹ, S03a1/a2-DN, bảng kê số dư tiền theo ngày, dự báo dòng tiền |
| Tiền gửi (NH) | 40% | Đối chiếu NH offline mẫu I–VI, sổ tiền gửi (S08), chuyển tiền nội bộ, khế ước vay |
| Mua hàng | 50% | Sổ chi tiết mua hàng, màn gộp phiếu nhập+hóa đơn, trả lại/giảm giá, đối chiếu công nợ NCC |
| Bán hàng | 50% | Sổ chi tiết bán hàng, hóa đơn điều chỉnh/thay thế, lãi lỗ theo đơn hàng |
| Quản lý HĐĐT | 10% | Toàn bộ pháp lý: ký số, gửi CQT, xử lý HĐ sai/hủy — cần chọn đối tác HĐĐT (blocking) |
| Kho | 35% | Giá BQ cuối kỳ/đích danh, sổ chi tiết VTHH, S12 thẻ kho, kiểm kê VN, báo cáo đối chiếu |
| Công nợ thu/trả | 30% | S31/S32 theo đối tượng/tuổi nợ, biên bản đối chiếu & xác nhận công nợ |
| Thuế | 45% | 03/TNDN, 05/QTT-TNCN, xuất XML iHTKK, nộp thuế điện tử (đã có: 01/GTGT + 2 bảng kê) |
| TSCĐ | 25% | Khấu hao 2 sổ (kế toán vs thuế), S21-DN, Thẻ TSCĐ, kiểm kê; chốt spec DRAFT khấu hao thuế |
| CCDC & CP trả trước | 60% | Điều chỉnh/điều chuyển/ghi giảm/kiểm kê CCDC, báo cáo phân bổ theo năm |
| Giá thành | 10% | Toàn bộ engine (P2 — chỉ làm khi xác nhận nhu cầu SX); đã có móng Cost Object dimension |
| Tổng hợp | 75% | Quyết toán tạm ứng, bảng tổng hợp chứng từ cùng loại (đã có: khóa sổ + kết chuyển + NKC/Sổ cái/CĐTK) |
| Báo cáo tài chính | 65% | B03-DN report page (template đã có), B09 thuyết minh; gỡ nhãn DRAFT sau khi KTT xác nhận |
| Phân tích tài chính | 15% | Bảng chỉ số tài chính + ngưỡng chuẩn (CSTC) |
| Thiết lập | 55% | UI quy tắc đánh số dạng bảng, đủ 16 role (hiện 9) |
| Danh mục + Số dư đầu | 65% | Số dư đầu mới 1/10 màn (thiếu công nợ/tồn kho/CCDC/TSCĐ đầu kỳ + carry-forward năm trước) |
| Tiền lương / Ngân sách | 0% | P2 — lương nên tích hợp HRMS sẵn có thay vì tự viết |

## 2. Lộ trình theo đợt

### Đợt 0 — Product-grade khẩn cấp (làm TRƯỚC mọi feature)
- [ ] **Git**: commit đầu tiên + remote + CI (repo hiện 0 commit — mất máy là mất trắng).
- [ ] **Vá quyền API**: 15 endpoint `api/dashboard.py` + `api/utils.py` raw SQL bỏ qua user permission (chỉ cần login là xem số liệu mọi company) — thêm check role, viết test 403.
- [ ] **Fix bug Frappe v16 aggregate** (KPI hiện 0): `frontend/src/pages/cash/cashStore.js:306`, `frontend/src/pages/module/gmLoaders.js:31,104-107,184-186` — pluck + sum phía client/whitelist method.
- [ ] **Sửa docs drift**: README dòng 41 ghi "mặc định TT200" (code là TT99); ARCHITECTURE mục mặc định #1; PACKAGING.md nói provision "chưa có" (đã có), SPA "giai đoạn 2" (đã xong); 8 vs 9 role; B03-DN hứa nhưng chưa có report page.
- [ ] **Khung integration test** qua bench site (site sạch → provision → chứng từ từng loại → 6 report → khóa sổ → kết chuyển); mở đầu bằng nhóm NVK (dễ nhất) rồi KS/KC/GTGT — 0/67 test case BA hiện được tự động hóa.
- [ ] Hợp nhất `voucher-api.js` trùng lặp với `api.js` (updateDoc/uploadFile đã có).

### Đợt 1 — Tiền & sổ sách lõi
S03a1/S03a2-DN, S08 sổ tiền gửi, bảng kê số dư tiền theo ngày, Kiểm kê quỹ (DocType + JE chênh lệch), đối chiếu NH offline mẫu I–VI, chuyển tiền nội bộ. Song song: **khởi động chọn đối tác HĐĐT** (blocking Đợt 5).

### Đợt 2 — Công nợ & mua/bán
S38 sổ chi tiết TK, sổ chi tiết mua/bán hàng, S31/S32 công nợ theo đối tượng/tuổi nợ, biên bản đối chiếu công nợ (print), trả lại/giảm giá mua-bán, hóa đơn điều chỉnh/thay thế (khóa HĐ gốc + liên kết ngược), BKHD bảng kê hóa đơn.

### Đợt 3 — Kho hoàn chỉnh
Giá BQ cuối kỳ + đích danh (nếu KTT không chấp nhận Moving Average — hỏi trước, quyết định rẻ nhất), sổ chi tiết VTHH + S12 thẻ kho, kiểm kê VN (phẩm chất/chênh lệch), báo cáo đối chiếu kho–sổ cái, lắp ráp/tháo dỡ UI.

### Đợt 4 — TSCĐ VN + đóng CCDC
Chốt DRAFT khấu hao thuế TNDN với KTT → khấu hao 2 sổ, phân bổ KH đa đối tượng, S21-DN + Thẻ TSCĐ, kiểm kê TS; CCDC điều chỉnh/điều chuyển/ghi giảm + sổ theo dõi.

### Đợt 5 — HĐĐT pháp lý (workstream riêng)
Tích hợp nhà cung cấp được TCT cấp phép (meInvoice/VNPT/Viettel): ký số, XML, gửi CQT, mẫu số/ký hiệu, HĐ thay thế/điều chỉnh theo NĐ123+NĐ70/2025. XL, 4–6 tuần sau khi chọn đối tác.

### Đợt 6 — Thuế mở rộng + đóng bộ BCTC
03/TNDN, 05/QTT-TNCN, xuất XML iHTKK, B03-DN report page, B09 thuyết minh, nghĩa vụ nhà nước; **KTT ký xác nhận toàn bộ 70 điểm DRAFT** (đối chiếu Phụ lục gốc TT99 — congbao.chinhphu.vn).

### Đợt 7 — Phân tích & vượt trội
CSTC chỉ số tài chính + ngưỡng, hợp nhất đa công ty + loại trừ nội bộ, đủ 16 role, quyết toán tạm ứng, giá thành/ngân sách (nếu có nhu cầu), số dư ban đầu đủ 10 màn + carry-forward.

## 3. "Hơn MISA" — khác biệt hóa

Đã có sẵn:
- ✅ Provision 1 lệnh (công ty + COA TT99 + role + naming) — MISA setup tay nhiều bước.
- ✅ BCTC data-driven: đổi Thông tư trên UI không sửa code — MISA phải phát hành bản riêng.
- ✅ Tool chuyển đổi TT200→TT99 tự quét + sinh JE — đi trước cả kết luận của BA (file 11).
- ✅ Kết chuyển lãi lỗ minh bạch từng dòng; khóa sổ có log + auto-close.
- ✅ Import Excel 4 bước CÓ UNDO; ma trận phân quyền ghi quyền thật Frappe.
- ✅ AI parse lệnh tiếng Việt ra nháp phiếu (local, chi phí 0) — AVA của MISA là cloud.
- ✅ Multi-company real-time 1 database — MISA hợp nhất bán thủ công 9 bước.
- ✅ 180 test tự động; self-host không phí thuê bao/user; first-mover "erpnext-vietnam" trên GitHub.

Khả thi (chưa có): hợp nhất BCTC + loại trừ nội bộ (điểm mù của MISA thường), API mở + webhook, đối chiếu NH thông minh (import sao kê + rule + AI match), cảnh báo proactive (nợ quá hạn/chi vượt quỹ/HĐ trùng/NCC rủi ro), tra MST tự động trên form, báo cáo real-time không cần "Lấy lại dữ liệu", mẫu in Jinja không giới hạn + song ngữ.

## 4. Định nghĩa DONE product-grade (đo được)

1. Git có lịch sử + CI xanh (job 1: 180 unit test mọi PR; job 2: integration docker+bench trước release).
2. `bench install-app` site sạch v15 VÀ v16 pass; provision 1 lệnh pass; migrate sạch.
3. 100% endpoint whitelist có check quyền — test user không role trả 403.
4. `grep -rE '(sum|count|avg)\(.*\) as '` trên frontend = 0; KPI hiện số thật trên v16.
5. Integration test chuỗi mua→nhập kho→bán→thu→phân bổ→kết chuyển→khóa sổ→B01/B02/CĐTK khớp số tính tay.
6. 67 test case BA (07_Test_Cases) pass, có ma trận traceability mã case → test function.
7. Hết nhãn DRAFT: KTT đối chiếu Phụ lục gốc TT99 và ký xác nhận từng mapping/mẫu in.
8. Từng report chỉ tính "parity" khi đối chiếu số với báo cáo MISA thật cùng bộ dữ liệu.
9. Docs khớp code; không demo/hardcode trong SPA; format số/ngày VN.
10. Hiệu năng: Sổ cái/NKC 100k GL Entry < 5s; import 10k dòng không timeout.
11. Backup/restore kiểm chứng; HĐĐT phát hành thật trên môi trường đối tác.

## 5. Quyết định treo cần chốt với kế toán trưởng (workshop 1–2 ngày — mở khóa nhiều nhất, rẻ nhất)

1. Phương pháp giá xuất kho: Moving Average có được chấp nhận không? (tiết kiệm cả Đợt 3 phần giá BQ cuối kỳ)
2. Workflow phê duyệt nhiều cấp trước chi tiền — có bắt buộc không? (MISA lõi không có)
3. Hợp nhất 3 công ty: nghĩa vụ BCTC hợp nhất thật hay chỉ nội bộ? (điểm mù của cả bộ BA — quyết định kiến trúc Internal Customer/Supplier từ đầu)
4. Chọn nhà cung cấp HĐĐT + T-VAN (blocking Đợt 5).
5. Phê chuẩn hồi tố các quyết định đã "chốt bằng code": khóa sổ rolling 1 ngày/công ty, phiếu thu/chi = JE + custom field, kết chuyển qua DocType riêng.
6. Đối chiếu 70 điểm DRAFT với Phụ lục gốc TT99.
