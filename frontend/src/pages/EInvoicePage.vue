<script setup>
// EInvoicePage — màn "16 Quản lý hóa đơn" (design dòng 2303-2372)
// Danh sách = Sales Invoice THẬT (custom field vn_einvoice_*) qua /api/resource (api.js).
// 2 chỉ số = getCount Sales Invoice theo vn_einvoice_status THẬT.
// KHÔNG còn số liệu mẫu — 3 state: loading / error (thử lại) / empty.
// Phát hành thật cần nối nhà cung cấp HĐĐT → nút disabled trạng thái thật.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, getCount, request, toast } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'
import EInvoiceMetrics from './einvoice/EInvoiceMetrics.vue'
import EInvoiceTable from './einvoice/EInvoiceTable.vue'
import EInvoiceFlow from './einvoice/EInvoiceFlow.vue'
import AdjustInvoiceModal from './einvoice/AdjustInvoiceModal.vue'
import { openAdjustInvoice } from './einvoice/adjustInvoiceStore.js'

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
function monthStartISO() {
  const d = new Date()
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-01'
}

// map trạng thái HĐĐT — copy từ design invStMap()
const ST_MAP = {
  chua: { l: 'Chưa phát hành', cl: 'var(--muted)', bg: 'var(--gray-soft)' },
  ph: { l: 'Đã phát hành', cl: 'var(--success)', bg: 'var(--success-soft)' },
  dc: { l: 'Đã điều chỉnh', cl: 'var(--warning)', bg: 'var(--warning-soft)' },
  tt: { l: 'Đã thay thế', cl: 'var(--warning)', bg: 'var(--warning-soft)' },
  huy: { l: 'Đã hủy', cl: 'var(--danger)', bg: 'var(--danger-soft)' }
}
// vn_einvoice_status (Select nhãn tiếng Việt) → khóa trạng thái design
const EINV_STATUS_KEY = {
  'Chưa phát hành': 'chua',
  'Đã phát hành': 'ph',
  'Đã điều chỉnh': 'dc',
  'Đã thay thế': 'tt',
  'Đã hủy': 'huy'
}

const company = ref('')

// ---------- dữ liệu Sales Invoice thật ----------
const loading = ref(true)
const error = ref('')
const docs = ref([])

function mapDoc(d) {
  const key = EINV_STATUS_KEY[d.vn_einvoice_status] || (d.docstatus === 2 ? 'huy' : 'chua')
  return {
    id: d.name,
    so: d.vn_einvoice_number || '', // số HĐĐT do CQT/nhà cung cấp cấp — nhập tay
    kh: d.vn_einvoice_serial || '', // ký hiệu hóa đơn thật (vn_einvoice_serial)
    ngay: fmtDate(d.posting_date),
    kh2: d.customer_name || d.customer || '—',
    goc: d.name,
    tien: d.grand_total || 0,
    st: key,
    docstatus: d.docstatus, // 1 = đã ghi sổ (điều kiện để đánh dấu đã phát hành)
    macqt: d.vn_einvoice_lookup_code || '—' // mã tra cứu CQT thật
  }
}

async function load() {
  loading.value = true
  error.value = ''
  const fields = [
    'name', 'posting_date', 'customer', 'customer_name', 'grand_total', 'docstatus',
    'vn_einvoice_status', 'vn_einvoice_serial', 'vn_einvoice_number', 'vn_einvoice_lookup_code'
  ]
  try {
    const data = await request('GET', '/api/resource/Sales Invoice', {
      fields,
      limit_page_length: 50,
      order_by: 'posting_date desc'
    })
    docs.value = (data || []).map(mapDoc)
  } catch (e) {
    docs.value = []
    error.value = e.message || 'Lỗi không xác định'
  }
  loading.value = false
}

// ---------- 2 chỉ số dưới: getCount THẬT theo vn_einvoice_status ----------
const issuedMonthCount = ref(null)
const issuedMonthSum = ref(0)
const adjReplacedCount = ref(null)
const metricsError = ref(false)

async function loadMetrics() {
  metricsError.value = false
  const from = monthStartISO()
  try {
    const issuedFilters = {
      company: company.value,
      vn_einvoice_status: 'Đã phát hành',
      posting_date: ['>=', from]
    }
    const [issued, adjusted, replaced] = await Promise.all([
      getCount('Sales Invoice', issuedFilters),
      getCount('Sales Invoice', { company: company.value, vn_einvoice_status: 'Đã điều chỉnh' }),
      getCount('Sales Invoice', { company: company.value, vn_einvoice_status: 'Đã thay thế' })
    ])
    issuedMonthCount.value = Number(issued) || 0
    adjReplacedCount.value = (Number(adjusted) || 0) + (Number(replaced) || 0)
    // Tổng tiền các HĐ đã phát hành trong tháng: cộng từ danh sách đã tải (số THẬT)
    issuedMonthSum.value = docs.value
      .filter((d) => d.st === 'ph' && d.ngay && d.ngay.slice(6) === from.slice(0, 4) &&
        d.ngay.slice(3, 5) === from.slice(5, 7))
      .reduce((a, d) => a + (d.tien || 0), 0)
  } catch (e) {
    metricsError.value = true
    issuedMonthCount.value = null
    adjReplacedCount.value = null
  }
}

async function loadAll() {
  await load()
  asOf.value = nowHM()
  if (company.value && !error.value) await loadMetrics()
}

onMounted(async () => {
  company.value = await resolveCompany()
  if (!company.value) {
    loading.value = false
    error.value = 'Chưa xác định được công ty làm việc'
    return
  }
  loadAll()
})

// ---------- state màn hình ----------
const invQ = ref('')
const asOf = ref('') // giờ chốt = giờ tải THẬT

const tabs = [
  { k: 'ra', label: 'Hóa đơn bán ra', active: true },
  { k: 'vao', label: 'Hóa đơn mua vào' },
  { k: 'ss', label: 'Xử lý sai sót' },
  { k: 'mau', label: 'Mẫu số / Ký hiệu' }
]
function onTab(t) {
  if (t.k === 'vao') {
    router.push({ path: '/mua-hang', query: { muaTab: 'hd' } })
    return
  }
  // Xử lý sai sót: màn thật — Thông báo 04/SS-HĐĐT + danh sách hóa đơn đã hủy
  if (t.k === 'ss') router.push('/hoa-don/sai-sot')
  // Khởi tạo mẫu số / ký hiệu hóa đơn được cấp (Vietnam E-Invoice Template)
  if (t.k === 'mau') router.push('/hoa-don/mau-so')
}

const filtered = computed(() => {
  const q = norm(invQ.value.trim())
  return docs.value.filter((d) => !q || norm(d.so + ' ' + d.kh2 + ' ' + d.goc + ' ' + d.macqt).indexOf(q) >= 0)
})
const chua = computed(() => docs.value.filter((d) => d.st === 'chua'))

const metrics = computed(() => [
  {
    label: 'Chưa phát hành',
    value: String(chua.value.length),
    sub: 'chứng từ đã Cất, chờ ký số',
    cl: chua.value.length ? 'var(--warning)' : 'var(--success)'
  },
  {
    label: 'Đã phát hành trong tháng',
    value: metricsError.value || issuedMonthCount.value === null ? '—' : String(issuedMonthCount.value),
    sub:
      metricsError.value || issuedMonthCount.value === null
        ? 'chưa lấy được số liệu'
        : issuedMonthSum.value
          ? 'tổng ' + fmt(issuedMonthSum.value) + ' đ'
          : 'CQT cấp mã theo nhà cung cấp HĐĐT',
    cl: 'var(--text)'
  },
  {
    label: 'Điều chỉnh / thay thế',
    value: metricsError.value || adjReplacedCount.value === null ? '—' : String(adjReplacedCount.value),
    sub: 'giữ liên kết hóa đơn gốc',
    cl: 'var(--text)'
  }
])

const rows = computed(() =>
  filtered.value.map((d) => {
    const m = ST_MAP[d.st] || ST_MAP.chua
    return {
      id: d.id,
      so: d.st === 'chua' ? 'Chưa phát hành' : d.so || d.goc,
      soCl: d.st === 'chua' ? 'var(--faint)' : 'var(--text)',
      deco: d.st === 'huy' ? 'line-through' : 'none',
      kh: d.kh || '—', ngay: d.ngay, kh2: d.kh2, goc: d.goc,
      tien: fmt(d.tien), macqt: d.macqt,
      st: m.l, stCl: m.cl, stBg: m.bg,
      canIssue: d.st === 'chua',
      // Đánh dấu ĐÃ PHÁT HÀNH (trạng thái nội bộ) — chỉ HĐ 'Chưa phát hành' đã ghi sổ
      canMarkIssued: d.st === 'chua' && d.docstatus === 1,
      // Hủy HĐ (trạng thái nội bộ) — chỉ HĐ đang 'Đã phát hành'
      canCancel: d.st === 'ph',
      // Chỉ lập HĐ điều chỉnh/thay thế từ HĐ đã phát hành (chưa hủy/chưa lập lại)
      canAdjust: d.st === 'ph'
    }
  })
)

// ---------- HĐ điều chỉnh / thay thế ----------
function onAdjust(originalName) {
  openAdjustInvoice(originalName)
}
function onAdjusted() {
  loadAll()
}

// ---------- Chuyển trạng thái HĐĐT NỘI BỘ (batch 20 set_einvoice_status) ----------
// LƯU Ý: đây chỉ là trạng thái theo dõi nội bộ, KHÔNG phải ký số / cấp mã CQT hợp pháp.
const statusBusy = ref('') // tên HĐ đang xử lý — chặn double-click
const ACTION_LABEL = { phat_hanh: 'đánh dấu đã phát hành', huy: 'hủy' }

async function onSetStatus(invoiceName, action) {
  if (statusBusy.value) return
  const label = ACTION_LABEL[action] || action
  statusBusy.value = invoiceName
  try {
    await callMethod('vn_accounting.api.einvoice.set_einvoice_status', {
      invoice: invoiceName,
      action
    })
    toast('Đã ' + label + ' hóa đơn ' + invoiceName + ' (trạng thái nội bộ)', 'success')
    await loadAll()
  } catch (e) {
    toast('Không ' + label + ' được hóa đơn: ' + (e.message || ''), 'danger')
  } finally {
    statusBusy.value = ''
  }
}
function onMarkIssued(invoiceName) {
  onSetStatus(invoiceName, 'phat_hanh')
}
function onCancelInvoice(invoiceName) {
  onSetStatus(invoiceName, 'huy')
}

// ---------- hành vi ----------
// Phát hành HĐĐT thật cần nối API nhà cung cấp HĐĐT (chưa có hạ tầng) → nút disabled.
const EINV_DISABLED_TITLE = 'Chưa kết nối nhà cung cấp HĐĐT — tính năng phát hành thuộc giai đoạn sau'

function exportBK() {
  if (!filtered.value.length) {
    toast('Không có hóa đơn nào trong bộ lọc hiện tại để xuất', 'info')
    return
  }
  const esc = (v) => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"'
  const head = ['Số hóa đơn', 'Ký hiệu', 'Ngày', 'Khách hàng', 'Chứng từ gốc', 'Tổng thanh toán', 'Mã CQT', 'Trạng thái']
  const lines = rows.value.map((r) => [r.so, r.kh, r.ngay, r.kh2, r.goc, r.tien, r.macqt, r.st])
  const csv = '﻿' + [head, ...lines].map((r) => r.map(esc).join(',')).join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = 'bang-ke-hoa-don-ban-ra.csv'
  a.click()
  URL.revokeObjectURL(a.href)
  toast('Đã xuất bảng kê ' + filtered.value.length + ' hóa đơn bán ra (CSV mở bằng Excel)', 'success')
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
      <span style="font-size:11.5px;color:var(--faint)">HĐĐT có mã CQT · NĐ 70/2025/NĐ-CP &amp; NĐ 123/2020/NĐ-CP</span>
    </div>
    <div style="flex:1;overflow:auto">
      <div style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <!-- Error state (thử lại) -->
        <div v-if="error" style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:44px 26px;box-shadow:var(--shadow);display:flex;flex-direction:column;align-items:center;gap:9px;text-align:center">
          <div style="width:42px;height:42px;border-radius:11px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center"><svg viewBox="0 0 20 20" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg></div>
          <div style="font-size:14px;font-weight:600">Không tải được hóa đơn bán ra</div>
          <div style="font-size:12.5px;color:var(--muted);max-width:520px;line-height:1.6">{{ error }}</div>
          <button class="btn-primary" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;margin-top:4px" @click="loadAll">Thử lại</button>
        </div>

        <template v-else>
        <EInvoiceMetrics :metrics="metrics" :as-of="asOf" @refresh="loadAll" />
        <EInvoiceFlow :chua-count="chua.length" />
        <div style="display:flex;align-items:center;gap:8px;margin-top:14px;flex-wrap:wrap">
          <button
            disabled
            :title="EINV_DISABLED_TITLE"
            style="display:flex;align-items:center;gap:7px;height:32px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;white-space:nowrap;opacity:.5;cursor:not-allowed"
          ><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3L9 11M17 3l-5 14-3-6-6-3z"></path></svg>Ký số &amp; phát hành ({{ chua.length }})</button>
          <span style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:11.5px;color:var(--muted);white-space:nowrap"><span style="width:6px;height:6px;border-radius:99px;background:var(--faint)"></span>Chưa kết nối nhà cung cấp HĐĐT</span>
          <div style="display:flex;align-items:center;gap:7px;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);width:240px">
            <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
            <input v-model="invQ" placeholder="Tìm số HĐ, khách hàng, mã CQT…" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
          </div>
          <div style="flex:1"></div>
          <button class="btn-export" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap" @click="exportBK"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 12V3M6 8.5L10 12.5l4-4M4 16.5h12"></path></svg>Bảng kê</button>
        </div>
        <EInvoiceTable
          :rows="rows"
          :loading="loading"
          :disabled-title="EINV_DISABLED_TITLE"
          :status-busy="statusBusy"
          @adjust="onAdjust"
          @mark-issued="onMarkIssued"
          @cancel-invoice="onCancelInvoice"
        />
        </template>
      </div>
    </div>
    <AdjustInvoiceModal @saved="onAdjusted" />
  </div>
</template>

<style scoped>
.tab-btn:hover { color: var(--text) !important; }
.btn-export:hover { color: var(--text) !important; border-color: var(--border2) !important; }
</style>
