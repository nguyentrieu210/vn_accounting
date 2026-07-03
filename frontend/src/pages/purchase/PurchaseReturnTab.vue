<script setup>
// Tab "Trả lại hàng mua" (debit note) — WIRE THẬT qua api.purchase_extra:
//   list_purchase_returns (bảng phiếu trả) + nút "Lập trả lại" mở modal:
//   chọn 1 hóa đơn mua gốc đã ghi sổ -> get_purchase_invoice_return_info (dòng
//   hàng + SL còn được trả) -> create_purchase_return: Purchase Invoice
//   is_return=1 qty ÂM, insert+SUBMIT -> ERPNext đảo GL (Nợ 331 / Có 156,152,632,
//   đảo cả 1331 nếu có thuế) và trừ THẲNG công nợ hóa đơn gốc. Server chặn trả quá.
import { onMounted, ref } from 'vue'
import { getList, callMethod, toast } from '../../api.js'
import { fmt, fromISO, resolveCompany } from './purchaseUtils.js'

const state = ref('loading') // loading | ready | error
const error = ref('')
const company = ref('')
const returns = ref([])

// Modal chọn hóa đơn gốc
const showPick = ref(false)
const pickList = ref([])
const pickLoading = ref(false)

// Modal trả hàng
const modalInvoice = ref('') // tên PI gốc đang mở modal trả
const modalState = ref('') // '' | loading | ready | error
const modalError = ref('')
const info = ref(null)
const lines = ref([])
const saving = ref(false)

async function loadReturns() {
  state.value = 'loading'
  error.value = ''
  try {
    company.value = await resolveCompany()
    returns.value = await callMethod('vn_accounting.api.purchase_extra.list_purchase_returns', {
      company: company.value
    })
    state.value = 'ready'
  } catch (e) {
    state.value = 'error'
    error.value = 'Không tải được phiếu trả hàng mua: ' + (e.message || 'lỗi không xác định')
  }
}
onMounted(loadReturns)

async function openPick() {
  showPick.value = true
  pickLoading.value = true
  try {
    // Hóa đơn mua đã ghi sổ, chưa phải phiếu trả — để chọn làm gốc
    pickList.value = await getList(
      'Purchase Invoice',
      { company: company.value, docstatus: 1, is_return: 0 },
      ['name', 'supplier_name', 'posting_date', 'grand_total', 'outstanding_amount'],
      100,
      'posting_date desc, creation desc'
    )
  } catch (e) {
    toast('Không tải được danh sách hóa đơn mua: ' + (e.message || 'lỗi'), 'danger')
    pickList.value = []
  } finally {
    pickLoading.value = false
  }
}

async function openReturn(piName) {
  showPick.value = false
  modalInvoice.value = piName
  modalState.value = 'loading'
  modalError.value = ''
  try {
    const data = await callMethod(
      'vn_accounting.api.purchase_extra.get_purchase_invoice_return_info',
      { invoice_name: piName }
    )
    info.value = data
    lines.value = (data.items || []).map((it) => ({ ...it, tra: 0 }))
    modalState.value = 'ready'
  } catch (e) {
    modalState.value = 'error'
    modalError.value = 'Không tải được thông tin hóa đơn: ' + (e.message || 'lỗi không xác định')
  }
}

function closeReturn() {
  modalInvoice.value = ''
  modalState.value = ''
  info.value = null
  lines.value = []
}

function setTra(line, v) {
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
    const res = await callMethod('vn_accounting.api.purchase_extra.create_purchase_return', {
      pi_name: modalInvoice.value,
      rows
    })
    toast(
      `Đã ghi sổ phiếu trả hàng mua ${res.return_invoice} (${fmt(Math.abs(res.grand_total))}) — công nợ ${modalInvoice.value} còn ${fmt(res.original_outstanding)}`,
      'success'
    )
    closeReturn()
    loadReturns()
  } catch (e) {
    toast('Lỗi trả lại hàng mua: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    saving.value = false
  }
}

function statusPill(r) {
  if (r.docstatus === 2) return { txt: 'ĐÃ HỦY', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (r.docstatus === 1) return { txt: 'ĐÃ GHI SỔ', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { txt: 'NHÁP', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <span style="color:var(--muted)">Mua hàng</span><span>/</span>
        <span style="color:var(--text);font-weight:600">Trả lại hàng mua</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Debit note — đảo Nợ 331 / Có 156,152,632, giảm công nợ phải trả</span>
      <button @click="loadReturns" class="bh-outline" style="height:32px;padding:0 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Tải lại</button>
      <button @click="openPick" class="bh-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Lập trả lại</button>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:1280px;margin:0 auto;padding:16px 24px 32px">
        <div v-if="state === 'loading'" style="display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);padding:24px">
          <span class="th-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
          Đang tải phiếu trả hàng mua…
        </div>
        <div v-else-if="state === 'error'" style="padding:24px">
          <div style="font-size:12.5px;color:var(--danger)">{{ error }}</div>
          <button @click="loadReturns" class="bh-outline" style="margin-top:10px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
        </div>

        <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead><tr>
              <th style="width:170px;padding:6px 10px 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số phiếu trả</th>
              <th style="width:110px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày</th>
              <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Nhà cung cấp</th>
              <th style="width:170px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trả cho hóa đơn</th>
              <th style="width:140px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Giá trị trả</th>
              <th style="width:120px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
            </tr></thead>
            <tbody>
              <tr v-if="!returns.length"><td colspan="6" style="padding:28px;text-align:center;color:var(--faint);font-size:12.5px">Chưa có phiếu trả hàng mua nào. Bấm "Lập trả lại" để tạo mới.</td></tr>
              <tr v-for="r in returns" :key="r.name">
                <td style="padding:7px 10px 7px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px">{{ r.name }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(r.posting_date) }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:240px">{{ r.supplier_name || r.supplier }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);color:var(--muted);font-size:12px">{{ r.return_against || '—' }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums;color:var(--danger)">{{ fmt(r.grand_total) }}</td>
                <td style="padding:7px 14px 7px 10px;border-bottom:1px solid var(--border)">
                  <span :style="{ background: statusPill(r).bg, color: statusPill(r).cl }" style="display:inline-block;padding:2px 8px;border-radius:20px;font-size:10.5px;font-weight:700;letter-spacing:.02em">{{ statusPill(r).txt }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Modal chọn hóa đơn gốc -->
    <div v-if="showPick" style="position:fixed;inset:0;background:rgba(16,24,40,.45);display:grid;place-items:center;z-index:100" @click.self="showPick = false">
      <div style="width:720px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);animation:popIn .12s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <b style="font-size:14px;font-weight:600;color:var(--text)">Chọn hóa đơn mua để trả lại</b>
          <div style="flex:1"></div>
          <button @click="showPick = false" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:7px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>
        <div style="padding:12px 18px 18px">
          <div v-if="pickLoading" style="font-size:12.5px;color:var(--muted);padding:14px 0">Đang tải hóa đơn mua…</div>
          <table v-else style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead><tr>
              <th style="padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Số hóa đơn</th>
              <th style="padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Nhà cung cấp</th>
              <th style="width:100px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Ngày</th>
              <th style="width:120px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Tổng tiền</th>
              <th style="width:90px;background:var(--surface2);border-bottom:1px solid var(--border)"></th>
            </tr></thead>
            <tbody>
              <tr v-if="!pickList.length"><td colspan="5" style="padding:20px;text-align:center;color:var(--faint)">Không có hóa đơn mua đã ghi sổ.</td></tr>
              <tr v-for="pi in pickList" :key="pi.name">
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary)">{{ pi.name }}</td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:200px">{{ pi.supplier_name }}</td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(pi.posting_date) }}</td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(pi.grand_total) }}</td>
                <td style="padding:4px 8px;border-bottom:1px solid var(--border);text-align:right"><button @click="openReturn(pi.name)" class="bh-outline" style="height:26px;padding:0 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--primary);font-size:12px;font-weight:600;cursor:pointer">Chọn</button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Modal trả hàng -->
    <div v-if="modalInvoice" style="position:fixed;inset:0;background:rgba(16,24,40,.45);display:grid;place-items:center;z-index:101" @click.self="closeReturn">
      <div style="width:720px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);animation:popIn .12s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <b style="font-size:14px;font-weight:600;color:var(--text)">Trả lại hàng mua — {{ modalInvoice }}</b>
          <span style="font-size:11px;color:var(--faint)">Purchase Invoice is_return=1 (đảo Nợ 331 / Có 156,152,632)</span>
          <div style="flex:1"></div>
          <button @click="closeReturn" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:7px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>
        <div style="padding:16px 18px">
          <div v-if="modalState === 'loading'" style="display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);padding:20px 0">
            <span class="th-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
            Đang tải dòng hàng của hóa đơn…
          </div>
          <div v-else-if="modalState === 'error'" style="padding:10px 0">
            <div style="font-size:12.5px;color:var(--danger)">{{ modalError }}</div>
          </div>
          <template v-else-if="modalState === 'ready'">
            <div style="display:flex;gap:22px;flex-wrap:wrap;font-size:12.5px;color:var(--muted);margin-bottom:12px">
              <span>Nhà cung cấp: <b style="color:var(--text);font-weight:600">{{ info.supplier_name || info.supplier }}</b></span>
              <span>Ngày hóa đơn: <b style="color:var(--text);font-weight:600;font-variant-numeric:tabular-nums">{{ fromISO(info.posting_date) }}</b></span>
              <span>Tổng hóa đơn: <b style="color:var(--text);font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(info.grand_total) }}</b></span>
              <span>Công nợ còn: <b style="color:var(--text);font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(info.outstanding_amount) }}</b></span>
              <span v-if="info.update_stock" style="color:var(--warning)">Hóa đơn kiêm nhập kho — phiếu trả sẽ XUẤT lại kho theo dòng gốc</span>
            </div>

            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
              <thead><tr>
                <th style="width:150px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Mã hàng</th>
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
                  <td style="padding:6px 8px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:200px">{{ l.item_name }}</td>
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
              <button @click="closeReturn" class="bh-outline" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer">Hủy</button>
              <button @click="save" :disabled="saving" class="bh-danger" style="height:34px;padding:0 16px;border:none;border-radius:8px;background:var(--danger);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang ghi sổ…' : 'Ghi sổ phiếu trả hàng' }}</button>
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bh-outline:hover { border-color: var(--border2); }
.bh-primary:hover { filter: brightness(0.96); }
.bh-danger:hover { filter: brightness(0.94); }
.bh-primary:disabled, .bh-outline:disabled, .bh-danger:disabled { opacity: 0.6; cursor: default; }
.th-spin { animation: thSpin 0.8s linear infinite; }
@keyframes thSpin { to { transform: rotate(360deg); } }
</style>
