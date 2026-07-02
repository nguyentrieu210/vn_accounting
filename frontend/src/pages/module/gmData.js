// gmData.js — CẤU HÌNH TĨNH màn 19 "Module nghiệp vụ" (data-driven), layout port từ design
// (Toka Kế Toán.dc.html — gmCellT/N/B dòng 4207-4216). Chỉ còn nhãn/tab/cột/cell-helper —
// toàn bộ SỐ LIỆU (metrics + rows) lấy thật qua gmLoaders.js; helper format ở src/lib/format.js.
import { fmt } from '../../lib/format.js'

// Map slug route /module/:name (nav.js) → key cấu hình
export const GM_KEY_BY_SLUG = {
  kho: 'inventory',
  'cong-cu-dung-cu': 'tools',
  'tai-san-co-dinh': 'assets',
  'tien-luong': 'payroll',
  'gia-thanh': 'costing',
  'ngan-sach': 'budget'
}

// ---- cell helpers (design gmCellT / gmCellN / gmCellB) ----
export function cellT(t, o) {
  o = o || {}
  return { isText: true, t: String(t), al: o.al || 'left', cl: o.cl || 'var(--text)', fw: o.fw || 400, mw: o.mw || 400 }
}
export function cellN(n, o) {
  o = o || {}
  return { isText: true, t: typeof n === 'number' ? fmt(n) : String(n), al: 'right', cl: o.cl || 'var(--text)', fw: o.fw || 500, mw: 200 }
}
export function cellB(kind, label) {
  const m = {
    success: ['var(--success-soft)', 'var(--success)'],
    warning: ['var(--warning-soft)', 'var(--warning)'],
    danger: ['var(--danger-soft)', 'var(--danger)'],
    gray: ['var(--gray-soft)', 'var(--muted)'],
    locked: ['var(--locked-soft)', 'var(--locked)']
  }[kind]
  return { isBadge: true, t: label, bg: m[0], bcl: m[1], al: 'left', cl: 'var(--text)', fw: 400, mw: 220 }
}

// ---- cấu hình tĩnh từng module (nhãn, tab, cột — KHÔNG chứa số liệu) ----
export const GM_CONFIG = {
  inventory: {
    tab: 'Tồn kho hiện thời',
    note: 'Giá xuất Bình quân tức thời · mẫu in 01-VT, 02-VT',
    cta: 'Nhập / Xuất kho',
    ctaMsg: 'Màn hình Nhập / Xuất kho thuộc giai đoạn sau — tạm nhập chứng từ qua Nhập từ Excel hoặc Frappe Desk',
    foot: 'Tồn kho âm bị chặn theo thiết lập "Xuất kho vượt tồn" (mức: Chặn)',
    cols: [
      { label: 'Mã hàng', al: 'left', w: 110 },
      { label: 'Tên hàng', al: 'left', w: 280 },
      { label: 'Kho', al: 'left', w: 130 },
      { label: 'ĐVT', al: 'left', w: 70 },
      { label: 'SL tồn', al: 'right', w: 100 },
      { label: 'Đơn giá BQ', al: 'right', w: 120 },
      { label: 'Giá trị tồn', al: 'right', w: 130 }
    ],
    emptyTitle: 'Chưa có tồn kho',
    emptyText: 'Nhập chứng từ mua hàng hoặc số dư tồn kho ban đầu để bắt đầu theo dõi.'
  },
  tools: {
    tab: 'Danh sách CCDC',
    note: 'Phân bổ chi phí trả trước · TK 242',
    cta: 'Ghi tăng CCDC',
    ctaMsg: 'Ghi tăng CCDC — form khai báo thuộc giai đoạn sau, tạm tạo qua Frappe Desk (Vietnam Tool and Supplies)',
    foot: 'Bút toán phân bổ tự động sinh vào cuối tháng — Nợ 642 / Có 242',
    cols: [
      { label: 'Mã', al: 'left', w: 110 },
      { label: 'Tên CCDC', al: 'left', w: 260 },
      { label: 'Ngày ghi tăng', al: 'left', w: 104 },
      { label: 'Nguyên giá', al: 'right', w: 110 },
      { label: 'Đã phân bổ', al: 'right', w: 110 },
      { label: 'Còn lại', al: 'right', w: 110 },
      { label: 'Kỳ còn', al: 'right', w: 70 },
      { label: 'Trạng thái', al: 'left', w: 130 }
    ],
    emptyTitle: 'Chưa có công cụ dụng cụ',
    emptyText: 'Ghi tăng CCDC đầu tiên để hệ thống tự sinh lịch phân bổ hàng kỳ.'
  },
  assets: {
    tab: 'Danh sách tài sản',
    note: 'Khấu hao đường thẳng · TK 214',
    cta: 'Ghi tăng tài sản',
    ctaMsg: 'Ghi tăng TSCĐ — form khai báo thuộc giai đoạn sau, tạm tạo qua Frappe Desk (Asset)',
    foot: 'Khấu hao tự động sinh cuối tháng — Nợ 642/641 · Có 214 · có biên bản kiểm kê tài sản định kỳ',
    cols: [
      { label: 'Mã', al: 'left', w: 110 },
      { label: 'Tên tài sản', al: 'left', w: 280 },
      { label: 'Ngày ghi tăng', al: 'left', w: 104 },
      { label: 'Nguyên giá', al: 'right', w: 124 },
      { label: 'Hao mòn lũy kế', al: 'right', w: 124 },
      { label: 'Giá trị còn lại', al: 'right', w: 124 },
      { label: 'Trạng thái', al: 'left', w: 130 }
    ],
    emptyTitle: 'Chưa có tài sản cố định',
    emptyText: 'Ghi tăng tài sản đầu tiên để theo dõi nguyên giá và khấu hao hàng tháng.'
  },
  budget: {
    tab: 'Ngân sách',
    note: 'So sánh ngân sách — thực tế · cảnh báo khi vượt',
    cta: 'Lập ngân sách',
    ctaMsg: 'Form lập ngân sách thuộc giai đoạn sau — tạm tạo qua Frappe Desk (Budget)',
    foot: 'Vượt ngân sách cảnh báo khi Cất chứng từ chi — cấu hình tại Thiết lập / Cảnh báo nghiệp vụ',
    cols: [
      { label: 'Mã ngân sách', al: 'left', w: 190 },
      { label: 'Năm tài chính', al: 'left', w: 110 },
      { label: 'Áp theo', al: 'left', w: 130 },
      { label: 'Đối tượng', al: 'left', w: 240 },
      { label: 'Trạng thái', al: 'left', w: 130 }
    ],
    emptyTitle: 'Chưa lập ngân sách',
    emptyText: 'Tạo Budget đầu tiên để kiểm soát chi tiêu theo khoản mục / trung tâm chi phí.'
  },
  payroll: {
    inactive: true,
    tab: 'Bảng lương',
    note: 'Lương — BHXH — thuế TNCN',
    cta: 'Tính lương',
    inactiveText:
      'Phân hệ Tiền lương chưa kích hoạt — backend chưa có doctype bảng lương. Tính năng sẽ mở khi phân hệ được bổ sung ở giai đoạn sau.'
  },
  costing: {
    inactive: true,
    tab: 'Kỳ tính giá thành',
    note: 'Đối tượng tập hợp chi phí: công trình lắp đặt',
    cta: 'Tính giá thành',
    inactiveText:
      'Phân hệ Giá thành chưa kích hoạt — backend chưa có doctype kỳ tính giá thành. Tính năng sẽ mở khi phân hệ được bổ sung ở giai đoạn sau.'
  }
}
