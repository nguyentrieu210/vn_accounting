// masterConfig.js — cấu hình 29 danh mục của hub 07 Danh mục (nhãn/cột/map field = config tĩnh hợp lệ)
// Doctype thật trên site: gọi qua /api/resource; item không có doctype tương ứng → dt: null (empty state thật)
import { getList } from '../../api.js'

// Company hiện hành: theo topbar (localStorage toka-company), fallback company đầu tiên trên site
export async function resolveCompany() {
  const cached = localStorage.getItem('toka-company')
  if (cached) return cached
  const rows = await getList('Company', {}, ['name'], 1)
  return (rows && rows[0] && rows[0].name) || ''
}

// fmt — copy nguyên từ design (dấu chấm ngăn cách nghìn, số âm bọc ngoặc)
export function fmt(n) {
  const v = Number(n) || 0
  const neg = v < 0
  const s = Math.round(Math.abs(v))
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}

const ST_DEFAULT = { on: 'Đang sử dụng', off: 'Ngừng theo dõi' }

// Nhóm hub — đúng cấu trúc design (dmGroups); count được thay bằng đếm thật lúc runtime
export const HUB_GROUPS = [
  { name: 'Đối tượng', items: ['Khách hàng', 'Nhà cung cấp', 'Nhân viên'] },
  { name: 'Vật tư, hàng hóa', items: ['Hàng hóa, dịch vụ', 'Kho', 'Đơn vị tính'] },
  { name: 'Tài chính, kế toán', items: ['Hệ thống tài khoản', 'Khoản mục chi phí', 'Mục thu / chi'] },
  { name: 'Ngân hàng, tiền tệ', items: ['Tài khoản ngân hàng', 'Loại tiền'] },
  { name: 'Tổ chức, dự án', items: ['Phòng ban', 'Công trình, dự án', 'Hợp đồng'] },
  { name: 'Khác', items: ['Đối tượng tập hợp chi phí', 'Mã thống kê'] }
]

// Map danh mục generic → doctype thật + cột hiển thị + map row → cells
// map(r) trả { code, cells: [..sau cột mã..], active: true/false/null (null = không có cột trạng thái) }
export const GENERIC_TYPES = {
  'Nhân viên': {
    label: 'Nhân viên',
    addLabel: 'Thêm nhân viên',
    doctype: 'Employee',
    fields: ['name', 'employee_name', 'designation', 'department', 'status'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên nhân viên' }, { label: 'Chức danh' }, { label: 'Phòng ban' }, { label: 'Trạng thái' }],
    st: { on: 'Đang làm việc', off: 'Đã nghỉ' },
    map: (r) => ({ code: r.name, cells: [r.employee_name || r.name, r.designation || '—', r.department || '—'], active: r.status === 'Active' })
  },
  Kho: {
    label: 'Kho',
    addLabel: 'Thêm kho',
    doctype: 'Warehouse',
    fields: ['name', 'warehouse_name', 'warehouse_type', 'is_group', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên kho' }, { label: 'Loại kho' }, { label: 'Cấp' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.warehouse_name || r.name, r.warehouse_type || '—', r.is_group ? 'Nhóm kho' : 'Kho chi tiết'], active: !r.disabled })
  },
  'Đơn vị tính': {
    label: 'Đơn vị tính',
    addLabel: 'Thêm đơn vị tính',
    doctype: 'UOM',
    fields: ['name', 'uom_name', 'must_be_whole_number', 'enabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên đơn vị tính' }, { label: 'Chỉ nhận số nguyên' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.uom_name || r.name, r.must_be_whole_number ? 'Có' : 'Không'], active: !!r.enabled })
  },
  'Hệ thống tài khoản': {
    label: 'Hệ thống tài khoản',
    addLabel: 'Thêm tài khoản',
    doctype: 'Account',
    fields: ['name', 'account_number', 'account_name', 'root_type', 'is_group', 'disabled'],
    order_by: 'account_number asc, name asc',
    limit: 300,
    cols: [{ label: 'Số hiệu' }, { label: 'Tên tài khoản' }, { label: 'Loại' }, { label: 'Cấp' }, { label: 'Trạng thái' }],
    st: { on: 'Đang sử dụng', off: 'Ngừng sử dụng' },
    map: (r) => ({
      code: r.account_number || r.name,
      cells: [
        r.account_name || r.name,
        { Asset: 'Tài sản', Liability: 'Nợ phải trả', Income: 'Doanh thu', Expense: 'Chi phí', Equity: 'Vốn chủ sở hữu' }[r.root_type] || r.root_type || '—',
        r.is_group ? 'Tổng hợp' : 'Chi tiết'
      ],
      active: !r.disabled
    })
  },
  'Khoản mục chi phí': {
    label: 'Khoản mục chi phí',
    addLabel: 'Thêm khoản mục',
    doctype: 'Vietnam Expense Item',
    fields: ['name', 'item_name', 'parent_expense_item', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên khoản mục' }, { label: 'Khoản mục cha' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.item_name || r.name, r.parent_expense_item || '—'], active: !r.disabled })
  },
  // Chưa có doctype tương ứng trên site — hiển thị empty state thật, không mở bảng giả
  'Mục thu / chi': { label: 'Mục thu / chi', doctype: null },
  'Tài khoản ngân hàng': {
    label: 'Tài khoản ngân hàng',
    addLabel: 'Thêm tài khoản NH',
    doctype: 'Bank Account',
    fields: ['name', 'account_name', 'bank', 'bank_account_no', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên tài khoản' }, { label: 'Ngân hàng' }, { label: 'Số tài khoản' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.account_name || r.name, r.bank || '—', r.bank_account_no || '—'], active: !r.disabled })
  },
  'Loại tiền': {
    label: 'Loại tiền',
    addLabel: 'Thêm loại tiền',
    doctype: 'Currency',
    fields: ['name', 'currency_name', 'symbol', 'enabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên loại tiền' }, { label: 'Ký hiệu' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.currency_name || r.name, r.symbol || '—'], active: !!r.enabled })
  },
  'Phòng ban': {
    label: 'Phòng ban',
    addLabel: 'Thêm phòng ban',
    doctype: 'Department',
    fields: ['name', 'department_name', 'company', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên phòng ban' }, { label: 'Công ty' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.department_name || r.name, r.company || '—'], active: !r.disabled })
  },
  'Công trình, dự án': {
    label: 'Công trình, dự án',
    addLabel: 'Thêm dự án',
    doctype: 'Project',
    fields: ['name', 'project_name', 'status', 'company'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên công trình, dự án' }, { label: 'Công ty' }, { label: 'Trạng thái' }],
    st: { on: 'Đang thực hiện', off: 'Đã đóng' },
    map: (r) => ({ code: r.name, cells: [r.project_name || r.name, r.company || '—'], active: r.status === 'Open' })
  },
  'Hợp đồng': {
    label: 'Hợp đồng',
    addLabel: 'Thêm hợp đồng',
    doctype: 'Contract',
    fields: ['name', 'party_name', 'start_date', 'end_date', 'status'],
    order_by: 'modified desc',
    cols: [{ label: 'Mã' }, { label: 'Đối tác' }, { label: 'Từ ngày' }, { label: 'Đến ngày' }, { label: 'Trạng thái' }],
    st: { on: 'Hiệu lực', off: 'Chưa ký / hết hiệu lực' },
    map: (r) => ({ code: r.name, cells: [r.party_name || '—', r.start_date || '—', r.end_date || '—'], active: r.status === 'Active' })
  },
  'Đối tượng tập hợp chi phí': {
    label: 'Đối tượng tập hợp chi phí',
    addLabel: 'Thêm đối tượng',
    doctype: 'Vietnam Cost Object',
    fields: ['name', 'object_name', 'object_type', 'company', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên đối tượng' }, { label: 'Loại đối tượng' }, { label: 'Công ty' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.object_name || r.name, r.object_type || '—', r.company || '—'], active: !r.disabled })
  },
  'Mã thống kê': {
    label: 'Mã thống kê',
    addLabel: 'Thêm mã thống kê',
    doctype: 'Vietnam Statistic Code',
    fields: ['name', 'statistic_name', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên mã thống kê' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.statistic_name || r.name], active: !r.disabled })
  }
}

// Doctype để đếm bản ghi thật trên hub — gồm cả 3 danh mục có trang riêng
export const COUNT_DOCTYPES = {
  'Khách hàng': 'Customer',
  'Nhà cung cấp': 'Supplier',
  'Hàng hóa, dịch vụ': 'Item'
}
for (const [name, cfg] of Object.entries(GENERIC_TYPES)) {
  if (cfg.doctype) COUNT_DOCTYPES[name] = cfg.doctype
}
