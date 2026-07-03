<script setup>
// ProcessFlowPage — màn "Quy trình" trực quan từng phân hệ (nhân bản MISA "Quy trình").
// Route /quy-trinh/:module — :module là slug phân hệ (ban-hang, mua-hang, kho,
// cong-cu-dung-cu, tai-san-co-dinh, tien-luong, gia-thanh, tien-mat, tien-gui);
// chấp nhận alias cũ 'ban'/'mua'/'sales'/'purchase'... (xem flowConfig.normalizeSlug).
//
// Cấu hình TĨNH lấy từ pages/process/flowConfig.js (KHÔNG backend). Riêng BÁN/MUA còn
// nạp SỐ ĐẾM THẬT (getCount SI/PI theo docstatus) đắp vào phụ đề node để giữ tính "sống".
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getCount } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'
import { getFlow, normalizeSlug, ICONS } from './process/flowConfig.js'
import FlowDiagram from './process-flow/FlowDiagram.vue'
import FlowSidebar from './process-flow/FlowSidebar.vue'

// Nhúng được: khi là tab "Quy trình" trong ModuleWorkspace → truyền moduleProp + embedded
// (ẩn thanh tab nội bộ để không lặp với thanh tab của workspace). Chạy độc lập /quy-trinh/:module
// thì đọc route param như cũ.
const props = defineProps({
  moduleProp: { type: String, default: '' },
  embedded: { type: Boolean, default: false }
})

const route = useRoute()
const router = useRouter()

const modKey = computed(() => props.moduleProp || route.params.module)
const slug = computed(() => normalizeSlug(modKey.value))
const flow = computed(() => getFlow(modKey.value))
const isSales = computed(() => slug.value === 'ban-hang')
const isPurchase = computed(() => slug.value === 'mua-hang')

const company = ref('')

// ---------- số đếm node THẬT (chỉ bán/mua) ----------
// order = đơn hàng mở; doc = chứng từ nháp (docstatus 0);
// inv = HĐĐT chưa phát hành (bán) / hóa đơn đầu vào nháp (mua); pay = hóa đơn còn nợ. null = chưa tải / lỗi.
const counts = ref({ order: null, doc: null, inv: null, pay: null })

async function loadCounts() {
  counts.value = { order: null, doc: null, inv: null, pay: null }
  if (!company.value) return
  if (!isSales.value && !isPurchase.value) return
  const sales = isSales.value
  const invDt = sales ? 'Sales Invoice' : 'Purchase Invoice'
  const orderDt = sales ? 'Sales Order' : 'Purchase Order'
  try {
    const base = { company: company.value }
    const tasks = [
      getCount(orderDt, Object.assign({ docstatus: 1, status: ['not in', ['Closed', 'Completed']] }, base)),
      getCount(invDt, Object.assign({ docstatus: 0 }, base)),
      sales
        ? getCount('Sales Invoice', Object.assign({ docstatus: 1, vn_einvoice_status: 'Chưa phát hành' }, base))
        : getCount('Purchase Invoice', Object.assign({ docstatus: 0 }, base)),
      getCount(invDt, Object.assign({ docstatus: 1, status: ['in', ['Unpaid', 'Overdue', 'Partly Paid']] }, base))
    ]
    const [order, doc, inv, pay] = await Promise.all(tasks)
    counts.value = {
      order: Number(order) || 0,
      doc: Number(doc) || 0,
      inv: Number(inv) || 0,
      pay: Number(pay) || 0
    }
  } catch (e) {
    counts.value = { order: null, doc: null, inv: null, pay: null }
  }
}

onMounted(async () => {
  company.value = await resolveCompany()
  loadCounts()
})
watch(slug, loadCounts)

// Phụ đề đếm: null (lỗi/chưa tải) → '—' không giả số
function subCount(n, tpl) {
  if (n === null || n === undefined) return '—'
  return tpl.replace('%n', String(n))
}

// Bảng màu icon xoay vòng cho các node (đồng bộ pattern design cũ)
const IC_PALETTE = [
  ['var(--primary-soft)', 'var(--primary)'],
  ['var(--warning-soft)', 'var(--warning)'],
  ['var(--locked-soft)', 'var(--locked)'],
  ['var(--success-soft)', 'var(--success)'],
  ['var(--danger-soft)', 'var(--danger)']
]

// Phụ đề THẬT cho node bán/mua: gắn theo THỨ TỰ node (order→doc→inv→pay).
// Trả { sub, subCl } hoặc null nếu node không có số đếm tương ứng.
function liveSub(i) {
  const c = counts.value
  const wc = (n) => (n ? 'var(--warning)' : 'var(--muted)')
  if (isSales.value) {
    const map = [
      { v: c.order, tpl: '%n đơn đang xử lý', cl: 'var(--muted)' },
      { v: c.doc, tpl: '%n nháp chờ hoàn thiện', cl: wc(c.doc) },
      { v: c.inv, tpl: '%n chưa phát hành', cl: wc(c.inv) }, // node "Chứng từ bán hàng"
      { v: c.inv, tpl: '%n chưa phát hành', cl: wc(c.inv) }, // node "Xuất HĐĐT"
      { v: c.pay, tpl: '%n hóa đơn còn phải thu', cl: wc(c.pay) }
    ]
    // 5 node bán hàng: 0 đơn,1 chứng từ,2 HĐĐT,3 thu — map lệch vì có node báo giá đầu.
    return map[i] || null
  }
  if (isPurchase.value) {
    const map = [
      { v: c.order, tpl: '%n đơn chờ hàng về', cl: 'var(--muted)' },
      { v: c.doc, tpl: '%n nháp · kiêm nhập kho', cl: wc(c.doc) },
      { v: c.inv, tpl: '%n nháp chờ hoàn thiện', cl: wc(c.inv) },
      { v: c.pay, tpl: '%n hóa đơn còn phải trả', cl: c.pay ? 'var(--danger)' : 'var(--muted)' }
    ]
    return map[i] || null
  }
  return null
}

// Node cho FlowDiagram: { d, icBg, icCl, title, sub, subCl, arrow, onClick }
const nodes = computed(() => {
  const f = flow.value
  if (!f) return []
  const list = f.nodes || []
  const live = isSales.value || isPurchase.value
  return list.map((n, i) => {
    const ic = IC_PALETTE[i % IC_PALETTE.length]
    let sub = n.sub || ''
    let subCl = 'var(--muted)'
    if (live) {
      const ls = liveSub(i)
      if (ls) {
        sub = subCount(ls.v, ls.tpl)
        subCl = ls.cl
      }
    }
    return {
      d: ICONS[n.icon] || ICONS.quote,
      icBg: ic[0],
      icCl: ic[1],
      title: n.label,
      sub,
      subCl,
      arrow: i < list.length - 1,
      onClick: () => router.push(n.route)
    }
  })
})

// Danh mục (object { label, route }) + Báo cáo ({ code, name })
const cats = computed(() => (flow.value ? flow.value.masters || [] : []))
const reps = computed(() =>
  (flow.value ? flow.value.reports || [] : []).map((r) => ({ code: r.code, name: r.name }))
)

const title = computed(() => (flow.value ? flow.value.title : 'Quy trình'))
const note = computed(() => (flow.value ? flow.value.note : ''))
const legal = computed(() => (flow.value ? flow.value.legal : ''))
const ctaLabel = computed(() => (flow.value ? flow.value.ctaLabel : 'Lập chứng từ'))

// Thanh tab trên đầu (giữ idiom cũ): Quy trình (active) · Chứng từ · Báo cáo
const docTab = computed(() => {
  if (isSales.value) return { label: 'Chứng từ bán hàng', route: { path: '/ban-hang' } }
  if (isPurchase.value) return { label: 'Chứng từ mua hàng', route: { path: '/mua-hang' } }
  const f = flow.value
  return f ? { label: 'Chứng từ', route: f.ctaRoute } : null
})
const tabs = computed(() => {
  const t = [{ label: 'Quy trình', active: true, onClick: () => {} }]
  if (docTab.value) t.push({ label: docTab.value.label, onClick: () => router.push(docTab.value.route) })
  t.push({ label: 'Báo cáo', onClick: () => router.push('/bao-cao') })
  return t
})

function onCta() {
  if (flow.value) router.push(flow.value.ctaRoute)
}
function onImport() {
  router.push('/nhap-excel')
}
// Danh mục: object có route → điều hướng thật; fallback /danh-muc
function onCat(c) {
  const path = c && typeof c === 'object' ? c.route : null
  router.push(path || '/danh-muc')
}
// Báo cáo: mở /bao-cao?bcSel=<code> (ReportCenterPage đọc query bcSel để chọn sẵn báo cáo)
function onRep(r) {
  router.push({ path: '/bao-cao', query: { bcSel: r.code } })
}
function onAllReps() {
  router.push('/bao-cao')
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <!-- Phân hệ không có cấu hình quy trình → hướng dẫn (empty-state) -->
    <div v-if="!flow" style="display:grid;place-items:center;height:100%">
      <div style="text-align:center;max-width:440px;padding:40px 20px">
        <div style="width:52px;height:52px;border-radius:14px;background:var(--surface);border:1px solid var(--border);display:grid;place-items:center;margin:0 auto 16px;color:var(--faint)">
          <svg viewBox="0 0 20 20" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h12M4 10h12M4 15h7"></path></svg>
        </div>
        <div style="font-size:15px;font-weight:600">Chưa có sơ đồ quy trình cho phân hệ này</div>
        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:6px">Chọn một phân hệ đã hỗ trợ (Bán hàng, Mua hàng, Kho, Công cụ dụng cụ, Tài sản cố định, Tiền lương, Giá thành, Tiền mặt, Tiền gửi) để xem sơ đồ nghiệp vụ và shortcut báo cáo.</div>
        <div style="display:flex;gap:8px;justify-content:center;margin-top:16px">
          <button class="tab-btn" style="height:34px;padding:0 14px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="router.push('/quy-trinh/ban-hang')">Xem quy trình Bán hàng</button>
          <button class="tab-btn" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer" @click="router.push('/')">Về Tổng quan</button>
        </div>
      </div>
    </div>

    <template v-else>
      <div v-if="!embedded" style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
        <button
          v-for="t in tabs"
          :key="t.label"
          class="tab-btn"
          :style="{ borderBottom: '2px solid ' + (t.active ? 'var(--primary)' : 'transparent'), color: t.active ? 'var(--primary)' : 'var(--muted)', fontWeight: t.active ? 600 : 500 }"
          style="height:42px;padding:0 13px;border:none;background:transparent;font-size:13px;cursor:pointer;white-space:nowrap"
          @click="t.onClick()"
        >{{ t.label }}</button>
        <div style="flex:1"></div>
        <span style="font-size:11.5px;color:var(--faint)">{{ note }}</span>
      </div>
      <div style="flex:1;overflow:auto">
        <div style="max-width:1440px;margin:0 auto;padding:22px 24px 0">
          <div style="font-size:15px;font-weight:600;margin-bottom:14px">{{ title }}</div>
        </div>
        <div style="display:flex;gap:18px;padding:0 24px 30px;max-width:1440px;margin:0 auto;align-items:stretch">
          <FlowDiagram :nodes="nodes" :cta-label="ctaLabel" :legal="legal" @cta="onCta" @import="onImport" />
          <FlowSidebar :cats="cats" :reps="reps" @cat="onCat" @rep="onRep" @all-reps="onAllReps" />
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.tab-btn:hover { color: var(--text) !important; }
</style>
