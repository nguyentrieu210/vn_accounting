<script setup>
// OpeningBalancePage.vue — 08 Số dư ban đầu: mục theo nhóm TK + tiến độ + cân đối THẬT + 3 cách nhập
// Port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1544-1576)
// TOÀN BỘ số liệu THẬT từ api/utils.get_opening_status (GL Entry is_opening='Yes') — không mock
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, toast } from '../api.js'
import { fmt, resolveCompany } from './masters/masterConfig.js'
import OpeningItemCard from './opening/OpeningItemCard.vue'
import StockOpeningModal from './opening/StockOpeningModal.vue'
import OpeningExcelModal from './opening/OpeningExcelModal.vue'
import { openOpeningStock } from './opening/openingStockStore.js'
import { openOpeningImport } from './opening/openingImportStore.js'

const router = useRouter()

// Cấu hình tĩnh hợp lệ: nhãn + icon (SVG copy nguyên từ design) + nhóm TK backend + doctype tham chiếu.
// groupKey khớp get_opening_status.groups[].key; hasPrevYear=false → nút "Từ năm trước" disabled (chưa có hạ tầng).
// CARDS.filter theo nhóm backend thật — mỗi card lấy entries/debit/credit từ get_opening_status.
const CARDS = [
  { name: 'Tiền mặt', groupKey: 'cash', unit: 'tài khoản', doctype: 'Account', d: 'M2.5 5.5h15v9h-15zM2.5 8.5h15M6 11.5h3' },
  { name: 'Tài khoản ngân hàng', groupKey: 'bank', unit: 'tài khoản', doctype: 'Bank Account', d: 'M3 7.5l7-4 7 4M4.5 7.5v6.5M15.5 7.5v6.5M3 14h14M2 16.5h16' },
  { name: 'Khách hàng (phải thu)', groupKey: 'receivable', unit: 'khách', doctype: 'Customer', d: 'M7.5 8.8a2.6 2.6 0 100-5.2 2.6 2.6 0 000 5.2zM2.5 16.5a5 5 0 0110 0M12.8 4a2.6 2.6 0 010 4.5M14.3 11.7a5 5 0 013.2 4.8' },
  { name: 'Nhà cung cấp (phải trả)', groupKey: 'payable', unit: 'NCC', doctype: 'Supplier', d: 'M2.5 3.5h2l2 9.5h8l2-6.5H6M8.5 16a1 1 0 100 2 1 1 0 000-2zM13.5 16a1 1 0 100 2 1 1 0 000-2z' },
  { name: 'Kho — vật tư hàng hóa', groupKey: 'stock', unit: 'mặt hàng', doctype: 'Item', d: 'M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7' },
  { name: 'Tài sản cố định', groupKey: 'fixed_asset', unit: 'TSCĐ', doctype: 'Asset', d: 'M4 17V3.5h8V17M7.3 6.5h.1M7.3 9.5h.1M12 17V9.5h4V17M2.5 17h15' },
  { name: 'Tài khoản khác', groupKey: 'other', unit: 'bút toán', doctype: null, d: 'M4.5 16.5v-6M9.5 16.5v-12M14.5 16.5v-8.5M2.5 18.2h15' }
]

const state = ref('loading') // 'loading' | 'ready' | 'empty' | 'error'
const errorMsg = ref('')
const company = ref('')
const status = reactive({ total_debit: 0, total_credit: 0, balanced: true, total_entries: 0, groupMap: {} })
const counts = reactive({}) // doctype -> số bản ghi thật

async function load() {
  state.value = 'loading'
  errorMsg.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) {
      state.value = 'empty'
      return
    }
    const res = await callMethod('vn_accounting.api.utils.get_opening_status', { company: company.value })
    status.total_debit = Number(res.total_debit) || 0
    status.total_credit = Number(res.total_credit) || 0
    status.balanced = !!res.balanced
    status.total_entries = Number(res.total_entries) || 0
    const gm = {}
    for (const g of res.groups || []) gm[g.key] = g
    status.groupMap = gm
    // Đếm bản ghi tham chiếu thật cho phụ đề (song song, không chặn hiển thị số dư)
    loadCounts()
    state.value = status.total_entries > 0 ? 'ready' : 'empty'
  } catch (e) {
    state.value = 'error'
    errorMsg.value = e.message || 'Không tải được trạng thái số dư ban đầu'
  }
}

async function loadCounts() {
  const doctypes = [...new Set(CARDS.map((c) => c.doctype).filter(Boolean))]
  await Promise.allSettled(
    doctypes.map(async (dt) => {
      try {
        const n = await callMethod('frappe.client.get_count', { doctype: dt })
        if (typeof n === 'number') counts[dt] = n
      } catch (e) {
        /* không có quyền/doctype — phụ đề bỏ phần đếm, vẫn hiển thị số dư thật */
      }
    })
  )
}

// Phụ đề card: entries mở sổ thật + số dư ròng thật của nhóm (|Nợ − Có|), kèm đếm đối tượng nếu có.
function cardSub(c) {
  const g = status.groupMap[c.groupKey]
  const entries = g ? Number(g.entries) || 0 : 0
  if (!entries) return 'Chưa khai'
  const net = (Number(g.debit) || 0) - (Number(g.credit) || 0)
  const amount = fmt(Math.abs(net))
  const cnt = c.doctype && typeof counts[c.doctype] === 'number' ? counts[c.doctype] : null
  const head = cnt !== null ? `${cnt} ${c.unit}` : `${entries} bút toán`
  return `${head} · ${amount}`
}

const cards = computed(() =>
  CARDS.map((c) => {
    const g = status.groupMap[c.groupKey]
    const done = !!(g && Number(g.entries) > 0)
    return {
      key: c.groupKey,
      name: c.name,
      sub: cardSub(c),
      d: c.d,
      st: done ? 'Hoàn tất' : 'Chưa nhập',
      stBg: done ? 'var(--success-soft)' : 'var(--gray-soft)',
      stCl: done ? 'var(--success)' : 'var(--muted)',
      icBg: done ? 'var(--success-soft)' : 'var(--surface2)',
      icCl: done ? 'var(--success)' : 'var(--faint)',
      hasPrevYear: false // chưa có hạ tầng chuyển số dư năm trước → nút disabled + tooltip thật
    }
  })
)

// Tiến độ + cân đối — tính THẬT từ get_opening_status
const opDone = computed(() => cards.value.filter((c) => c.st === 'Hoàn tất').length)
const opTotal = computed(() => cards.value.length)
const opPct = computed(() => (opTotal.value ? Math.round((opDone.value / opTotal.value) * 100) : 0))
const opTotNo = computed(() => fmt(status.total_debit))
const opTotCo = computed(() => fmt(status.total_credit))
const opBalCl = computed(() => (status.balanced ? 'var(--success)' : 'var(--danger)'))
const opBalBd = computed(() => (status.balanced ? 'var(--success)' : 'var(--danger)'))

onMounted(load)

// --- Nhập tay: mở Journal Entry is_opening PREFILL THẬT trên desk Frappe ---
// Gọi api/misc.get_opening_entry_prefill (đọc thật danh sách TK chi tiết + số dư sổ
// hiện có theo nhóm) → dựng sẵn dòng con `accounts` với chiều Nợ/Có gợi ý, rồi đẩy
// vào localStorage 'route_options' (Frappe desk đọc khi mở /new để prefill cả field
// cha is_opening/company lẫn child grid accounts). Không mock — nếu prefill lỗi vẫn
// mở form với is_opening/company để người dùng tự nhập.
const tayBusy = ref(false)

async function onTay(c) {
  if (tayBusy.value) return
  // Tồn kho đầu kỳ: mở modal Stock Reconciliation 'Opening Stock' (JE không tạo tồn thực)
  if (c && c.key === 'stock') {
    openOpeningStock()
    return
  }
  // TSCĐ đầu kỳ: dùng form Ghi tăng TSCĐ (có ô Hao mòn lũy kế đầu kỳ) ở module Tài sản cố định
  if (c && c.key === 'fixed_asset') {
    toast('Khai TSCĐ đầu kỳ ở màn Tài sản cố định → Ghi tăng tài sản (điền Hao mòn lũy kế đầu kỳ)', 'info')
    router.push('/module/tai-san-co-dinh')
    return
  }
  tayBusy.value = true
  try {
    if (!company.value) company.value = await resolveCompany()
    const opts = { is_opening: 'Yes' }
    if (company.value) opts.company = company.value

    if (company.value) {
      try {
        const args = { company: company.value }
        if (c && c.key) args.group = c.key // 'Tài khoản khác' (other) không có group hợp lệ → bỏ, lấy toàn bộ
        const res = await callMethod('vn_accounting.api.misc.get_opening_entry_prefill', args)
        const rows = (res && res.accounts) || []
        if (rows.length) {
          // TK công nợ: backend trả MỖI ĐỐI TƯỢNG 1 dòng (party_type + party thật);
          // dòng chưa có đối tượng chỉ mang party_type gợi ý để người dùng chọn.
          opts.accounts = rows.map((a) => ({
            account: a.account,
            debit_in_account_currency: Number(a.opening_debit) || 0,
            credit_in_account_currency: Number(a.opening_credit) || 0,
            party_type: a.party_type || (a.group === 'receivable' ? 'Customer' : a.group === 'payable' ? 'Supplier' : undefined),
            party: a.party || undefined
          }))
        } else {
          toast('Nhóm này chưa có tài khoản chi tiết để mở sổ — mở form trống để nhập tay', 'info')
        }
      } catch (e) {
        toast('Không lấy được số dư sổ để điền sẵn — mở form trống: ' + (e.message || 'lỗi máy chủ'), 'warning')
      }
    }

    try {
      localStorage.setItem('route_options', JSON.stringify(opts))
    } catch (e) {
      /* localStorage không khả dụng — vẫn mở form, người dùng tự đặt is_opening */
    }
    window.open('/app/journal-entry/new', '_blank', 'noopener')
  } finally {
    tayBusy.value = false
  }
}

// Excel: mở wizard nhập SỐ DƯ BAN ĐẦU từ Excel (api/import_opening — 4 bước, có hoàn tác).
// KHÔNG đẩy sang /nhap-excel nữa: wizard đó chỉ nhập danh mục KH/NCC/hàng hóa.
function onExcel() {
  openOpeningImport()
}

// Từ năm trước: CHƯA kết nối hạ tầng kết chuyển số dư năm trước → nút LUÔN disabled ở card
// (hasPrevYear=false). Handler chỉ là guard no-op — không toast giả, không hành động giả.
function onNamTruoc() {
  /* no-op: nút disabled thật, chưa có backend kết chuyển năm trước để nối */
}
</script>

<template>
  <div style="height:100%;overflow:auto">
    <div style="max-width:1280px;margin:0 auto;padding:20px 24px 40px">
      <div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap">
        <div style="flex:1;min-width:260px"><h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Số dư ban đầu</h1><div style="font-size:12.5px;color:var(--faint);margin-top:2px">Khai trình số dư đầu kỳ — mỗi mục có 3 cách nhập</div></div>
        <div style="display:flex;align-items:center;gap:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px 14px;box-shadow:var(--shadow)">
          <div><div style="font-size:11px;color:var(--faint)">Tiến độ khai trình</div><div style="font-size:14px;font-weight:600">{{ opDone }}/{{ opTotal }} nhóm đã có số dư</div></div>
          <div style="width:150px;height:6px;border-radius:99px;background:var(--surface2);overflow:hidden"><div :style="{ width: opPct + '%', height: '100%', borderRadius: '99px', background: 'var(--success)' }"></div></div>
        </div>
        <div :style="{ display: 'flex', alignItems: 'center', gap: '9px', background: 'var(--surface)', border: '1px solid ' + opBalBd, borderRadius: '10px', padding: '10px 14px', boxShadow: 'var(--shadow)' }">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" :stroke="opBalCl" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3v14M5 5.5L2.4 10.7a2.9 2.9 0 005.2 0L5 5.5zM15 5.5l-2.6 5.2a2.9 2.9 0 005.2 0L15 5.5zM4 5.5h12M7 17h6"></path></svg>
          <div><div style="font-size:11px;color:var(--faint)">Cân đối realtime</div><div :style="{ fontSize: '12.5px', fontWeight: 600, color: opBalCl }">Nợ {{ opTotNo }} {{ status.balanced ? '=' : '≠' }} Có {{ opTotCo }} {{ status.balanced ? '✓' : '✗' }}</div></div>
        </div>
      </div>

      <!-- loading: skeleton nhẹ theo lưới card -->
      <div v-if="state === 'loading'" style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px">
        <div v-for="i in 6" :key="'sk' + i" style="display:flex;align-items:center;gap:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px 14px;box-shadow:var(--shadow)">
          <div class="sk" style="width:34px;height:34px;border-radius:9px;flex:none"></div>
          <div style="flex:1"><div class="sk" style="width:55%;margin-bottom:7px"></div><div class="sk" style="width:35%"></div></div>
        </div>
      </div>

      <!-- error: thông báo + thử lại -->
      <div v-else-if="state === 'error'" style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:44px 24px;text-align:center">
        <div style="font-size:13.5px;font-weight:600;color:var(--danger);margin-bottom:4px">Không tải được trạng thái số dư ban đầu</div>
        <div style="font-size:12px;color:var(--faint);margin-bottom:14px">{{ errorMsg }}</div>
        <button class="retry-btn" @click="load" style="height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
      </div>

      <!-- empty: chưa có bút toán mở sổ nào — CTA nhập tay -->
      <div v-else-if="state === 'empty'" style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:48px 24px;text-align:center">
        <svg viewBox="0 0 20 20" width="30" height="30" fill="none" stroke="var(--faint)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom:10px"><path d="M10 3v14M5 5.5L2.4 10.7a2.9 2.9 0 005.2 0L5 5.5zM15 5.5l-2.6 5.2a2.9 2.9 0 005.2 0L15 5.5zM4 5.5h12M7 17h6"></path></svg>
        <div style="font-size:13.5px;font-weight:600;margin-bottom:4px">Chưa khai số dư ban đầu</div>
        <div style="font-size:12px;color:var(--faint);margin-bottom:16px">Chưa có bút toán mở sổ (is_opening) nào cho công ty này — chọn một cách nhập bên dưới để bắt đầu khai trình số dư đầu kỳ.</div>
        <div style="display:inline-flex;gap:8px;flex-wrap:wrap;justify-content:center">
          <button class="add-btn" @click="onTay({})" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Nhập tay (bút toán mở sổ)</button>
          <button class="ghost-btn" @click="onTay({ key: 'stock' })" style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Nhập tồn kho đầu kỳ</button>
          <button class="ghost-btn" @click="onExcel" style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Nhập từ Excel</button>
        </div>
      </div>

      <!-- ready: lưới card nhóm số dư thật -->
      <div v-else style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px">
        <OpeningItemCard
          v-for="c in cards"
          :key="c.key"
          :item="c"
          @tay="onTay(c)"
          @excel="onExcel"
          @nam-truoc="onNamTruoc(c)"
        />
      </div>
    </div>

    <!-- Modal nhập tồn kho đầu kỳ (Stock Reconciliation 'Opening Stock') -->
    <StockOpeningModal @saved="load" />

    <!-- Modal nhập số dư ban đầu từ Excel (Journal Entry is_opening, có hoàn tác) -->
    <OpeningExcelModal @saved="load" />
  </div>
</template>

<style scoped>
.retry-btn:hover { border-color: var(--border2); }
.add-btn:hover { background: var(--primary-h); }
.ghost-btn:hover { border-color: var(--border2); }
.sk { height: 10px; border-radius: 5px; background: var(--surface2); animation: skPulse 1.2s ease-in-out infinite; }
@keyframes skPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
</style>
