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

// Nhóm hub — tổ chức 1:1 theo cây Danh mục MISA (Đối tượng / Vật tư hàng hóa /
// Tài khoản / Chi phí / Ngân hàng / Cơ cấu tổ chức / Tài sản / Khác);
// count được thay bằng đếm thật lúc runtime.
// MISA có thêm: Loại CCDC (chưa có doctype phân loại — sổ CCDC là Vietnam Tool
// and Supplies, hiện empty state thật), Tiền lương/Thuế TTĐB-tài nguyên nằm ở
// phân hệ riêng, TK kết chuyển/TK ngầm định thiết lập trong màn nghiệp vụ.
export const HUB_GROUPS = [
  { name: 'Đối tượng', items: ['Khách hàng', 'Nhà cung cấp', 'Nhân viên', 'Nhóm khách hàng', 'Nhóm nhà cung cấp'] },
  { name: 'Vật tư, hàng hóa', items: ['Hàng hóa, dịch vụ', 'Nhóm vật tư hàng hóa', 'Kho', 'Đơn vị tính'] },
  { name: 'Tài khoản', items: ['Hệ thống tài khoản'] },
  { name: 'Chi phí', items: ['Khoản mục chi phí', 'Đối tượng tập hợp chi phí', 'Công trình, dự án', 'Loại công trình'] },
  { name: 'Ngân hàng', items: ['Ngân hàng', 'Tài khoản ngân hàng'] },
  { name: 'Cơ cấu tổ chức', items: ['Phòng ban'] },
  { name: 'Tài sản', items: ['Loại tài sản cố định', 'Loại công cụ dụng cụ'] },
  { name: 'Khác', items: ['Điều khoản thanh toán', 'Loại tiền', 'Mã thống kê', 'Mục thu / chi', 'Hợp đồng'] }
]

// Map danh mục generic → doctype thật + cột hiển thị + map row → cells
// map(r) trả { code, cells: [..sau cột mã..], active: true/false/null (null = không có cột trạng thái) }
//
// form (tùy chọn) — thêm/sửa NGAY TRONG SPA (side panel, không mở Frappe desk):
//   fields: [{ key, label, type: 'text'|'check'|'select', options, required, lockOnEdit, from, default, placeholder }]
//     - from: field lấy giá trị prefill khi sửa (mặc định = key; 'name' cho field autoname)
//     - lockOnEdit: không cho sửa (field cấu thành tên bản ghi — đổi = rename, làm trên desk)
//   toDoc(m, ctx)   → doc insert qua /api/resource (ctx.company khi needsCompany)
//   toUpdate(m)     → data PUT khi sửa (chỉ field sửa được)
//   needsCompany    → tự resolve company hiện hành đưa vào ctx
//   prepare(m, ctx, api) → hook async chạy trước khi cất (VD: tự tạo Bank chưa có)
// Danh mục KHÔNG có form (Nhân viên/Hệ thống tài khoản/Hợp đồng — nhiều field bắt
// buộc/cây TK/điều khoản) giữ fallback mở form hệ thống như cũ.
export const GENERIC_TYPES = {
  'Nhân viên': {
    label: 'Nhân viên',
    addLabel: 'Thêm nhân viên',
    doctype: 'Employee',
    fields: ['name', 'employee_name', 'designation', 'department', 'status'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên nhân viên' }, { label: 'Chức danh' }, { label: 'Phòng ban' }, { label: 'Trạng thái' }],
    st: { on: 'Đang làm việc', off: 'Đã nghỉ' },
    map: (r) => ({ code: r.name, cells: [r.employee_name || r.name, r.designation || '—', r.department || '—'], active: r.status === 'Active' }),
    // Form gọn TẠO nhân viên tối thiểu (v16 Employee bắt buộc: first_name, gender→Link Gender,
    // date_of_birth, date_of_joining, company, status). Sửa: chỉ đổi trạng thái (các field
    // cấu thành hồ sơ khóa sau khi tạo — hồ sơ nhân sự đầy đủ làm ở phân hệ HR).
    form: {
      needsCompany: true,
      fields: [
        { key: 'first_name', label: 'Tên nhân viên', required: true, lockOnEdit: true, placeholder: 'VD: Nguyễn Văn An' },
        { key: 'last_name', label: 'Họ (để trống nếu đã gộp vào tên)', lockOnEdit: true },
        {
          key: 'gender',
          label: 'Giới tính',
          type: 'select',
          default: 'Male',
          lockOnEdit: true,
          options: [
            { value: 'Male', label: 'Nam' },
            { value: 'Female', label: 'Nữ' },
            { value: 'Other', label: 'Khác' }
          ]
        },
        { key: 'date_of_birth', label: 'Ngày sinh', required: true, lockOnEdit: true, placeholder: 'YYYY-MM-DD' },
        { key: 'date_of_joining', label: 'Ngày vào làm', required: true, lockOnEdit: true, placeholder: 'YYYY-MM-DD' },
        {
          key: 'status',
          label: 'Trạng thái',
          type: 'select',
          default: 'Active',
          options: [
            { value: 'Active', label: 'Đang làm việc' },
            { value: 'Inactive', label: 'Tạm nghỉ' },
            { value: 'Left', label: 'Đã nghỉ' }
          ]
        }
      ],
      // Gender là Link bắt buộc; site sạch có thể chưa có → tự tạo (khỏi bắt người dùng rời SPA)
      prepare: async (m, ctx, api) => {
        const g = (m.gender || '').trim()
        if (!g) return
        const found = await api.getList('Gender', { name: g }, ['name'], 1)
        if (!found || !found.length) await api.insertDoc({ doctype: 'Gender', gender: g })
      },
      toDoc: (m, ctx) => ({
        doctype: 'Employee',
        first_name: (m.first_name || '').trim(),
        last_name: (m.last_name || '').trim() || undefined,
        gender: m.gender || 'Male',
        date_of_birth: m.date_of_birth,
        date_of_joining: m.date_of_joining,
        status: m.status || 'Active',
        company: ctx.company
      }),
      // Chỉ đổi trạng thái nhân viên (các field hồ sơ đã khóa lockOnEdit)
      toUpdate: (m) => ({ status: m.status || 'Active' })
    }
  },
  Kho: {
    label: 'Kho',
    addLabel: 'Thêm kho',
    doctype: 'Warehouse',
    fields: ['name', 'warehouse_name', 'warehouse_type', 'is_group', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên kho' }, { label: 'Loại kho' }, { label: 'Cấp' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.warehouse_name || r.name, r.warehouse_type || '—', r.is_group ? 'Nhóm kho' : 'Kho chi tiết'], active: !r.disabled }),
    form: {
      needsCompany: true,
      fields: [
        { key: 'warehouse_name', label: 'Tên kho', required: true, lockOnEdit: true },
        { key: 'disabled', label: 'Ngừng theo dõi', type: 'check' }
      ],
      toDoc: (m, ctx) => ({ doctype: 'Warehouse', warehouse_name: m.warehouse_name, company: ctx.company, disabled: m.disabled ? 1 : 0 }),
      toUpdate: (m) => ({ disabled: m.disabled ? 1 : 0 })
    }
  },
  'Đơn vị tính': {
    label: 'Đơn vị tính',
    addLabel: 'Thêm đơn vị tính',
    doctype: 'UOM',
    fields: ['name', 'uom_name', 'must_be_whole_number', 'enabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên đơn vị tính' }, { label: 'Chỉ nhận số nguyên' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.uom_name || r.name, r.must_be_whole_number ? 'Có' : 'Không'], active: !!r.enabled }),
    form: {
      fields: [
        { key: 'uom_name', label: 'Tên đơn vị tính', required: true, lockOnEdit: true },
        { key: 'must_be_whole_number', label: 'Chỉ nhận số nguyên (không lẻ)', type: 'check' },
        { key: 'enabled', label: 'Đang sử dụng', type: 'check', default: true }
      ],
      toDoc: (m) => ({ doctype: 'UOM', uom_name: m.uom_name, must_be_whole_number: m.must_be_whole_number ? 1 : 0, enabled: m.enabled ? 1 : 0 }),
      toUpdate: (m) => ({ must_be_whole_number: m.must_be_whole_number ? 1 : 0, enabled: m.enabled ? 1 : 0 })
    }
  },
  // ---- Nhóm KH / NCC / VTHH (tree doctype của ERPNext — sau vietnamize_masters
  // node gốc đã là "Tất cả nhóm..."; nhóm cha mặc định = node gốc thật (lft nhỏ
  // nhất) tra lúc cất nên không phụ thuộc site đã Việt hóa hay chưa) ----
  'Nhóm khách hàng': {
    label: 'Nhóm khách hàng',
    addLabel: 'Thêm nhóm KH',
    doctype: 'Customer Group',
    fields: ['name', 'customer_group_name', 'parent_customer_group', 'is_group'],
    order_by: 'lft asc',
    cols: [{ label: 'Mã' }, { label: 'Tên nhóm' }, { label: 'Nhóm cha' }, { label: 'Cấp' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.customer_group_name || r.name, r.parent_customer_group || '—', r.is_group ? 'Nhóm tổng hợp' : 'Nhóm chi tiết'], active: null }),
    form: {
      fields: [
        { key: 'customer_group_name', label: 'Tên nhóm khách hàng', required: true, lockOnEdit: true },
        { key: 'parent_customer_group', label: 'Nhóm cha (bỏ trống — tự gắn nhóm gốc)' },
        { key: 'is_group', label: 'Là nhóm tổng hợp (chứa nhóm con)', type: 'check', lockOnEdit: true }
      ],
      prepare: async (m, ctx, api) => {
        if ((m.parent_customer_group || '').trim()) return
        const roots = await api.getList('Customer Group', { is_group: 1 }, ['name'], 1, 'lft asc')
        m.parent_customer_group = roots && roots.length ? roots[0].name : ''
      },
      toDoc: (m) => ({ doctype: 'Customer Group', customer_group_name: (m.customer_group_name || '').trim(), parent_customer_group: (m.parent_customer_group || '').trim() || undefined, is_group: m.is_group ? 1 : 0 }),
      // Sửa: chỉ đổi nhóm cha (tên = rename, is_group đổi trên desk); bỏ trống → giữ nguyên
      toUpdate: (m) => {
        const p = (m.parent_customer_group || '').trim()
        return p ? { parent_customer_group: p } : {}
      }
    }
  },
  'Nhóm nhà cung cấp': {
    label: 'Nhóm nhà cung cấp',
    addLabel: 'Thêm nhóm NCC',
    doctype: 'Supplier Group',
    fields: ['name', 'supplier_group_name', 'parent_supplier_group', 'is_group'],
    order_by: 'lft asc',
    cols: [{ label: 'Mã' }, { label: 'Tên nhóm' }, { label: 'Nhóm cha' }, { label: 'Cấp' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.supplier_group_name || r.name, r.parent_supplier_group || '—', r.is_group ? 'Nhóm tổng hợp' : 'Nhóm chi tiết'], active: null }),
    form: {
      fields: [
        { key: 'supplier_group_name', label: 'Tên nhóm nhà cung cấp', required: true, lockOnEdit: true },
        { key: 'parent_supplier_group', label: 'Nhóm cha (bỏ trống — tự gắn nhóm gốc)' },
        { key: 'is_group', label: 'Là nhóm tổng hợp (chứa nhóm con)', type: 'check', lockOnEdit: true }
      ],
      prepare: async (m, ctx, api) => {
        if ((m.parent_supplier_group || '').trim()) return
        const roots = await api.getList('Supplier Group', { is_group: 1 }, ['name'], 1, 'lft asc')
        m.parent_supplier_group = roots && roots.length ? roots[0].name : ''
      },
      toDoc: (m) => ({ doctype: 'Supplier Group', supplier_group_name: (m.supplier_group_name || '').trim(), parent_supplier_group: (m.parent_supplier_group || '').trim() || undefined, is_group: m.is_group ? 1 : 0 }),
      toUpdate: (m) => {
        const p = (m.parent_supplier_group || '').trim()
        return p ? { parent_supplier_group: p } : {}
      }
    }
  },
  'Nhóm vật tư hàng hóa': {
    label: 'Nhóm vật tư hàng hóa',
    addLabel: 'Thêm nhóm VTHH',
    doctype: 'Item Group',
    fields: ['name', 'item_group_name', 'parent_item_group', 'is_group'],
    order_by: 'lft asc',
    cols: [{ label: 'Mã' }, { label: 'Tên nhóm' }, { label: 'Nhóm cha' }, { label: 'Cấp' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.item_group_name || r.name, r.parent_item_group || '—', r.is_group ? 'Nhóm tổng hợp' : 'Nhóm chi tiết'], active: null }),
    form: {
      fields: [
        { key: 'item_group_name', label: 'Tên nhóm vật tư hàng hóa', required: true, lockOnEdit: true },
        { key: 'parent_item_group', label: 'Nhóm cha (bỏ trống — tự gắn nhóm gốc)' },
        { key: 'is_group', label: 'Là nhóm tổng hợp (chứa nhóm con)', type: 'check', lockOnEdit: true }
      ],
      prepare: async (m, ctx, api) => {
        if ((m.parent_item_group || '').trim()) return
        const roots = await api.getList('Item Group', { is_group: 1 }, ['name'], 1, 'lft asc')
        m.parent_item_group = roots && roots.length ? roots[0].name : ''
      },
      toDoc: (m) => ({ doctype: 'Item Group', item_group_name: (m.item_group_name || '').trim(), parent_item_group: (m.parent_item_group || '').trim() || undefined, is_group: m.is_group ? 1 : 0 }),
      toUpdate: (m) => {
        const p = (m.parent_item_group || '').trim()
        return p ? { parent_item_group: p } : {}
      }
    }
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
    map: (r) => ({ code: r.name, cells: [r.item_name || r.name, r.parent_expense_item || '—'], active: !r.disabled }),
    form: {
      fields: [
        { key: 'code', label: 'Mã khoản mục', required: true, lockOnEdit: true, from: 'name', placeholder: 'VD: KM001' },
        { key: 'item_name', label: 'Tên khoản mục', required: true },
        { key: 'parent_expense_item', label: 'Khoản mục cha (mã — bỏ trống nếu không có)' },
        { key: 'disabled', label: 'Ngừng theo dõi', type: 'check' }
      ],
      toDoc: (m) => ({ doctype: 'Vietnam Expense Item', code: m.code, item_name: m.item_name, parent_expense_item: m.parent_expense_item || undefined, disabled: m.disabled ? 1 : 0 }),
      toUpdate: (m) => ({ item_name: m.item_name, parent_expense_item: m.parent_expense_item || '', disabled: m.disabled ? 1 : 0 })
    }
  },
  // Chưa có doctype tương ứng trên site — hiển thị empty state thật, không mở bảng giả
  'Mục thu / chi': { label: 'Mục thu / chi', doctype: null },
  'Ngân hàng': {
    label: 'Ngân hàng',
    addLabel: 'Thêm ngân hàng',
    doctype: 'Bank',
    fields: ['name', 'bank_name', 'swift_number'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên ngân hàng' }, { label: 'Mã SWIFT' }],
    st: ST_DEFAULT,
    // Bank không có cột trạng thái → active: null (ẩn cột trạng thái)
    map: (r) => ({ code: r.name, cells: [r.bank_name || r.name, r.swift_number || '—'], active: null }),
    form: {
      fields: [
        { key: 'bank_name', label: 'Tên ngân hàng', required: true, lockOnEdit: true, placeholder: 'VD: Vietcombank' },
        { key: 'swift_number', label: 'Mã SWIFT', placeholder: 'VD: BFTVVNVX' }
      ],
      toDoc: (m) => ({ doctype: 'Bank', bank_name: (m.bank_name || '').trim(), swift_number: (m.swift_number || '').trim() || undefined }),
      toUpdate: (m) => ({ swift_number: (m.swift_number || '').trim() })
    }
  },
  'Tài khoản ngân hàng': {
    label: 'Tài khoản ngân hàng',
    addLabel: 'Thêm tài khoản NH',
    doctype: 'Bank Account',
    fields: ['name', 'account_name', 'bank', 'bank_account_no', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên tài khoản' }, { label: 'Ngân hàng' }, { label: 'Số tài khoản' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.account_name || r.name, r.bank || '—', r.bank_account_no || '—'], active: !r.disabled }),
    form: {
      needsCompany: true,
      fields: [
        { key: 'account_name', label: 'Tên tài khoản', required: true, lockOnEdit: true },
        { key: 'bank', label: 'Ngân hàng', required: true, lockOnEdit: true, placeholder: 'VD: Vietcombank' },
        { key: 'bank_account_no', label: 'Số tài khoản' },
        { key: 'disabled', label: 'Ngừng theo dõi', type: 'check' }
      ],
      // Ngân hàng chưa có trong danh mục Bank → tự tạo (khỏi bắt người dùng rời SPA)
      prepare: async (m, ctx, api) => {
        const bank = (m.bank || '').trim()
        if (!bank) return
        const found = await api.getList('Bank', { name: bank }, ['name'], 1)
        if (!found || !found.length) await api.insertDoc({ doctype: 'Bank', bank_name: bank })
      },
      toDoc: (m, ctx) => ({ doctype: 'Bank Account', account_name: m.account_name, bank: (m.bank || '').trim(), bank_account_no: m.bank_account_no || undefined, is_company_account: 1, company: ctx.company, disabled: m.disabled ? 1 : 0 }),
      toUpdate: (m) => ({ bank_account_no: m.bank_account_no || '', disabled: m.disabled ? 1 : 0 })
    }
  },
  'Loại tiền': {
    label: 'Loại tiền',
    addLabel: 'Thêm loại tiền',
    doctype: 'Currency',
    fields: ['name', 'currency_name', 'symbol', 'enabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên loại tiền' }, { label: 'Ký hiệu' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.currency_name || r.name, r.symbol || '—'], active: !!r.enabled }),
    form: {
      fields: [
        { key: 'currency_name', label: 'Mã / tên loại tiền', required: true, lockOnEdit: true, from: 'name', placeholder: 'VD: USD' },
        { key: 'symbol', label: 'Ký hiệu', placeholder: 'VD: $' },
        { key: 'enabled', label: 'Đang sử dụng', type: 'check', default: true }
      ],
      toDoc: (m) => ({ doctype: 'Currency', currency_name: m.currency_name, symbol: m.symbol || undefined, enabled: m.enabled ? 1 : 0 }),
      toUpdate: (m) => ({ symbol: m.symbol || '', enabled: m.enabled ? 1 : 0 })
    }
  },
  'Phòng ban': {
    label: 'Phòng ban',
    addLabel: 'Thêm phòng ban',
    doctype: 'Department',
    fields: ['name', 'department_name', 'company', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên phòng ban' }, { label: 'Công ty' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.department_name || r.name, r.company || '—'], active: !r.disabled }),
    form: {
      needsCompany: true,
      fields: [
        { key: 'department_name', label: 'Tên phòng ban', required: true, lockOnEdit: true },
        { key: 'disabled', label: 'Ngừng theo dõi', type: 'check' }
      ],
      toDoc: (m, ctx) => ({ doctype: 'Department', department_name: m.department_name, company: ctx.company, disabled: m.disabled ? 1 : 0 }),
      toUpdate: (m) => ({ disabled: m.disabled ? 1 : 0 })
    }
  },
  'Công trình, dự án': {
    label: 'Công trình, dự án',
    addLabel: 'Thêm dự án',
    doctype: 'Project',
    fields: ['name', 'project_name', 'status', 'company'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên công trình, dự án' }, { label: 'Công ty' }, { label: 'Trạng thái' }],
    st: { on: 'Đang thực hiện', off: 'Đã đóng' },
    map: (r) => ({ code: r.name, cells: [r.project_name || r.name, r.company || '—'], active: r.status === 'Open' }),
    form: {
      needsCompany: true,
      fields: [
        { key: 'project_name', label: 'Tên công trình, dự án', required: true },
        {
          key: 'status',
          label: 'Trạng thái',
          type: 'select',
          default: 'Open',
          options: [
            { value: 'Open', label: 'Đang thực hiện' },
            { value: 'Completed', label: 'Hoàn thành' },
            { value: 'Cancelled', label: 'Đã hủy' }
          ]
        }
      ],
      toDoc: (m, ctx) => ({ doctype: 'Project', project_name: m.project_name, company: ctx.company, status: m.status || 'Open' }),
      toUpdate: (m) => ({ project_name: m.project_name, status: m.status || 'Open' })
    }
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
    map: (r) => ({ code: r.name, cells: [r.object_name || r.name, r.object_type || '—', r.company || '—'], active: !r.disabled }),
    form: {
      needsCompany: true,
      fields: [
        { key: 'code', label: 'Mã đối tượng', required: true, lockOnEdit: true, from: 'name', placeholder: 'VD: DT001' },
        { key: 'object_name', label: 'Tên đối tượng', required: true },
        { key: 'object_type', label: 'Loại đối tượng', type: 'select', options: ['Sản phẩm', 'Công trình', 'Đơn hàng', 'Hợp đồng', 'Phân xưởng', 'Khác'] },
        { key: 'disabled', label: 'Ngừng theo dõi', type: 'check' }
      ],
      toDoc: (m, ctx) => ({ doctype: 'Vietnam Cost Object', code: m.code, object_name: m.object_name, object_type: m.object_type || undefined, company: ctx.company, disabled: m.disabled ? 1 : 0 }),
      toUpdate: (m) => ({ object_name: m.object_name, object_type: m.object_type || '', disabled: m.disabled ? 1 : 0 })
    }
  },
  'Mã thống kê': {
    label: 'Mã thống kê',
    addLabel: 'Thêm mã thống kê',
    doctype: 'Vietnam Statistic Code',
    fields: ['name', 'statistic_name', 'disabled'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên mã thống kê' }, { label: 'Trạng thái' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.statistic_name || r.name], active: !r.disabled }),
    form: {
      fields: [
        { key: 'code', label: 'Mã thống kê', required: true, lockOnEdit: true, from: 'name', placeholder: 'VD: TK001' },
        { key: 'statistic_name', label: 'Tên mã thống kê', required: true },
        { key: 'disabled', label: 'Ngừng theo dõi', type: 'check' }
      ],
      toDoc: (m) => ({ doctype: 'Vietnam Statistic Code', code: m.code, statistic_name: m.statistic_name, disabled: m.disabled ? 1 : 0 }),
      toUpdate: (m) => ({ statistic_name: m.statistic_name, disabled: m.disabled ? 1 : 0 })
    }
  },
  // Loại TSCĐ = Asset Category chuẩn ERPNext. KHÔNG có form nhanh trong SPA:
  // child table accounts (TK nguyên giá / hao mòn lũy kế / chi phí khấu hao
  // theo từng company) là bắt buộc → thêm/sửa trên form hệ thống như COA.
  'Loại tài sản cố định': {
    label: 'Loại tài sản cố định',
    addLabel: 'Thêm loại TSCĐ',
    doctype: 'Asset Category',
    fields: ['name', 'asset_category_name'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên loại tài sản cố định' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.asset_category_name || r.name], active: null })
  },
  // MISA "Loại CCDC": chưa có doctype phân loại CCDC riêng (Vietnam Tool and
  // Supplies là SỔ CCDC, không phải danh mục loại) → empty state thật
  'Loại công cụ dụng cụ': { label: 'Loại công cụ dụng cụ', doctype: null },
  'Loại công trình': {
    label: 'Loại công trình',
    addLabel: 'Thêm loại công trình',
    doctype: 'Project Type',
    fields: ['name', 'project_type', 'description'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên loại công trình' }, { label: 'Mô tả' }],
    st: ST_DEFAULT,
    map: (r) => ({ code: r.name, cells: [r.project_type || r.name, r.description || '—'], active: null }),
    form: {
      fields: [
        { key: 'project_type', label: 'Tên loại công trình', required: true, lockOnEdit: true, placeholder: 'VD: Xây lắp' },
        { key: 'description', label: 'Mô tả' }
      ],
      toDoc: (m) => ({ doctype: 'Project Type', project_type: (m.project_type || '').trim(), description: (m.description || '').trim() || undefined }),
      toUpdate: (m) => ({ description: (m.description || '').trim() })
    }
  },
  'Điều khoản thanh toán': {
    label: 'Điều khoản thanh toán',
    addLabel: 'Thêm điều khoản',
    doctype: 'Payment Terms Template',
    fields: ['name', 'template_name'],
    order_by: 'name asc',
    cols: [{ label: 'Mã' }, { label: 'Tên điều khoản' }],
    st: ST_DEFAULT,
    // Payment Terms Template không có cột trạng thái → active: null (ẩn cột trạng thái)
    map: (r) => ({ code: r.name, cells: [r.template_name || r.name], active: null }),
    form: {
      fields: [
        { key: 'template_name', label: 'Tên điều khoản', required: true, lockOnEdit: true, from: 'name', placeholder: 'VD: Hạn nợ 30 ngày' },
        { key: 'credit_days', label: 'Số ngày được nợ (kể từ ngày hóa đơn)', required: true, placeholder: 'VD: 30' }
      ],
      // 1 dòng terms 100% sau N ngày — đồng bộ pattern api/masters.py _get_or_create_terms_template
      toDoc: (m) => ({
        doctype: 'Payment Terms Template',
        template_name: (m.template_name || '').trim(),
        terms: [{ invoice_portion: 100, due_date_based_on: 'Day(s) after invoice date', credit_days: parseInt(m.credit_days, 10) || 0 }]
      }),
      // Sửa số ngày: PUT ghi đè child table terms (Frappe thay toàn bộ dòng con)
      toUpdate: (m) => ({
        terms: [{ invoice_portion: 100, due_date_based_on: 'Day(s) after invoice date', credit_days: parseInt(m.credit_days, 10) || 0 }]
      })
    }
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
