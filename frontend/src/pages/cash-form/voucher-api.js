// voucher-api.js — lớp mỏng cho màn 03 Form phiếu thu/chi, ủy quyền cho api.js
// (shell sở hữu). Giữ nguyên tên + chữ ký export cũ để consumer không phải sửa.

import { uploadFile as apiUploadFile } from '../../api'

// Sửa/xóa document — dùng thẳng bản của shell (cùng hành vi PUT/DELETE /api/resource)
export { updateDoc, deleteDoc } from '../../api'

// Upload tệp đính kèm — giữ chữ ký cũ (file, {doctype, docname, isPrivate}),
// chuyển sang uploadFile(file, doctype, docname, options) của shell.
// Trả về File doc: {name, file_name, file_url, file_size, ...}
export function uploadFile(file, { doctype, docname, isPrivate = 1 } = {}) {
  return apiUploadFile(file, doctype, docname, { is_private: isPrivate })
}
