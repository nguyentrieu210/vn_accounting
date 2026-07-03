<script setup>
// 02b Danh sách thu chi tiền mặt — port pixel-faithful từ design "Toka Kế Toán.dc.html" (dòng 403-519)
// Dữ liệu 100% server: list phân trang limit_start, thẻ chỉ số aggregate theo kỳ, tồn quỹ TK 111.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  state,
  filtered,
  fmt,
  fmtDate,
  loadDocs,
  loadMore,
  hasMore,
  setKy,
  setStatus,
  refreshAll,
  loadStats,
  loadBalance,
  exportCsv,
  printVoucher,
  openPanel,
  ghiSo,
  huyChungTu,
  goForm,
  stMap,
  COLS,
  colsCfg,
  colVisible,
  toggleCol,
  resetCols,
  colCount
} from './cashStore'
import { toast } from '../../api'
import PayByInvoiceModal from '../cash-form/PayByInvoiceModal.vue'
import { openPayByInvoice } from '../cash-form/payByInvoiceStore.js'
import AdvanceSettleModal from '../cash-form/AdvanceSettleModal.vue'
import { openSettle } from '../cash-form/advanceSettleStore.js'

const router = useRouter()

// Trả tiền theo hóa đơn (NCC): mở modal chọn HĐ mua outstanding → Payment Entry allocate
function payByInvoice() {
  state.menuOpen = null
  openPayByInvoice('Supplier')
}
// Quyết toán tạm ứng nhân viên: Nợ chi phí (627/641/642) / Có 141 (party Employee)
function settleAdvance() {
  state.menuOpen = null
  openSettle()
}

// ---------------- 3 thẻ chỉ số (WIRE THẬT: aggregate server theo kỳ + số dư TK 111) ----------------
const metrics = computed(() => {
  const s = state.stats
  const sL = state.statsLoading
  const bL = state.balLoading
  return [
    {
      label: 'Tổng thu kỳ này',
      value: sL ? '…' : s ? fmt(s.thu) : '—',
      sub: sL ? 'đang tải' : s ? s.thuCnt + ' phiếu thu' : 'lỗi tải — bấm ↻',
      cl: 'var(--success)'
    },
    {
      label: 'Tổng chi kỳ này',
      value: sL ? '…' : s ? fmt(s.chi) : '—',
      sub: sL ? 'đang tải' : s ? s.chiCnt + ' phiếu chi' : 'lỗi tải — bấm ↻',
      cl: 'var(--text)'
    },
    {
      label: 'Tồn quỹ hiện tại',
      value: bL ? '…' : state.balance == null ? '—' : fmt(state.balance),
      sub: bL ? 'đang tải' : state.balance == null ? state.balError || 'lỗi tải — bấm ↻' : 'số dư TK 111 đến hôm nay',
      cl: 'var(--primary)'
    }
  ]
})
function reloadMetrics() {
  loadStats()
  loadBalance()
}

// ---------------- Split-button menus ----------------
const thuTypes = ['1. Thu tiền khách hàng', '2. Thu hoàn tạm ứng', '3. Thu tiền vay', '4. Rút tiền gửi về quỹ', '5. Thu khác']
const chiTypes = ['1. Trả tiền nhà cung cấp', '2. Tạm ứng cho nhân viên', '3. Chi mua ngoài có hóa đơn', '4. Chi mua ngoài không có hóa đơn', '5. Trả lương nhân viên', '6. Nộp bảo hiểm xã hội', '7. Nộp thuế GTGT', '8. Nộp thuế khác', '9. Trả nợ vay', '10. Nộp thuế TNDN tạm tính']

function toggleMenu(k) {
  state.menuOpen = state.menuOpen === k ? null : k
}
function goThuForm() {
  goForm(null, { mode: 'pt' })
}
function goChiForm() {
  goForm(null, { mode: 'pc' })
}
function pickType(mode, label) {
  state.menuOpen = null
  goForm(null, { mode, loai: label })
  toast('Loại nghiệp vụ: ' + label + ' — định khoản mặc định tự sinh', 'info')
}
function importExcel() {
  state.menuOpen = null
  router.push('/nhap-excel')
}
function aiAdd() {
  // Design mở AI panel (apOpen) — panel do App shell sở hữu, phát event để shell bắt (xem openIssues)
  window.dispatchEvent(new CustomEvent('toka:open-ai'))
}

// ---------------- Kỳ + Trạng thái (filter server-side — setKy/setStatus tải lại từ server) ----------------
const kyOpts = computed(() =>
  ['Tháng này', 'Tháng trước', 'Quý này', 'Năm nay', 'Tùy chọn…'].map((k) => ({
    label: k,
    fw: state.ky === k ? 600 : 400,
    onClick: () => setKy(k)
  }))
)
const stOpts = computed(() =>
  [{ k: 'all', label: 'Tất cả', dot: 'var(--border2)' }]
    .concat(Object.keys(stMap).map((k) => ({ k, label: stMap[k].l, dot: stMap[k].cl })))
    .map((o) => ({
      label: o.label,
      dot: o.dot,
      fw: state.fStatus === o.k ? 600 : 400,
      onClick: () => setStatus(o.k)
    }))
)
const fStatusLabel = computed(() => (state.fStatus === 'all' ? 'Tất cả' : stMap[state.fStatus].l))

// Ẩn/hiện cột: panel chọn cột thật (lưu localStorage qua toggleCol/resetCols trong store)
function toggleColsPanel() {
  toggleMenu('mCols')
}

// ---------------- Rows (port mapping từ design cashVals) ----------------
const rows = computed(() =>
  filtered.value.map((d) => {
    const sel = !!state.sel[String(d.id)]
    const hov = state.hover === d.id
    const locked = d.st === 'khoa'
    const m = stMap[d.st]
    return {
      id: d.id,
      so: d.so,
      ngay: d.ngay,
      dt: d.dt,
      dg: d.dg,
      loai: d.loai,
      thu: d.thu ? fmt(d.thu) : '',
      chi: d.chi ? fmt(d.chi) : '',
      rawThu: d.thu,
      stKey: d.st,
      st: m.l,
      stCl: m.cl,
      stBg: m.bg,
      locked,
      sel,
      bg: sel ? 'var(--primary-soft)' : hov ? 'var(--surface2)' : 'var(--surface)',
      ckDis: locked,
      tcl: d.st === 'huy' ? 'var(--faint)' : 'var(--text)',
      deco: d.st === 'huy' ? 'line-through' : 'none',
      actOp: hov ? 1 : 0,
      aCl: locked ? 'var(--faint)' : 'var(--muted)',
      aCur: locked ? 'not-allowed' : 'pointer',
      editTitle: locked ? 'Kỳ đã khóa sổ — không sửa được' : 'Sửa',
      ghiTitle: locked ? 'Kỳ đã khóa sổ' : d.st === 'ghi' ? 'Hủy chứng từ (chuyển Đã hủy)' : 'Ghi sổ'
    }
  })
)

// Trạng thái vùng bảng: loading (skeleton) / error (thử lại) / empty (CTA) / dữ liệu
const showSkeleton = computed(() => state.loading)
const showError = computed(() => !state.loading && !!state.error)
const showEmpty = computed(() => !state.loading && !state.error && state.loaded && !filtered.value.length)
const emptyBySearch = computed(() => showEmpty.value && !!state.fQ.trim())

function onCheck(r) {
  if (r.ckDis) return
  const sel2 = Object.assign({}, state.sel)
  sel2[String(r.id)] = !sel2[String(r.id)]
  state.sel = sel2
}
const selectable = computed(() => filtered.value.filter((d) => d.st !== 'khoa'))
const allSel = computed(
  () => selectable.value.length > 0 && selectable.value.every((d) => state.sel[String(d.id)])
)
function toggleAll() {
  const sel2 = {}
  if (!allSel.value) selectable.value.forEach((d) => (sel2[String(d.id)] = true))
  state.sel = sel2
}

function aView(r) {
  openPanel(r.id)
}
function aEdit(r) {
  if (r.locked) {
    toast('Kỳ đã khóa sổ (đến ' + fmtDate(state.closingDate) + ') — cần quyền "Bỏ khóa sổ" để sửa', 'locked')
    return
  }
  goForm(r.id)
}
// WIRE THẬT: ghi sổ = submit; hủy = frappe.client.cancel (docstatus 2 Đã hủy — KHÔNG trở về Nháp)
async function aGhi(r) {
  if (r.locked) {
    toast('Kỳ đã khóa sổ', 'locked')
    return
  }
  if (r.stKey === 'huy') {
    toast('Chứng từ đã hủy — mở panel Xem nhanh để Lập bản sửa (amend)', 'warning')
    return
  }
  const huyMode = r.stKey === 'ghi'
  const ok = huyMode ? await huyChungTu([r.id]) : await ghiSo([r.id])
  if (ok)
    toast(
      huyMode ? 'Đã hủy ' + r.so + ' (docstatus Đã hủy) — dùng "Lập bản sửa" nếu cần thay thế' : 'Đã ghi sổ ' + r.so,
      'success'
    )
  refreshAll()
}
// WIRE THẬT: in mẫu 01-TT/02-TT qua printview của Frappe
function aPrint(r) {
  printVoucher(r.id, !!r.rawThu)
}

// ---------------- Footer tổng (tính trên dữ liệu server đã tải, sau lọc tìm nhanh) ----------------
const totThu = computed(() => filtered.value.reduce((a, d) => a + (d.thu || 0), 0))
const totChi = computed(() => filtered.value.reduce((a, d) => a + (d.chi || 0), 0))
const delta = computed(() => (totThu.value - totChi.value >= 0 ? '+' : '') + fmt(totThu.value - totChi.value))
</script>

<template>
  <div style="flex:1;overflow:auto">
    <div style="padding:18px 24px 90px;max-width:1440px;margin:0 auto">
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
        <div v-for="m in metrics" :key="m.label" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:13px 16px;box-shadow:var(--shadow)">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><span style="font-size:12.5px;font-weight:500;color:var(--muted);white-space:nowrap">{{ m.label }}</span><span @click="reloadMetrics" title="Tải lại" style="font-size:11px;color:var(--faint);white-space:nowrap;cursor:pointer">{{ state.asOf }} ↻</span></div>
          <div style="display:flex;align-items:baseline;gap:8px;margin-top:6px"><span :style="`font-size:21px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.01em;color:${m.cl}`">{{ m.value }}</span><span style="font-size:11.5px;color:var(--faint)">{{ m.sub }}</span></div>
        </div>
      </div>

      <div style="display:flex;align-items:center;gap:8px;margin-top:14px;flex-wrap:wrap;position:relative;z-index:30">
        <div style="position:relative;display:flex" @click.stop>
          <button class="h-prim" @click="goThuForm" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px 0 0 7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thu tiền</button>
          <button class="h-prim" @click="toggleMenu('mThu')" style="display:grid;place-items:center;width:24px;height:32px;padding:0;border:none;border-left:1px solid rgba(255,255,255,.28);border-radius:0 7px 7px 0;background:var(--primary);color:#fff;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
          <div v-if="state.menuOpen === 'mThu'" style="position:absolute;top:36px;left:0;width:250px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .13s ease">
            <button v-for="i in thuTypes" :key="i" class="h-s2" @click="pickType('pt', i)" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left">{{ i }}</button>
            <div style="border-top:1px solid var(--border);margin:4px 2px"></div>
            <button class="h-s2" @click="importExcel" style="display:flex;align-items:center;gap:8px;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="var(--success)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 3h9l3 3v11H4zM7.5 9.5l5 5M12.5 9.5l-5 5"></path></svg>Nhập từ Excel…</button>
          </div>
        </div>
        <div style="position:relative;display:flex" @click.stop>
          <button class="h-ring" @click="goChiForm" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--primary);border-right:none;border-radius:7px 0 0 7px;background:var(--primary-soft);color:var(--primary);font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Chi tiền</button>
          <button class="h-ring" @click="toggleMenu('mChi')" style="display:grid;place-items:center;width:24px;height:32px;padding:0;border:1px solid var(--primary);border-radius:0 7px 7px 0;background:var(--primary-soft);color:var(--primary);cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
          <div v-if="state.menuOpen === 'mChi'" style="position:absolute;top:36px;left:0;width:272px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .13s ease;max-height:340px;overflow:auto">
            <button v-for="i in chiTypes" :key="i" class="h-s2" @click="pickType('pc', i)" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left">{{ i }}</button>
            <div style="border-top:1px solid var(--border);margin:4px 2px"></div>
            <button class="h-s2" @click="payByInvoice" style="display:flex;align-items:center;gap:8px;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h12v10H4zM4 9h12M8 13h4"></path></svg>Trả tiền theo hóa đơn…</button>
            <button class="h-s2" @click="settleAdvance" style="display:flex;align-items:center;gap:8px;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5a3 3 0 100 6 3 3 0 000-6zM4 16c0-2.7 2.7-4.5 6-4.5s6 1.8 6 4.5"></path></svg>Quyết toán tạm ứng nhân viên…</button>
            <button class="h-s2" @click="importExcel" style="display:flex;align-items:center;gap:8px;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="var(--success)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 3h9l3 3v11H4zM7.5 9.5l5 5M12.5 9.5l-5 5"></path></svg>Nhập từ Excel…</button>
          </div>
        </div>
        <div style="border-radius:8px;padding:1px;background:var(--ai-grad)">
          <button class="h-s2" @click="aiAdd" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:none;border-radius:7px;background:var(--surface);cursor:pointer;white-space:nowrap">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="var(--locked)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8z"></path></svg>
            <span style="font-size:12.5px;font-weight:600;background:var(--ai-grad);-webkit-background-clip:text;background-clip:text;color:transparent">Thêm bằng AI</span>
          </button>
        </div>
        <div style="width:1px;height:20px;background:var(--border);margin:0 2px"></div>
        <div style="position:relative" @click.stop>
          <button class="h-bd" @click="toggleMenu('mKy')" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;cursor:pointer;white-space:nowrap"><span style="color:var(--faint)">Kỳ:</span> {{ state.ky }} <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
          <div v-if="state.menuOpen === 'mKy'" style="position:absolute;top:36px;left:0;width:180px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .13s ease">
            <button v-for="i in kyOpts" :key="i.label" class="h-s2" @click="i.onClick" :style="`display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:${i.fw}`">{{ i.label }}</button>
          </div>
        </div>
        <div style="position:relative" @click.stop>
          <button class="h-bd" @click="toggleMenu('mSt')" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;cursor:pointer;white-space:nowrap"><span style="color:var(--faint)">Trạng thái:</span> {{ fStatusLabel }} <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
          <div v-if="state.menuOpen === 'mSt'" style="position:absolute;top:36px;left:0;width:190px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .13s ease">
            <button v-for="i in stOpts" :key="i.label" class="h-s2" @click="i.onClick" :style="`display:flex;align-items:center;gap:8px;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:${i.fw}`"><span :style="`width:7px;height:7px;border-radius:99px;background:${i.dot};flex:none`"></span>{{ i.label }}</button>
          </div>
        </div>
        <div class="f-prim" style="display:flex;align-items:center;gap:7px;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);width:250px">
          <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
          <input v-model="state.fQ" placeholder="Tìm số CT, đối tượng, diễn giải (F3)" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
        </div>
        <div style="flex:1"></div>
        <button class="h-bd2" @click="exportCsv" title="Xuất CSV (mở bằng Excel) từ dữ liệu đang tải" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:500;cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 12V3M6 8.5L10 12.5l4-4M4 16.5h12"></path></svg>Xuất Excel</button>
        <div style="position:relative" @click.stop>
          <button class="h-bd2" @click="toggleColsPanel" title="Ẩn/hiện cột" style="display:grid;place-items:center;width:32px;height:32px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M3.5 3.5h13v13h-13zM8 3.5v13M13 3.5v13"></path></svg></button>
          <div v-if="state.menuOpen === 'mCols'" style="position:absolute;top:36px;right:0;width:200px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:6px;z-index:80;animation:popIn .13s ease">
            <div style="font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;padding:4px 8px 6px">Cột hiển thị</div>
            <label v-for="c in COLS" :key="c.k" class="h-s2" style="display:flex;align-items:center;gap:9px;width:100%;padding:7px 8px;border-radius:6px;cursor:pointer;font-size:12.5px;color:var(--text)">
              <input type="checkbox" :checked="colsCfg[c.k]" @change="toggleCol(c.k)" style="accent-color:var(--primary);width:14px;height:14px;cursor:pointer">{{ c.label }}
            </label>
            <div style="border-top:1px solid var(--border);margin:4px 2px"></div>
            <button class="h-s2" @click="resetCols" style="display:block;width:100%;padding:7px 8px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12px;color:var(--primary);text-align:left;font-weight:500">Hiện tất cả</button>
          </div>
        </div>
      </div>

      <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <div style="overflow:auto;max-height:calc(100vh - 384px);min-height:300px">
          <table style="width:100%;min-width:1150px;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead>
              <tr>
                <th style="position:sticky;top:0;left:0;z-index:5;background:var(--surface2);width:38px;padding:7px 0 7px 12px;border-bottom:1px solid var(--border);text-align:left"><input type="checkbox" :checked="allSel" @change="toggleAll" style="accent-color:var(--primary);width:14px;height:14px;cursor:pointer"></th>
                <th style="position:sticky;top:0;left:38px;z-index:5;background:var(--surface2);min-width:112px;padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số chứng từ</th>
                <th v-if="colVisible('ngay')" style="position:sticky;top:0;left:150px;z-index:5;background:var(--surface2);min-width:92px;padding:7px 12px;border-bottom:1px solid var(--border);border-right:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày HT</th>
                <th v-if="colVisible('dt')" style="position:sticky;top:0;z-index:4;background:var(--surface2);min-width:200px;padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Đối tượng</th>
                <th v-if="colVisible('dg')" style="position:sticky;top:0;z-index:4;background:var(--surface2);min-width:240px;padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Diễn giải</th>
                <th v-if="colVisible('loai')" style="position:sticky;top:0;z-index:4;background:var(--surface2);min-width:180px;padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Loại lý do</th>
                <th v-if="colVisible('thu')" style="position:sticky;top:0;z-index:4;background:var(--surface2);min-width:118px;padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Thu</th>
                <th v-if="colVisible('chi')" style="position:sticky;top:0;z-index:4;background:var(--surface2);min-width:118px;padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Chi</th>
                <th style="position:sticky;top:0;right:112px;z-index:5;background:var(--surface2);min-width:128px;padding:7px 12px;border-bottom:1px solid var(--border);border-left:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
                <th style="position:sticky;top:0;right:0;z-index:5;background:var(--surface2);width:112px;padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)"></th>
              </tr>
            </thead>
            <!-- Loading: skeleton nhẹ -->
            <tbody v-if="showSkeleton">
              <tr v-for="i in 6" :key="'sk' + i">
                <td style="padding:0 0 0 12px;border-bottom:1px solid var(--border)"><div class="skel" style="width:14px;height:14px"></div></td>
                <td style="padding:11px 12px;border-bottom:1px solid var(--border)"><div class="skel" style="width:78px;height:11px"></div></td>
                <td v-if="colVisible('ngay')" style="padding:11px 12px;border-bottom:1px solid var(--border);border-right:1px solid var(--border)"><div class="skel" style="width:64px;height:11px"></div></td>
                <td v-if="colVisible('dt')" style="padding:11px 12px;border-bottom:1px solid var(--border)"><div class="skel" style="width:150px;height:11px"></div></td>
                <td v-if="colVisible('dg')" style="padding:11px 12px;border-bottom:1px solid var(--border)"><div class="skel" style="width:190px;height:11px"></div></td>
                <td v-if="colVisible('loai')" style="padding:11px 12px;border-bottom:1px solid var(--border)"><div class="skel" style="width:120px;height:11px"></div></td>
                <td v-if="colVisible('thu')" style="padding:11px 12px;border-bottom:1px solid var(--border)"><div class="skel" style="width:74px;height:11px;margin-left:auto"></div></td>
                <td v-if="colVisible('chi')" style="padding:11px 12px;border-bottom:1px solid var(--border)"><div class="skel" style="width:74px;height:11px;margin-left:auto"></div></td>
                <td style="padding:11px 12px;border-bottom:1px solid var(--border);border-left:1px solid var(--border)"><div class="skel" style="width:86px;height:16px;border-radius:99px"></div></td>
                <td style="padding:11px 12px;border-bottom:1px solid var(--border)"></td>
              </tr>
            </tbody>
            <!-- Error: thông báo + thử lại -->
            <tbody v-else-if="showError">
              <tr>
                <td :colspan="colCount" style="border-bottom:1px solid var(--border)">
                  <div style="padding:34px 16px;text-align:center">
                    <div style="width:44px;height:44px;border-radius:12px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg></div>
                    <div style="font-size:12.5px;font-weight:600">Không tải được danh sách chứng từ</div>
                    <div style="font-size:12px;color:var(--faint);margin-top:3px;max-width:420px;margin-left:auto;margin-right:auto;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ state.error }}</div>
                    <button class="h-prim" @click="loadDocs(true)" style="margin-top:12px;height:30px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
                  </div>
                </td>
              </tr>
            </tbody>
            <!-- Empty: theo tìm kiếm hoặc chưa có chứng từ -->
            <tbody v-else-if="showEmpty">
              <tr>
                <td :colspan="colCount" style="border-bottom:1px solid var(--border)">
                  <div v-if="emptyBySearch" style="padding:26px 16px;text-align:center;color:var(--faint);font-size:12.5px">Không tìm thấy kết quả cho "{{ state.fQ }}" trong dữ liệu đã tải.<br>Thử số chứng từ (PC00012), tên đối tượng hoặc diễn giải.</div>
                  <div v-else style="padding:34px 16px;text-align:center">
                    <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);color:var(--faint);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h10V17l-2.5-1.4L10 17l-2.5-1.4L5 17zM8 6.8h4.5M8 10h4.5"></path></svg></div>
                    <div style="font-size:12.5px;font-weight:600">Chưa có chứng từ thu chi nào{{ state.fStatus !== 'all' ? ' ở trạng thái ' + fStatusLabel : '' }} trong kỳ {{ state.ky }}</div>
                    <div style="font-size:12px;color:var(--faint);margin-top:3px">Lập phiếu thu 01-TT / phiếu chi 02-TT — chứng từ sẽ hiển thị tại đây</div>
                    <button class="h-prim" @click="goThuForm" style="margin-top:12px;height:30px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer">+ Thu tiền</button>
                  </div>
                </td>
              </tr>
            </tbody>
            <tbody v-else>
              <tr v-for="r in rows" :key="r.id" @click="openPanel(r.id)" @mouseenter="state.hover = r.id" @mouseleave="state.hover = null" style="cursor:pointer">
                <td :style="`position:sticky;left:0;z-index:2;background:${r.bg};padding:0 0 0 12px;border-bottom:1px solid var(--border)`"><input type="checkbox" :checked="r.sel" :disabled="r.ckDis" @click.stop @change="onCheck(r)" style="accent-color:var(--primary);width:14px;height:14px;cursor:pointer"></td>
                <td :style="`position:sticky;left:38px;z-index:2;background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border)`"><span style="display:flex;align-items:center;gap:5px"><svg v-if="r.locked" viewBox="0 0 20 20" width="12" height="12" style="flex:none;color:var(--locked)" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 017 0V9M5 9h10v7.5H5z"></path></svg><span style="font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;font-size:12.5px">{{ r.so }}</span></span></td>
                <td v-if="colVisible('ngay')" :style="`position:sticky;left:150px;z-index:2;background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border);border-right:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;font-size:12.5px`">{{ r.ngay }}</td>
                <td v-if="colVisible('dt')" :style="`background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border);max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500;color:${r.tcl};text-decoration:${r.deco}`">{{ r.dt }}</td>
                <td v-if="colVisible('dg')" :style="`background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border);max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted);text-decoration:${r.deco}`">{{ r.dg }}</td>
                <td v-if="colVisible('loai')" :style="`background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-size:12.5px;white-space:nowrap`">{{ r.loai }}</td>
                <td v-if="colVisible('thu')" :style="`background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500;color:var(--success)`">{{ r.thu }}</td>
                <td v-if="colVisible('chi')" :style="`background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500`">{{ r.chi }}</td>
                <td :style="`position:sticky;right:112px;z-index:2;background:${r.bg};padding:8px 12px;border-bottom:1px solid var(--border);border-left:1px solid var(--border)`"><span :style="`display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:${r.stBg};color:${r.stCl};font-size:11.5px;font-weight:600;white-space:nowrap`"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}</span></td>
                <td :style="`position:sticky;right:0;z-index:2;background:${r.bg};padding:4px 10px;border-bottom:1px solid var(--border)`"><span :style="`display:flex;justify-content:flex-end;gap:1px;opacity:${r.actOp};transition:opacity .12s`"><button class="h-grayt" @click.stop="aView(r)" title="Xem nhanh" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 10S5.5 4.8 10 4.8 17.5 10 17.5 10 14.5 15.2 10 15.2 2.5 10 2.5 10zM10 12.2a2.2 2.2 0 100-4.4 2.2 2.2 0 000 4.4z"></path></svg></button><button class="h-gray" @click.stop="aEdit(r)" :title="r.editTitle" :style="`display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:${r.aCl};cursor:${r.aCur}`"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12.8 3.7l3.5 3.5L7 16.5l-4.3.8.8-4.3zM11.3 5.2l3.5 3.5"></path></svg></button><button class="h-gray" @click.stop="aGhi(r)" :title="r.ghiTitle" :style="`display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:${r.aCl};cursor:${r.aCur}`"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></button><button class="h-grayt" @click.stop="aPrint(r)" title="In (01-TT / 02-TT)" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7V3h8v4M6 14H3.5V7h13V14H14M6 11.5h8V17H6z"></path></svg></button></span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12.5px">
          <span style="display:flex;align-items:center;gap:10px;color:var(--muted)">
            <span>{{ filtered.length }} chứng từ · kỳ {{ state.ky }}</span>
            <button v-if="hasMore" class="h-bd" @click="loadMore" :disabled="state.loadingMore" style="height:24px;padding:0 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:11.5px;font-weight:500;cursor:pointer">{{ state.loadingMore ? 'Đang tải…' : 'Tải thêm (' + (state.total - state.docs.length) + ' còn lại)' }}</button>
          </span>
          <span style="display:flex;gap:18px;font-variant-numeric:tabular-nums"><span style="color:var(--muted)">Tổng thu: <b style="font-weight:600;color:var(--success)">{{ fmt(totThu) }}</b></span><span style="color:var(--muted)">Tổng chi: <b style="font-weight:600;color:var(--text)">{{ fmt(totChi) }}</b></span><span style="color:var(--muted)">Chênh lệch: <b style="font-weight:600;color:var(--primary)">{{ delta }}</b></span></span>
        </div>
      </div>
    </div>
    <PayByInvoiceModal @saved="refreshAll" />
    <AdvanceSettleModal @saved="refreshAll" />
  </div>
</template>

<style scoped>
/* port từ style-hover / style-focus của design (dùng !important vì style gốc là inline) */
.h-prim:hover{background:var(--primary-h)!important}
.h-ring:hover{background:var(--primary-ring)!important}
.h-s2:hover{background:var(--surface2)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-bd2:hover{color:var(--text)!important;border-color:var(--border2)!important}
.h-gray:hover{background:var(--gray-soft)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.f-prim:focus-within{border-color:var(--primary)!important}
/* skeleton loading nhẹ */
.skel{background:var(--surface2);border-radius:4px;animation:skelPulse 1.1s ease-in-out infinite}
@keyframes skelPulse{0%,100%{opacity:.55}50%{opacity:1}}
</style>
