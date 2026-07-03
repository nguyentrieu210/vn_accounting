<script setup>
// BankPage — màn "15 Tiền gửi ngân hàng" (design dòng 2218-2300)
// Số dư từng TK = api/dashboard.get_bank_balances THẬT; chứng từ = Payment Entry THẬT.
// KHÔNG còn số liệu mẫu — 3 state thật: loading / error (thử lại) / empty (CTA).
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, request, toast } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'
import BankAccountCards from './bank/BankAccountCards.vue'
import BankTable from './bank/BankTable.vue'
import BankReconcile from './bank/BankReconcile.vue'
import BankVoucherModal from './bank/BankVoucherModal.vue'
import BankVoucherDetailPanel from './bank/BankVoucherDetailPanel.vue'
import { openBankVoucher } from './bank/bankVoucherStore.js'

const router = useRouter()

// ---------- utils (copy logic từ design) ----------
function fmt(n) {
  const neg = n < 0
  const s = Math.round(Math.abs(n)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}
function norm(s) {
  return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd')
}
function fmtDate(d) {
  if (!d) return ''
  const p = String(d).split('-')
  return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : String(d)
}
function nowHM() {
  const d = new Date()
  return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0')
}

// map trạng thái — copy từ design cashStMap()
const ST_MAP = {
  nhap: { l: 'Nháp', cl: 'var(--muted)', bg: 'var(--gray-soft)' },
  cho: { l: 'Chờ duyệt', cl: 'var(--warning)', bg: 'var(--warning-soft)' },
  ghi: { l: 'Đã ghi sổ', cl: 'var(--success)', bg: 'var(--success-soft)' },
  huy: { l: 'Đã hủy', cl: 'var(--danger)', bg: 'var(--danger-soft)' },
  khoa: { l: 'Đã khóa sổ', cl: 'var(--locked)', bg: 'var(--locked-soft)' }
}

const company = ref('')

// ---------- side-panel chi tiết chứng từ tiền gửi (Payment Entry) — mở NGAY trong SPA ----------
const detailOpen = ref(false)
const detailName = ref('')
function openDetail(name) {
  detailName.value = name
  detailOpen.value = true
}
function closeDetail() {
  detailOpen.value = false
}

// ---------- số dư ngân hàng THẬT: api/dashboard.get_bank_balances ----------
const balances = ref([]) // { account, account_name, account_number, balance }
const balLoading = ref(true)
const balError = ref('')
const asOf = ref('') // giờ chốt số dư = giờ tải THẬT

async function loadBalances() {
  balLoading.value = true
  balError.value = ''
  try {
    const rows = await callMethod('vn_accounting.api.dashboard.get_bank_balances', {
      company: company.value
    })
    balances.value = rows || []
    asOf.value = nowHM()
  } catch (e) {
    balError.value = e.message || 'Lỗi không xác định'
  }
  balLoading.value = false
}

const bankAccts = computed(() =>
  balances.value.map((b) => ({
    key: b.account,
    bank: b.account_name || b.account,
    num: b.account_number || '',
    val: fmt(b.balance || 0)
  }))
)

// ---------- dữ liệu Payment Entry thật ----------
const docsLoading = ref(true)
const docsError = ref('')
const docs = ref([])

// account (docname) -> tên hiển thị theo danh sách số dư
const accLabel = computed(() => {
  const m = {}
  for (const b of balances.value) m[b.account] = b.account_name || b.account
  return m
})

async function loadDocs() {
  docsLoading.value = true
  docsError.value = ''
  try {
    const data = await request('GET', '/api/resource/Payment Entry', {
      filters: { company: company.value },
      fields: ['name', 'posting_date', 'payment_type', 'party', 'party_name', 'paid_from', 'paid_to', 'paid_amount', 'received_amount', 'remarks', 'docstatus'],
      limit_page_length: 50,
      order_by: 'posting_date desc'
    })
    docs.value = (data || []).map((d) => {
      const acc = d.payment_type === 'Receive' ? d.paid_to || '' : d.paid_from || ''
      return {
        so: d.name,
        ngay: fmtDate(d.posting_date),
        tkAcc: acc,
        tk: acc,
        dt: d.party_name || d.party || '—',
        dg: (d.remarks || '').split('\n')[0],
        thu: d.payment_type === 'Receive' ? d.received_amount || 0 : 0,
        chi: d.payment_type === 'Receive' ? 0 : d.paid_amount || 0,
        st: d.docstatus === 2 ? 'huy' : d.docstatus === 1 ? 'ghi' : 'nhap'
      }
    })
  } catch (e) {
    docs.value = []
    docsError.value = e.message || 'Lỗi không xác định'
  }
  docsLoading.value = false
}

async function refreshAll() {
  await Promise.all([loadBalances(), loadDocs()])
}

onMounted(async () => {
  company.value = await resolveCompany()
  if (!company.value) {
    balLoading.value = false
    docsLoading.value = false
    balError.value = 'Chưa xác định được công ty làm việc'
    docsError.value = 'Chưa xác định được công ty làm việc'
    return
  }
  refreshAll()
})

// ---------- state màn hình ----------
const bankQ = ref('')
const bankTk = ref('all') // 'all' | docname Account — build từ chính danh sách số dư
const menuTk = ref(false)
const tab = ref('tc')

const tabs = computed(() => [
  { k: 'qt', label: 'Quy trình' },
  { k: 'tc', label: 'Thu, chi tiền gửi', active: tab.value === 'tc' },
  { k: 'dc', label: 'Đối chiếu ngân hàng', active: tab.value === 'dc' },
  { k: 'bc', label: 'Báo cáo' }
])
function onTab(t) {
  if (t.k === 'bc') {
    router.push({ path: '/bao-cao', query: { bcSel: 'S08-DN' } })
    return
  }
  if (t.k === 'qt') {
    // Quy trình dạng sơ đồ hiện chỉ dựng cho Bán/Mua (ProcessFlowPage nhận 'ban'|'mua').
    // Chưa có sơ đồ quy trình tiền gửi → báo trung thực, không giả điều hướng.
    toast('Sơ đồ quy trình tiền gửi chưa dựng — hiện thao tác trực tiếp ở tab Thu, chi tiền gửi', 'info')
    return
  }
  tab.value = t.k
}

// dropdown tài khoản: build từ chính danh sách số dư thật (không hardcode ngân hàng)
const bankTkOpts = computed(() => {
  const opts = [{ k: 'all', label: 'Tất cả tài khoản', fw: bankTk.value === 'all' ? 600 : 400 }]
  for (const b of balances.value) {
    opts.push({ k: b.account, label: b.account_name || b.account, fw: bankTk.value === b.account ? 600 : 400 })
  }
  return opts
})
const bankTkLabel = computed(() => {
  if (bankTk.value === 'all') return 'Tất cả'
  const b = balances.value.find((x) => x.account === bankTk.value)
  return b ? b.account_name || b.account : 'Tất cả'
})

const filtered = computed(() => {
  const q = norm(bankQ.value.trim())
  return docs.value.filter(
    (d) =>
      (bankTk.value === 'all' || d.tkAcc === bankTk.value) &&
      (!q || norm(d.so + ' ' + d.dt + ' ' + d.dg).indexOf(q) >= 0)
  )
})
const rows = computed(() =>
  filtered.value.map((d) => {
    const m = ST_MAP[d.st] || ST_MAP.nhap
    return {
      so: d.so, ngay: d.ngay, tk: accLabel.value[d.tkAcc] || d.tk, dt: d.dt, dg: d.dg,
      thu: d.thu ? fmt(d.thu) : '', chi: d.chi ? fmt(d.chi) : '',
      st: m.l, stCl: m.cl, stBg: m.bg, locked: d.st === 'khoa', _st: d.st
    }
  })
)
const totThu = computed(() => fmt(filtered.value.reduce((a, d) => a + (d.thu || 0), 0)))
const totChi = computed(() => fmt(filtered.value.reduce((a, d) => a + (d.chi || 0), 0)))

// ---------- hành vi (theo design bankVals) ----------
function onRowClick(r) {
  if (r.locked) {
    toast('Kỳ đã khóa sổ — chỉ xem', 'locked')
    return
  }
  // Mọi chứng từ tiền gửi (UNC/Báo có/chuyển nội bộ) là Payment Entry — mở side-panel
  // chi tiết NGAY trong SPA (không còn đá sang Frappe Desk /app/payment-entry).
  openDetail(r.so)
}
// Báo có (thu tiền gửi) / UNC (chi tiền gửi): mở modal tạo Payment Entry ĐÚNG nghiệp vụ
// (Nợ/Có 112 theo TK ngân hàng đang chọn) — thay cho lỗi cũ điều hướng nhầm sang form
// phiếu tiền mặt (định khoản 111).
function addBC() {
  openBankVoucher('bc', bankTk.value !== 'all' ? bankTk.value : null)
}
function addUNC() {
  openBankVoucher('unc', bankTk.value !== 'all' ? bankTk.value : null)
}
// Chuyển tiền nội bộ giữa 2 TK ngân hàng (Payment Entry Internal Transfer, 112 → 112)
function addNB() {
  openBankVoucher('nb', bankTk.value !== 'all' ? bankTk.value : null)
}
function openAi() {
  // AI panel do shell (App.vue) sở hữu — mở qua event toka:open-ai
  window.dispatchEvent(new CustomEvent('toka:open-ai'))
}
function goMasters() {
  router.push('/danh-muc')
}
// Xuất Excel: xuất CSV THẬT từ đúng dữ liệu đang lọc (mở được bằng Excel)
function exportExcel() {
  if (!filtered.value.length) {
    toast('Không có chứng từ nào trong bộ lọc hiện tại để xuất', 'info')
    return
  }
  const esc = (v) => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"'
  const head = ['Số chứng từ', 'Ngày HT', 'TK ngân hàng', 'Đối tượng', 'Diễn giải', 'Thu', 'Chi', 'Trạng thái']
  const lines = rows.value.map((r) => [r.so, r.ngay, r.tk, r.dt, r.dg, r.thu, r.chi, r.st])
  const csv = '﻿' + [head, ...lines].map((r) => r.map(esc).join(',')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = 'chung-tu-tien-gui.csv'
  a.click()
  URL.revokeObjectURL(a.href)
  toast('Đã xuất ' + filtered.value.length + ' chứng từ tiền gửi (CSV mở bằng Excel)', 'success')
}
function pickTk(k) {
  bankTk.value = k
  menuTk.value = false
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button
        v-for="t in tabs"
        :key="t.k"
        class="tab-btn"
        :style="{ borderBottom: '2px solid ' + (t.active ? 'var(--primary)' : 'transparent'), color: t.active ? 'var(--primary)' : 'var(--muted)', fontWeight: t.active ? 600 : 500 }"
        style="height:42px;padding:0 13px;border:none;background:transparent;font-size:13px;cursor:pointer;white-space:nowrap"
        @click="onTab(t)"
      >{{ t.label }}</button>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">UNC tự định khoản Có 112 theo tài khoản ngân hàng</span>
    </div>
    <div style="flex:1;overflow:auto">
      <div style="padding:18px 24px 90px;max-width:1440px;margin:0 auto">
        <BankAccountCards
          :accts="bankAccts"
          :as-of="asOf"
          :loading="balLoading"
          :error="balError"
          @refresh="refreshAll"
          @setup="goMasters"
        />

        <!-- Tab Đối chiếu ngân hàng offline: SỐ LIỆU THẬT qua api/misc.get_bank_reconciliation_data -->
        <BankReconcile v-if="tab === 'dc'" :company="company" :accts="balances" />

        <!-- Tab Thu, chi tiền gửi -->
        <template v-else>
        <div style="display:flex;align-items:center;gap:8px;margin-top:14px;flex-wrap:wrap">
          <button class="btn-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="addBC"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thu tiền gửi (Báo có)</button>
          <button class="btn-primary-soft" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--primary);border-radius:7px;background:var(--primary-soft);color:var(--primary);font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="addUNC"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Chi tiền gửi (UNC)</button>
          <button class="btn-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="addNB"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9l-2.5-2.5M16 13H7l2.5 2.5"></path></svg>Chuyển tiền nội bộ</button>
          <div style="border-radius:8px;padding:1px;background:var(--ai-grad)">
            <button class="btn-ai" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:none;border-radius:7px;background:var(--surface);cursor:pointer;white-space:nowrap" @click="openAi">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="var(--locked)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8z"></path></svg>
              <span style="font-size:12.5px;font-weight:600;background:var(--ai-grad);-webkit-background-clip:text;background-clip:text;color:transparent">Thêm bằng AI</span>
            </button>
          </div>
          <div style="width:1px;height:20px;background:var(--border);margin:0 2px"></div>
          <div style="position:relative">
            <button class="btn-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;cursor:pointer;white-space:nowrap;max-width:280px" @click="menuTk = !menuTk"><span style="color:var(--faint)">Tài khoản:</span> <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ bankTkLabel }}</span> <svg viewBox="0 0 20 20" width="12" height="12" style="flex:none" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
            <div v-if="menuTk" style="position:absolute;top:36px;left:0;width:260px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .13s ease">
              <button
                v-for="i in bankTkOpts"
                :key="i.k"
                class="menu-item"
                :style="{ fontWeight: i.fw }"
                style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"
                @click="pickTk(i.k)"
              >{{ i.label }}</button>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:7px;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);width:240px">
            <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
            <input v-model="bankQ" placeholder="Tìm số CT, đối tượng… (F3)" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
          </div>
          <div style="flex:1"></div>
          <button class="btn-export" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap" @click="exportExcel"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 12V3M6 8.5L10 12.5l4-4M4 16.5h12"></path></svg>Xuất Excel</button>
        </div>
        <BankTable
          :rows="rows"
          :loading="docsLoading"
          :error="docsError"
          :count="filtered.length"
          :tot-thu="totThu"
          :tot-chi="totChi"
          @row-click="onRowClick"
          @retry="loadDocs"
          @add="addUNC"
        />
        </template>
      </div>
    </div>

    <!-- Modal tạo chứng từ tiền gửi (UNC / Báo có) = Payment Entry -->
    <BankVoucherModal @saved="refreshAll" />

    <!-- Side-panel chi tiết chứng từ tiền gửi (Payment Entry) — thay điều hướng sang Frappe Desk -->
    <BankVoucherDetailPanel :open="detailOpen" :name="detailName" @close="closeDetail" />
  </div>
</template>

<style scoped>
.tab-btn:hover { color: var(--text) !important; }
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary-soft:hover { background: var(--primary-ring) !important; }
.btn-ai:hover { background: var(--surface2) !important; }
.btn-outline:hover { border-color: var(--border2) !important; }
.menu-item:hover { background: var(--surface2); }
.btn-export:hover { color: var(--text) !important; border-color: var(--border2) !important; }
</style>
