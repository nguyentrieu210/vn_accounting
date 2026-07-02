// voucher-api.js — helper HTTP cục bộ cho màn 03 Form phiếu thu/chi.
// api.js (shell sở hữu) chưa có updateDoc/uploadFile/deleteDoc — viết wrapper
// tại đây trên nền request() dùng chung; khi shell bổ sung thì thay import.

import { request } from '../../api'

// Sửa document đã có (PUT /api/resource) — dùng cho "sửa nháp tại chỗ"
export function updateDoc(doctype, name, data) {
  return request(
    'PUT',
    `/api/resource/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}`,
    data
  )
}

// Xóa document (dùng gỡ File đính kèm)
export function deleteDoc(doctype, name) {
  return request(
    'DELETE',
    `/api/resource/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}`
  )
}

// Upload tệp đính kèm thật — POST multipart /api/method/upload_file.
// request() của shell chỉ gửi JSON nên gọi fetch trực tiếp (cùng CSRF header).
export async function uploadFile(file, { doctype, docname, isPrivate = 1 } = {}) {
  const fd = new FormData()
  fd.append('file', file, file.name)
  fd.append('is_private', String(isPrivate))
  if (doctype) fd.append('doctype', doctype)
  if (docname) fd.append('docname', docname)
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
    const err = new Error(
      (body && (body.exception || body._server_messages || body.message)) ||
        `HTTP ${res.status} ${res.statusText}`
    )
    err.status = res.status
    err.body = body
    throw err
  }
  return body.message // File doc: {name, file_name, file_url, file_size, ...}
}
