<script setup>
// ProcessFlowPage — màn "13 Quy trình module Bán / Mua" (design dòng 1933-1991)
// Nhận :module từ route /quy-trinh/:module — 'ban' (bán hàng) hoặc 'mua' (mua hàng)
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getCount } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'
import FlowDiagram from './process-flow/FlowDiagram.vue'
import FlowSidebar from './process-flow/FlowSidebar.vue'

const route = useRoute()
const router = useRouter()

const isS = computed(() => {
  const m = String(route.params.module || '').toLowerCase()
  return m === 'ban' || m === 'ban-hang' || m === 'sales'
})

const company = ref('')

// ---------- số đếm node THẬT (getCount SI/PI theo docstatus) ----------
// counts.doc = chứng từ nháp (docstatus 0); counts.inv = hóa đơn chưa phát hành / đầu vào chờ;
// counts.order = đơn hàng mở; counts.pay = hóa đơn còn nợ. null = chưa tải / lỗi.
const counts = ref({ order: null, doc: null, inv: null, pay: null })

async function loadCounts() {
  if (!company.value) return
  const sales = isS.value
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
watch(isS, loadCounts)

// Phụ đề node từ số thật; null (lỗi/chưa tải) → dấu — không giả số
function subCount(n, sing, plural) {
  if (n === null || n === undefined) return '—'
  return (n === 1 ? sing : plural).replace('%n', String(n))
}

// icon path + màu copy nguyên từ design (tqVals)
const icOrder = ['var(--primary-soft)', 'var(--primary)']
const icDoc = ['var(--warning-soft)', 'var(--warning)']
const icInv = ['var(--locked-soft)', 'var(--locked)']
const icCash = ['var(--success-soft)', 'var(--success)']
const dCart = 'M2.5 3.5h2l2 9.5h8l2-6.5H6M8.5 16a1 1 0 100 2 1 1 0 000-2zM13.5 16a1 1 0 100 2 1 1 0 000-2z'
const dDoc = 'M5 2.5h10V17l-2.5-1.4L10 17l-2.5-1.4L5 17zM8 6.8h4.5M8 10h4.5'
const dInv = 'M17 3L9 11M17 3l-5 14-3-6-6-3z'
const dIn = 'M10 3v10M5.5 8.5L10 13l4.5-4.5M4 17h12'
const dOut = 'M10 13V3M5.5 7.5L10 3l4.5 4.5M4 17h12'
const dBox = 'M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7'

function node(d, ic, title, sub, subCl, onClick, arrow) {
  return { d, icBg: ic[0], icCl: ic[1], title, sub, subCl, onClick, arrow }
}

// Phụ đề node = số THẬT từ getCount; màu cảnh báo chỉ bật khi thực sự có > 0
const nodes = computed(() => {
  const c = counts.value
  const wc = (n) => (n ? 'var(--warning)' : 'var(--muted)')
  return isS.value
    ? [
        node(dCart, icOrder, 'Đơn đặt hàng', subCount(c.order, '%n đơn đang xử lý', '%n đơn đang xử lý'), 'var(--muted)', () => router.push('/ban-hang'), true),
        node(dDoc, icDoc, 'Chứng từ bán hàng', subCount(c.doc, '%n nháp chờ hoàn thiện', '%n nháp chờ hoàn thiện'), wc(c.doc), () => router.push('/ban-hang'), true),
        node(dInv, icInv, 'Hóa đơn điện tử', subCount(c.inv, '%n chưa phát hành', '%n chưa phát hành'), wc(c.inv), () => router.push('/hoa-don'), true),
        node(dIn, icCash, 'Thu tiền', subCount(c.pay, '%n hóa đơn còn phải thu', '%n hóa đơn còn phải thu'), wc(c.pay), () => router.push({ path: '/tien-mat', query: { cashTab: 'thuchi' } }), false)
      ]
    : [
        node(dCart, icOrder, 'Đơn mua hàng', subCount(c.order, '%n đơn chờ hàng về', '%n đơn chờ hàng về'), 'var(--muted)', () => router.push('/mua-hang'), true),
        node(dBox, icDoc, 'Chứng từ mua hàng', subCount(c.doc, '%n nháp · kiêm nhập kho', '%n nháp · kiêm nhập kho'), wc(c.doc), () => router.push('/mua-hang'), true),
        node(dDoc, icInv, 'Hóa đơn đầu vào', subCount(c.inv, '%n nháp chờ hoàn thiện', '%n nháp chờ hoàn thiện'), wc(c.inv), () => router.push({ path: '/mua-hang', query: { muaTab: 'hd' } }), true),
        node(dOut, icCash, 'Trả tiền NCC', subCount(c.pay, '%n hóa đơn còn phải trả', '%n hóa đơn còn phải trả'), c.pay ? 'var(--danger)' : 'var(--muted)', () => router.push('/tien-gui'), false)
      ]
})

const tabs = computed(() => [
  { label: 'Quy trình', active: true, onClick: () => {} },
  { label: isS.value ? 'Chứng từ bán hàng' : 'Chứng từ mua hàng', onClick: () => router.push(isS.value ? '/ban-hang' : '/mua-hang') },
  { label: 'Báo cáo', onClick: () => router.push('/bao-cao') }
])

const note = computed(() =>
  isS.value
    ? 'Doanh thu theo TT 200/2014/TT-BTC · HĐĐT theo NĐ 70/2025/NĐ-CP'
    : 'Giá gốc tồn kho theo TT 200 · khấu trừ thuế theo TT 219/2013/TT-BTC'
)
const ctaLabel = computed(() => (isS.value ? 'Lập chứng từ bán hàng' : 'Lập chứng từ mua hàng'))
const legal = computed(() =>
  isS.value
    ? 'Căn cứ pháp lý: Quản lý hóa đơn theo NĐ 70/2025/NĐ-CP, NĐ 123/2020/NĐ-CP · Doanh thu theo Thông tư 200/2014/TT-BTC'
    : 'Căn cứ pháp lý: Thông tư 200/2014/TT-BTC · Khấu trừ thuế GTGT đầu vào theo Thông tư 219/2013/TT-BTC'
)
const cats = computed(() =>
  isS.value
    ? ['Khách hàng', 'Hàng hóa, dịch vụ', 'Chính sách giá', 'Nhân viên kinh doanh']
    : ['Nhà cung cấp', 'Hàng hóa, dịch vụ', 'Kho', 'Khoản mục chi phí']
)
const reps = computed(() =>
  isS.value
    ? [
        { code: 'BKHD', name: 'Bảng kê hóa đơn bán ra' },
        { code: 'S31-DN', name: 'Sổ chi tiết công nợ phải thu' },
        { code: 'B02-DN', name: 'Báo cáo kết quả kinh doanh' }
      ]
    : [
        { code: 'S32-DN', name: 'Sổ chi tiết công nợ phải trả' },
        { code: 'S12-DN', name: 'Thẻ kho' },
        { code: '01/GTGT', name: 'Tờ khai thuế GTGT' }
      ]
)

function onCta() {
  router.push(isS.value ? '/ban-hang' : '/mua-hang')
}
function onImport() {
  router.push('/nhap-excel')
}
function onCat() {
  router.push('/danh-muc')
}
function onRep(r) {
  router.push({ path: '/bao-cao', query: { bcSel: r.code } })
}
function onAllReps() {
  router.push('/bao-cao')
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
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
      <div style="display:flex;gap:18px;padding:22px 24px 30px;max-width:1440px;margin:0 auto;align-items:stretch">
        <FlowDiagram :nodes="nodes" :cta-label="ctaLabel" :legal="legal" @cta="onCta" @import="onImport" />
        <FlowSidebar :cats="cats" :reps="reps" @cat="onCat" @rep="onRep" @all-reps="onAllReps" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.tab-btn:hover { color: var(--text) !important; }
</style>
