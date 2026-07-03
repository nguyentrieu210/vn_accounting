<script setup>
// Tab Trả lại hàng bán (Sales Invoice is_return=1, credit note) — nhân bản MISA.
// WIRE THẬT: list qua api.sales_chain.list_sales_returns (server-side, qua guard).
// Nút "Lập trả lại" mở picker chọn 1 hóa đơn bán GỐC đã ghi sổ (không phải phiếu
// trả) rồi emit('return', invoice) — cha (SalesInvoicePage) mở SalesReturnModal đã
// có. Sau khi ghi sổ phiếu trả, cha gọi refresh() qua @done -> load lại danh sách.
import { onMounted, ref } from 'vue'
import { callMethod, getList, toast } from '../../api.js'
import { fmt, fromISO, resolveCompany, periodFilters } from './salesUtils.js'

const emit = defineEmits(['return'])

const company = ref('')
const rows = ref([])
const loading = ref(false)
const loadError = ref('')

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) throw new Error('Chưa có Công ty nào trên hệ thống')
    const data = await callMethod('vn_accounting.api.sales_chain.list_sales_returns', {
      company: company.value,
      limit: 50
    })
    rows.value = Array.isArray(data) ? data : []
  } catch (e) {
    rows.value = []
    loadError.value = 'Không tải được danh sách trả lại hàng bán: ' + (e.message || 'lỗi không xác định')
  } finally {
    loading.value = false
  }
}
onMounted(load)

// Cha gọi lại sau khi ghi sổ 1 phiếu trả (qua ref) để làm mới danh sách.
defineExpose({ load })

function statusPill(r) {
  if (r.docstatus === 2) return { txt: 'ĐÃ HỦY', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (r.docstatus === 1) return { txt: 'ĐÃ GHI SỔ', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { txt: 'NHÁP', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}

// ---------------- Picker chọn hóa đơn gốc để trả ----------------
const picker = ref(false)
const pickerLoading = ref(false)
const pickerError = ref('')
const invoices = ref([]) // hóa đơn bán đã ghi sổ, KHÔNG phải phiếu trả
const chosen = ref('')

async function openPicker() {
  chosen.value = ''
  picker.value = true
  pickerLoading.value = true
  pickerError.value = ''
  try {
    // Hóa đơn bán ĐÃ GHI SỔ (docstatus=1), không phải phiếu trả (is_return=0), của công ty.
    const list = await getList(
      'Sales Invoice',
      { company: company.value, docstatus: 1, is_return: 0 },
      ['name', 'customer_name', 'customer', 'posting_date', 'grand_total', 'outstanding_amount'],
      50,
      'posting_date desc, creation desc'
    )
    invoices.value = Array.isArray(list) ? list : []
  } catch (e) {
    invoices.value = []
    pickerError.value = 'Không tải được danh sách hóa đơn bán: ' + (e.message || 'lỗi không xác định')
  } finally {
    pickerLoading.value = false
  }
}

function confirmPick() {
  const inv = (chosen.value || '').trim()
  if (!inv) {
    toast('Chưa chọn hóa đơn bán gốc để trả lại', 'warning')
    return
  }
  picker.value = false
  emit('return', inv)
}
</script>

<template>
  <div style="flex:1;overflow:auto;min-height:0">
    <div style="max-width:1280px;margin:0 auto;padding:16px 24px 32px">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px">
        <span style="font-size:12.5px;color:var(--muted)">Phiếu trả lại hàng bán (credit note — GL đảo Nợ 511 / Có 131, giảm thẳng công nợ hóa đơn gốc)</span>
        <div style="flex:1"></div>
        <button @click="load" class="sr-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 10a6.5 6.5 0 11-1.9-4.6M16.5 2.5v3h-3"></path></svg>Tải lại</button>
        <button @click="openPicker" class="sr-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4L3.5 8.5 8 13M3.5 8.5H13a3.5 3.5 0 013.5 3.5v0A3.5 3.5 0 0113 15.5H9"></path></svg>Lập trả lại</button>
      </div>

      <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead><tr>
            <th style="width:160px;padding:6px 10px 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số phiếu trả</th>
            <th style="width:110px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày</th>
            <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Khách hàng</th>
            <th style="width:160px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Hóa đơn gốc</th>
            <th style="width:150px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Giá trị trả</th>
            <th style="width:120px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
          </tr></thead>
          <tbody>
            <template v-if="loading">
              <tr v-for="i in 4" :key="'sk' + i">
                <td v-for="c in 6" :key="c" style="padding:11px 10px;border-bottom:1px solid var(--border)"><div class="sr-sk" style="width:70%"></div></td>
              </tr>
            </template>
            <tr v-else-if="loadError">
              <td colspan="6" style="padding:30px 14px;text-align:center">
                <div style="font-size:12.5px;color:var(--danger)">{{ loadError }}</div>
                <button @click="load" class="sr-outline" style="margin-top:12px;height:32px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
              </td>
            </tr>
            <tr v-else-if="!rows.length">
              <td colspan="6" style="padding:36px 14px;text-align:center">
                <div style="font-size:13px;font-weight:600;color:var(--text)">Chưa có phiếu trả lại hàng bán nào</div>
                <div style="font-size:12px;color:var(--muted);margin-top:4px">Bấm "Lập trả lại", chọn hóa đơn bán gốc đã ghi sổ rồi nhập số lượng trả</div>
                <button @click="openPicker" class="sr-primary" style="margin-top:14px;display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Lập trả lại</button>
              </td>
            </tr>
            <template v-else>
              <tr v-for="r in rows" :key="r.name" class="sr-row">
                <td style="padding:8px 10px 8px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums">{{ r.name }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(r.posting_date) }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:280px">{{ r.customer_name || r.customer }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);color:var(--muted);font-size:12px;font-variant-numeric:tabular-nums">{{ r.return_against || '—' }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums;color:var(--danger)">{{ fmt(r.grand_total) }}</td>
                <td style="padding:8px 14px 8px 10px;border-bottom:1px solid var(--border)"><span :style="{ background: statusPill(r).bg, color: statusPill(r).cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:10.5px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ statusPill(r).txt }}</span></td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Picker chọn hóa đơn bán gốc để trả -->
    <div v-if="picker" style="position:fixed;inset:0;background:rgba(16,24,40,.45);display:grid;place-items:center;z-index:100" @click.self="picker = false">
      <div style="width:640px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);animation:popIn .12s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <b style="font-size:14px;font-weight:600;color:var(--text)">Chọn hóa đơn bán để trả lại</b>
          <span style="font-size:11px;color:var(--faint)">Chỉ hóa đơn ĐÃ GHI SỔ (không phải phiếu trả)</span>
          <div style="flex:1"></div>
          <button @click="picker = false" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:7px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>
        <div style="padding:16px 18px">
          <div v-if="pickerLoading" style="display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);padding:16px 0">
            <span class="sr-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
            Đang tải danh sách hóa đơn bán…
          </div>
          <div v-else-if="pickerError" style="padding:8px 0">
            <div style="font-size:12.5px;color:var(--danger)">{{ pickerError }}</div>
            <button @click="openPicker" class="sr-outline" style="margin-top:10px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
          </div>
          <div v-else-if="!invoices.length" style="padding:16px 0;font-size:12.5px;color:var(--muted)">Không có hóa đơn bán đã ghi sổ nào để trả lại.</div>
          <template v-else>
            <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Hóa đơn bán gốc
              <select v-model="chosen" style="margin-top:6px;display:block;width:100%;height:34px;padding:0 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;box-sizing:border-box">
                <option value="">— Chọn hóa đơn —</option>
                <option v-for="inv in invoices" :key="inv.name" :value="inv.name">
                  {{ inv.name }} · {{ inv.customer_name || inv.customer }} · {{ fmt(inv.grand_total) }} · {{ fromISO(inv.posting_date) }}
                </option>
              </select>
            </label>
            <div style="font-size:11px;color:var(--faint);margin-top:8px">Chọn hóa đơn rồi bấm "Tiếp tục" — nhập số lượng trả từng dòng ở bước sau.</div>
          </template>

          <div style="display:flex;align-items:center;gap:12px;margin-top:16px;padding-top:12px;border-top:1px solid var(--border)">
            <div style="flex:1"></div>
            <button @click="picker = false" class="sr-outline" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer">Hủy</button>
            <button @click="confirmPick" :disabled="!chosen" class="sr-primary" style="height:34px;padding:0 16px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer">Tiếp tục</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sr-outline:hover { border-color: var(--border2); }
.sr-primary:hover { background: var(--primary-h); }
.sr-primary:disabled { opacity: 0.6; cursor: default; }
.sr-row:hover { background: var(--surface2); }
.sr-spin { animation: srSpin 0.8s linear infinite; }
@keyframes srSpin { to { transform: rotate(360deg); } }
.sr-sk {
  height: 12px;
  border-radius: 6px;
  background: var(--surface2);
  animation: srPulse 1.2s ease-in-out infinite;
}
@keyframes srPulse {
  0%, 100% { opacity: 0.55; }
  50% { opacity: 1; }
}
</style>
