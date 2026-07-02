<script setup>
// CashVoucherFormPage.vue — màn 03 Form phiếu thu/chi (port pixel-faithful từ
// design "Toka Kế Toán.dc.html" dòng 599-816, screen "03 Form phiếu chi PC00013").
// Route: /tien-mat/phieu/:name? (?mode=pt cho phiếu thu; ?amount/kind/party/remark
// prefill từ AI panel). Khóa sổ đọc THẬT từ api/utils.get_closing_state.
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  state, meta, locked, lockedByClosing, closingDMY,
  init, retryInit, save, tryLeave, audit, openQuickAdd
} from './cash-form/voucherFormStore'
import VoucherHeaderCards from './cash-form/VoucherHeaderCards.vue'
import VoucherGrid from './cash-form/VoucherGrid.vue'
import VoucherFooter from './cash-form/VoucherFooter.vue'
import LeaveModal from './cash-form/LeaveModal.vue'
import QuickAddPartyModal from './cash-form/QuickAddPartyModal.vue'

const route = useRoute()
const router = useRouter()

// Badge trạng thái: design có NHÁP / ĐÃ KHÓA SỔ; chứng từ thật thêm docstatus 1/2
// (dùng vocabulary màn danh sách của design: Đã ghi sổ / Đã hủy)
const badge = computed(() => {
  if (lockedByClosing.value) return { label: 'ĐÃ KHÓA SỔ', bg: 'var(--locked-soft)', cl: 'var(--locked)' }
  if (state.docstatus === 1) return { label: 'ĐÃ GHI SỔ', bg: 'var(--success-soft)', cl: 'var(--success)' }
  if (state.docstatus === 2) return { label: 'ĐÃ HỦY', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  return { label: 'NHÁP', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
})

function goBcCash() {
  router.push('/tien-mat')
}
function goBcList() {
  router.push('/tien-mat')
}
function goUnlock() {
  router.push('/tong-hop') // design chiGoUnlock: go('general', { thTab: 'khoaso' })
}

function onKey(e) {
  if ((e.ctrlKey || e.metaKey) && (e.key || '').toLowerCase() === 's') {
    e.preventDefault()
    save()
  } else if (e.key === 'F9') {
    e.preventDefault()
    openQuickAdd()
  }
}
function onDocClick() {
  state.menuOpen = null
  state.picker = null
}

onMounted(() => {
  window.addEventListener('keydown', onKey)
  document.addEventListener('click', onDocClick)
  init(route.params.name || null, route.query)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  document.removeEventListener('click', onDocClick)
})
watch(
  () => [route.params.name, route.query.mode],
  () => {
    if (route.name === 'cash-voucher-form') init(route.params.name || null, route.query)
  }
)
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button class="btn-back" title="Quay lại danh sách" style="display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer" @click="tryLeave"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l-6 6 6 6"></path></svg></button>
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <a class="bc-link" style="color:var(--muted);cursor:pointer;text-decoration:none" @click="goBcCash">{{ meta.bc }}</a><span>/</span>
        <a class="bc-link" style="color:var(--muted);cursor:pointer;text-decoration:none" @click="goBcList">Thu, chi tiền</a><span>/</span>
        <span style="color:var(--text);font-weight:600">{{ meta.title }} {{ state.so }}</span>
      </nav>
      <span style="font-size:11px;color:var(--faint);border:1px solid var(--border);border-radius:5px;padding:2px 7px">URL riêng — share link, mở nhiều tab được</span>
      <div style="flex:1"></div>
      <button class="btn-audit" title="Lịch sử sửa đổi (audit trail)" style="display:flex;align-items:center;gap:6px;height:28px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;cursor:pointer" @click="audit"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 5.5V10l3 2M10 17.5a7.5 7.5 0 110-15 7.5 7.5 0 010 15"></path></svg>Lịch sử</button>
      <span :style="{ display: 'inline-flex', alignItems: 'center', gap: '6px', height: '24px', padding: '0 10px', borderRadius: '99px', background: badge.bg, color: badge.cl, fontSize: '11px', fontWeight: 700, letterSpacing: '.05em' }"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ badge.label }}</span>
    </div>

    <!-- Banner khóa — design dòng 613-619; ngày khóa sổ THẬT từ get_closing_state -->
    <div v-if="locked && !state.loading && !state.loadError" style="display:flex;align-items:center;gap:10px;padding:9px 24px;background:var(--locked-soft);border-bottom:1px solid var(--border);flex:none">
      <svg viewBox="0 0 20 20" width="15" height="15" style="flex:none;color:var(--locked)" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 017 0V9M5 9h10v7.5H5z"></path></svg>
      <span style="flex:1;font-size:12.5px;color:var(--locked);font-weight:500">{{ lockedByClosing ? 'Chứng từ thuộc kỳ đã khóa sổ (đến ' + closingDMY + ') — mọi trường bị khóa, không thể sửa hay xóa.' : 'Chứng từ đã ghi sổ — Bỏ ghi ở danh sách Thu, chi tiền nếu cần sửa.' }}</span>
      <button v-if="lockedByClosing" class="btn-unlock" style="height:28px;padding:0 12px;border:1px solid var(--locked);border-radius:7px;background:transparent;color:var(--locked);font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap" @click="goUnlock">Đi tới Bỏ khóa sổ →</button>
    </div>

    <!-- Loading: skeleton nhẹ -->
    <div v-if="state.loading" style="flex:1;display:grid;place-items:center;min-height:0">
      <div style="display:flex;flex-direction:column;align-items:center;gap:12px">
        <span class="spin" style="width:26px;height:26px;border:3px solid var(--border);border-top-color:var(--primary);border-radius:99px"></span>
        <span style="font-size:12.5px;color:var(--muted)">Đang tải chứng từ…</span>
      </div>
    </div>

    <!-- Error: thông báo + thử lại -->
    <div v-else-if="state.loadError" style="flex:1;display:grid;place-items:center;min-height:0">
      <div style="display:flex;flex-direction:column;align-items:center;gap:10px;max-width:420px;text-align:center;padding:0 24px">
        <svg viewBox="0 0 20 20" width="30" height="30" fill="none" stroke="var(--danger)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg>
        <span style="font-size:13px;color:var(--text);font-weight:600">Không tải được chứng từ</span>
        <span style="font-size:12.5px;color:var(--muted);line-height:1.55;word-break:break-word">{{ state.loadError }}</span>
        <button class="btn-retry" style="height:32px;padding:0 16px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="retryInit">Thử lại</button>
      </div>
    </div>

    <div v-else style="flex:1;overflow:auto;min-height:0">
      <div :style="{ maxWidth: '1280px', margin: '0 auto', padding: '18px 24px 0', pointerEvents: locked ? 'none' : 'auto', opacity: locked ? 0.55 : 1 }">
        <VoucherHeaderCards />
        <VoucherGrid />
      </div>
      <VoucherFooter />
    </div>

    <LeaveModal />
    <QuickAddPartyModal />
  </div>
</template>

<style scoped>
/* style-hover của design → class :hover tương đương */
.btn-back:hover { color: var(--text); border-color: var(--border2); }
.bc-link:hover { color: var(--primary); }
.btn-audit:hover { color: var(--text); border-color: var(--border2); }
.btn-unlock:hover { background: var(--locked); color: #fff; }
.btn-retry:hover { background: var(--primary-h); }
.spin { animation: vf-spin .8s linear infinite; }
@keyframes vf-spin { to { transform: rotate(360deg); } }
</style>
