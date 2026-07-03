<script setup>
// BankVoucherDetailPanel — side-panel PHẢI hiển thị chi tiết 1 chứng từ tiền gửi
// (Payment Entry: UNC chi / Báo có thu / chuyển nội bộ) NGAY trong SPA, thay cho
// hành vi cũ window.open('/app/payment-entry/...') đá người dùng sang Frappe Desk.
//
// Nguồn dữ liệu: getDoc('Payment Entry', name) qua REST resource — đọc 1 bản ghi
// đơn (không phải get_all nhiều field nên KHÔNG dính chặn field-permission v16).
// State THẬT: loading / error (thử lại) / loaded. Không số liệu mẫu.
import { ref, watch } from 'vue'
import { getDoc } from '../../api.js'
import { fmt, fmtDate } from '../../lib/format.js'

const props = defineProps({
  // Bật/tắt panel + mã Payment Entry cần xem (r.so bên BankPage)
  open: { type: Boolean, default: false },
  name: { type: String, default: '' }
})
const emit = defineEmits(['close'])

const loading = ref(false)
const error = ref('')
const doc = ref(null)

async function load() {
  if (!props.name) return
  loading.value = true
  error.value = ''
  doc.value = null
  try {
    doc.value = await getDoc('Payment Entry', props.name)
  } catch (e) {
    error.value = e.message || 'Lỗi không xác định'
  }
  loading.value = false
}

// Nạp lại mỗi lần mở panel hoặc đổi mã chứng từ
watch(
  () => [props.open, props.name],
  () => {
    if (props.open && props.name) load()
  },
  { immediate: true }
)

function close() {
  emit('close')
}

// ---- nhãn phái sinh từ doc (an toàn khi doc null) ----
const D = () => doc.value || {}
function typeLabel() {
  const d = D()
  if (d.payment_type === 'Internal Transfer') return 'Chuyển tiền nội bộ'
  if (d.payment_type === 'Receive') return 'Thu tiền gửi (Báo có)'
  if (d.payment_type === 'Pay') return 'Chi tiền gửi (UNC)'
  return d.payment_type || '—'
}
function statusLabel() {
  const s = D().docstatus
  if (s === 2) return { l: 'Đã hủy', cl: 'var(--danger)', bg: 'var(--danger-soft)' }
  if (s === 1) return { l: 'Đã ghi sổ', cl: 'var(--success)', bg: 'var(--success-soft)' }
  return { l: 'Nháp', cl: 'var(--muted)', bg: 'var(--gray-soft)' }
}
// Số tiền hiển thị: Receive dùng received_amount, còn lại dùng paid_amount
function mainAmount() {
  const d = D()
  const v = d.payment_type === 'Receive' ? d.received_amount || d.paid_amount : d.paid_amount
  return fmt(Number(v) || 0)
}
</script>

<template>
  <!-- Overlay + side-panel phải (giống lớp modal hiện có: inset 0, z cao) -->
  <div
    v-if="open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.4);display:flex;justify-content:flex-end;animation:fadeIn .12s ease"
    @click.self="close"
  >
    <div style="width:520px;max-width:calc(100vw - 40px);height:100%;background:var(--surface);border-left:1px solid var(--border);box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:slideInR .16s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border);flex:none">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7.5l7-4 7 4M4.5 7.5v6.5M15.5 7.5v6.5M3 14h14M2 16.5h16"></path></svg>
        </div>
        <div style="flex:1;min-width:0">
          <div style="font-size:15px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ name || 'Chứng từ tiền gửi' }}</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Chi tiết Payment Entry · chỉ xem</div>
        </div>
        <button class="h-grayt" @click="close" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- loading -->
        <div v-if="loading" style="padding:40px 16px;text-align:center;color:var(--faint);font-size:12.5px">Đang tải chứng từ…</div>

        <!-- error (thử lại) -->
        <div v-else-if="error" style="padding:30px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được chứng từ</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ error }}</div>
          <button class="h-bd" @click="load" style="margin-top:14px;height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Thử lại</button>
        </div>

        <!-- loaded -->
        <template v-else-if="doc">
          <!-- Loại + trạng thái + số tiền -->
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <div style="flex:1;min-width:0">
              <div style="font-size:12.5px;font-weight:600;color:var(--text)">{{ typeLabel() }}</div>
              <div style="font-size:11.5px;color:var(--faint);margin-top:2px">{{ fmtDate(doc.posting_date) }}</div>
            </div>
            <span :style="{ color: statusLabel().cl, background: statusLabel().bg }" style="font-size:11px;font-weight:600;padding:3px 9px;border-radius:20px;white-space:nowrap">{{ statusLabel().l }}</span>
          </div>

          <div style="text-align:right;padding:12px 14px;border:1px solid var(--border);border-radius:10px;background:var(--surface2);margin-bottom:16px">
            <div style="font-size:11.5px;color:var(--faint)">Số tiền</div>
            <div style="font-size:22px;font-weight:700;color:var(--text);margin-top:2px">{{ mainAmount() }}</div>
          </div>

          <!-- Bảng field đặc thù tiền gửi -->
          <div style="display:grid;grid-template-columns:130px 1fr;row-gap:11px;column-gap:12px;font-size:12.5px">
            <div style="color:var(--faint)">Loại thanh toán</div>
            <div style="color:var(--text);font-weight:500">{{ typeLabel() }}</div>

            <template v-if="doc.party_type || doc.party">
              <div style="color:var(--faint)">Đối tượng</div>
              <div style="color:var(--text)">{{ doc.party_name || doc.party || '—' }}<span v-if="doc.party_type" style="color:var(--faint)"> · {{ doc.party_type }}</span></div>
            </template>

            <div style="color:var(--faint)">Tài khoản chi (Có)</div>
            <div style="color:var(--text)">{{ doc.paid_from || '—' }}<span v-if="doc.paid_from_account_currency" style="color:var(--faint)"> · {{ doc.paid_from_account_currency }}</span></div>

            <div style="color:var(--faint)">Tài khoản thu (Nợ)</div>
            <div style="color:var(--text)">{{ doc.paid_to || '—' }}<span v-if="doc.paid_to_account_currency" style="color:var(--faint)"> · {{ doc.paid_to_account_currency }}</span></div>

            <div style="color:var(--faint)">Số tiền chi</div>
            <div style="color:var(--text)">{{ fmt(Number(doc.paid_amount) || 0) }}</div>

            <template v-if="doc.payment_type === 'Receive' && doc.received_amount">
              <div style="color:var(--faint)">Số tiền thu</div>
              <div style="color:var(--text)">{{ fmt(Number(doc.received_amount) || 0) }}</div>
            </template>

            <template v-if="doc.vn_voucher_purpose">
              <div style="color:var(--faint)">Loại lý do</div>
              <div style="color:var(--text)">{{ doc.vn_voucher_purpose }}</div>
            </template>

            <template v-if="doc.vn_payment_method">
              <div style="color:var(--faint)">Phương thức</div>
              <div style="color:var(--text)">{{ doc.vn_payment_method }}</div>
            </template>

            <template v-if="doc.reference_no">
              <div style="color:var(--faint)">Số tham chiếu</div>
              <div style="color:var(--text)">{{ doc.reference_no }}</div>
            </template>

            <template v-if="doc.reference_date">
              <div style="color:var(--faint)">Ngày tham chiếu</div>
              <div style="color:var(--text)">{{ fmtDate(doc.reference_date) }}</div>
            </template>

            <template v-if="doc.remarks">
              <div style="color:var(--faint)">Diễn giải</div>
              <div style="color:var(--text);white-space:pre-line">{{ doc.remarks }}</div>
            </template>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border);flex:none">
        <div style="flex:1"></div>
        <button class="h-bd" @click="close" style="height:34px;padding:0 16px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-bd:hover { border-color: var(--border2) !important; }
.h-grayt:hover { background: var(--gray-soft) !important; color: var(--text) !important; }
@keyframes slideInR { from { transform: translateX(24px); opacity: .6; } to { transform: translateX(0); opacity: 1; } }
</style>
