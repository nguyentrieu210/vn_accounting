// gmLoaders.js — tải SỐ LIỆU THẬT cho màn 19 "Module nghiệp vụ".
// Map module → doctype thật: kho→Bin/Item, cong-cu-dung-cu→Vietnam Tool and Supplies,
// tai-san-co-dinh→Asset, ngan-sach→Budget. Metrics = get_count + tải cột thô rồi tự cộng
// phía client (Frappe v16 chặn aggregate sum/count alias trong fields của get_list).
import { callMethod, getList } from '../../api.js'
import { fmt, fmtDate } from '../../lib/format.js'
import { cellT, cellN, cellB } from './gmData.js'

const code = (t) => cellT(t, { cl: 'var(--primary)', fw: 600 })
const mut = (t, mw) => cellT(t, { cl: 'var(--muted)', mw })

// Gắn doctype + name (ẩn) lên MẢNG cell của 1 row để side-panel chi tiết mở đúng
// bản ghi. Row vẫn là mảng cell (v-for / .map chỉ duyệt index số) nên field phụ
// _doctype/_name không phá template GenericModuleScreen. Chỉ dùng cho row ứng với
// 1 chứng từ thật (CCDC/TSCĐ/Ngân sách/lương/giá thành); row tồn kho tổng hợp KHÔNG gắn.
function withId(cells, doctype, name) {
  cells._doctype = doctype
  cells._name = name
  return cells
}

// Số lượng có thể lẻ — giữ tối đa 2 chữ số thập phân kiểu VN
function fmtQty(n) {
  const v = Number(n) || 0
  return v % 1 === 0 ? fmt(v) : v.toLocaleString('vi-VN', { maximumFractionDigits: 2 })
}

function num(v) {
  return Number(v) || 0
}

// Frappe v16 chặn aggregate trong fields của get_list → tự cộng cột phía client
function sumBy(rows, field) {
  return (rows || []).reduce((t, r) => t + num(r[field]), 0)
}

function pctTxt(part, total) {
  if (!(total > 0)) return '0%'
  return ((part / total) * 100).toFixed(1).replace('.', ',') + '%'
}

// ---------------- Kho: tồn hiện thời từ Bin + danh mục Item ----------------
async function loadInventory() {
  const [aggRows, itemCount, whCount, draftSE] = await Promise.all([
    callMethod('frappe.client.get_list', {
      doctype: 'Bin',
      fields: ['stock_value', 'actual_qty'],
      limit_page_length: 0
    }),
    callMethod('frappe.client.get_count', { doctype: 'Item', filters: { disabled: 0 } }),
    callMethod('frappe.client.get_count', { doctype: 'Warehouse', filters: { is_group: 0, disabled: 0 } }),
    callMethod('frappe.client.get_count', { doctype: 'Stock Entry', filters: { docstatus: 0 } })
  ])
  const a = {
    total_value: sumBy(aggRows, 'stock_value'),
    total_qty: sumBy(aggRows, 'actual_qty')
  }

  const bins = await callMethod('frappe.client.get_list', {
    doctype: 'Bin',
    filters: { actual_qty: ['!=', 0] },
    fields: ['item_code', 'warehouse', 'actual_qty', 'valuation_rate', 'stock_value'],
    order_by: 'stock_value desc',
    limit_page_length: 20
  })
  const codes = [...new Set((bins || []).map((b) => b.item_code))]
  const nameByCode = {}
  const uomByCode = {}
  if (codes.length) {
    const items = await getList('Item', { name: ['in', codes] }, ['name', 'item_name', 'stock_uom'], 0)
    for (const it of items || []) {
      nameByCode[it.name] = it.item_name || it.name
      uomByCode[it.name] = it.stock_uom || ''
    }
  }

  const rows = (bins || []).map((b) => [
    code(b.item_code),
    cellT(nameByCode[b.item_code] || b.item_code, { fw: 500, mw: 300 }),
    mut(b.warehouse, 160),
    mut(uomByCode[b.item_code] || '—', 90),
    cellN(fmtQty(b.actual_qty)),
    cellN(num(b.valuation_rate), { cl: 'var(--muted)', fw: 400 }),
    cellN(num(b.stock_value), { fw: 600 })
  ])

  const metrics = [
    {
      label: 'Giá trị tồn kho',
      value: fmt(num(a.total_value)),
      sub: itemCount + ' mặt hàng · ' + whCount + ' kho',
      cl: 'var(--primary)'
    },
    {
      label: 'Chứng từ chờ ghi sổ',
      value: String(draftSE),
      sub: 'phiếu nhập, xuất kho ở trạng thái Nháp',
      cl: draftSE > 0 ? 'var(--warning)' : 'var(--text)'
    },
    {
      label: 'Tổng số lượng tồn',
      value: fmtQty(a.total_qty),
      sub: 'trên tất cả kho',
      cl: 'var(--text)'
    }
  ]
  return { metrics, rows }
}

// ---------------- CCDC: Vietnam Tool and Supplies ----------------
const TOOL_STATUS_BADGE = {
  'Đang sử dụng': ['success', 'Đang phân bổ'],
  'Đã phân bổ hết': ['gray', 'Đã phân bổ hết'],
  'Đã ghi giảm': ['danger', 'Đã ghi giảm']
}

async function loadTools() {
  const [aggRows, docs] = await Promise.all([
    callMethod('frappe.client.get_list', {
      doctype: 'Vietnam Tool and Supplies',
      filters: { docstatus: 1 },
      fields: ['total_value', 'allocated_value', 'remaining_value'],
      limit_page_length: 0
    }),
    callMethod('frappe.client.get_list', {
      doctype: 'Vietnam Tool and Supplies',
      filters: { docstatus: ['<', 2] },
      fields: [
        'name', 'tool_name', 'posting_date', 'total_value', 'allocated_value',
        'remaining_value', 'allocation_periods', 'status', 'docstatus'
      ],
      order_by: 'posting_date desc',
      limit_page_length: 20
    })
  ])
  const a = {
    tv: sumBy(aggRows, 'total_value'),
    av: sumBy(aggRows, 'allocated_value'),
    rv: sumBy(aggRows, 'remaining_value'),
    cnt: (aggRows || []).length
  }

  const rows = (docs || []).map((d) => {
    const total = num(d.total_value)
    const remaining = num(d.remaining_value)
    const periods = num(d.allocation_periods)
    const remainingPeriods = total > 0 && periods > 0 ? Math.round((remaining / total) * periods) : 0
    const badge =
      d.docstatus === 0 ? ['gray', 'Nháp'] : TOOL_STATUS_BADGE[d.status] || ['gray', d.status || '—']
    return withId([
      code(d.name),
      cellT(d.tool_name || d.name, { fw: 500, mw: 280 }),
      mut(fmtDate(d.posting_date)),
      cellN(total),
      cellN(num(d.allocated_value), { cl: 'var(--muted)', fw: 400 }),
      cellN(remaining),
      cellN(periods ? remainingPeriods + '/' + periods : '—', { fw: 400, cl: 'var(--muted)' }),
      cellB(badge[0], badge[1])
    ], 'Vietnam Tool and Supplies', d.name)
  })

  const metrics = [
    {
      label: 'Nguyên giá CCDC',
      value: fmt(num(a.tv)),
      sub: num(a.cnt) + ' CCDC đang theo dõi',
      cl: 'var(--text)'
    },
    {
      label: 'Đã phân bổ lũy kế',
      value: fmt(num(a.av)),
      sub: pctTxt(num(a.av), num(a.tv)) + ' nguyên giá',
      cl: 'var(--text)'
    },
    {
      label: 'Giá trị còn lại',
      value: fmt(num(a.rv)),
      sub: 'chờ phân bổ các kỳ tới',
      cl: 'var(--primary)'
    }
  ]
  return { metrics, rows }
}

// ---------------- TSCĐ: Asset (ERPNext) ----------------
const ASSET_STATUS_BADGE = {
  Draft: ['gray', 'Nháp'],
  Submitted: ['success', 'Đang sử dụng'],
  'Partially Depreciated': ['success', 'Đang khấu hao'],
  'Fully Depreciated': ['gray', 'Đã khấu hao hết'],
  Scrapped: ['danger', 'Đã thanh lý'],
  Sold: ['gray', 'Đã bán'],
  'In Maintenance': ['warning', 'Đang bảo trì'],
  'Out of Order': ['danger', 'Hỏng']
}

async function loadAssets() {
  // Frappe v16 chặn field gross_purchase_amount qua API list -> query server-side.
  const res = await callMethod('vn_accounting.api.misc.get_asset_summary', {})
  const aggRows = (res && res.agg) || []
  const docs = (res && res.docs) || []
  const a = {
    g: sumBy(aggRows, 'purchase_amount'),
    v: sumBy(aggRows, 'value_after_depreciation'),
    cnt: aggRows.length
  }
  const gross = num(a.g)
  const bookValue = num(a.v)
  const accumulated = gross - bookValue

  const rows = (docs || []).map((d) => {
    const g = num(d.purchase_amount)
    const v = num(d.value_after_depreciation)
    const badge = ASSET_STATUS_BADGE[d.status] || ['gray', d.status || '—']
    return withId([
      code(d.name),
      cellT(d.asset_name || d.name, { fw: 500, mw: 300 }),
      mut(fmtDate(d.purchase_date)),
      cellN(g),
      cellN(g - v, { cl: 'var(--muted)', fw: 400 }),
      cellN(v),
      cellB(badge[0], badge[1])
    ], 'Asset', d.name)
  })

  const metrics = [
    { label: 'Nguyên giá TSCĐ', value: fmt(gross), sub: num(a.cnt) + ' tài sản', cl: 'var(--text)' },
    {
      label: 'Hao mòn lũy kế',
      value: fmt(accumulated),
      sub: pctTxt(accumulated, gross) + ' nguyên giá',
      cl: 'var(--text)'
    },
    { label: 'Giá trị còn lại', value: fmt(bookValue), sub: 'theo sổ sách', cl: 'var(--primary)' }
  ]
  return { metrics, rows }
}

// ---------------- Ngân sách: Budget (ERPNext) ----------------
async function loadBudget() {
  // Frappe v16 chặn field fiscal_year qua API list -> query server-side.
  const res = await callMethod('vn_accounting.api.misc.get_budget_summary', {})
  const docs = (res && res.docs) || []
  const c = (res && res.counts) || { total: 0, approved: 0, draft: 0 }
  const total = c.total
  const approved = c.approved
  const draft = c.draft

  const AGAINST_VI = { 'Cost Center': 'Trung tâm chi phí', Project: 'Dự án' }
  const rows = (docs || []).map((d) =>
    withId(
      [
        code(d.name),
        mut(d.from_fiscal_year || '—', 130),
        cellT(AGAINST_VI[d.budget_against] || d.budget_against || '—'),
        mut(d.cost_center || d.project || '—', 260),
        d.docstatus === 1 ? cellB('success', 'Đã duyệt') : cellB('gray', 'Nháp')
      ],
      'Budget',
      d.name
    )
  )

  const metrics = [
    { label: 'Ngân sách đã lập', value: String(total), sub: 'tất cả năm tài chính', cl: 'var(--text)' },
    { label: 'Đã duyệt', value: String(approved), sub: 'đang áp dụng kiểm soát chi', cl: 'var(--primary)' },
    { label: 'Nháp', value: String(draft), sub: 'chưa áp dụng', cl: draft > 0 ? 'var(--warning)' : 'var(--text)' }
  ]
  return { metrics, rows }
}

// ---------------- Tiền lương: Vietnam Salary Sheet ----------------
const PAYROLL_STATUS_BADGE = {
  0: ['gray', 'Nháp'],
  1: ['success', 'Đã ghi sổ'],
  2: ['danger', 'Đã hủy']
}

async function loadPayroll() {
  // Bảng lương đọc qua endpoint whitelist server-side (api/payroll.py) — số NV
  // là COUNT child table, không lấy được qua client get_list (v16).
  const docs = await callMethod('vn_accounting.api.payroll.list_salary_sheets', {})
  const list = Array.isArray(docs) ? docs : []
  const now = new Date()
  const thisMonth = list.filter(
    (d) => d.docstatus === 1 && num(d.month) === now.getMonth() + 1 && num(d.year) === now.getFullYear()
  )
  const submitted = list.filter((d) => d.docstatus === 1)
  const draft = list.filter((d) => d.docstatus === 0)

  const rows = list.map((d) => {
    const badge = PAYROLL_STATUS_BADGE[d.docstatus] || ['gray', d.status || '—']
    return withId([
      code(d.name),
      cellT('Tháng ' + (num(d.month) || '—') + '/' + (num(d.year) || '—'), { fw: 500 }),
      cellN(num(d.employee_count), { fw: 400, cl: 'var(--muted)' }),
      cellN(num(d.total_gross)),
      cellN(num(d.total_net), { fw: 600 }),
      cellB(badge[0], badge[1])
    ], 'Vietnam Salary Sheet', d.name)
  })

  const metrics = [
    {
      label: 'Bảng lương đã lập',
      value: String(list.length),
      sub: submitted.length + ' đã ghi sổ',
      cl: 'var(--text)'
    },
    {
      label: 'Chi lương tháng này',
      value: fmt(sumBy(thisMonth, 'total_net')),
      sub: 'thực lĩnh đã ghi sổ tháng ' + (now.getMonth() + 1) + '/' + now.getFullYear(),
      cl: 'var(--primary)'
    },
    {
      label: 'Chờ ghi sổ',
      value: String(draft.length),
      sub: 'bảng lương ở trạng thái Nháp',
      cl: draft.length > 0 ? 'var(--warning)' : 'var(--text)'
    }
  ]
  return { metrics, rows }
}

// ---------------- Giá thành: Vietnam Costing Period ----------------
const COSTING_STATUS_BADGE = {
  'Nháp': ['gray', 'Nháp'],
  'Đã nghiệm thu': ['success', 'Đã nghiệm thu'],
  'Đã hủy': ['danger', 'Đã hủy']
}

async function loadCosting() {
  // Đọc qua endpoint whitelist (v16 chặn đọc doctype app qua get_list phía client)
  const res = await callMethod('vn_accounting.api.costing.list_costing_periods', {})
  const docs = (res && res.docs) || []

  const rows = docs.map((d) => {
    const badge =
      d.docstatus === 0
        ? ['gray', 'Nháp']
        : COSTING_STATUS_BADGE[d.status] || ['gray', d.status || '—']
    return withId([
      code(d.name),
      mut(fmtDate(d.from_date) + ' – ' + fmtDate(d.to_date), 230),
      cellN(num(d.line_count), { fw: 400, cl: 'var(--muted)' }),
      cellN(num(d.total_period_cost)),
      cellN(num(d.total_acceptance), { fw: 600 }),
      cellB(badge[0], badge[1])
    ], 'Vietnam Costing Period', d.name)
  })

  const submitted = docs.filter((d) => d.docstatus === 1)
  const metrics = [
    {
      label: 'Kỳ tính giá thành',
      value: String(docs.length),
      sub: submitted.length + ' kỳ đã nghiệm thu',
      cl: 'var(--text)'
    },
    {
      label: 'CP tập hợp (kỳ đã ghi sổ)',
      value: fmt(sumBy(submitted, 'total_period_cost')),
      sub: 'Nợ − Có TK 154 theo đối tượng',
      cl: 'var(--text)'
    },
    {
      label: 'Đã nghiệm thu vào giá vốn',
      value: fmt(sumBy(submitted, 'total_acceptance')),
      sub: 'Nợ 632 / Có 154 lũy kế',
      cl: 'var(--primary)'
    }
  ]
  return { metrics, rows }
}

export const GM_LOADERS = {
  inventory: loadInventory,
  tools: loadTools,
  assets: loadAssets,
  budget: loadBudget,
  payroll: loadPayroll,
  costing: loadCosting
}
