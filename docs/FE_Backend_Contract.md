# Hợp đồng FE → Backend — SPA `vn_accounting`

> **Snapshot lúc trích, có thể lệch với thay đổi Round 1 đang chạy song song.** Tài liệu này chụp trạng thái **hiện tại** của `C:/Toka/vn_accounting/frontend/src` đối chiếu với backend `C:/Toka/vn_accounting/vn_accounting`. Một workflow khác (Round 1) đang sửa cùng các file — coi đây là ảnh chụp tại thời điểm trích, không phải hợp đồng cuối cùng.

Mục tiêu: dùng làm **bản driver** để xây backend đúng những gì frontend cần. Mỗi màn liệt kê **DATA-NEED** (dữ liệu hiển thị) và **ACTION** (nút/hành động), phân loại:

- ✅ **CÓ** — backend nội bộ đang phục vụ (nêu endpoint / report / DocType cụ thể).
- 🔶 **STUB** — FE hiện toast/placeholder/disabled/hardcode/localStorage; backend nội bộ **CHƯA** có.
- 🌐 **EXTERNAL** — cần đối tác ngoài (HĐĐT ký số, ngân hàng Open Banking, cổng CQT, email/SMTP server); **không** tính là thiếu backend nội bộ.

---

## Bản đồ tầng dữ liệu FE (api.js)

FE gọi Frappe qua `C:/Toka/vn_accounting/frontend/src/api.js`:

| Helper | Đích thật |
|---|---|
| `callMethod(dotted, args)` | `POST /api/method/<dotted>` |
| `getList(dt, filters, fields, limit, order_by)` | `GET /api/resource/<dt>` |
| `getDoc(dt, name)` | `GET /api/resource/<dt>/<name>` |
| `insertDoc(doc)` | `POST /api/resource/<dt>` |
| `updateDoc(dt, name, data)` | `PUT /api/resource/<dt>/<name>` |
| `deleteDoc(dt, name)` | `DELETE /api/resource/<dt>/<name>` |
| `getCount(dt, filters)` | `POST /api/method/frappe.client.get_count` |
| `submitDoc(doc)` | `POST /api/method/frappe.client.submit` |
| `uploadFile(file, dt, name)` | `POST /api/method/upload_file` |
| `runReport(name, filters)` | `POST /api/method/frappe.desk.query_report.run` |
| (in) `window.open('/printview?doctype=…&name=…&format=…')` | Print Format Jinja của Frappe |
| (doc method) `callMethod('run_doc_method', {dt, dn, method, args})` | chạy `@frappe.whitelist()` trên controller DocType |

## Kho backend nội bộ THẬT (đối chiếu)

**API method** (`vn_accounting/api/*.py`):
- `api.dashboard`: `get_kpis`, `get_revenue_expense_series`, `get_expense_revenue_breakdown`, `get_aging`, `get_setup_checklist`, `get_insights`, `get_bank_balances`
- `api.utils`: `money_in_words`, `get_series_preview`, `get_account_balance`, `get_closing_state`, `get_valuation_rate`, `get_party_balances`, `get_opening_status`
- `api.ai`: `parse_voucher_command`
- `api.import_excel`: `get_template`, `preview`, `validate_rows`, `do_import`, `undo_import`
- `api.permissions`: `get_matrix`, `set_perm`, `get_users_by_role`
- (guards.py = helper nội bộ, không phải endpoint)

**DocType controller có `@frappe.whitelist()` (gọi qua `run_doc_method`)**:
- `Vietnam Books Closing Setting` → `set_closing(closing_date, reason, action)`, `unlock(reason)`
- `Vietnam Profit Allocation Voucher` → `get_allocation_lines()`
- `Vietnam Tax Declaration` → `fetch_invoices()`

**Script Report ĐÃ ĐỦ FILE (json+py+js) — chạy được** (6): `B01 DN`, `B02 DN`, `Bang Can Doi Tai Khoan`, `So Cai Tai Khoan`, `So Nhat Ky Chung`, `So Quy Tien Mat`.

**Thư mục report còn RỖNG (chỉ `__init__.py`, do Round 1 đang xây)** — coi như STUB (11): `b03_dn`, `bang_ke_hoa_don_hang_hoa_ban_ra`, `bang_ke_hoa_don_hang_hoa_mua_vao`, `cac_chi_so_tai_chinh`, `so_chi_tiet_cong_no_phai_thu` (có 1 file .py trơ), `so_chi_tiet_cong_no_phai_tra`, `so_chi_tiet_vat_tu_hang_hoa`, `so_quy_tien_gui_ngan_hang`, `tong_hop_cong_no_phai_thu`, `tong_hop_cong_no_phai_tra`, `tong_hop_ton_kho`.

**Print Format Jinja THẬT** (8): `Phieu Thu 01 TT` (JE), `Phieu Chi 02 TT` (JE), `Uy Nhiem Chi` (Payment Entry), `Phieu Nhap Kho 01 VT` (Stock Entry), `Phieu Xuat Kho 02 VT` (Stock Entry), `Hoa Don Ban Hang Noi Bo` (Sales Invoice), `To Khai 01 GTGT` (Vietnam Tax Declaration), `Bien Ban Kiem Ke Quy`.

**Custom field nghiệp vụ đã có** (setup/*.py): `Sales/Purchase Invoice.vn_einvoice_*`, `vn_marketplace`; `Journal Entry.vn_voucher_kind/vn_voucher_purpose/vn_counterparty_name`; `Company.vn_signatory_*/vn_accounting_standard/vn_closing_date`.

---

# 1. Dashboard — Tổng quan
`pages/DashboardPage.vue` + `pages/dashboard/*` + `components/AiPanel.vue`

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Dashboard | 4 thẻ KPI (tiền/phải thu/phải trả/tồn kho) + spark + delta + meta | Data | ✅ | `callMethod api.dashboard.get_kpis(company, from, to)` |
| Dashboard | Chart 12 tháng doanh thu/chi phí/lợi nhuận | Data | ✅ | `api.dashboard.get_revenue_expense_series(company, months)` |
| Dashboard | 2 donut: doanh thu theo TK con, chi phí theo nhóm | Data | ✅ | `api.dashboard.get_expense_revenue_breakdown(company, from, to)` |
| Dashboard | Tuổi nợ phải thu (AR aging) | Data | ✅ | `api.dashboard.get_aging(company, 'Customer')` |
| Dashboard | Tuổi nợ phải trả (AP aging) | Data | ✅ | `api.dashboard.get_aging(company, 'Supplier')` |
| Dashboard | Checklist thiết lập x/6 | Data | ✅ | `api.dashboard.get_setup_checklist(company)` |
| Dashboard | 3 nhận định AI (rule-based) | Data | ✅ | `api.dashboard.get_insights(company, from, to)` |
| Dashboard | Tên/công ty làm việc | Data | ✅ | `getList('Company', …, [name, company_name])` |
| Dashboard | Làm mới / đổi kỳ / kỳ tùy chọn | Action | ✅ | gọi lại 7 endpoint trên (Promise.all) |
| AiPanel | Phân tích lệnh → nháp phiếu thu/chi | Action | ✅ | `api.ai.parse_voucher_command(text)` → mở form `/tien-mat/phieu?ai=1&…` |

---

# 2. Tiền mặt
`pages/CashPage.vue` + `pages/cash/*` (cashStore.js)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Tiền mặt | Danh sách Journal Entry (phiếu thu/chi) | Data | ✅ | `getList('Journal Entry', filters, [vn_voucher_kind, vn_counterparty_name, total_debit, docstatus, vn_voucher_purpose…])` |
| Tiền mặt | Tổng số dòng khớp filter (phân trang) | Data | ✅ | `getCount('Journal Entry', filters)` |
| Tiền mặt | Số dư quỹ TK 111 tính đến hôm nay | Data | ✅ | `api.utils.get_account_balance(account 111, company, date)` |
| Tiền mặt | Thẻ Tổng thu / Tổng chi / Tồn quỹ trong kỳ | Data | ✅ | `frappe.client.get_list` (fields nhẹ) + cộng client |
| Tiền mặt | Đếm chứng từ nháp chờ ghi sổ (thu/chi) | Data | ✅ | `getCount('Journal Entry', {docstatus:0, vn_voucher_kind})` |
| Tiền mặt | Badge "ĐÃ KHÓA SỔ" | Data | ✅ | `api.utils.get_closing_state(company)` |
| Tiền mặt | Chi tiết phiếu (side peek) | Data | ✅ | `getDoc('Journal Entry', name)` |
| Tiền mặt | Ghi sổ hàng loạt | Action | ✅ | `getDoc` + `submitDoc('Journal Entry')` |
| Tiền mặt | Hủy chứng từ | Action | ✅ | `callMethod('frappe.client.cancel', {doctype, name})` |
| Tiền mặt | Xóa chứng từ nháp | Action | ✅ | `deleteDoc('Journal Entry', name)` |
| Tiền mặt | Lập bản sửa (amend) | Action | ✅ | copy + `insertDoc('Journal Entry')` |
| Tiền mặt | **In lô 01-TT / 02-TT** | Action | ✅ | `/printview?doctype=Journal Entry&format=Phieu Thu/Chi …` (Print Format thật) |
| Tiền mặt | Xuất Excel danh sách | Action | ✅ | CSV client-side (không cần backend) |
| Tiền mặt | **Kiểm kê quỹ** | Action | 🔶 | toast "Chưa có phân hệ Kiểm kê quỹ" — *DocType `Vietnam Cash Count` + `…Denomination` đã tồn tại nhưng FE CHƯA nối* |

---

# 3. Form phiếu thu / chi
`pages/CashVoucherFormPage.vue` + `pages/cash-form/*` (voucherFormStore.js)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Form phiếu | Số phiếu kế tiếp (preview) | Data | ✅ | `api.utils.get_series_preview('Journal Entry', 'PC-.#####')` |
| Form phiếu | Doc đang sửa | Data | ✅ | `getDoc('Journal Entry', name)` |
| Form phiếu | Badge khóa sổ | Data | ✅ | `api.utils.get_closing_state(company)` |
| Form phiếu | Số tiền bằng chữ | Data | ✅ | `api.utils.money_in_words(amount)` (debounce; fallback client) |
| Form phiếu | Tra cứu KH/NCC (mã, tên, địa chỉ) | Data | ✅ | `getList/getDoc('Customer'/'Supplier')` |
| Form phiếu | Danh sách TK (picker Nợ/Có) | Data | ✅ | `getList('Account', {company, is_group:0})` |
| Form phiếu | Danh sách Khoản mục CP | Data | ✅ | `getList('Vietnam Expense Item')` |
| Form phiếu | Options loại phiếu thu/chi | Data | ✅ | `getList('Custom Field', {dt:'Journal Entry', fieldname:'vn_voucher_purpose'})` |
| Form phiếu | Cất (nháp) | Action | ✅ | `insertDoc`/`updateDoc('Journal Entry')` |
| Form phiếu | Cất và In | Action | ✅ | save + `/printview?…&format=…` |
| Form phiếu | Thêm nhanh KH/NCC (F9) | Action | ✅ | `insertDoc('Customer'/'Supplier')` |
| Form phiếu | Đính kèm tệp / xóa tệp | Action | ✅ | `uploadFile(file,'Journal Entry',name)` / `deleteDoc('File')` |
| Form phiếu | Gợi ý định khoản tự động | Data | 🔶 | comment "backend chưa có endpoint gợi ý định khoản nên KHÔNG render" |
| Form phiếu | Lịch sử sửa đổi (Version) | Data | ✅/🌐 | Frappe Version qua `/api/resource` (chuẩn Frappe, không phải backend app) |

---

# 4. Số dư ban đầu
`pages/OpeningBalancePage.vue` + `pages/opening/*`

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Số dư ban đầu | Tổng hợp số dư mở sổ theo nhóm (tiền/NH/phải thu/phải trả/kho/TSCĐ) | Data | ✅ | `api.utils.get_opening_status(company)` (GL is_opening='Yes') |
| Số dư ban đầu | Đếm bản ghi từng danh mục | Data | ✅ | `getCount('Customer'/'Supplier'/'Item'…)` |
| Số dư ban đầu | Trạng thái cân đối Nợ=Có | Data | ✅ | field `balanced` từ get_opening_status |
| Số dư ban đầu | Nhập tay | Action | ✅ | mở JE form `/app/journal-entry/new` (route_options is_opening) |
| Số dư ban đầu | Nhập từ Excel | Action | ✅ | điều hướng `/nhap-excel` |
| Số dư ban đầu | **Từ năm trước** (chuyển số dư) | Action | 🔶 | disabled + toast "chưa có hạ tầng chuyển số dư năm trước" |

---

# 5. Bán hàng (hóa đơn bán)
`pages/SalesInvoicePage.vue` + `pages/sales/*` (salesUtils.js)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Bán hàng | Danh sách Sales Invoice (+docstatus, vn_einvoice_status) | Data | ✅ | `getList('Sales Invoice', …)` |
| Bán hàng | Đếm hóa đơn theo kỳ | Data | ✅ | `getCount('Sales Invoice', filters)` |
| Bán hàng | Kho (leaf), template thuế, KH, Item | Data | ✅ | `getList('Warehouse'/'Sales Taxes and Charges Template'/'Customer')`, `getDoc('Item')` |
| Bán hàng | Đơn giá vốn (COGS) | Data | ✅ | `api.utils.get_valuation_rate(item_code, warehouse)` |
| Bán hàng | Options sàn TMĐT | Data | ✅ | `getList('Custom Field', {dt:'Sales Invoice', fieldname:'vn_marketplace'})` |
| Bán hàng | Cất hóa đơn | Action | ✅ | `insertDoc('Sales Invoice')` (+ taxes từ template) |
| Bán hàng | Ghi sổ (Thu tiền ngay) | Action | ✅ | `submitDoc` + `insertDoc/submitDoc('Payment Entry')` phiếu thu |
| Bán hàng | In hóa đơn | Action | ✅ | `/printview?doctype=Sales Invoice` (Print Format `Hoa Don Ban Hang Noi Bo`) |

---

# 6. Mua hàng (hóa đơn mua)
`pages/PurchaseInvoicePage.vue` + `pages/purchase/*` (purchaseUtils.js)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Mua hàng | Danh sách Purchase Invoice (+vn_einvoice_number) | Data | ✅ | `getList('Purchase Invoice', …)` |
| Mua hàng | Đếm hóa đơn theo kỳ | Data | ✅ | `getCount('Purchase Invoice', filters)` |
| Mua hàng | Kho, template thuế, NCC, Item mua | Data | ✅ | `getList('Warehouse'/'Purchase Taxes and Charges Template'/'Supplier')`, `getDoc('Item')` |
| Mua hàng | Cất hóa đơn | Action | ✅ | `insertDoc('Purchase Invoice')` (+ taxes) |
| Mua hàng | Ghi sổ (Thanh toán ngay) | Action | ✅ | `submitDoc` + `insertDoc/submitDoc('Payment Entry')` phiếu chi |
| Mua hàng | In hóa đơn | Action | ✅ | `/printview?doctype=Purchase Invoice` |
| Mua hàng | **Tra cứu CQT** (đối chiếu HĐĐT đầu vào) | Action | 🌐 | disabled "Chưa kết nối cổng tra cứu HĐĐT của CQT" |

---

# 7. Hóa đơn điện tử (HĐĐT)
`pages/EInvoicePage.vue` + `pages/einvoice/*`

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| HĐĐT | Danh sách HĐ bán ra + trường vn_einvoice_* | Data | ✅ | `getList('Sales Invoice', fields vn_einvoice_*)` (custom field đã có) |
| HĐĐT | Đếm: chưa phát hành / đã phát hành tháng / điều chỉnh + thay thế | Data | ✅ | `getCount('Sales Invoice', {vn_einvoice_status})` |
| HĐĐT | Xuất bảng kê CSV | Action | ✅ | CSV client-side |
| HĐĐT | **Ký số & phát hành HĐĐT** | Action | 🌐 | disabled "Chưa kết nối nhà cung cấp HĐĐT — giai đoạn sau" |
| HĐĐT | **Xử lý sai sót** (điều chỉnh/thay thế) | Action | 🔶 | toast "giai đoạn sau" |

---

# 8. Thuế GTGT
`pages/TaxPage.vue` + `pages/tax/*` (TaxDeclarationDetail.vue, RegisterTable.vue)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Thuế | Danh sách tờ khai | Data | ✅ | `getList('Vietnam Tax Declaration', …)` |
| Thuế | To-do tờ khai + hạn nộp | Data | ✅ | tính client từ danh sách + ngày |
| Thuế | Chi tiết tờ khai + chỉ tiêu [21]-[43] | Data | ✅ | `getDoc('Vietnam Tax Declaration', name)` |
| Thuế | Bảng kê mua vào / bán ra | Data | ✅ | child table `purchase_register`/`sales_register` |
| Thuế | **Lập tờ khai 01/GTGT** | Action | ✅ | `insertDoc('Vietnam Tax Declaration', declaration_type:'01/GTGT')` |
| Thuế | **Lấy dữ liệu hóa đơn trong kỳ** | Action | ✅ | `run_doc_method('Vietnam Tax Declaration', fetch_invoices)` + `updateDoc` |
| Thuế | **In tờ khai** | Action | ✅ | `/printview?…&format=To Khai 01 GTGT` |
| Thuế | Lập **05/KK-TNCN** | Action | 🔶 | disabled "chưa hỗ trợ lập trên app — hiện chỉ 01/GTGT" |
| Thuế | Lập **03/TNDN** | Action | 🔶 | disabled "chưa hỗ trợ lập trên app" |

> Ghi chú: `tax_formulas.py` đã có `compute_tndn`/`compute_tncn` (thuần) nhưng CHƯA có DocType tờ khai 03/TNDN, 05/KK-TNCN để FE nối.

---

# 9. Danh mục
`pages/MasterDataPage.vue` + `pages/masters/*` (masterConfig.js)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Danh mục | List KH / NCC / Item | Data | ✅ | `getList('Customer'/'Supplier'/'Item')` |
| Danh mục | Công nợ theo đối tượng | Data | ✅ | `api.utils.get_party_balances(company, party_type, 500)` |
| Danh mục | Tồn kho theo Item | Data | ✅ | `getList('Bin', {item_code in codes})` |
| Danh mục | ~13 danh mục generic (Employee/Warehouse/UOM/Account/Vietnam Expense Item/Bank Account/Currency/Department/Project/Contract/Vietnam Cost Object/Vietnam Statistic Code) | Data | ✅ | `getList(<doctype>)` theo GENERIC_TYPES |
| Danh mục | "Mục thu / chi" | Data | 🔶 | `doctype:null` — chưa có DocType, chỉ empty-state |
| Danh mục | Đếm bản ghi mỗi danh mục | Data | ✅ | `getCount(<doctype>)` |
| Danh mục | Preview naming series (JE/PE) | Data | ✅ | `api.utils.get_series_preview` + `getList('Property Setter')` |
| Danh mục | Địa chỉ KH/NCC | Data | ✅ | `getList/insertDoc/updateDoc('Address')` (Dynamic Link) |
| Danh mục | Cất danh mục | Action | ✅ | `insertDoc`/`updateDoc(<doctype>)` |

---

# 10. Tổng hợp (Sổ cái)
`pages/GeneralLedgerPage.vue` + `pages/gl/*` (ClosingTab.vue, AllocationTab.vue)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| GL · Khóa sổ | Trạng thái khóa sổ | Data | ✅ | `getList('Vietnam Books Closing Setting', {company})` |
| GL · Khóa sổ | Lịch sử khóa/bỏ khóa | Data | ✅ | `getList('Vietnam Books Closing Log', {company})` |
| GL · Khóa sổ | Preview số chứng từ sẽ khóa | Data | ✅ | `frappe.client.get_count` theo doctype nghiệp vụ |
| GL · Khóa sổ | **Khóa sổ** | Action | ✅ | `run_doc_method('Vietnam Books Closing Setting', set_closing, {closing_date, reason})` |
| GL · Khóa sổ | **Bỏ khóa sổ** (bắt buộc lý do) | Action | ✅ | `run_doc_method(…, unlock, {reason})` |
| GL · Khóa sổ | Bật/tắt + offset khóa sổ tự động | Action | ✅ | `updateDoc('Vietnam Books Closing Setting', {auto_close_enabled, auto_close_offset_days})` |
| GL · Kết chuyển | Lấy dòng kết chuyển 5/6/7/8 | Data | ✅ | `run_doc_method('Vietnam Profit Allocation Voucher', get_allocation_lines)` |
| GL · Kết chuyển | Số dư 4212 cuối kỳ | Data | ✅ | `erpnext.accounts.utils.get_balance_on` |
| GL · Kết chuyển | **Cất & ghi sổ kết chuyển lãi lỗ** | Action | ✅ | `PUT allocations` + `submitDoc('Vietnam Profit Allocation Voucher')` |
| GL · Tab NVK khác | (chứng từ nghiệp vụ khác) | Action | 🔶 | tab disabled "sắp có" — chưa có hạ tầng |

---

# 11. Ngân hàng (tiền gửi)
`pages/BankPage.vue` + `pages/bank/*`

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Ngân hàng | Số dư từng TK ngân hàng (112/Bank) | Data | ✅ | `api.dashboard.get_bank_balances(company)` |
| Ngân hàng | Danh sách Payment Entry (chứng từ tiền gửi) | Data | ✅ | `getList('Payment Entry', {company})` |
| Ngân hàng | Lập UNC (chi tiền gửi) | Action | ✅ | điều hướng form → `insertDoc('Payment Entry')` |
| Ngân hàng | **Báo có** (thu qua NH) | Action | 🔶 | toast "cùng pattern phiếu thu — TK Nợ 112 tự sinh" (chưa nối) |
| Ngân hàng | Xuất Excel | Action | ✅ | CSV client-side |
| Ngân hàng | **Đối chiếu ngân hàng / Kết nối NH** | Action | 🌐 | disabled "Đối chiếu tự động cần API ngân hàng (Open Banking) — giai đoạn sau" |

---

# 12. Trung tâm báo cáo
`pages/ReportCenterPage.vue` + `pages/reports/*` (reportCatalog.js, ReportViewer.vue)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Báo cáo | Catalog nhóm báo cáo | Data | ✅ | static reportCatalog.js |
| Báo cáo | Danh sách Company / Account cho filter | Data | ✅ | `getList('Company'/'Account')` |
| Báo cáo | Kết quả báo cáo | Data | ✅/🔶 | `runReport(<name>, filters)` — chỉ 6 report ✅ (bên dưới) |
| Báo cáo | Yêu thích ⭐ | Action | ✅ | localStorage `toka-bc-favs` (client-only, không cần backend) |
| Báo cáo | Tab Đã lưu / Lịch / AI | Action | 🔶 | placeholder UI |

**Report codes — ✅ nối thật (6):**
- `S03a-DN` → `So Nhat Ky Chung`
- `S03b-DN` → `So Cai Tai Khoan` (needsAccount)
- `S06-DN` → `Bang Can Doi Tai Khoan`
- `S07-DN` → `So Quy Tien Mat` (needsAccount, TK 111%)
- `B01-DN` → `B01 DN` (asOfOnly)
- `B02-DN` → `B02 DN`

**Report codes — 🔶 STUB "sắp có" (11):** `S03a1-DN`, `S03a2-DN`, `S08-DN`, `S38-DN`, `B03-DN`, `S31-DN`, `S32-DN`, `S12-DN`, `BKHD`, `01/GTGT`, `CSTC`. (Thư mục report tương ứng ở backend đang rỗng — Round 1 xây.)

---

# 13. Nhập từ Excel (Wizard 4 bước)
`pages/ImportWizardPage.vue` + `pages/import/*` (wizardApi.js)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Import | DocType hỗ trợ (Customer/Supplier/Item) + field spec | Data | ✅ | static (khớp `api.excel_matching.FIELD_SPECS`) |
| Import | Tải file mẫu | Action | ✅ | `api.import_excel.get_template(doctype, variant)` |
| Import | Upload file | Action | ✅ | `uploadFile(file)` |
| Import | Xem trước + gợi ý mapping | Data | ✅ | `api.import_excel.preview(file_url, doctype)` |
| Import | Kiểm tra dòng | Action | ✅ | `api.import_excel.validate_rows(file_url, doctype, mapping)` |
| Import | Nhập dữ liệu | Action | ✅ | `api.import_excel.do_import(…, mode)` |
| Import | Hoàn tác đợt nhập | Action | ✅ | `api.import_excel.undo_import(names, doctype)` |

---

# 14. Phân quyền
`pages/PermissionPage.vue` + `pages/permission/*`

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Phân quyền | 9 role Vietnam + ma trận 7 cột + 4 nhóm DocType + perms + sources | Data | ✅ | `api.permissions.get_matrix()` |
| Phân quyền | User theo role | Data | ✅ | `api.permissions.get_users_by_role(role)` |
| Phân quyền | Bật/tắt ô quyền (tách theo ptype của cột) | Action | ✅ | `api.permissions.set_perm(role, doctype, ptype, value)` |
| Phân quyền | So sánh 2 role / tìm kiếm | Action | 🔶 | client-only |
| Phân quyền | **Log thay đổi quyền** | Action | 🔶 | disabled "sẽ bật khi có audit log server" |

---

# 15. Thiết lập
`pages/SettingsPage.vue` + `pages/settings/*`

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Thiết lập · Chung | Thông tin công ty + 5 chữ ký + chuẩn KT | Data/Action | ✅ | `getDoc/updateDoc('Company', {vn_signatory_*, vn_accounting_standard, tax_id})` |
| Thiết lập · Ngày | Khóa sổ tự động (bật/tắt/offset) | Data/Action | ✅ | `getList/updateDoc/insertDoc('Vietnam Books Closing Setting')` |
| Thiết lập · Ngày | Chế độ ngày hạch toán / cảnh báo ngày lệch | Action | 🔶 | toggle UI-only, **chưa có field/DocType lưu** |
| Thiết lập · Đánh số | Cho sửa số chứng từ tay | Action | 🔶 | toggle UI-only |
| Thiết lập · Cảnh báo | Cấu hình chặn/cảnh báo nghiệp vụ | Data | 🔶 | empty-state "chưa có DocType lưu cấu hình" |
| Thiết lập · Giao diện | Theme sáng/tối + hiện lại checklist | Action | 🔶 | localStorage (`toka-theme`, `toka-checklist-hidden`) |
| Thiết lập · HĐĐT | Kết nối nhà cung cấp HĐĐT / chữ ký số | Action | 🌐 | disabled "chưa có hạ tầng kết nối — giai đoạn sau" |
| Thiết lập · Email | Cấu hình SMTP + lịch gửi báo cáo | Action | 🌐/🔶 | trỏ Frappe admin Email Account (ngoài phạm vi FE) |

---

# 16. Quy trình module (Bán / Mua)
`pages/ProcessFlowPage.vue` + `pages/process-flow/*`

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Quy trình | Đếm node (Đơn hàng/Nháp/HĐ chưa phát hành/Còn nợ) | Data | ✅ | `getCount('Sales/Purchase Order' + 'Sales/Purchase Invoice')` theo docstatus/status |
| Quy trình | Sơ đồ + sidebar danh mục/báo cáo | Data | 🔶 | static hardcode (không fetch) |
| Quy trình | Điều hướng tới form/HĐĐT/tiền/báo cáo | Action | ✅ | `router.push` |

---

# 17. Module nghiệp vụ (placeholder)
`pages/ModulePlaceholderPage.vue` + `pages/module/*` (GenericModuleScreen.vue, gmData.js, gmLoaders.js)

| Màn | Data-need / Action | Loại | Trạng thái | Endpoint / Report / DocType phục vụ |
|---|---|---|---|---|
| Kho (`/kho`) | Thẻ số + lưới tồn kho (top 20) | Data | ✅ | `frappe.client.get_list/get_count` trên `Bin`/`Item`/`Warehouse`/`Stock Entry` |
| CCDC (`/cong-cu-dung-cu`) | Thẻ số + lưới CCDC | Data | ✅ | `frappe.client.get_list` trên `Vietnam Tool and Supplies` |
| TSCĐ (`/tai-san-co-dinh`) | Thẻ số + lưới tài sản | Data | ✅ | `frappe.client.get_list` trên `Asset` |
| Ngân sách (`/ngan-sach`) | Thẻ số + lưới ngân sách | Data | ✅ | `frappe.client.get_list/get_count` trên `Budget` |
| Mọi module active | Nút CTA tạo mới (Nhập/Xuất kho, Ghi tăng CCDC/TSCĐ, Lập ngân sách) | Action | 🔶 | toast "form thuộc giai đoạn sau — tạm tạo qua Frappe Desk" |
| Mọi module | Xuất Excel lưới / mở chi tiết dòng | Action | 🔶 | toast (chưa nối) |
| Tiền lương (`/tien-luong`) | Toàn bộ | Data/Action | 🔶 | `inactive:true` — "backend chưa có doctype bảng lương" |
| Giá thành (`/gia-thanh`) | Toàn bộ | Data/Action | 🔶 | `inactive:true` — "backend chưa có doctype kỳ tính giá thành" |

---

# Shell dùng chung

| Thành phần | Data-need / Action | Loại | Trạng thái | Phục vụ |
|---|---|---|---|---|
| AppTopbar | Danh sách + chọn Company | Data | ✅ | `getList('Company')` + localStorage `toka-company` |
| AppTopbar | Danh sách + chọn Fiscal Year | Data | ✅ | `getList('Fiscal Year')` + localStorage |
| CommandPalette | Danh sách lệnh (điều hướng) | Data | 🔶 | hardcode + `router.push` (client-only) |

---

# THIẾU BACKEND (🔶) — Backlog xây theo frontend

Danh sách mọi thứ FE cần mà **backend nội bộ chưa có**, kèm đề xuất (tên + input/output ngắn). Xếp theo mức chặn nghiệp vụ.

### A. Báo cáo còn rỗng (Round 1 đang xây) — ưu tiên cao
FE đã có UI + `runReport`, chỉ chờ Script Report ở backend:
1. **`So Nhat Ky Thu Tien` (S03a1-DN)** — in(company, from, to) → out: sổ nhật ký thu tiền (GL Entry lọc phiếu thu).
2. **`So Nhat Ky Chi Tien` (S03a2-DN)** — tương tự phiếu chi.
3. **`So Quy Tien Gui Ngan Hang` (S08-DN)** — in(company, account 112, from, to) → out: sổ tiền gửi (đã có thư mục `so_quy_tien_gui_ngan_hang`).
4. **`So Chi Tiet Tai Khoan` (S38-DN)** — in(company, account, from, to) → out: phát sinh chi tiết 1 TK.
5. **`B03 DN` — Lưu chuyển tiền tệ** (thư mục `b03_dn`).
6. **`So Chi Tiet Cong No Phai Thu` (S31-DN)** / **`…Phai Tra` (S32-DN)** (thư mục đã có).
7. **`Tong Hop Cong No Phai Thu` / `…Phai Tra`** (thư mục đã có).
8. **`So Chi Tiet Vat Tu Hang Hoa` / Thẻ kho (S12-DN)** + **`Tong Hop Ton Kho`** (thư mục đã có).
9. **`Bang Ke Hoa Don Hang Hoa Ban Ra` / `…Mua Vao` (BKHD)** (thư mục đã có).
10. **`Cac Chi So Tai Chinh` (CSTC)** — bảng chỉ số tài chính (thư mục đã có).
> Report `01/GTGT` trong catalog: hiện tờ khai lập qua DocType `Vietnam Tax Declaration` (đã ✅), mục catalog này có thể trỏ về màn Thuế thay vì cần Script Report.

### B. Nghiệp vụ chưa có hạ tầng nội bộ
11. **Kiểm kê quỹ** — DocType `Vietnam Cash Count` (+ `…Denomination`) đã tồn tại ở backend nhưng FE **chưa nối**; cần: endpoint/`run_doc_method` sinh phiếu kiểm kê từ số dư 111 tại thời điểm + in `Bien Ban Kiem Ke Quy`. → Nối FE `CashProcessTab` vào DocType này.
12. **Báo có ngân hàng** (thu tiền gửi) — FE toast placeholder; cần route/pattern tạo `Payment Entry` receive TK 112 (giống UNC đã có).
13. **Chuyển số dư đầu kỳ từ năm trước** — đề xuất `api.utils.transfer_prior_year_opening(company, from_fy, to_fy)` → sinh JE is_opening từ số dư cuối năm trước; out: {created, balanced}.
14. **Gợi ý định khoản tự động** trên form phiếu — đề xuất `api.ai.suggest_entries(voucher_kind, party, remark, amount)` → [{account, side}]; FE đã chừa chỗ render.
15. **Tờ khai 03/TNDN & 05/KK-TNCN** — `tax_formulas.py` đã có `compute_tndn/compute_tncn`; cần DocType tờ khai + `fetch`/`compute` method + Print Format, rồi FE bật nút (hiện disabled).
16. **Xử lý sai sót HĐĐT** (điều chỉnh/thay thế) — cần workflow tạo HĐ điều chỉnh/thay thế giữ liên kết gốc.

### C. Cấu hình / thiết lập chưa có nơi lưu
17. **Cấu hình cảnh báo nghiệp vụ** — đề xuất DocType `Vietnam Business Rule Setting` (per company): mức Chặn/Cảnh báo cho xuất kho vượt tồn, trùng số CT, hạn mức công nợ, lệch Nợ-Có, ngày lệch. FE section "Cảnh báo" + toggle "ngày hạch toán/sửa số" đang UI-only.
18. **Chế độ ngày hạch toán mặc định + cho sửa số tay** — đề xuất thêm field Company `vn_doc_date_mode`, `vn_allow_manual_number_edit`, `vn_alert_date_mismatch` (hoặc gộp vào DocType Setting trên).
19. **Log thay đổi quyền** (audit) — đề xuất DocType `Vietnam Permission Change Log` + ghi trong `api.permissions.set_perm`; FE có nút disabled sẵn.

### D. Tạo form trong màn Module (chỉ có lưới đọc)
20. **Form tạo** cho Kho (Stock Entry nhập/xuất), CCDC (`Vietnam Tool and Supplies`), TSCĐ (`Asset`), Ngân sách (`Budget`) — hiện CTA chỉ toast "tạo qua Frappe Desk". Cần màn form SPA hoặc route nhúng.
21. **Danh mục "Mục thu / chi"** — chưa có DocType; đề xuất tạo hoặc gộp vào `Vietnam Expense Item`.
22. **Xuất Excel lưới module** — hiện toast; làm CSV client-side như các màn khác (không cần backend).

---

# MISMATCH — FE gọi hàm/tham số backend không khớp

**Không phát hiện mismatch.** Mọi lời gọi `callMethod('vn_accounting.api.*')` đều trỏ tới hàm CÓ THẬT trong `api/*.py`. Mọi `run_doc_method` đều trỏ tới `@frappe.whitelist()` có thật:
- `Vietnam Books Closing Setting.set_closing` / `.unlock` ✅
- `Vietnam Profit Allocation Voucher.get_allocation_lines` ✅
- `Vietnam Tax Declaration.fetch_invoices` ✅

Mọi `/api/resource/<DocType>` đều dùng DocType tồn tại (chuẩn ERPNext hoặc app). Các report `runReport('<name>')` chỉ gọi 6 report đã đủ file; 11 report còn lại được **chặn ở FE** (không có field `report` trong catalog) nên không tạo lỗi 404 — đây là stub có kiểm soát, không phải mismatch.

*Lưu ý theo dõi (không phải lỗi hiện tại):* nếu Round 1 tạo report với `report_name` khác cách viết trong `reportCatalog.js` (vd "So Quy Tien Gui Ngan Hang" vs tên khác), cần đồng bộ tên khi bật field `report`.

---

# EXTERNAL (🌐) — chờ đối tác, KHÔNG tính thiếu backend nội bộ

1. **Ký số & phát hành HĐĐT** (EInvoicePage, SettingsPage · HĐĐT) — cần nhà cung cấp HĐĐT (VNPT/Viettel/…): ký số + gửi CQT + nhận mã.
2. **Tra cứu / đối chiếu HĐĐT đầu vào với CQT** (PurchaseEInvoiceTab) — cổng tra cứu `hoadondientu.gdt.gov.vn`.
3. **Đối chiếu ngân hàng / Kết nối ngân hàng** (BankPage) — Open Banking API của ngân hàng.
4. **Email/SMTP server + lịch gửi báo cáo** (SettingsPage · Email) — cấu hình Email Account của Frappe/hạ tầng gửi mail.

---

# TỔNG KẾT

Đếm theo hạng mục (data-need + action) trên 17 màn + shell:

- ✅ **CÓ (backend nội bộ phục vụ):** ~78 hạng mục — toàn bộ nghiệp vụ lõi (dashboard, tiền mặt, form thu/chi, bán/mua hàng, thuế 01/GTGT, danh mục, khóa sổ, kết chuyển lãi lỗ, ngân hàng đọc số, báo cáo 6 mẫu, import Excel, phân quyền, module đọc số liệu, topbar) đã nối thật.
- 🔶 **STUB (thiếu backend nội bộ):** ~27 hạng mục — gom trong "THIẾU BACKEND" ở trên (11 báo cáo rỗng + kiểm kê quỹ + báo có + chuyển số dư năm trước + gợi ý định khoản + 2 tờ khai + xử lý sai sót HĐĐT + cấu hình cảnh báo/ngày/đánh số + audit log quyền + form tạo trong module + vài toggle UI-only).
- 🌐 **EXTERNAL (chờ đối tác):** 4 hạng mục — HĐĐT phát hành, tra cứu CQT, Open Banking, email/SMTP.

**MISMATCH:** 0.

*(Số đếm là xấp xỉ do một số hạng mục gộp/tách khác nhau giữa các cụm màn; con số phản ánh tỷ lệ, không phải kiểm phiếu tuyệt đối.)*
