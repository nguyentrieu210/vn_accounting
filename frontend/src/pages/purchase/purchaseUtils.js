// purchaseUtils.js — helpers riêng cho module Mua hàng (wire API thật)
// Tái dùng toàn bộ helper generic từ salesUtils; chỉ bổ sung phần đặc thù Purchase.
import { getList, getDoc, request } from '../../api.js'
export {
  fmt, parseDigits, toISO, fromISO, todayDMY, addDaysDMY,
  resolveCompany, PERIODS, periodFilters, listDocs, countDocs,
  loadWarehouses, loadTaxTemplates, loadItemTaxTemplates, templateForRate, taxesFromTemplate,
  getValuationRate, createInstantPayment
} from '../sales/salesUtils.js'

/** Đọc Supplier thật: tên + MST cho tab Chứng từ mua hàng */
export async function fetchSupplier(code) {
  const list = await getList('Supplier', { name: code }, ['name', 'supplier_name', 'tax_id'], 1)
  if (!list || !list.length) return null
  return { supplier_name: list[0].supplier_name || '', tax_id: list[0].tax_id || '' }
}

/**
 * Tài khoản thuế cho MUA HÀNG NHẬP KHẨU (loại "2. Mua hàng nhập khẩu").
 * Gọi backend vn_accounting.api.purchase.get_import_duty_accounts — trả:
 *   { import_duty_account, import_duty_fallback, import_vat_payable_account, input_vat_account }.
 * import_duty_account = TK 3333 (thuế NK phải nộp); fallback=true khi phải dùng
 * TK Tax bất kỳ (FE cảnh báo kiểm tra). Xem giới hạn GTGT hàng NK ở backend.
 */
export function fetchImportDutyAccounts(company) {
  return request(
    'GET',
    '/api/method/vn_accounting.api.purchase.get_import_duty_accounts',
    { company }
  )
}

/**
 * Ghi sổ GTGT HÀNG NHẬP KHẨU (khâu hải quan): Journal Entry riêng Nợ 1331 / Có 33312.
 * GTGT hàng NK KHÔNG do NCC nước ngoài thu ⇒ không qua công nợ 331 ⇒ tách khỏi PI.
 * Gọi SAU KHI ghi sổ (submit) Purchase Invoice nhập khẩu, truyền tên PI + số tiền VAT.
 * Trả { journal_entry, debit_account, credit_account, vat_amount }.
 */
export function createImportVatJe(company, purchaseInvoice, vatAmount, postingDate) {
  return request(
    'POST',
    '/api/method/vn_accounting.api.purchase.create_import_vat_je',
    { company, purchase_invoice: purchaseInvoice, vat_amount: vatAmount, posting_date: postingDate }
  )
}

/**
 * Đọc Item cho mua hàng: tên, giá mua gần nhất, kho mặc định theo company.
 * (Purchase Invoice định khoản 156/331 — không cần standard_rate bán.)
 */
export async function fetchItemForPurchase(code, company) {
  const doc = await getDoc('Item', code)
  const defs = doc.item_defaults || []
  const byCompany = defs.find((x) => x.company === company) || defs[0] || {}
  return {
    item_name: doc.item_name || '',
    last_purchase_rate: Number(doc.last_purchase_rate) || 0,
    valuation_rate: Number(doc.valuation_rate) || 0,
    default_warehouse: byCompany.default_warehouse || ''
  }
}
