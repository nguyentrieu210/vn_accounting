// reportCatalog.js — danh sách nhóm báo cáo (tên + mã Thông tư) port từ design bcData()
// item có `report` = tên Report thật trong Frappe (wire runReport); không có → disabled "sắp có"
// Filter đối chiếu với định nghĩa thật vn_accounting/vn_accounting/report/*/*.js:
//   needsAccount   — report có filter `account` (reqd): So Cai Tai Khoan, So Quy Tien Mat
//   accountNumberLike — giới hạn danh sách tài khoản (S07: TK quỹ 111%)
//   asOfOnly       — report chỉ có filter `to_date` (B01 DN không nhận from_date)

export const REPORT_GROUPS = [
  {
    name: 'Tiền mặt, tiền gửi',
    items: [
      { code: 'S03a1-DN', name: 'Sổ nhật ký thu tiền' },
      { code: 'S03a2-DN', name: 'Sổ nhật ký chi tiền' },
      // So Quy Tien Mat.js: filter account reqd, get_query account_number like '111%'
      { code: 'S07-DN', name: 'Sổ quỹ tiền mặt', report: 'So Quy Tien Mat', needsAccount: true, accountNumberLike: '111%' },
      { code: 'S08-DN', name: 'Sổ tiền gửi ngân hàng' }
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
      { code: 'B03-DN', name: 'Báo cáo lưu chuyển tiền tệ' }
    ]
  },
  {
    name: 'Công nợ',
    items: [
      { code: 'S31-DN', name: 'Sổ chi tiết công nợ phải thu' },
      { code: 'S32-DN', name: 'Sổ chi tiết công nợ phải trả' }
    ]
  },
  {
    name: 'Kho, hóa đơn, thuế',
    items: [
      { code: 'S12-DN', name: 'Thẻ kho' },
      { code: 'BKHD', name: 'Bảng kê hóa đơn bán ra' },
      { code: '01/GTGT', name: 'Tờ khai thuế GTGT' }
    ]
  },
  {
    name: 'Phân tích',
    items: [{ code: 'CSTC', name: 'Bảng chỉ số tài chính' }]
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
