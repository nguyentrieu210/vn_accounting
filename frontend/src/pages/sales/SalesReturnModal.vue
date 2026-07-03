<script setup>
// Modal Trả lại hàng bán / Giảm giá hàng bán (credit note) — nhân bản MISA.
// WIRE THẬT: nạp dòng gốc + SL đã trả qua api.sales_chain.get_invoice_return_info
// (server-side, qua guard); Cất -> create_sales_return: Sales Invoice is_return=1
// qty ÂM, insert+SUBMIT -> ERPNext tự đảo GL (Nợ 511 / Có 131, đảo cả 3331 nếu
// hóa đơn có thuế) và trừ THẲNG công nợ hóa đơn gốc. Server chặn trả quá SL.
import { onMounted, ref } from 'vue'
import { callMethod, toast } from '../../api.js'
import { fmt, fromISO } from './salesUtils.js'

const props = defineProps({
  // Tên Sales Invoice gốc (đã ghi sổ) cần trả hàng
  invoice: { type: String, required: true }
})
const emit = defineEmits(['close', 'done'])

const state = ref('loading') // loading | ready | error
const error = ref('')
const info = ref(null)
const lines = ref([]) // [{item_code, item_name, qty, returned_qty, remaining_qty, rate, tra}]
const saving = ref(false)

async function load() {
  state.value = 'loading'
  error.value = ''
  try {
    const data = await callMethod('vn_accounting.api.sales_chain.get_invoice_return_info', {
      invoice_name: props.invoice
    })
    info.value = data
    lines.value = (data.items || []).map((it) => ({ ...it, tra: 0 }))
    state.value = 'ready'
  } catch (e) {
    state.value = 'error'
    error.value = 'Không tải được thông tin hóa đơn: ' + (e.message || 'lỗi không xác định')
  }
}
onMounted(load)

function setTra(line, v) {
  // Chỉ nhận số (cho phép lẻ), kẹp trong [0, SL còn được trả]
  let n = parseFloat(String(v).replace(',', '.').replace(/[^\d.]/g, ''))
  if (isNaN(n) || n < 0) n = 0
  if (n > line.remaining_qty) n = line.remaining_qty
  line.tra = n
}

function totalReturn() {
  return lines.value.reduce((a, l) => a + (Number(l.tra) || 0) * (Number(l.rate) || 0), 0)
}

async function save() {
  if (saving.value) return
  const rows = lines.value
    .filter((l) => Number(l.tra) > 0)
    .map((l) => ({ item_code: l.item_code, qty: Number(l.tra) }))
  if (!rows.length) {
    toast('Chưa nhập số lượng trả cho dòng nào', 'warning')
    return
  }
  saving.value = true
  try {
    const res = await callMethod('vn_accounting.api.sales_chain.create_sales_return', {
      invoice_name: props.invoice,
      rows
    })
    toast(
      `Đã ghi sổ phiếu trả hàng ${res.return_invoice} (${fmt(Math.abs(res.grand_total))}) — công nợ ${props.invoice} còn ${fmt(res.original_outstanding)}`,
      'success'
    )
    emit('done', res.return_invoice)
  } catch (e) {
    toast('Lỗi trả lại hàng: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div style="position:fixed;inset:0;background:rgba(16,24,40,.45);display:grid;place-items:center;z-index:100" @click.self="$emit('close')">
    <div style="width:720px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);animation:popIn .12s ease">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <b style="font-size:14px;font-weight:600;color:var(--text)">Trả lại hàng bán — {{ invoice }}</b>
        <span style="font-size:11px;color:var(--faint)">Backend: Sales Invoice is_return=1 (credit note, GL đảo Nợ 511 / Có 131)</span>
        <div style="flex:1"></div>
        <button @click="$emit('close')" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:7px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <div style="padding:16px 18px">
        <div v-if="state === 'loading'" style="display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);padding:20px 0">
          <span class="th-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
          Đang tải dòng hàng của hóa đơn…
        </div>
        <div v-else-if="state === 'error'" style="padding:10px 0">
          <div style="font-size:12.5px;color:var(--danger)">{{ error }}</div>
          <button @click="load" class="th-outline" style="margin-top:10px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
        </div>

        <template v-else>
          <div style="display:flex;gap:22px;flex-wrap:wrap;font-size:12.5px;color:var(--muted);margin-bottom:12px">
            <span>Khách hàng: <b style="color:var(--text);font-weight:600">{{ info.customer_name || info.customer }}</b></span>
            <span>Ngày hóa đơn: <b style="color:var(--text);font-weight:600;font-variant-numeric:tabular-nums">{{ fromISO(info.posting_date) }}</b></span>
            <span>Tổng hóa đơn: <b style="color:var(--text);font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(info.grand_total) }}</b></span>
            <span>Công nợ còn: <b style="color:var(--text);font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(info.outstanding_amount) }}</b></span>
            <span v-if="info.update_stock" style="color:var(--warning)">Hóa đơn kiêm xuất kho — phiếu trả sẽ NHẬP LẠI kho theo dòng gốc</span>
          </div>

          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead><tr>
              <th style="width:140px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Mã hàng</th>
              <th style="padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Tên hàng</th>
              <th style="width:70px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">SL gốc</th>
              <th style="width:70px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Đã trả</th>
              <th style="width:100px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Đơn giá</th>
              <th style="width:90px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">SL trả</th>
              <th style="width:110px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Tiền trả</th>
            </tr></thead>
            <tbody>
              <tr v-for="l in lines" :key="l.item_code">
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12px">{{ l.item_code }}</td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:220px">{{ l.item_name }}</td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ l.qty }}</td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ l.returned_qty }}</td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(l.rate) }}</td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)">
                  <input :value="l.tra" @input="setTra(l, $event.target.value)" :disabled="l.remaining_qty <= 0" :title="'Tối đa ' + l.remaining_qty" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;font-variant-numeric:tabular-nums;box-sizing:border-box" />
                </td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums;color:var(--danger)">{{ Number(l.tra) > 0 ? '−' + fmt(Number(l.tra) * l.rate) : '—' }}</td>
              </tr>
            </tbody>
          </table>
          <div style="font-size:11px;color:var(--faint);margin-top:6px">SL trả tối đa = SL gốc − đã trả các phiếu trước. Tiền trả chưa gồm thuế — server đảo thuế theo hóa đơn gốc khi ghi sổ.</div>

          <div style="display:flex;align-items:center;gap:14px;margin-top:14px;padding-top:12px;border-top:1px solid var(--border)">
            <div style="flex:1"></div>
            <span style="font-size:12px;color:var(--muted)">Tiền hàng trả lại <b style="font-size:16px;font-weight:600;color:var(--danger);font-variant-numeric:tabular-nums;margin-left:6px">−{{ fmt(totalReturn()) }}</b></span>
            <button @click="$emit('close')" class="th-outline" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer">Hủy</button>
            <button @click="save" :disabled="saving" class="th-danger" style="height:34px;padding:0 16px;border:none;border-radius:8px;background:var(--danger);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang ghi sổ…' : 'Ghi sổ phiếu trả hàng' }}</button>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.th-outline:hover { border-color: var(--border2); }
.th-danger:hover { filter: brightness(0.94); }
.th-danger:disabled { opacity: 0.7; cursor: default; }
.th-spin { animation: thSpin 0.8s linear infinite; }
@keyframes thSpin { to { transform: rotate(360deg); } }
</style>
