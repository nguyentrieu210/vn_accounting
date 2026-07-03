// adjustInvoiceStore.js — WIRE THẬT: lập HĐ điều chỉnh / thay thế / chiết khấu.
// Gọi backend vn_accounting.api.einvoice.create_adjustment_invoice để tạo Sales
// Invoice nháp mới giữ liên kết ngược (vn_original_invoice) tới hóa đơn gốc, đồng
// thời chuyển trạng thái HĐ gốc (Đã điều chỉnh / Đã thay thế) nếu gốc đã phát hành.
// HĐ mới KHÔNG tự ghi sổ — kế toán rà soát số liệu chênh lệch rồi mới ghi sổ.
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'

// Các loại HĐ xử lý sai sót cho phép lập (khớp _ADJ_TYPES ở backend).
export const ADJ_TYPES = [
  { v: 'Điều chỉnh', label: 'Hóa đơn điều chỉnh', hint: 'Điều chỉnh tăng/giảm số liệu HĐ gốc (gốc → Đã điều chỉnh)' },
  { v: 'Thay thế', label: 'Hóa đơn thay thế', hint: 'Thay thế toàn bộ HĐ gốc bị sai (gốc → Đã thay thế)' },
  { v: 'Chiết khấu', label: 'Hóa đơn chiết khấu thương mại', hint: 'Chiết khấu cuối kỳ — không đổi trạng thái HĐ gốc' }
]

export const adj = reactive({
  open: false,
  original: '', // tên Sales Invoice gốc
  adjType: 'Điều chỉnh',
  reason: '',
  saving: false
})

export function openAdjustInvoice(originalName) {
  adj.open = true
  adj.original = originalName || ''
  adj.adjType = 'Điều chỉnh'
  adj.reason = ''
  adj.saving = false
}

export function closeAdjustInvoice() {
  if (adj.saving) return
  adj.open = false
}

// Lập HĐ mới. onSaved(result) chạy sau khi tạo xong để màn danh sách tải lại.
export async function saveAdjustInvoice(onSaved) {
  if (adj.saving) return null
  if (!adj.original) {
    toast('Chưa xác định được hóa đơn gốc để lập điều chỉnh/thay thế', 'warning')
    return null
  }
  if (!ADJ_TYPES.some((t) => t.v === adj.adjType)) {
    toast('Chọn loại hóa đơn (điều chỉnh / thay thế / chiết khấu) trước khi lập', 'warning')
    return null
  }
  adj.saving = true
  try {
    const res = await callMethod('vn_accounting.api.einvoice.create_adjustment_invoice', {
      original_invoice: adj.original,
      adj_type: adj.adjType,
      reason: (adj.reason || '').trim() || null
    })
    const newName = (res && res.new_invoice) || ''
    toast('Đã lập ' + adj.adjType.toLowerCase() + ' ' + newName + ' (nháp, chờ rà soát số liệu)', 'success')
    adj.open = false
    if (typeof onSaved === 'function') onSaved(res)
    return res
  } catch (e) {
    toast('Không lập được hóa đơn điều chỉnh/thay thế: ' + (e.message || ''), 'danger')
    return null
  } finally {
    adj.saving = false
  }
}
