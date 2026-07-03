// api.js — lớp gọi Frappe REST + toast store dùng chung toàn app
import { reactive } from 'vue'

// ---------------- Toasts (port từ design: toast icons/màu) ----------------
const TOAST_ICONS = {
  success: 'M4 10.5l4 4 8-9',
  info: 'M10 9v5M10 6.2v.1M10 17.5a7.5 7.5 0 110-15 7.5 7.5 0 010 15',
  warning: 'M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z',
  danger: 'M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z',
  locked: 'M6 9V6.5a4 4 0 018 0V9M5 9h10v7.5H5z'
}
const TOAST_COLORS = {
  success: 'var(--success)',
  info: 'var(--primary)',
  warning: 'var(--warning)',
  danger: 'var(--danger)',
  locked: 'var(--locked)'
}

const toasts = reactive([])

export function toast(msg, kind = 'info') {
  const id = Math.random().toString(36).slice(2)
  toasts.push({
    id,
    msg,
    cl: TOAST_COLORS[kind] || TOAST_COLORS.info,
    d: TOAST_ICONS[kind] || TOAST_ICONS.info
  })
  setTimeout(() => {
    const i = toasts.findIndex((t) => t.id === id)
    if (i > -1) toasts.splice(i, 1)
  }, 3400)
}

export function useToast() {
  return { toasts, toast }
}

// ---------------- HTTP core ----------------
// Làm sạch thông điệp lỗi Frappe cho người dùng: ưu tiên _server_messages
// (thông điệp frappe.throw/msgprint, thường tiếng Việt), bỏ tiền tố kỹ thuật
// "frappe.exceptions.XxxError:" / "pymysql...:" và thẻ HTML.
function cleanError(body) {
  if (body && body._server_messages) {
    try {
      const texts = JSON.parse(body._server_messages)
        .map((m) => {
          try {
            return JSON.parse(m).message
          } catch (e) {
            return m
          }
        })
        .filter(Boolean)
        .map((t) => String(t).replace(/<[^>]+>/g, '').trim())
        .filter(Boolean)
      if (texts.length) return texts.join(' · ')
    } catch (e) {
      /* rơi xuống exception */
    }
  }
  if (body && body.exception) {
    return String(body.exception)
      .replace(/^[\w.]+(Error|Exception):\s*/, '')
      .replace(/<[^>]+>/g, '')
      .trim()
  }
  if (body && body.message && typeof body.message === 'string') return body.message
  return null
}

async function parseResponse(res) {
  let body = {}
  try {
    body = await res.json()
  } catch (e) {
    body = {}
  }

  if (!res.ok) {
    const raw = JSON.stringify(body)
    if (res.status === 403 && /csrf/i.test(raw)) {
      toast('Phiên làm việc không hợp lệ (CSRF) — hãy tải lại trang rồi thao tác lại', 'warning')
    }
    const err = new Error(cleanError(body) || `HTTP ${res.status} ${res.statusText}`)
    err.status = res.status
    err.body = body
    throw err
  }

  if (body && body.message !== undefined) return body.message
  if (body && body.data !== undefined) return body.data
  return body
}

export async function request(method, path, data) {
  const opts = {
    method,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'X-Frappe-CSRF-Token': window.csrf_token || ''
    }
  }
  let url = path
  if (data && (method === 'GET' || method === 'HEAD')) {
    const qs = new URLSearchParams()
    for (const [k, v] of Object.entries(data)) {
      if (v === undefined || v === null) continue
      qs.append(k, typeof v === 'string' ? v : JSON.stringify(v))
    }
    const q = qs.toString()
    if (q) url += (url.includes('?') ? '&' : '?') + q
  } else if (data !== undefined) {
    opts.headers['Content-Type'] = 'application/json'
    opts.body = JSON.stringify(data)
  }

  const res = await fetch(url, opts)
  return parseResponse(res)
}

// ---------------- Helpers Frappe ----------------
export function getList(doctype, filters = {}, fields = ['name'], limit = 20, order_by) {
  return request('GET', `/api/resource/${encodeURIComponent(doctype)}`, {
    filters,
    fields,
    limit_page_length: limit,
    order_by
  })
}

export function getDoc(doctype, name) {
  return request(
    'GET',
    `/api/resource/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}`
  )
}

export function insertDoc(doc) {
  return request('POST', `/api/resource/${encodeURIComponent(doc.doctype)}`, doc)
}

export function updateDoc(doctype, name, data) {
  return request(
    'PUT',
    `/api/resource/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}`,
    data
  )
}

export function deleteDoc(doctype, name) {
  return request(
    'DELETE',
    `/api/resource/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}`
  )
}

export function getCount(doctype, filters = {}) {
  return request('POST', '/api/method/frappe.client.get_count', { doctype, filters })
}

// Upload tệp đính kèm — multipart /api/method/upload_file (KHÔNG set Content-Type,
// để browser tự thêm boundary). Trả về File doc {file_url, name, ...}.
export async function uploadFile(file, doctype, docname, options = {}) {
  const fd = new FormData()
  fd.append('file', file, file.name)
  if (doctype) fd.append('doctype', doctype)
  if (docname) fd.append('docname', docname)
  fd.append('is_private', options.is_private ? '1' : '0')
  if (options.fieldname) fd.append('fieldname', options.fieldname)
  if (options.folder) fd.append('folder', options.folder)
  const res = await fetch('/api/method/upload_file', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'X-Frappe-CSRF-Token': window.csrf_token || ''
    },
    body: fd
  })
  return parseResponse(res)
}

export function submitDoc(doc) {
  return request('POST', '/api/method/frappe.client.submit', { doc })
}

export function callMethod(dotted, args = {}) {
  return request('POST', `/api/method/${dotted}`, args)
}

export function runReport(reportName, filters = {}) {
  return request('POST', '/api/method/frappe.desk.query_report.run', {
    report_name: reportName,
    filters
  })
}

export default {
  request,
  getList,
  getDoc,
  insertDoc,
  updateDoc,
  deleteDoc,
  getCount,
  uploadFile,
  submitDoc,
  callMethod,
  runReport,
  toast,
  useToast
}
