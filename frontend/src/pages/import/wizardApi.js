// wizardApi.js — gọi API THẬT vn_accounting.api.import_excel.* + upload file cho Wizard nhập Excel.
// Đọc shape trả về từ C:/Toka/vn_accounting/vn_accounting/api/import_excel.py (KHÔNG đoán).
import api, { callMethod } from '../../api.js'

const BASE = 'vn_accounting.api.import_excel.'

// DocType backend hỗ trợ nhập Excel (FIELD_SPECS trong vn_accounting/api/excel_matching.py)
export const IMPORT_DOCTYPES = [
  { value: 'Customer', label: 'Khách hàng' },
  { value: 'Supplier', label: 'Nhà cung cấp' },
  { value: 'Item', label: 'Hàng hóa, dịch vụ' }
]

// Nhãn trường hệ thống theo DocType — bám FIELD_SPECS variant "full" của backend
// (chỉ là NHÃN/OPTIONS config; server validate lại fieldname khi validate_rows/do_import)
export const FIELD_OPTIONS = {
  Customer: [
    { fieldname: 'customer_name', label: 'Tên khách hàng', reqd: 1 },
    { fieldname: 'customer_type', label: 'Loại khách hàng' },
    { fieldname: 'customer_group', label: 'Nhóm khách hàng' },
    { fieldname: 'territory', label: 'Khu vực' },
    { fieldname: 'tax_id', label: 'Mã số thuế' },
    { fieldname: 'mobile_no', label: 'Số điện thoại' },
    { fieldname: 'email_id', label: 'Email' },
    { fieldname: 'website', label: 'Website' },
    { fieldname: 'default_currency', label: 'Tiền tệ mặc định' },
    { fieldname: 'default_price_list', label: 'Bảng giá mặc định' },
    { fieldname: 'payment_terms', label: 'Điều khoản thanh toán' },
    { fieldname: 'customer_details', label: 'Ghi chú' }
  ],
  Supplier: [
    { fieldname: 'supplier_name', label: 'Tên nhà cung cấp', reqd: 1 },
    { fieldname: 'supplier_type', label: 'Loại nhà cung cấp' },
    { fieldname: 'supplier_group', label: 'Nhóm nhà cung cấp' },
    { fieldname: 'country', label: 'Quốc gia' },
    { fieldname: 'tax_id', label: 'Mã số thuế' },
    { fieldname: 'mobile_no', label: 'Số điện thoại' },
    { fieldname: 'email_id', label: 'Email' },
    { fieldname: 'website', label: 'Website' },
    { fieldname: 'default_currency', label: 'Tiền tệ mặc định' },
    { fieldname: 'payment_terms', label: 'Điều khoản thanh toán' },
    { fieldname: 'supplier_details', label: 'Ghi chú' }
  ],
  Item: [
    { fieldname: 'item_code', label: 'Mã hàng', reqd: 1 },
    { fieldname: 'item_name', label: 'Tên hàng' },
    { fieldname: 'item_group', label: 'Nhóm hàng', reqd: 1 },
    { fieldname: 'stock_uom', label: 'Đơn vị tính' },
    { fieldname: 'standard_rate', label: 'Giá bán' },
    { fieldname: 'valuation_rate', label: 'Giá vốn' },
    { fieldname: 'is_stock_item', label: 'Theo dõi tồn kho' },
    { fieldname: 'description', label: 'Mô tả' },
    { fieldname: 'brand', label: 'Thương hiệu' },
    { fieldname: 'is_sales_item', label: 'Là hàng bán' },
    { fieldname: 'is_purchase_item', label: 'Là hàng mua' }
  ]
}

export const SKIP_LABEL = '— Bỏ qua cột —'

export function fieldLabel(doctype, fieldname) {
  if (!fieldname) return SKIP_LABEL
  const f = (FIELD_OPTIONS[doctype] || []).find((x) => x.fieldname === fieldname)
  return f ? f.label : fieldname
}

// ---------------- API import_excel (whitelist thật) ----------------
export function getTemplate(doctype, variant = 'basic') {
  // -> {file_url, file_name, fields}
  return callMethod(BASE + 'get_template', { doctype, variant })
}

export function previewFile(file_url, doctype, limit = 20) {
  // -> {columns, rows, total_rows, suggested_mapping}
  return callMethod(BASE + 'preview', { file_url, doctype, limit })
}

export function validateRows(file_url, doctype, mapping) {
  // -> {rows: [{row_no, status, messages}], total, ok, error}
  return callMethod(BASE + 'validate_rows', { file_url, doctype, mapping })
}

export function doImport(file_url, doctype, mapping, mode) {
  // -> {created, updated, failed: [{row_no, error}], batch_label}
  return callMethod(BASE + 'do_import', { file_url, doctype, mapping, mode })
}

export function undoImport(names, doctype) {
  // -> {deleted, failed: [{name, error}]}
  return callMethod(BASE + 'undo_import', { names_json: names, doctype })
}

// ---------------- Upload file thật (frappe /api/method/upload_file) ----------------
export async function uploadXlsx(file) {
  // Ưu tiên helper của shell nếu api.js đã có uploadFile
  if (typeof api.uploadFile === 'function') return api.uploadFile(file)

  const fd = new FormData()
  fd.append('file', file, file.name)
  fd.append('is_private', '1')
  const res = await fetch('/api/method/upload_file', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'X-Frappe-CSRF-Token': window.csrf_token || ''
    },
    body: fd
  })
  let body = {}
  try {
    body = await res.json()
  } catch (e) {
    body = {}
  }
  if (!res.ok) {
    throw new Error(
      (body && (body.exception || body._server_messages || body.message)) ||
        `HTTP ${res.status} ${res.statusText}`
    )
  }
  return body.message // File doc: {file_url, file_name, ...}
}

// ---------------- Tiện ích ----------------
export function colLetter(i) {
  // 0 -> A, 25 -> Z, 26 -> AA (tên cột Excel)
  let n = i + 1
  let s = ''
  while (n > 0) {
    const m = (n - 1) % 26
    s = String.fromCharCode(65 + m) + s
    n = Math.floor((n - 1) / 26)
  }
  return s
}

export function downloadCsv(filename, header, rows) {
  const esc = (v) => '"' + String(v === null || v === undefined ? '' : v).replace(/"/g, '""') + '"'
  const csv = '﻿' + [header, ...rows].map((r) => r.map(esc).join(',')).join('\r\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}
