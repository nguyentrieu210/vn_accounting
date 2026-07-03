// vatClosingStore.js — state + wiring API THẬT cho Kết chuyển thuế GTGT cuối kỳ.
// Nguồn số liệu + ghi sổ: vn_accounting.api.vat_closing.preview_vat_closing /
// close_vat_period. Bù trừ GTGT đầu vào (133/1331 dư Nợ) với đầu ra (3331/33311
// dư Có) bằng bút toán Nợ 33311 / Có 1331 = min(2 số dư). Toast kết quả THẬT.
// Nhân bản khuôn assetStore.js: open, loading/error, saving; reactive object.
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { resolveCompany } from './glUtil.js'

// Ngày cuối kỳ mặc định = ngày cuối tháng trước (thói quen chốt GTGT theo tháng).
function endOfPrevMonth() {
  const d = new Date()
  const last = new Date(d.getFullYear(), d.getMonth(), 0) // ngày 0 tháng này = cuối tháng trước
  const y = last.getFullYear()
  const m = String(last.getMonth() + 1).padStart(2, '0')
  const day = String(last.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

export const vs = reactive({
  open: false,
  company: '',
  toDate: endOfPrevMonth(), // ngày cuối kỳ (YYYY-MM-DD) — dùng cho cả preview + close
  // Preview
  previewLoading: false,
  previewError: '',
  loaded: false, // đã có kết quả preview cho toDate hiện tại chưa
  outputVat: 0, // dư Có 3331* — thuế GTGT đầu ra phải nộp
  inputVat: 0, // dư Nợ 133*  — thuế GTGT đầu vào được khấu trừ
  offset: 0, // số kết chuyển = min(outputVat, inputVat)
  remainingPayable: 0, // sau kết chuyển: còn phải nộp (dư Có 33311)
  remainingDeductible: 0, // sau kết chuyển: còn được khấu trừ chuyển kỳ sau (dư Nợ 133)
  outputAccount: '', // leaf 33311 (dòng ghi Nợ)
  inputAccount: '', // leaf 1331 (dòng ghi Có)
  // Close
  saving: false
})

// Mở modal + tự nạp preview cho ngày cuối kỳ mặc định.
export async function openVatClosing() {
  vs.open = true
  vs.saving = false
  if (!vs.company) vs.company = await resolveCompany()
  await loadPreview()
}

export function closeVatClosing() {
  if (vs.saving) return
  vs.open = false
}

function applyPreview(res) {
  vs.outputVat = Number(res.output_vat) || 0
  vs.inputVat = Number(res.input_vat) || 0
  vs.offset = Number(res.offset) || 0
  vs.remainingPayable = Number(res.remaining_payable) || 0
  vs.remainingDeductible = Number(res.remaining_deductible) || 0
  vs.outputAccount = res.output_account || ''
  vs.inputAccount = res.input_account || ''
  vs.loaded = true
}

// Gọi preview_vat_closing cho vs.toDate — không ghi sổ.
export async function loadPreview() {
  if (!vs.toDate) {
    vs.previewError = 'Chưa chọn ngày cuối kỳ'
    return
  }
  vs.previewLoading = true
  vs.previewError = ''
  vs.loaded = false
  try {
    if (!vs.company) vs.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.vat_closing.preview_vat_closing', {
      company: vs.company,
      to_date: vs.toDate
    })
    applyPreview(res)
  } catch (e) {
    vs.previewError = e.message || 'Không tính được số dư thuế GTGT'
    toast('Không xem trước kết chuyển GTGT được: ' + vs.previewError, 'danger')
  } finally {
    vs.previewLoading = false
  }
}

// Gọi close_vat_period — tạo Journal Entry Nợ 33311 / Có 1331 = offset (nếu >0).
export async function doVatClosing() {
  if (vs.saving) return
  if (!(Number(vs.offset) > 0)) {
    toast('Không có số thuế GTGT để kết chuyển (số kết chuyển = 0)', 'warning')
    return
  }
  vs.saving = true
  try {
    if (!vs.company) vs.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.vat_closing.close_vat_period', {
      company: vs.company,
      posting_date: vs.toDate
    })
    if (res.journal_entry) {
      toast(
        'Đã kết chuyển thuế GTGT — bút toán ' +
          res.journal_entry +
          ' (Nợ 33311 / Có 1331 = ' +
          (Number(res.offset) || 0).toLocaleString('vi-VN') +
          ')',
        'success'
      )
      vs.open = false
    } else {
      toast(res.message || 'Không có số thuế GTGT để kết chuyển', 'info')
      await loadPreview()
    }
  } catch (e) {
    toast('Không kết chuyển thuế GTGT được: ' + (e.message || ''), 'danger')
  } finally {
    vs.saving = false
  }
}
