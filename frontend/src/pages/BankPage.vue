<script setup>
// BankPage — màn "15 Tiền gửi ngân hàng" (design dòng 2218-2300)
// Thanh tab 1:1 MISA BA (docs/MISA_Tab_Structure_Audit.md mục 2, KHÔNG menu Khác):
//   Quy trình | Thu, chi tiền | Đối chiếu ngân hàng | Dự báo dòng tiền |
//   Ngân hàng điện tử | Khế ước đi vay | Báo cáo | Khế ước cho vay
// NH điện tử (external) + Khế ước đi vay/cho vay (chưa dựng) = placeholder TRUNG THỰC.
// Số dư từng TK = api/dashboard.get_bank_balances THẬT; chứng từ = Payment Entry THẬT.
// KHÔNG còn số liệu mẫu — 3 state thật: loading / error (thử lại) / empty (CTA).
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, request, toast } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'
import ModuleWorkspace from './workspace/ModuleWorkspace.vue'
import WorkspacePlaceholder from './workspace/WorkspacePlaceholder.vue'
import ProcessFlowPage from './ProcessFlowPage.vue'
import CashFlowForecast from './cash/CashFlowForecast.vue'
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

// ---------- Thanh tab MISA (ModuleWorkspace, KHÔNG menu Khác — đúng MISA BA) ----------
const TABS = [
  { key: 'qt', label: 'Quy trình' },
  { key: 'tc', label: 'Thu, chi tiền' },
  { key: 'dc', label: 'Đối chiếu ngân hàng' },
  { key: 'dubao', label: 'Dự báo dòng tiền' },
  { key: 'nhdt', label: 'Ngân hàng điện tử' },
  { key: 'kudv', label: 'Khế ước đi vay' },
  { key: 'baocao', label: 'Báo cáo' },
  { key: 'kucv', label: 'Khế ước cho vay' }
]
const activeTab = ref('qt')

function go(to) {
  if (to) router.push(to)
}

// Tab Báo cáo: danh sách báo cáo phân hệ Tiền gửi — code THẬT trong reports/reportCatalog.js
// (nhóm "Tiền mặt, tiền gửi": S08-DN · S-CTNB · S03a1-DN · S03a2-DN).
const BANK_REPORTS = [
  { code: 'S08-DN', name: 'Sổ tiền gửi ngân hàng' },
  { code: 'S-CTNB', name: 'Sổ chi tiết chuyển tiền nội bộ' },
  { code: 'S03a1-DN', name: 'Sổ nhật ký thu tiền' },
  { code: 'S03a2-DN', name: 'Sổ nhật ký chi tiền' }
]
function goReport(code) {
  router.push({ path: '/bao-cao', query: { bcSel: code } })
}
function goAllReports() {
  router.push('/bao-cao')
}

// ---------- state màn hình ----------
const bankQ = ref('')
const bankTk = ref('all') // 'all' | docname Account — build từ chính danh sách số dư
const menuTk = ref(false)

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
    <ModuleWorkspace
      v-model="activeTab"
      :tabs="TABS"
      :menu="null"
      note="Đơn vị tính: Đồng (VND)"
    >
      <!-- Quy trình -->
      <ProcessFlowPage v-if="activeTab === 'qt'" module-prop="tien-gui" embedded />

      <!-- Dự báo dòng tiền — TÁI DÙNG component phân hệ Tiền mặt (số liệu company-wide) -->
      <CashFlowForecast v-else-if="activeTab === 'dubao'" />

      <!-- Ngân hàng điện tử — external, placeholder TRUNG THỰC (cần đối tác cổng NH, KHÔNG giả lập) -->
      <div v-else-if="activeTab === 'nhdt'" style="padding-bottom:40px">
        <WorkspacePlaceholder
          title="Ngân hàng điện tử"
          desc="Kết nối trực tiếp với ngân hàng để tự động lấy sao kê, nhận báo có/báo nợ và chuyển tiền ngay trong phần mềm. Tính năng cần ký kết nối với đối tác cổng ngân hàng (dịch vụ bên ngoài) nên chưa khả dụng trên hệ thống này — không giả lập dữ liệu."
          wip="Chưa có kết nối cổng ngân hàng — đang chờ đối tác cung cấp dịch vụ"
        />
        <div style="text-align:center;margin-top:-40px">
          <button disabled title="Chưa có kết nối cổng ngân hàng" style="height:34px;padding:0 16px;border:1px solid var(--border);border-radius:8px;background:var(--gray-soft);color:var(--faint);font-size:13px;font-weight:600;cursor:not-allowed;font-family:inherit">Kết nối ngân hàng điện tử</button>
        </div>
      </div>

      <!-- Khế ước đi vay — nghiệp vụ khoản vay chưa dựng, placeholder TRUNG THỰC -->
      <WorkspacePlaceholder
        v-else-if="activeTab === 'kudv'"
        title="Khế ước đi vay"
        desc="Theo dõi từng khế ước vay ngân hàng/đối tượng khác: số tiền vay, lãi suất, kỳ trả nợ gốc và lãi (TK 341). Nghiệp vụ này chưa được dựng trên hệ thống — tạm thời hạch toán nhận nợ/trả nợ vay bằng Chứng từ nghiệp vụ khác ở phân hệ Tổng hợp."
        wip="Nghiệp vụ khế ước đi vay chưa được dựng — dự kiến giai đoạn sau"
        :ctas="[{ label: 'Chứng từ nghiệp vụ khác', to: '/tong-hop' }]"
        @go="go"
      />

      <!-- Khế ước cho vay — nghiệp vụ chưa dựng, placeholder TRUNG THỰC -->
      <WorkspacePlaceholder
        v-else-if="activeTab === 'kucv'"
        title="Khế ước cho vay"
        desc="Theo dõi từng khế ước cho vay: đối tượng vay, số tiền, lãi suất, kỳ thu gốc và lãi (TK 1283 — Đầu tư nắm giữ đến ngày đáo hạn/Cho vay). Nghiệp vụ này chưa được dựng trên hệ thống — tạm thời hạch toán cho vay/thu nợ bằng Chứng từ nghiệp vụ khác ở phân hệ Tổng hợp."
        wip="Nghiệp vụ khế ước cho vay chưa được dựng — dự kiến giai đoạn sau"
        :ctas="[{ label: 'Chứng từ nghiệp vụ khác', to: '/tong-hop' }]"
        @go="go"
      />

      <!-- Báo cáo: danh sách báo cáo tiền gửi → /bao-cao?bcSel=<code> -->
      <div v-else-if="activeTab === 'baocao'" style="padding:18px 24px 60px;max-width:760px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:10px">
          <div>
            <div style="font-size:15px;font-weight:600;letter-spacing:-.01em">Báo cáo phân hệ Tiền gửi</div>
            <div style="font-size:12px;color:var(--faint);margin-top:2px">Sổ tiền gửi, chuyển tiền nội bộ và nhật ký thu chi — mở tại Trung tâm báo cáo với báo cáo được chọn sẵn.</div>
          </div>
          <div style="flex:1"></div>
          <button class="btn-outline" @click="goAllReports" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit">Tất cả báo cáo →</button>
        </div>
        <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
          <button
            v-for="(r, i) in BANK_REPORTS"
            :key="r.code"
            class="menu-item"
            @click="goReport(r.code)"
            :style="{ borderTop: i > 0 ? '1px solid var(--border)' : 'none' }"
            style="display:flex;align-items:center;gap:12px;width:100%;padding:13px 16px;border:none;background:transparent;cursor:pointer;font-family:inherit;text-align:left"
          >
            <span style="flex:none;min-width:74px;font-size:11px;font-weight:700;color:var(--primary);background:var(--primary-soft);border-radius:6px;padding:3px 8px;text-align:center">{{ r.code }}</span>
            <span style="flex:1;font-size:13px;font-weight:500;color:var(--text)">{{ r.name }}</span>
            <svg viewBox="0 0 20 20" width="14" height="14" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7.5 5l5 5-5 5"></path></svg>
          </button>
        </div>
      </div>

      <!-- Thu, chi tiền | Đối chiếu ngân hàng — GIỮ NGUYÊN nội dung/logic -->
      <div v-else style="padding:18px 24px 90px;max-width:1440px;margin:0 auto">
        <BankAccountCards
          :accts="bankAccts"
          :as-of="asOf"
          :loading="balLoading"
          :error="balError"
          @refresh="refreshAll"
          @setup="goMasters"
        />

        <!-- Tab Đối chiếu ngân hàng offline: SỐ LIỆU THẬT qua api/misc.get_bank_reconciliation_data -->
        <BankReconcile v-if="activeTab === 'dc'" :company="company" :accts="balances" />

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
    </ModuleWorkspace>

    <!-- Modal tạo chứng từ tiền gửi (UNC / Báo có) = Payment Entry -->
    <BankVoucherModal @saved="refreshAll" />

    <!-- Side-panel chi tiết chứng từ tiền gửi (Payment Entry) — thay điều hướng sang Frappe Desk -->
    <BankVoucherDetailPanel :open="detailOpen" :name="detailName" @close="closeDetail" />
  </div>
</template>

<style scoped>
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary-soft:hover { background: var(--primary-ring) !important; }
.btn-ai:hover { background: var(--surface2) !important; }
.btn-outline:hover { border-color: var(--border2) !important; }
.menu-item:hover { background: var(--surface2); }
.btn-export:hover { color: var(--text) !important; border-color: var(--border2) !important; }
</style>
