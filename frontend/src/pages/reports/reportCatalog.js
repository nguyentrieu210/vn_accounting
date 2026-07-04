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
    ]
  },
  {
    name: 'Phân tích',
    items: [
      // Cac Chi So Tai Chinh: company + from + to, có cột "Tiêu chuẩn" (benchmark)
      { code: 'CSTC', name: 'Bảng chỉ số tài chính', report: 'Cac Chi So Tai Chinh' },
      // Lãi lỗ theo từng hóa đơn bán hàng: doanh thu 511 − giá vốn 632
      { code: 'LL-HD', name: 'Lãi lỗ theo hóa đơn bán hàng', report: 'Lai Lo Theo Hoa Don Ban Hang' }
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
