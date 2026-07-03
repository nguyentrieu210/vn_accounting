// purchaseUtils.js — helpers riêng cho module Mua hàng (wire API thật)
// Tái dùng toàn bộ helper generic từ salesUtils; chỉ bổ sung phần đặc thù Purchase.
import { getList, getDoc } from '../../api.js'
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
