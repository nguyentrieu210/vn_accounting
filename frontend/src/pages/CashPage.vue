<script setup>
// 02 Tiền mặt — WORKSPACE phân hệ Tiền mặt (route /tien-mat), nhân bản 1:1 MISA AMIS.
// Thanh tab ngang qua ModuleWorkspace (MISA CA — docs/MISA_Tab_Structure_Audit.md mục 1):
//   Quy trình | Thu, chi tiền | Kiểm kê | Dự báo dòng tiền | Báo cáo
// MISA Tiền mặt KHÔNG có menu Khác → menu=null. "Kiểm kê" chỉ mở modal (watch-revert).
// Dữ liệu 100% server (danh sách, tồn quỹ TK 111, thẻ chỉ số, khóa sổ, dự báo). Không còn số mock.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  state,
  refreshAll,
  selIds,
  clearSel,
  closePanel,
  ghiSo,
  huyChungTu,
  delDocs,
  batchPrint,
  kk,
  openCashCount,
  closeCashCount
} from './cash/cashStore'
import { toast } from '../api'
import ModuleWorkspace from './workspace/ModuleWorkspace.vue'
import ProcessFlowPage from './ProcessFlowPage.vue'
import CashListTab from './cash/CashListTab.vue'
import CashPeekPanel from './cash/CashPeekPanel.vue'
import CashCountModal from './cash/CashCountModal.vue'
import CashFlowForecast from './cash/CashFlowForecast.vue'

const route = useRoute()
const router = useRouter()

// ---------------- Thanh tab MISA (không có menu Khác) ----------------
const TABS = [
  { key: 'quytrinh', label: 'Quy trình' },
  { key: 'thuchi', label: 'Thu, chi tiền' },
  { key: 'kiemke', label: 'Kiểm kê' },
  { key: 'dubao', label: 'Dự báo dòng tiền' },
  { key: 'baocao', label: 'Báo cáo' }
]
const activeTab = ref('quytrinh')
// Tab trước khi chọn Kiểm kê — để trả về sau khi mở modal (Kiểm kê chỉ mở modal, không đổi nội dung)
const prevTab = ref('quytrinh')

// Tab Báo cáo: danh sách báo cáo phân hệ Tiền mặt — code THẬT trong reports/reportCatalog.js
// (S07-DN · S03a1-DN · S03a2-DN thuộc nhóm "Tiền mặt, tiền gửi"; B03-DN = Dòng tiền).
const CASH_REPORTS = [
  { code: 'S07-DN', name: 'Sổ quỹ tiền mặt' },
  { code: 'S03a1-DN', name: 'Sổ nhật ký thu tiền' },
  { code: 'S03a2-DN', name: 'Sổ nhật ký chi tiền' },
  { code: 'B03-DN', name: 'Báo cáo lưu chuyển tiền tệ (Dòng tiền)' }
]
function goReport(code) {
  router.push({ path: '/bao-cao', query: { bcSel: code } })
}
function goAllReports() {
  router.push('/bao-cao')
}

// Kiểm kê giữ nguyên hành vi cũ: mở modal Vietnam Cash Count toàn màn, KHÔNG chuyển nội dung tab.
// Khi ModuleWorkspace set activeTab='kiemke' → mở modal rồi trả activeTab về tab trước đó.
watch(activeTab, (t, old) => {
  if (t === 'kiemke') {
    openCashCount()
    activeTab.value = old && old !== 'kiemke' ? old : prevTab.value
    return
  }
  prevTab.value = t
})

// Node quy trình (ProcessFlowPage) điều hướng /tien-mat?cashTab=thuchi → chuyển sang tab Thu, chi tiền.
watch(
  () => route.query.cashTab,
  (v) => {
    if (v === 'thuchi') activeTab.value = 'thuchi'
  },
  { immediate: true }
)

// ---------------- Bulk actions (WIRE THẬT: submit / cancel / delete Journal Entry) ----------------
function findDoc(id) {
  return state.docs.find((x) => String(x.id) === String(id))
}
async function bulkGhi() {
  const el = selIds.value.filter((i) => {
    const d = findDoc(i)
    return d && d.st === 'nhap'
  })
  if (!el.length) {
    toast('Không có chứng từ Nháp trong lựa chọn', 'warning')
    return
  }
  const ok = await ghiSo(el)
  clearSel()
  if (ok) toast('Đã ghi sổ ' + ok + ' chứng từ', 'success')
  refreshAll()
}
// Hủy chứng từ đã ghi sổ (frappe.client.cancel → docstatus 2 "Đã hủy", KHÔNG trở về Nháp)
async function bulkHuy() {
  const el = selIds.value.filter((i) => {
    const d = findDoc(i)
    return d && d.st === 'ghi'
  })
  if (!el.length) {
    toast('Không có chứng từ Đã ghi sổ trong lựa chọn', 'warning')
    return
  }
  const ok = await huyChungTu(el)
  clearSel()
  if (ok) toast('Đã hủy ' + ok + ' chứng từ (docstatus Đã hủy) — dùng "Lập bản sửa" nếu cần thay thế', 'success')
  refreshAll()
}
// In theo lô: WIRE THẬT api/print.get_batch_print_html → 1 cửa sổ in gộp (tự bung hộp thoại in)
async function bulkPrint() {
  const rows = selIds.value.map(findDoc).filter(Boolean)
  if (!rows.length) return
  await batchPrint(rows)
}
function bulkDel() {
  state.confirmDel = true
}
function delCancel() {
  state.confirmDel = false
}
async function delDo() {
  const el = selIds.value.filter((i) => {
    const d = findDoc(i)
    return d && d.st !== 'ghi' && d.st !== 'khoa'
  })
  state.confirmDel = false
  if (!el.length) {
    clearSel()
    toast('Chứng từ Đã ghi sổ cần Hủy trước; chứng từ đã khóa sổ không thể xóa', 'warning')
    return
  }
  const ok = await delDocs(el)
  clearSel()
  if (ok) toast('Đã xóa ' + ok + ' chứng từ Nháp', 'success')
  refreshAll()
}

// ---------------- Phím tắt + đóng menu khi click ra ngoài ----------------
function onKey(e) {
  if (e.key === 'Escape') {
    if (state.confirmDel) state.confirmDel = false
    else if (kk.open) closeCashCount()
    else if (state.panelName) closePanel()
    else if (state.menuOpen) state.menuOpen = null
  }
}
function onWinClick() {
  state.menuOpen = null
}
onMounted(() => {
  refreshAll()
  window.addEventListener('keydown', onKey)
  window.addEventListener('click', onWinClick)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  window.removeEventListener('click', onWinClick)
})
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
      <ProcessFlowPage v-if="activeTab === 'quytrinh'" module-prop="tien-mat" embedded />

      <!-- Thu, chi tiền -->
      <CashListTab v-else-if="activeTab === 'thuchi'" />

      <!-- Dự báo dòng tiền (api/cashflow.forecast — dùng chung với Tiền gửi) -->
      <CashFlowForecast v-else-if="activeTab === 'dubao'" />

      <!-- Báo cáo: danh sách báo cáo phân hệ → /bao-cao?bcSel=<code> -->
      <div v-else-if="activeTab === 'baocao'" style="padding:18px 24px 60px;max-width:760px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:10px">
          <div>
            <div style="font-size:15px;font-weight:600;letter-spacing:-.01em">Báo cáo phân hệ Tiền mặt</div>
            <div style="font-size:12px;color:var(--faint);margin-top:2px">Sổ quỹ, nhật ký thu chi và dòng tiền — mở tại Trung tâm báo cáo với báo cáo được chọn sẵn.</div>
          </div>
          <div style="flex:1"></div>
          <button class="h-bd" @click="goAllReports" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit">Tất cả báo cáo →</button>
        </div>
        <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
          <button
            v-for="(r, i) in CASH_REPORTS"
            :key="r.code"
            class="h-s2"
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

      <!-- fallback -->
      <div v-else style="padding:40px;text-align:center;color:var(--faint);font-size:13px">Chọn một tab.</div>
    </ModuleWorkspace>

    <!-- Bulk action bar -->
    <div v-if="selIds.length > 0" style="position:fixed;bottom:24px;left:50%;transform:translateX(-50%);z-index:45;animation:slideUp .18s ease">
      <div style="display:flex;align-items:center;gap:7px;padding:8px 10px;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg)">
        <span style="font-size:12.5px;font-weight:600;padding:0 8px;color:var(--primary)">{{ selIds.length }} đã chọn</span>
        <div style="width:1px;height:18px;background:var(--border)"></div>
        <button class="h-prim" @click="bulkGhi" style="height:30px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Ghi sổ</button>
        <button class="h-bd" @click="bulkHuy" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Hủy chứng từ</button>
        <button class="h-bd" @click="bulkPrint" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">In theo lô</button>
        <button class="h-danger" @click="bulkDel" style="height:30px;padding:0 12px;border:1px solid var(--danger);border-radius:7px;background:transparent;color:var(--danger);font-size:12.5px;font-weight:600;cursor:pointer">Xóa</button>
        <button class="h-grayt" @click="clearSel" title="Bỏ chọn" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>
    </div>

    <!-- Confirm delete modal (hành động phá hủy duy nhất dùng modal) -->
    <div v-if="state.confirmDel" style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease">
      <div style="width:380px;background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);padding:20px;animation:popIn .15s ease">
        <div style="display:flex;gap:12px">
          <div style="width:36px;height:36px;border-radius:10px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.5h13M8 5.5V4a1 1 0 011-1h2a1 1 0 011 1v1.5M5.5 5.5l.8 11a1 1 0 001 .9h5.4a1 1 0 001-.9l.8-11M8.2 9v5M11.8 9v5"></path></svg></div>
          <div style="flex:1"><div style="font-size:14.5px;font-weight:600">Xóa {{ selIds.length }} chứng từ?</div><div style="font-size:12.5px;color:var(--muted);line-height:1.55;margin-top:5px">Hành động này không thể hoàn tác. Chứng từ đã ghi sổ cần "Hủy chứng từ" trước khi xóa; chứng từ thuộc kỳ khóa sổ không thể xóa.</div></div>
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px">
          <button class="h-bd" @click="delCancel" style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Hủy</button>
          <button class="h-op9" @click="delDo" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--danger);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Xóa vĩnh viễn</button>
        </div>
      </div>
    </div>

    <!-- Side panel peek -->
    <CashPeekPanel v-if="state.panelName" />

    <!-- Modal Kiểm kê quỹ (Vietnam Cash Count) -->
    <CashCountModal v-if="kk.open" />
  </div>
</template>

<style scoped>
/* port từ style-hover của design (dùng !important vì style gốc là inline) */
.tab-btn:hover{color:var(--text)!important}
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-s2:hover{background:var(--surface2)!important}
.h-danger:hover{background:var(--danger-soft)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.h-op9:hover{opacity:.9}
</style>
