// reportCatalog.js — danh sách nhóm báo cáo (tên + mã Thông tư) port từ design bcData()
// item có `report` = tên Report thật trong Frappe (wire runReport); không có → disabled "sắp có"
// Filter đối chiếu với định nghĩa thật vn_accounting/vn_accounting/report/*/*.js:
//   needsAccount   — report có filter `account` (reqd): So Cai Tai Khoan, So Quy Tien Mat,
//                    So Quy Tien Gui Ngan Hang
//   accountNumberLike — giới hạn danh sách tài khoản (S07: 111%, S08: 112%)
//   asOfOnly       — report chỉ có filter `to_date` (B01 DN không nhận from_date)
//   needsItem      — report có filter `item_code` reqd (So Chi Tiet Vat Tu Hang Hoa)

export const REPORT_GROUPS = [
  {
    name: 'Tiền mặt, tiền gửi',
    items: [
      { code: 'S03a1-DN', name: 'Sổ nhật ký thu tiền', report: 'So Nhat Ky Thu Tien' },
      { code: 'S03a2-DN', name: 'Sổ nhật ký chi tiền', report: 'So Nhat Ky Chi Tien' },
      // So Quy Tien Mat.js: filter account reqd, get_query account_number like '111%'
      { code: 'S07-DN', name: 'Sổ quỹ tiền mặt', report: 'So Quy Tien Mat', needsAccount: true, accountNumberLike: '111%' },
      // So Quy Tien Gui Ngan Hang.js: account reqd (TK 112%), + from/to
      { code: 'S08-DN', name: 'Sổ tiền gửi ngân hàng', report: 'So Quy Tien Gui Ngan Hang', needsAccount: true, accountNumberLike: '112%' },
      // So Chi Tiet Chuyen Tien Noi Bo: company + from/to — Payment Entry Internal Transfer
      { code: 'S-CTNB', name: 'Sổ chi tiết chuyển tiền nội bộ', report: 'So Chi Tiet Chuyen Tien Noi Bo' },
      // Bang Ke So Du Tien Theo Ngay: số dư cuối ngày 111*/112* từng ngày trong kỳ
      { code: 'BKSD-NGAY', name: 'Bảng kê số dư tiền theo ngày', report: 'Bang Ke So Du Tien Theo Ngay' }
    ,
      { code: "BC-TG", name: "Báo cáo tiền gửi", report: "Bao Cao Tien Gui" },
      { code: "BKSD-NH", name: "Bảng kê số dư ngân hàng", report: "Bang Ke So Du Ngan Hang", asOfOnly: true },
      { code: "TH-KUDV", name: "Tổng hợp tình hình khế ước đi vay", report: "Tong Hop Tinh Hinh Khe Uoc", presetFilters: {"loan_type": "Đi vay"} },
      { code: "TH-KUCV", name: "Tổng hợp tình hình khế ước cho vay", report: "Tong Hop Tinh Hinh Khe Uoc", presetFilters: {"loan_type": "Cho vay"} },
      { code: "BKCT-KUDV", name: "Bảng kê chứng từ theo khế ước đi vay", report: "Bang Ke Chung Tu Theo Khe Uoc", presetFilters: {"loan_type": "Đi vay"} },
      { code: "BKCT-KUCV", name: "Bảng kê chứng từ theo khế ước cho vay", report: "Bang Ke Chung Tu Theo Khe Uoc", presetFilters: {"loan_type": "Cho vay"} },
      { code: "LTN-KU", name: "Tổng hợp lịch trả nợ khế ước vay", report: "Lich Tra No Khe Uoc" },
      { code: "S34-DN", name: "Sổ chi tiết tiền vay", report: "So Chi Tiet Tien Vay" }
    ]
  },
  {
    // Engine tham số hóa trục (Tong Hop Ban Hang Theo Truc) — 1 report phủ nhiều mẫu MISA;
    // presetFilters khóa sẵn axis (ReportViewer merge vào filters sau cùng)
    name: 'Bán hàng',
    items: [
      { code: 'THBH-KH', name: 'Tổng hợp bán hàng theo khách hàng', report: 'Tong Hop Ban Hang Theo Truc', presetFilters: { axis: 'customer' } },
      { code: 'THBH-NKH', name: 'Tổng hợp bán hàng theo nhóm khách hàng', report: 'Tong Hop Ban Hang Theo Truc', presetFilters: { axis: 'customer_group' } },
      { code: 'THBH-MH', name: 'Tổng hợp bán hàng theo mặt hàng', report: 'Tong Hop Ban Hang Theo Truc', presetFilters: { axis: 'item' } },
      { code: 'THBH-NMH', name: 'Tổng hợp bán hàng theo nhóm mặt hàng', report: 'Tong Hop Ban Hang Theo Truc', presetFilters: { axis: 'item_group' } },
      { code: 'THBH-MHKH', name: 'Tổng hợp bán hàng theo mặt hàng và khách hàng', report: 'Tong Hop Ban Hang Theo Truc', presetFilters: { axis: 'item', group_by_second: 'customer' } },
      { code: 'THBH-DP', name: 'Tổng hợp bán hàng theo địa phương', report: 'Tong Hop Ban Hang Theo Truc', presetFilters: { axis: 'territory' } },
      { code: 'THBH-NV', name: 'Tổng hợp bán hàng theo nhân viên bán hàng', report: 'Tong Hop Ban Hang Theo Truc', presetFilters: { axis: 'sales_person' } },
      { code: 'S03a4-DN', name: 'Sổ nhật ký bán hàng', report: 'So Nhat Ky Ban Hang' }
    ,
      { code: "S35-DN", name: "Sổ chi tiết bán hàng (S35-DN)", report: "So Chi Tiet Ban Hang S35" },
      { code: "THBH-DH", name: "Tổng hợp bán hàng theo đơn hàng", report: "Tong Hop Ban Hang Theo Truc", presetFilters: {"axis": "sales_order"} },
      { code: "THBH-CT", name: "Tổng hợp bán hàng theo công trình", report: "Tong Hop Ban Hang Theo Truc", presetFilters: {"axis": "project"} },
      { code: "THBH-TMDT", name: "Tổng hợp bán hàng theo sàn TMĐT", report: "Tong Hop Ban Hang Theo Truc", presetFilters: {"axis": "marketplace"} },
      { code: "THBH-MTK", name: "Tổng hợp bán hàng theo mã thống kê và mặt hàng", report: "Tong Hop Ban Hang Theo Truc", presetFilters: {"axis": "statistics", "group_by_second": "item"} },
      { code: "THXK-BH", name: "Tổng hợp xuất kho bán hàng", report: "Tong Hop Xuat Kho Ban Hang" },
      { code: "S-BH", name: "Sổ theo dõi bảo hành", report: "So Theo Doi Bao Hanh" },
      { code: "THDH-CT", name: "Tình hình thực hiện đơn đặt hàng (chi tiết)", report: "Tinh Hinh Thuc Hien Don Hang", presetFilters: {"doc_type": "Sales Order", "detail": 1} },
      { code: "THDH-TH", name: "Tình hình thực hiện đơn đặt hàng (tổng hợp)", report: "Tinh Hinh Thuc Hien Don Hang", presetFilters: {"doc_type": "Sales Order", "detail": 0} },
      { code: "LLDH-TH", name: "Tổng hợp lãi lỗ theo đơn hàng", report: "Lai Lo Theo Don Hang TH" },
      { code: "TKDH-CG", name: "Thống kê tồn kho và đơn đặt hàng chưa giao", report: "Ton Kho Va Dat Hang Chua Giao" },
      { code: "THHD-BAN", name: "Tình hình thực hiện hợp đồng bán", report: "Tinh Hinh Thuc Hien Hop Dong", presetFilters: {"bo_type": "Selling"} },
      { code: "DSMH-HD", name: "Doanh số mặt hàng theo hợp đồng", report: "Doanh So Mat Hang Theo Hop Dong" },
      { code: "TTHD-DOT", name: "Thanh toán hợp đồng theo đợt", report: "Thanh Toan Hop Dong Theo Dot" },
      { code: "LLHD-TH", name: "Tổng hợp lãi lỗ theo hợp đồng", report: "Lai Lo Theo Hop Dong", presetFilters: {"detail": 0} },
      { code: "LLHD-CT", name: "Chi tiết lãi lỗ theo hợp đồng", report: "Lai Lo Theo Hop Dong", presetFilters: {"detail": 1} },
      { code: "CPHD-KM", name: "Chi phí hợp đồng theo khoản mục", report: "Chi Phi Hop Dong Theo Khoan Muc" },
      { code: "CNHD-PT", name: "Công nợ phải thu theo hợp đồng", report: "Cong No Theo Hop Dong", presetFilters: {"side": "receivable"} },
      { code: "CNHD-2C", name: "Tổng hợp phải thu - phải trả theo hợp đồng", report: "Cong No Theo Hop Dong", presetFilters: {"side": "both"} }
    ]
  },
  {
    name: 'Mua hàng',
    items: [
      { code: 'THMH-MH', name: 'Tổng hợp mua hàng theo mặt hàng', report: 'Tong Hop Mua Hang Theo Truc', presetFilters: { axis: 'item' } },
      { code: 'THMH-MHNCC', name: 'Tổng hợp mua hàng theo mặt hàng và NCC', report: 'Tong Hop Mua Hang Theo Truc', presetFilters: { axis: 'item', group_by_second: 'supplier' } },
      { code: 'THMH-NCC', name: 'Tổng hợp mua hàng theo nhà cung cấp', report: 'Tong Hop Mua Hang Theo Truc', presetFilters: { axis: 'supplier' } },
      { code: 'THMH-NH', name: 'Tổng hợp mua hàng theo nhóm hàng', report: 'Tong Hop Mua Hang Theo Truc', presetFilters: { axis: 'item_group' } },
      { code: 'THMH-NNCC', name: 'Tổng hợp mua hàng theo nhóm nhà cung cấp', report: 'Tong Hop Mua Hang Theo Truc', presetFilters: { axis: 'supplier_group' } },
      { code: 'S03a3-DN', name: 'Sổ nhật ký mua hàng', report: 'So Nhat Ky Mua Hang', needsParty: true, partyType: 'Supplier', partyKey: 'supplier' }
    ,
      { code: "DC-CPMH-MH", name: "Đối chiếu chi phí mua hàng — theo chứng từ mua hàng", report: "Doi Chieu Chi Phi Mua Hang", presetFilters: {"direction": "purchase"} },
      { code: "DC-CPMH-CP", name: "Đối chiếu chi phí mua hàng — theo chứng từ chi phí", report: "Doi Chieu Chi Phi Mua Hang", presetFilters: {"direction": "expense"} },
      { code: "THDM-CT", name: "Tình hình thực hiện đơn mua hàng", report: "Tinh Hinh Thuc Hien Don Hang", presetFilters: {"doc_type": "Purchase Order", "detail": 1} },
      { code: "THHD-MUA", name: "Tình hình thực hiện hợp đồng mua", report: "Tinh Hinh Thuc Hien Hop Dong", presetFilters: {"bo_type": "Purchasing"} },
      { code: "CNHD-PTR", name: "Công nợ phải trả theo hợp đồng mua", report: "Cong No Theo Hop Dong", presetFilters: {"side": "payable"} }
    ]
  },
  {
    name: 'Sổ kế toán',
    items: [
      { code: 'S03a-DN', name: 'Sổ nhật ký chung', report: 'So Nhat Ky Chung' },
      { code: 'S03b-DN', name: 'Sổ cái tài khoản', report: 'So Cai Tai Khoan', needsAccount: true },
      // S06-DN không có trong design gốc — thêm để wire report thật 'Bang Can Doi Tai Khoan'
      { code: 'S06-DN', name: 'Bảng cân đối tài khoản', report: 'Bang Can Doi Tai Khoan' },
      { code: 'S38-DN', name: 'Sổ chi tiết tài khoản' }
    ]
  },
  {
    name: 'Báo cáo tài chính',
    items: [
      // b01_dn.js chỉ có company + to_date (số dư thời điểm) — không gửi from_date
      { code: 'B01-DN', name: 'Bảng cân đối kế toán', report: 'B01 DN', asOfOnly: true },
      { code: 'B02-DN', name: 'Báo cáo kết quả kinh doanh', report: 'B02 DN' },
      // b03_dn.js: company + from_date + to_date (template tùy chọn, tự lấy mặc định)
      { code: 'B03-DN', name: 'Báo cáo lưu chuyển tiền tệ', report: 'B03 DN' }
    ,
      { code: "B03-DN-GT", name: "Báo cáo lưu chuyển tiền tệ (PP gián tiếp)", report: "B03 DN Gian Tiep" },
      { code: "B03a-DN-GT", name: "LCTT (PP gián tiếp) giữa niên độ", report: "B03 DN Gian Tiep", presetFilters: {"from_date": "2026-01-01", "to_date": "2026-06-30"} },
      { code: "B01a-DN", name: "Bảng cân đối kế toán giữa niên độ", report: "B01 DN", presetFilters: {"to_date": "2026-06-30"}, asOfOnly: true },
      { code: "B02a-DN", name: "Báo cáo kết quả kinh doanh giữa niên độ", report: "B02 DN", presetFilters: {"from_date": "2026-01-01", "to_date": "2026-06-30"} },
      { code: "B03a-DN", name: "LCTT (PP trực tiếp) giữa niên độ", report: "B03 DN", presetFilters: {"from_date": "2026-01-01", "to_date": "2026-06-30"} },
      { code: "B09-DN", name: "Thuyết minh báo cáo tài chính (rút gọn)", report: "B09 DN Thuyet Minh" },
      { code: "NVNN", name: "Tình hình thực hiện nghĩa vụ với nhà nước", report: "Tinh Hinh Nghia Vu Nha Nuoc" }
    ]
  },
  {
    name: 'Công nợ',
    items: [
      // So/Tong Hop Cong No: company + from + to (party/account tùy chọn)
      // needsParty: lọc theo 1 Khách hàng/NCC cụ thể (backend nhận party/customer/supplier)
      { code: 'S31-DN', name: 'Sổ chi tiết công nợ phải thu', report: 'So Chi Tiet Cong No Phai Thu', needsParty: true, partyType: 'Customer', partyKey: 'party' },
      { code: 'S32-DN', name: 'Sổ chi tiết công nợ phải trả', report: 'So Chi Tiet Cong No Phai Tra', needsParty: true, partyType: 'Supplier', partyKey: 'party' },
      { code: 'THCN-PT', name: 'Tổng hợp công nợ phải thu', report: 'Tong Hop Cong No Phai Thu', needsParty: true, partyType: 'Customer', partyKey: 'party' },
      { code: 'THCN-PTR', name: 'Tổng hợp công nợ phải trả', report: 'Tong Hop Cong No Phai Tra', needsParty: true, partyType: 'Supplier', partyKey: 'party' },
      // Aging: company + to_date (mốc tính tuổi nợ) + party tùy chọn — bucket theo due_date
      { code: 'CNPT-TN', name: 'Công nợ phải thu theo tuổi nợ', report: 'Cong No Phai Thu Theo Tuoi No', needsParty: true, partyType: 'Customer', partyKey: 'customer' },
      { code: 'CNPTR-TN', name: 'Công nợ phải trả theo tuổi nợ', report: 'Cong No Phai Tra Theo Tuoi No', needsParty: true, partyType: 'Supplier', partyKey: 'supplier' }
    ,
      { code: "THCN-NVCT", name: "Tổng hợp công nợ nhân viên theo công trình", report: "Tong Hop Cong No Nhan Vien Theo Cong Trinh" },
      { code: "CTCN-NVCT", name: "Chi tiết công nợ nhân viên theo công trình", report: "Chi Tiet Cong No Nhan Vien Theo Cong Trinh" }
    ]
  },
  {
    name: 'Tài sản, công cụ dụng cụ',
    items: [
      { code: 'S21-DN', name: 'Sổ tài sản cố định', report: 'So Tai San Co Dinh' },
      // Bang Tinh Khau Hao Tscd Theo Nam: company + year (backend tự lấy năm của to_date nếu FE gửi from/to)
      { code: 'BKH-NAM', name: 'Bảng tính khấu hao TSCĐ theo năm', report: 'Bang Tinh Khau Hao Tscd Theo Nam' },
      { code: 'S-CCDC', name: 'Sổ theo dõi công cụ dụng cụ', report: 'So Theo Doi CCDC' },
      // Tinh Hinh Tam Ung Nhan Vien: GL TK 141 theo party Employee
      { code: 'S-TU', name: 'Tình hình tạm ứng nhân viên', report: 'Tinh Hinh Tam Ung Nhan Vien' }
    ,
      { code: "PB-CCDC-NAM", name: "Bảng phân bổ CCDC theo năm", report: "Bang Phan Bo CCDC Theo Nam" },
      { code: "CT-GIAM-CCDC", name: "Chi tiết giảm CCDC", report: "Chi Tiet Giam CCDC" },
      { code: "S-CCDC-DV", name: "Sổ theo dõi CCDC theo đơn vị sử dụng", report: "So Theo Doi CCDC Theo Don Vi" },
      { code: "TH-CPTT", name: "Tình hình phân bổ chi phí trả trước", report: "Tinh Hinh Phan Bo CPTT", presetFilters: {"view": "period"} },
      { code: "TH-CPTT-NAM", name: "Tình hình phân bổ chi phí trả trước theo năm", report: "Tinh Hinh Phan Bo CPTT", presetFilters: {"view": "year"} },
      { code: "DC-CCDC-SC", name: "Đối chiếu sổ CCDC/CPTT với sổ cái", report: "Doi Chieu CCDC So Cai" },
      { code: "S21-DN-M2", name: "Sổ tài sản cố định (mẫu 2)", report: "So TSCD Mau 2" },
      { code: "DC-TS-SC", name: "Đối chiếu sổ tài sản với sổ cái", report: "Doi Chieu So Tai San So Cai" }
    ]
  },
  {
    name: 'Kho, hóa đơn, thuế',
    items: [
      // So Chi Tiet Vat Tu Hang Hoa: item_code reqd (+ warehouse tùy chọn)
      { code: 'S10-DN', name: 'Sổ chi tiết vật tư hàng hóa', report: 'So Chi Tiet Vat Tu Hang Hoa', needsItem: true },
      { code: 'S02-DN', name: 'Sổ chi tiết bán hàng', report: 'So Chi Tiet Ban Hang' },
      // The Kho: item_code + warehouse đều bắt buộc (thẻ theo 1 vật tư trong 1 kho)
      { code: 'S12-DN', name: 'Thẻ kho', report: 'The Kho', needsItem: true, needsWarehouse: true },
      { code: 'THTK', name: 'Tổng hợp tồn kho (Nhập - Xuất - Tồn)', report: 'Tong Hop Ton Kho' },
      // Tinh Gia Xuat Kho Dinh Ky: BQGQ cả kỳ (report xem — không repost)
      { code: 'TGXK', name: 'Bảng tính giá xuất kho (bình quân gia quyền)', report: 'Tinh Gia Xuat Kho Dinh Ky' },
      { code: 'BKHD-BR', name: 'Bảng kê hóa đơn hàng hóa bán ra', report: 'Bang Ke Hoa Don Hang Hoa Ban Ra' },
      { code: 'BKHD-MV', name: 'Bảng kê hóa đơn hàng hóa mua vào', report: 'Bang Ke Hoa Don Hang Hoa Mua Vao' },
      { code: '01/GTGT', name: 'Tờ khai thuế GTGT' }
    ,
      { code: "QT-GTGT-NAM", name: "Tổng hợp quyết toán thuế GTGT năm", report: "Tong Hop Quyet Toan GTGT Nam" },
      { code: "02/TNDN", name: "Bảng kê thu mua hàng hóa, dịch vụ mua vào không có hóa đơn", report: "Bang Ke Mua Khong Hoa Don" },
      { code: "DC-BKT-SC", name: "Đối chiếu bảng kê thuế với sổ cái", report: "Doi Chieu Bang Ke Thue So Cai" },
      { code: "DC-HD-BK", name: "Đối chiếu hóa đơn với bảng kê mua vào", report: "Doi Chieu Hoa Don Bang Ke" }
    ]
  },
  {
    name: 'Phân tích',
    items: [
      // Cac Chi So Tai Chinh: company + from + to, có cột "Tiêu chuẩn" (benchmark)
      { code: 'CSTC', name: 'Bảng chỉ số tài chính', report: 'Cac Chi So Tai Chinh' },
      // Lãi lỗ theo từng hóa đơn bán hàng: doanh thu 511 − giá vốn 632
      { code: 'LL-HD', name: 'Lãi lỗ theo hóa đơn bán hàng', report: 'Lai Lo Theo Hoa Don Ban Hang' }
    ,
      { code: "BCDTK-CN", name: "Bảng cân đối tài khoản nhiều chi nhánh", report: "Bctc Nhieu Chi Nhanh", presetFilters: {"view": "bcdtk"} },
      { code: "BCDKT-CN", name: "Bảng cân đối kế toán (B01) nhiều chi nhánh", report: "Bctc Nhieu Chi Nhanh", presetFilters: {"view": "bcdkt"} },
      { code: "KQKD-CN", name: "KQKD (B02) nhiều chi nhánh", report: "Bctc Nhieu Chi Nhanh", presetFilters: {"view": "kqkd"} },
      { code: "KQKD-CT-CN", name: "KQKD chi tiết theo tài khoản nhiều chi nhánh", report: "Bctc Nhieu Chi Nhanh", presetFilters: {"view": "kqkd_chitiet"} },
      { code: "PT-CN", name: "Phân tích DT/CP/TS giữa chi nhánh", report: "Bctc Nhieu Chi Nhanh", presetFilters: {"view": "phan_tich"} },
      { code: "CTDT-CN", name: "Chi tiết doanh thu theo chi nhánh", report: "Bctc Nhieu Chi Nhanh", presetFilters: {"view": "doanh_thu"} },
      { code: "CTCP-CN", name: "Chi tiết chi phí theo chi nhánh", report: "Bctc Nhieu Chi Nhanh", presetFilters: {"view": "chi_phi"} },
      { code: "PT-BCDTK-TG", name: "Bảng cân đối tài khoản theo thời gian", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "bcdtk"} },
      { code: "PT-KQKD-TYLE", name: "Báo cáo kết quả hoạt động kinh doanh so sánh tỷ lệ trên doanh thu", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "kqkd_tyle"} },
      { code: "PT-DT-NK", name: "Báo cáo chi tiết doanh thu theo nhiều kỳ", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "doanh_thu_chitiet"} },
      { code: "PT-CP-NK", name: "Báo cáo chi tiết chi phí theo nhiều kỳ", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "chi_phi_chitiet"} },
      { code: "PT-TT-BCDKT", name: "Phân tích tăng trưởng chỉ tiêu Bảng cân đối kế toán", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "tang_truong_bcdkt"} },
      { code: "PT-TT-BCDKT-TL", name: "Phân tích tăng trưởng chỉ tiêu Bảng cân đối kế toán (tóm lược)", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "tang_truong_bcdkt_tomluoc"} },
      { code: "PT-CC-TSNV", name: "Phân tích cơ cấu tài sản - nguồn vốn", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "co_cau_ts_nv"} },
      { code: "PT-KQKD-NK", name: "Báo cáo KQKD chi tiết doanh thu và chi phí theo nhiều kỳ", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "kqkd"} },
      { code: "PT-KQKD-DV", name: "Báo cáo KQKD chi tiết doanh thu và chi phí theo đơn vị", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "chi_phi_chitiet"}, needsCostCenter: true },
      { code: "PT-KNTT", name: "Phân tích khả năng tạo tiền từng hoạt động", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "kha_nang_tao_tien"} },
      { code: "PT-TT-KQKD", name: "Phân tích tăng trưởng kết quả kinh doanh", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "tang_truong_kqkd"} },
      { code: "PT-LCTT-TG", name: "Báo cáo lưu chuyển tiền tệ theo thời gian", report: "Phan Tich Theo Thoi Gian", presetFilters: {"view": "lctt_theo_thoi_gian"} },
      { code: "SS-SLDS-KH", name: "So sánh số lượng - doanh số bán theo thời gian (khách hàng, mặt hàng)", report: "So Sanh Ban Hang Theo Thoi Gian", presetFilters: {"axis": "customer"} },
      { code: "SS-SLDS-NV", name: "So sánh số lượng - doanh số bán theo thời gian (nhân viên, mặt hàng)", report: "So Sanh Ban Hang Theo Thoi Gian", presetFilters: {"axis": "sales_person"} },
      { code: "PT-DT-SP", name: "Phân tích doanh thu sản phẩm theo thời gian", report: "So Sanh Ban Hang Theo Thoi Gian", presetFilters: {"axis": "item"} }
    ]
  },
  {
    name: "Tổng hợp",
    items: [
      { code: "LL-MTK", name: "Lãi lỗ theo mã thống kê (tổng hợp)", report: "Lai Lo Theo Truc", presetFilters: {"axis": "statistics", "detail": 0} },
      { code: "LL-MTK-CT", name: "Lãi lỗ theo mã thống kê (chi tiết)", report: "Lai Lo Theo Truc", presetFilters: {"axis": "statistics", "detail": 1} },
      { code: "LL-DV", name: "Lãi lỗ theo đơn vị (tổng hợp)", report: "Lai Lo Theo Truc", presetFilters: {"axis": "cost_center", "detail": 0} },
      { code: "LL-DV-CT", name: "Lãi lỗ theo đơn vị (chi tiết)", report: "Lai Lo Theo Truc", presetFilters: {"axis": "cost_center", "detail": 1} },
      { code: "CP-DV", name: "Chi phí theo đơn vị", report: "Chi Phi Theo Truc", presetFilters: {"axis": "cost_center"} },
      { code: "CP-KMCP", name: "Chi phí theo khoản mục chi phí", report: "Chi Phi Theo Truc", presetFilters: {"axis": "expense_item"} },
      { code: "CP-DVKM", name: "Chi phí theo đơn vị và khoản mục chi phí", report: "Chi Phi Theo Truc", presetFilters: {"axis": "both"} },
      { code: "CP-KHL", name: "Chi phí không hợp lý", report: "Chi Phi Khong Hop Ly" },
      { code: "CTPS-DV", name: "Chi tiết phát sinh tài khoản theo đơn vị", report: "So Chi Tiet Phat Sinh Tai Khoan", presetFilters: {"axis": "cost_center"}, needsAccount: true },
      { code: "CTPS-KMCP", name: "Chi tiết phát sinh tài khoản theo khoản mục chi phí", report: "So Chi Tiet Phat Sinh Tai Khoan", presetFilters: {"axis": "expense_item"}, needsAccount: true },
      { code: "SCTPS-TK", name: "Sổ chi tiết phát sinh tài khoản", report: "So Chi Tiet Phat Sinh Tai Khoan", presetFilters: {"axis": ""}, needsAccount: true },
      { code: "THCTG-NO", name: "Bảng tổng hợp chứng từ gốc cùng loại (bên Nợ)", report: "Bang Tong Hop Chung Tu Goc Cung Loai", presetFilters: {"dr_or_cr": "no"}, needsAccount: true },
      { code: "THCTG-CO", name: "Bảng tổng hợp chứng từ gốc cùng loại (bên Có)", report: "Bang Tong Hop Chung Tu Goc Cung Loai", presetFilters: {"dr_or_cr": "co"}, needsAccount: true },
      { code: "PS-CDK", name: "Báo cáo phát sinh theo cặp định khoản", report: "Phat Sinh Theo Cap Dinh Khoan" },
      { code: "TH-TK", name: "Báo cáo tổng hợp theo tài khoản", report: "Tong Hop Theo Tai Khoan" },
      { code: "TH-MTK", name: "Báo cáo tổng hợp theo mã thống kê", report: "Tong Hop Theo Ma Thong Ke" },
      { code: "SCT-DT", name: "Sổ chi tiết tài khoản theo đối tượng", report: "So Chi Tiet Tai Khoan Theo Party", needsAccount: true },
      { code: "CNNV-HD", name: "Công nợ nhân viên theo hợp đồng (tổng hợp)", report: "Cong No Nhan Vien Theo Hop Dong", presetFilters: {"detail": 0} },
      { code: "CNNV-HD-CT", name: "Công nợ nhân viên theo hợp đồng (chi tiết)", report: "Cong No Nhan Vien Theo Hop Dong", presetFilters: {"detail": 1} },
      { code: "QT-TU-CT", name: "Tình hình quyết toán tạm ứng nhân viên theo chứng từ", report: "Quyet Toan Tam Ung Theo Chung Tu" }
    ]
  },
  {
    name: "Giá thành",
    items: [
      { code: "S36-DN", name: "Sổ chi phí sản xuất, kinh doanh (S36-DN)", report: "So Chi Phi San Xuat Kinh Doanh" },
      { code: "S36-CT", name: "Sổ chi phí SXKD theo công trình (S36-DN)", report: "So Chi Phi San Xuat Kinh Doanh", presetFilters: {"object_type": "Công trình"} },
      { code: "S36-DH", name: "Sổ chi phí SXKD theo đơn hàng (S36-DN)", report: "So Chi Phi San Xuat Kinh Doanh", presetFilters: {"object_type": "Đơn hàng"} },
      { code: "S36-HD", name: "Sổ chi phí SXKD theo hợp đồng (S36-DN)", report: "So Chi Phi San Xuat Kinh Doanh", presetFilters: {"object_type": "Hợp đồng"} },
      { code: "S37-YT", name: "Thẻ tính giá thành — theo yếu tố chi phí (S37-DN)", report: "The Tinh Gia Thanh", presetFilters: {"view": "yeu_to"} },
      { code: "S37-KM", name: "Thẻ tính giá thành — theo khoản mục chi phí (S37-DN)", report: "The Tinh Gia Thanh", presetFilters: {"view": "khoan_muc"} },
      { code: "BKPNX-DT", name: "Bảng kê phiếu nhập, xuất theo đối tượng THCP", report: "Bang Ke Phieu Nhap Xuat Theo Doi Tuong" },
      { code: "BKPNX-CT", name: "Bảng kê phiếu nhập, xuất theo công trình", report: "Bang Ke Phieu Nhap Xuat Theo Doi Tuong", presetFilters: {"object_type": "Công trình"} },
      { code: "BKPNX-DH", name: "Bảng kê phiếu nhập, xuất theo đơn hàng", report: "Bang Ke Phieu Nhap Xuat Theo Doi Tuong", presetFilters: {"object_type": "Đơn hàng"} },
      { code: "BKPNX-HD", name: "Bảng kê phiếu nhập, xuất theo hợp đồng", report: "Bang Ke Phieu Nhap Xuat Theo Doi Tuong", presetFilters: {"object_type": "Hợp đồng"} },
      { code: "SCTTK-DT", name: "Sổ chi tiết tài khoản theo đối tượng THCP", report: "So Chi Tiet Tai Khoan Theo Doi Tuong" },
      { code: "SCTTK-DT-KM", name: "Sổ chi tiết tài khoản theo đối tượng THCP và khoản mục CP", report: "So Chi Tiet Tai Khoan Theo Doi Tuong", presetFilters: {"group_by_kmcp": 1} },
      { code: "SCTTK-CT", name: "Sổ chi tiết tài khoản theo công trình", report: "So Chi Tiet Tai Khoan Theo Doi Tuong", presetFilters: {"object_type": "Công trình"} },
      { code: "SCTTK-CT-KM", name: "Sổ chi tiết tài khoản theo công trình và khoản mục CP", report: "So Chi Tiet Tai Khoan Theo Doi Tuong", presetFilters: {"object_type": "Công trình", "group_by_kmcp": 1} },
      { code: "SCTTK-DH", name: "Sổ chi tiết tài khoản theo đơn hàng", report: "So Chi Tiet Tai Khoan Theo Doi Tuong", presetFilters: {"object_type": "Đơn hàng"} },
      { code: "SCTTK-DH-KM", name: "Sổ chi tiết tài khoản theo đơn hàng và khoản mục CP", report: "So Chi Tiet Tai Khoan Theo Doi Tuong", presetFilters: {"object_type": "Đơn hàng", "group_by_kmcp": 1} },
      { code: "SCTTK-HD", name: "Sổ chi tiết tài khoản theo hợp đồng", report: "So Chi Tiet Tai Khoan Theo Doi Tuong", presetFilters: {"object_type": "Hợp đồng"} },
      { code: "SCTTK-HD-KM", name: "Sổ chi tiết tài khoản theo hợp đồng và khoản mục CP", report: "So Chi Tiet Tai Khoan Theo Doi Tuong", presetFilters: {"object_type": "Hợp đồng", "group_by_kmcp": 1} },
      { code: "THCP-DT", name: "Tổng hợp chi phí SXKD theo đối tượng THCP", report: "Tong Hop Chi Phi Theo Doi Tuong" },
      { code: "THCP-CT", name: "Tổng hợp chi phí SXKD theo công trình", report: "Tong Hop Chi Phi Theo Doi Tuong", presetFilters: {"object_type": "Công trình"} },
      { code: "THCP-DH", name: "Tổng hợp chi phí SXKD theo đơn hàng", report: "Tong Hop Chi Phi Theo Doi Tuong", presetFilters: {"object_type": "Đơn hàng"} },
      { code: "THCP-HD", name: "Tổng hợp chi phí SXKD theo hợp đồng", report: "Tong Hop Chi Phi Theo Doi Tuong", presetFilters: {"object_type": "Hợp đồng"} },
      { code: "THNXK-DT", name: "Tổng hợp nhập xuất kho theo đối tượng THCP", report: "Tong Hop Nhap Xuat Kho Theo Doi Tuong" },
      { code: "THNXK-CT", name: "Tổng hợp nhập xuất kho theo công trình", report: "Tong Hop Nhap Xuat Kho Theo Doi Tuong", presetFilters: {"object_type": "Công trình"} },
      { code: "THNXK-DH", name: "Tổng hợp nhập xuất kho theo đơn hàng", report: "Tong Hop Nhap Xuat Kho Theo Doi Tuong", presetFilters: {"object_type": "Đơn hàng"} },
      { code: "THNXK-HD", name: "Tổng hợp nhập xuất kho theo hợp đồng", report: "Tong Hop Nhap Xuat Kho Theo Doi Tuong", presetFilters: {"object_type": "Hợp đồng"} },
      { code: "BTGT", name: "Bảng tính giá thành (theo kỳ tính giá thành)", report: "Bang Tinh Gia Thanh" },
      { code: "LLCT-TH", name: "Tổng hợp lãi lỗ theo công trình (mẫu ngang)", report: "Lai Lo Theo Cong Trinh", presetFilters: {"layout": "ngang", "object_type": "Công trình"} },
      { code: "LLCT-DOC", name: "Tổng hợp lãi lỗ theo công trình (mẫu dọc)", report: "Lai Lo Theo Cong Trinh", presetFilters: {"layout": "doc", "object_type": "Công trình"} },
      { code: "LLCT-CT", name: "Chi tiết lãi lỗ theo công trình (theo tài khoản)", report: "Lai Lo Theo Cong Trinh", presetFilters: {"layout": "ngang", "detail": 1, "object_type": "Công trình"} },
      { code: "LKCPC", name: "Liệt kê chứng từ chi phí chung theo kỳ tính giá thành", report: "Liet Ke Chung Tu Chi Phi Chung" },
      { code: "SSDT-CT", name: "So sánh chi phí dự toán và thực tế công trình", report: "So Sanh Du Toan Thuc Te Cong Trinh", presetFilters: {"axis": "project"} }
    ]
  },
  {
    name: "Kho",
    items: [
      { code: "THTK-NK", name: "Tồn kho trên nhiều kho (bảng chéo)", report: "Ton Kho Nhieu Kho Cheo" },
      { code: "NXT-NK", name: "Nhập xuất tồn trên nhiều kho", report: "Nhap Xuat Ton Nhieu Kho" },
      { code: "THTK-NVT", name: "Tổng hợp tồn kho theo nhóm vật tư hàng hóa", report: "Tong Hop Ton Kho Theo Nhom" },
      { code: "TK-DVT", name: "Tồn kho theo đơn vị tính (quy đổi)", report: "Ton Kho Theo Don Vi Tinh" },
      { code: "S-CKNB", name: "Sổ chuyển kho nội bộ", report: "So Chuyen Kho Noi Bo" },
      { code: "TK-CTNC", name: "Tồn theo chứng từ nhập chưa chuyển kho (ước FIFO)", report: "Ton Theo Chung Tu Nhap Chua Chuyen" },
      { code: "DC-KTTK", name: "Đối chiếu nhập xuất giữa kế toán và thủ kho", report: "Doi Chieu Nhap Xuat Ke Toan Thu Kho" },
      { code: "DC-LRTD", name: "Đối chiếu lắp ráp / tháo dỡ", report: "Doi Chieu Lap Rap Thao Do" },
      { code: "THXK-LSX", name: "Tổng hợp xuất kho theo lệnh sản xuất", report: "Tong Hop Xuat Kho Theo Lenh San Xuat", presetFilters: {"flow": "consumption"} },
      { code: "TDSX", name: "Tiến độ sản xuất", report: "Tien Do San Xuat" },
      { code: "DC-NXK-CN", name: "Đối chiếu nhập xuất kho giữa chi nhánh", report: "Doi Chieu NXK Giua Chi Nhanh", noCompanyFilter: true }
    ]
  },
  {
    name: "Công nợ phải thu",
    items: [
      { code: "CNPT-NKH", name: "Tổng hợp công nợ phải thu theo nhóm khách hàng", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "customer_group"} },
      { code: "CNPT-MH", name: "Tổng hợp công nợ phải thu theo mặt hàng", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "item"} },
      { code: "CNPT-MH-CT", name: "Chi tiết công nợ phải thu theo mặt hàng", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "item", "detail": 1} },
      { code: "CNPT-HD", name: "Tổng hợp công nợ phải thu theo hóa đơn", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "invoice"} },
      { code: "CNPT-NV", name: "Tổng hợp công nợ phải thu theo nhân viên bán hàng", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "sales_person"} },
      { code: "CNPT-NV-CT", name: "Chi tiết công nợ phải thu theo nhân viên bán hàng", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "sales_person", "detail": 1} },
      { code: "CNPT-DDH", name: "Tổng hợp công nợ phải thu theo đơn đặt hàng", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "sales_order"} },
      { code: "CNPT-DDH-CT", name: "Chi tiết công nợ phải thu theo đơn đặt hàng", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "sales_order", "detail": 1} },
      { code: "CNPT-CTR", name: "Tổng hợp công nợ phải thu theo công trình", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "project"} },
      { code: "CNPT-CTR-CT", name: "Chi tiết công nợ phải thu theo công trình", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "project", "detail": 1} },
      { code: "CNPT-DVKD", name: "Tổng hợp công nợ phải thu theo đơn vị kinh doanh", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "territory"} },
      { code: "CNPT-GT-CT", name: "Chi tiết công nợ phải thu theo khoản giảm trừ", report: "Cong No Phai Thu Theo Truc", presetFilters: {"axis": "customer", "detail": 1, "giam_tru": 1}, needsParty: true, partyType: "Customer", partyKey: "customer" },
      { code: "CNPT-TN-CT", name: "Chi tiết công nợ phải thu theo tuổi nợ", report: "Chi Tiet Cong No Phai Thu Theo Tuoi No", needsParty: true, partyType: "Customer", partyKey: "customer" },
      { code: "THTT-KH", name: "Tổng hợp thanh toán công nợ khách hàng", report: "Tong Hop Thanh Toan Cong No Khach Hang", needsParty: true, partyType: "Customer", partyKey: "customer" },
      { code: "NTT-KH", name: "Báo cáo ngày thanh toán theo khách hàng", report: "Tong Hop Thanh Toan Cong No Khach Hang", needsParty: true, partyType: "Customer", partyKey: "customer" },
      { code: "TB-CN", name: "Thông báo công nợ", report: "Thong Bao Cong No", presetFilters: {"mau": "thong_bao"}, needsParty: true, partyType: "Customer", partyKey: "customer", partyReqd: true },
      { code: "TB-CN2", name: "Thông báo công nợ (Mẫu 2)", report: "Thong Bao Cong No", presetFilters: {"mau": "thong_bao_2"}, needsParty: true, partyType: "Customer", partyKey: "customer", partyReqd: true },
      { code: "GDN-TT", name: "Giấy đề nghị thanh toán công nợ", report: "Thong Bao Cong No", presetFilters: {"mau": "de_nghi"}, needsParty: true, partyType: "Customer", partyKey: "customer", partyReqd: true },
      { code: "BBDC-PT", name: "Biên bản đối chiếu công nợ phải thu", report: "Bien Ban Doi Chieu Cong No Phai Thu", needsParty: true, partyType: "Customer", partyKey: "customer", partyReqd: true }
    ]
  },
  {
    name: "Công nợ phải trả",
    items: [
      { code: "THCN-PTR-MH", name: "Tổng hợp công nợ phải trả theo mặt hàng", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "item", "detail": 0} },
      { code: "CTCN-PTR-MH", name: "Chi tiết công nợ phải trả theo mặt hàng", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "item", "detail": 1} },
      { code: "THCN-PTR-HD", name: "Tổng hợp công nợ phải trả theo hóa đơn", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "invoice", "detail": 0} },
      { code: "CTCN-PTR-HD", name: "Chi tiết công nợ phải trả theo hóa đơn", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "invoice", "detail": 1} },
      { code: "THCN-PTR-NVM", name: "Tổng hợp công nợ phải trả theo nhân viên mua hàng", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "owner", "detail": 0} },
      { code: "CTCN-PTR-NVM", name: "Chi tiết công nợ phải trả theo nhân viên mua hàng", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "owner", "detail": 1} },
      { code: "THCN-PTR-DMH", name: "Tổng hợp công nợ phải trả theo đơn mua hàng", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "purchase_order", "detail": 0} },
      { code: "CTCN-PTR-DMH", name: "Chi tiết công nợ phải trả theo đơn mua hàng", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "purchase_order", "detail": 1} },
      { code: "THCN-PTR-HDM", name: "Tổng hợp công nợ phải trả theo hợp đồng mua", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "blanket_order", "detail": 0} },
      { code: "CTCN-PTR-HDM", name: "Chi tiết công nợ phải trả theo hợp đồng mua", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "blanket_order", "detail": 1} },
      { code: "THCN-PTR-CTR", name: "Tổng hợp công nợ phải trả theo công trình", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "project", "detail": 0} },
      { code: "CTCN-PTR-CTR", name: "Chi tiết công nợ phải trả theo công trình", report: "Cong No Phai Tra Theo Truc", presetFilters: {"axis": "project", "detail": 1} },
      { code: "CTCN-PTR-TN", name: "Chi tiết công nợ phải trả theo tuổi nợ", report: "Chi Tiet Cong No Phai Tra Theo Tuoi No", needsParty: true, partyType: "Supplier", partyKey: "supplier" },
      { code: "TBCN-NCC", name: "Thông báo công nợ với nhà cung cấp", report: "Thong Bao Cong No NCC", needsParty: true, partyType: "Supplier", partyKey: "supplier", partyRequired: true },
      { code: "BBDC-PTR", name: "Biên bản đối chiếu và xác nhận công nợ phải trả", report: "Bien Ban Doi Chieu Cong No Phai Tra", needsParty: true, partyType: "Supplier", partyKey: "supplier", partyRequired: true },
      { code: "DCTT-PTR", name: "Đối chiếu chi tiết công nợ phải trả với chi tiết thanh toán", report: "Doi Chieu Cong No Thanh Toan", presetFilters: {"party_type": "Supplier"}, needsParty: true, partyType: "Supplier", partyKey: "party" },
      { code: "DCTT-PT", name: "Đối chiếu chi tiết công nợ phải thu với chi tiết thanh toán", report: "Doi Chieu Cong No Thanh Toan", presetFilters: {"party_type": "Customer"}, needsParty: true, partyType: "Customer", partyKey: "party" }
    ]
  },
  {
    name: "Tiền lương",
    items: [
      { code: "BTL-CD", name: "Bảng tổng hợp thanh toán tiền lương (bảng lương cố định)", report: "Bang Tong Hop Thanh Toan Luong" },
      { code: "BTL-TG", name: "Bảng tổng hợp thanh toán tiền lương (bảng lương thời gian)", report: "Bang Tong Hop Thanh Toan Luong" },
      { code: "TH-LNV", name: "Báo cáo tổng hợp lương nhân viên", report: "Tong Hop Luong Nhan Vien" }
    ]
  },
  {
    name: "Ngân sách",
    items: [
      { code: "NS-TH", name: "Tình hình thực hiện ngân sách", report: "Tinh Hinh Thuc Hien Ngan Sach", presetFilters: {"scope": "all"} },
      { code: "NS-DT", name: "Tình hình thực hiện doanh thu so với kế hoạch", report: "Tinh Hinh Thuc Hien Ngan Sach", presetFilters: {"scope": "revenue"} },
      { code: "NS-CP", name: "Tình hình chi phí thực tế so với kế hoạch", report: "Tinh Hinh Thuc Hien Ngan Sach", presetFilters: {"scope": "expense"} }
    ]
  }
]

export function findReport(code) {
  for (const g of REPORT_GROUPS) {
    const it = g.items.find((i) => i.code === code)
    if (it) return it
  }
  return null
}

// bỏ dấu tiếng Việt để tìm kiếm (port từ this.norm của design)
export function norm(s) {
  return String(s || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd')
}
