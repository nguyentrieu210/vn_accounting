// salesUtils.js — helpers dùng chung cho module Bán hàng & Mua hàng (wire API thật)
import { request, getList, getDoc, callMethod, insertDoc, submitDoc } from '../../api.js'

/** Format số kiểu VN: 1250000 -> "1.250.000" */
export function fmt(n) {
  return (Number(n) || 0).toLocaleString('vi-VN')
}

/** Lấy phần số nguyên từ chuỗi nhập (design: e.target.value.replace(/[^\d]/g,'')) */
export function parseDigits(v) {
  const d = String(v == null ? '' : v).replace(/[^\d]/g, '')
  return d ? parseInt(d, 10) : 0
}

/** 'dd/mm/yyyy' -> 'yyyy-mm-dd' cho API Frappe; trả nguyên nếu không khớp */
export function toISO(ddmmyyyy) {
  const m = String(ddmmyyyy || '')
    .trim()
    .match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/)
  if (!m) return ddmmyyyy
  return `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`
}

/** 'yyyy-mm-dd' -> 'dd/mm/yyyy' để hiển thị */
export function fromISO(iso) {
  const m = String(iso || '')
    .trim()
    .match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return iso || ''
  return `${m[3]}/${m[2]}/${m[1]}`
}

function pad(x) {
  return String(x).padStart(2, '0')
}

/** Ngày hôm nay 'dd/mm/yyyy' */
export function todayDMY() {
  const d = new Date()
  return pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + '/' + d.getFullYear()
}

/** Cộng n ngày vào 'dd/mm/yyyy' */
export function addDaysDMY(dmy, n) {
  const iso = toISO(dmy)
  const d = new Date(String(iso) + 'T00:00:00')
  if (isNaN(d)) return dmy
  d.setDate(d.getDate() + n)
  return pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + '/' + d.getFullYear()
}

/** Company hiện hành: theo topbar (localStorage toka-company), fallback company đầu tiên */
export async function resolveCompany() {
  const cached = localStorage.getItem('toka-company')
  if (cached) return cached
  const rows = await getList('Company', {}, ['name'], 1)
  return (rows && rows[0] && rows[0].name) || ''
}

// ---------------- Lọc kỳ + phân trang (server-side) ----------------
export const PERIODS = [
  { k: 'thang', label: 'Tháng này' },
  { k: 'quy', label: 'Quý này' },
  { k: 'nam', label: 'Năm nay' },
  { k: 'all', label: 'Tất cả' }
]

/** Filters posting_date theo kỳ — dạng list để REST + get_count cùng dùng */
export function periodFilters(period) {
  const d = new Date()
  const y = d.getFullYear()
  const m = d.getMonth()
  const iso = (yy, mm, dd) => yy + '-' + pad(mm + 1) + '-' + pad(dd)
  let from = null
  let to = null
  if (period === 'thang') {
    from = iso(y, m, 1)
    to = iso(y, m, new Date(y, m + 1, 0).getDate())
  } else if (period === 'quy') {
    const q = Math.floor(m / 3) * 3
    from = iso(y, q, 1)
    to = iso(y, q + 2, new Date(y, q + 3, 0).getDate())
  } else if (period === 'nam') {
    from = iso(y, 0, 1)
    to = iso(y, 11, 31)
  }
  if (!from) return []
  return [
    ['posting_date', '>=', from],
    ['posting_date', '<=', to]
  ]
}

/** getList có order_by + limit_start (phân trang server-side) */
export function listDocs(doctype, { filters = [], fields = ['name'], orderBy = '', start = 0, limit = 20 } = {}) {
  const params = { filters, fields, limit_start: start, limit_page_length: limit }
  if (orderBy) params.order_by = orderBy
  return request('GET', `/api/resource/${encodeURIComponent(doctype)}`, params)
}

/** Tổng số bản ghi theo filters — frappe.client.get_count */
export function countDocs(doctype, filters = []) {
  return callMethod('frappe.client.get_count', { doctype, filters })
}

// ---------------- Danh mục thật cho form ----------------
/** Kho thật của công ty (leaf, chưa disable) */
export function loadWarehouses(company) {
  return getList('Warehouse', { company, is_group: 0, disabled: 0 }, ['name', 'warehouse_name'], 0)
}

/**
 * Mẫu thuế GTGT thật (Sales/Purchase Taxes and Charges Template) của công ty.
 * Rate suy từ title do setup/tax_templates.py đặt: "Thuế GTGT đầu ra 8%"...
 */
export async function loadTaxTemplates(doctype, company) {
  const rows = await getList(doctype, { company, disabled: 0 }, ['name', 'title'], 0)
  return (rows || []).map((r) => {
    const m = /([\d.]+)\s*%/.exec(r.title || r.name || '')
    return { name: r.name, title: r.title, rate: m ? parseFloat(m[1]) : null }
  })
}

export function templateForRate(templates, rate) {
  return (
    (templates || []).find((t) => t.rate !== null && Math.abs(t.rate - Number(rate)) < 0.001) || null
  )
}

/**
 * Item Tax Template thật của công ty (do setup/tax_templates.py seed: "Thuế GTGT X%").
 * Dùng cho bán/mua ĐA THUẾ SUẤT: gắn item_tax_template theo từng dòng → ERPNext
 * tính thuế theo mặt hàng (override rate của dòng thuế 3331). Rate suy từ title.
 */
export async function loadItemTaxTemplates(company) {
  const rows = await getList('Item Tax Template', { company }, ['name', 'title'], 0)
  return (rows || []).map((r) => {
    const m = /([\d.]+)\s*%/.exec(r.title || r.name || '')
    return { name: r.name, title: r.title, rate: m ? parseFloat(m[1]) : null }
  })
}

/** Đọc các dòng taxes của template để gắn vào chứng từ khi Cất (grand_total server có thuế) */
export async function taxesFromTemplate(doctype, name) {
  const tpl = await getDoc(doctype, name)
  return (tpl.taxes || []).map((t) => {
    const row = {
      charge_type: t.charge_type,
      account_head: t.account_head,
      rate: t.rate,
      description: t.description
    }
    if (t.category) row.category = t.category
    if (t.add_deduct_tax) row.add_deduct_tax = t.add_deduct_tax
    if (t.included_in_print_rate) row.included_in_print_rate = t.included_in_print_rate
    return row
  })
}

/** Options sàn TMĐT đọc THẬT từ meta Custom Field Sales Invoice.vn_marketplace */
export async function loadMarketplaceOptions() {
  const rows = await getList(
    'Custom Field',
    { dt: 'Sales Invoice', fieldname: 'vn_marketplace' },
    ['options'],
    1
  )
  if (!rows || !rows.length) return []
  return String(rows[0].options || '')
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean)
}

/** Đọc Item thật: tên, giá bán/mua, kho mặc định theo company (Item Default) */
export async function fetchItem(code, company) {
  const doc = await getDoc('Item', code)
  const defs = doc.item_defaults || []
  const byCompany = defs.find((x) => x.company === company) || defs[0] || {}
  return {
    item_name: doc.item_name || '',
    standard_rate: Number(doc.standard_rate) || 0,
    last_purchase_rate: Number(doc.last_purchase_rate) || 0,
    default_warehouse: byCompany.default_warehouse || ''
  }
}

/** Đơn giá vốn thật — api/utils.get_valuation_rate (Bin -> fallback Item) */
export function getValuationRate(item_code, warehouse) {
  return request(
    'GET',
    '/api/method/vn_accounting.api.utils.get_valuation_rate',
    warehouse ? { item_code, warehouse } : { item_code }
  )
}

/**
 * Đơn giá bán GỢI Ý theo Chính sách giá (api/pricing.get_item_selling_rate):
 * tra Item Price theo Selling Price List của khách/công ty rồi áp Pricing Rule
 * (chiết khấu/đặt giá theo KH/nhóm/số lượng). Trả về
 * {price_list, price_list_rate, rate, discount_percentage, pricing_rule}.
 * rate = đơn giá gợi ý đã áp quy tắc (đưa vào ô Đơn giá của form bán).
 */
export function fetchSuggestedRate(company, item_code, customer, qty) {
  return callMethod('vn_accounting.api.pricing.get_item_selling_rate', {
    company,
    item_code,
    customer: customer || '',
    qty: qty || 1
  })
}

// ---------------- Thu/Chi tiền ngay: Payment Entry thật ----------------
async function resolvePaymentAccount(company, method) {
  const type = method === 'ck' ? 'Bank' : 'Cash'
  const field = method === 'ck' ? 'default_bank_account' : 'default_cash_account'
  try {
    const comp = await getList('Company', { name: company }, [field], 1)
    const acc = comp && comp[0] && comp[0][field]
    if (acc) {
      const info = await getList('Account', { name: acc }, ['name', 'account_currency'], 1)
      if (info && info.length) return info[0]
    }
  } catch (e) {
    // rơi xuống tra theo account_type
  }
  const rows = await getList(
    'Account',
    { company, account_type: type, is_group: 0, disabled: 0 },
    ['name', 'account_currency'],
    1
  )
  return rows && rows.length ? rows[0] : null
}

async function resolveModeOfPayment(method) {
  try {
    const rows = await getList(
      'Mode of Payment',
      { type: method === 'ck' ? 'Bank' : 'Cash', enabled: 1 },
      ['name'],
      1
    )
    return rows && rows.length ? rows[0].name : ''
  } catch (e) {
    return ''
  }
}

/**
 * Tạo + ghi sổ Payment Entry thật đối trừ với hóa đơn vừa ghi sổ
 * (luồng "Thu tiền ngay"/"Thanh toán ngay" — 2 chứng từ đúng nghiệp vụ).
 * direction: 'receive' (SI) | 'pay' (PI); method: 'tm' | 'ck'.
 */
export async function createInstantPayment({
  company,
  direction,
  party,
  amount,
  method,
  refDoctype,
  refName,
  outstanding,
  postingDate
}) {
  const acc = await resolvePaymentAccount(company, method)
  if (!acc) {
    throw new Error(
      `Không tìm thấy tài khoản ${method === 'ck' ? 'Ngân hàng' : 'Tiền mặt'} của công ty ${company}`
    )
  }
  const mode = await resolveModeOfPayment(method)
  const pe = {
    doctype: 'Payment Entry',
    payment_type: direction === 'pay' ? 'Pay' : 'Receive',
    company,
    posting_date: postingDate,
    party_type: direction === 'pay' ? 'Supplier' : 'Customer',
    party,
    paid_amount: amount,
    received_amount: amount,
    source_exchange_rate: 1,
    target_exchange_rate: 1,
    references: [
      {
        reference_doctype: refDoctype,
        reference_name: refName,
        total_amount: amount,
        outstanding_amount: outstanding != null ? outstanding : amount,
        allocated_amount: amount
      }
    ]
  }
  if (direction === 'pay') {
    pe.paid_from = acc.name
    if (acc.account_currency) pe.paid_from_account_currency = acc.account_currency
  } else {
    pe.paid_to = acc.name
    if (acc.account_currency) pe.paid_to_account_currency = acc.account_currency
  }
  if (mode) pe.mode_of_payment = mode
  if (method === 'ck') {
    pe.reference_no = refName
    pe.reference_date = postingDate
  }
  const inserted = await insertDoc(pe)
  return submitDoc(inserted)
}
