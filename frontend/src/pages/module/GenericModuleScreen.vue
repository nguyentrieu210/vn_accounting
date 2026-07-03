<script setup>
// GenericModuleScreen — màn "19 Module nghiệp vụ" (data-driven), port pixel-faithful
// từ design (dòng 2531-2589). SỐ LIỆU (metrics + rows) lấy THẬT qua GM_LOADERS
// (gmLoaders.js → doctype thật: Bin/Item, Vietnam Tool and Supplies, Asset, Budget).
// 4 state: loading (skeleton) / empty (empty-state + CTA) / error (thử lại) /
// inactive (phân hệ chưa kích hoạt — TK chưa có doctype: tien-luong, gia-thanh).
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from '../../api.js'
import { norm, fmt, fmtDate } from '../../lib/format.js'
import { NAV } from '../../nav'
import { GM_CONFIG } from './gmData.js'
import { GM_LOADERS } from './gmLoaders.js'
import StockEntryModal from './StockEntryModal.vue'
import { st as stockState, openStock, loadEntries, printEntry, modeOfEntry } from './stockStore.js'

const props = defineProps({ modKey: { type: String, required: true } })
const router = useRouter()

function nowHHMM() {
  const d = new Date()
  return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0')
}
const asOf = ref(nowHHMM())

const q = ref('')
const cfg = computed(() => GM_CONFIG[props.modKey] || {})
const modName = computed(() => (NAV.find((n) => n.key === props.modKey) || {}).label || '')

// ---------------- State dữ liệu THẬT: loading / error / metrics / rows ----------------
const s = reactive({ loading: true, error: false, metrics: [], rows: [] })

// ---------------- Kho: tab con "Nhập / Xuất kho" (danh sách Stock Entry) ----------------
const isKho = computed(() => props.modKey === 'inventory')
// 'stock' = tồn kho hiện thời (mặc định), 'entries' = danh sách phiếu nhập/xuất/chuyển
const khoTab = ref('stock')

const STOCK_STATUS = {
  0: ['gray', 'Nháp'],
  1: ['success', 'Đã ghi sổ'],
  2: ['danger', 'Đã hủy']
}
function stTypeLabel(row) {
  return row.vn_stock_voucher_type || row.stock_entry_type || '—'
}
const stockRows = computed(() =>
  (stockState.entries || []).map((r) => {
    const badge = STOCK_STATUS[r.docstatus] || ['gray', '—']
    return {
      name: r.name,
      ngay: fmtDate(r.posting_date),
      loai: stTypeLabel(r),
      amount: fmt(Number(r.total_amount) || 0),
      st: badge[1],
      stKind: badge[0],
      mode: modeOfEntry(r)
    }
  })
)

function openStockEntry(mode) {
  openStock(mode)
}
function onPrintEntry(row) {
  printEntry(row.name, row.mode)
}

async function load() {
  // Phân hệ chưa có hạ tầng thật (tien-luong, gia-thanh) → không gọi API
  if (cfg.value.inactive) {
    s.loading = false
    s.error = false
    s.metrics = []
    s.rows = []
    return
  }
  const loader = GM_LOADERS[props.modKey]
  if (!loader) {
    s.loading = false
    s.error = true
    return
  }
  s.loading = true
  s.error = false
  try {
    const data = await loader()
    s.metrics = data.metrics || []
    s.rows = data.rows || []
    asOf.value = nowHHMM()
  } catch (e) {
    s.error = true
    s.metrics = []
    s.rows = []
  }
  s.loading = false
}

onMounted(load)
// Đổi module (cùng component, khác modKey) → tải lại; reset ô tìm kiếm
watch(
  () => props.modKey,
  () => {
    q.value = ''
    khoTab.value = 'stock'
    entriesLoaded = false
    load()
  }
)

// Lọc theo từ khóa không dấu — copy logic design (dòng 4332-4333)
const rows = computed(() => {
  const nq = norm(q.value.trim())
  return s.rows.filter((r) => !nq || norm(r.map((c) => c.t).join(' ')).indexOf(nq) >= 0)
})

const tabs = computed(() => {
  if (isKho.value) {
    return [
      {
        label: 'Quy trình',
        active: false,
        onClick: () => toast('Quy trình ' + modName.value + ' — sơ đồ node sống cùng pattern Tiền mặt / Mua / Bán', 'info')
      },
      { label: cfg.value.tab, active: khoTab.value === 'stock', onClick: () => { khoTab.value = 'stock' } },
      { label: 'Nhập / Xuất kho', active: khoTab.value === 'entries', onClick: goEntriesTab },
      { label: 'Báo cáo', active: false, onClick: () => router.push('/bao-cao') }
    ]
  }
  return [
    {
      label: 'Quy trình',
      active: false,
      onClick: () => toast('Quy trình ' + modName.value + ' — sơ đồ node sống cùng pattern Tiền mặt / Mua / Bán', 'info')
    },
    { label: cfg.value.tab, active: true, onClick: () => {} },
    { label: 'Báo cáo', active: false, onClick: () => router.push('/bao-cao') }
  ]
})

// Lần đầu vào tab "Nhập / Xuất kho" mới tải danh sách phiếu (list_stock_entries)
let entriesLoaded = false
function goEntriesTab() {
  khoTab.value = 'entries'
  if (!entriesLoaded) {
    entriesLoaded = true
    loadEntries()
  }
}

function onCta() {
  // Kho: CTA "Nhập / Xuất kho" mở modal tạo phiếu (mặc định Nhập kho) thay vì toast
  if (isKho.value) {
    openStock('receipt')
    return
  }
  toast(cfg.value.ctaMsg, 'info')
}
function onImport() {
  router.push('/nhap-excel')
}
function onExport() {
  if (!rows.value.length) {
    toast('Chưa có dòng nào để xuất', 'warning')
    return
  }
  toast('Đang xuất ' + rows.value.length + ' dòng ra Excel…', 'success')
}
function onRow() {
  toast('Chi tiết mở trang riêng / side-panel — cùng pattern toàn hệ thống', 'info')
}
</script>

<template>
  <!-- Phân hệ chưa kích hoạt (chưa có doctype thật) — empty-state đúng idiom design placeholder -->
  <div v-if="cfg.inactive" style="display:grid;place-items:center;height:100%">
    <div style="text-align:center;max-width:420px;padding:40px 20px">
      <div style="width:52px;height:52px;border-radius:14px;background:var(--surface);border:1px solid var(--border);display:grid;place-items:center;margin:0 auto 16px;color:var(--faint)">
        <svg viewBox="0 0 20 20" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 117 0V9M4.5 9h11v7.5h-11z"></path></svg>
      </div>
      <div style="font-size:15px;font-weight:600">Phân hệ {{ modName }} chưa kích hoạt</div>
      <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:6px">{{ cfg.inactiveText }}</div>
      <div style="display:flex;gap:8px;justify-content:center;margin-top:16px">
        <button class="btn-primary" @click="router.push('/tien-mat')">Xem module Tiền mặt</button>
        <button class="btn-ghost" @click="router.push('/')">Về Tổng quan</button>
      </div>
    </div>
  </div>

  <div v-else style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button
        v-for="t in tabs"
        :key="t.label"
        class="gm-tab"
        :class="{ on: t.active }"
        @click="t.onClick"
      >{{ t.label }}</button>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">{{ cfg.note }}</span>
    </div>
    <div style="flex:1;overflow:auto">
      <!-- Kho · tab "Nhập / Xuất kho": danh sách Stock Entry + 3 nút tạo phiếu -->
      <div v-if="isKho && khoTab === 'entries'" style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:14px;flex-wrap:wrap">
          <button class="gm-cta" @click="openStockEntry('receipt')">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Nhập kho
          </button>
          <button class="gm-cta" @click="openStockEntry('issue')" style="background:var(--warning)">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4.5 10h11"></path></svg>Xuất kho
          </button>
          <button class="gm-cta" @click="openStockEntry('transfer')" style="background:var(--muted)">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9l-3-3M16 13H7l3 3"></path></svg>Chuyển kho
          </button>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadEntries" :disabled="stockState.listLoading">{{ stockState.listLoading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 300px);min-height:260px">
            <table style="width:100%;min-width:760px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số phiếu</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Loại phiếu</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Giá trị</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right"></th>
                </tr>
              </thead>
              <tbody>
                <template v-if="stockState.listLoading">
                  <tr v-for="i in 6" :key="'se-skel-' + i">
                    <td v-for="c in 6" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="stockState.listError">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được danh sách phiếu kho</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ stockState.listError }}</div>
                      <button class="gm-retry" @click="loadEntries">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!stockRows.length">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                      <div style="text-align:center;max-width:360px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">Chưa có phiếu nhập / xuất kho</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Bấm Nhập kho / Xuất kho / Chuyển kho ở trên để tạo phiếu đầu tiên.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openStockEntry('receipt')">Nhập kho</button>
                          <button class="gm-ghost" @click="openStockEntry('issue')">Xuất kho</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in stockRows" v-else :key="r.name" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:280px">{{ r.loai }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.amount }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + r.stKind + '-soft)', color: r.stKind === 'gray' ? 'var(--muted)' : 'var(--' + r.stKind + ')' }">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}
                    </span>
                  </td>
                  <td style="padding:6px 12px;border-bottom:1px solid var(--border);text-align:right">
                    <button class="gm-ghost" @click="onPrintEntry(r)" title="In phiếu (mẫu 01-VT / 02-VT)" style="height:28px;padding:0 10px">In</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>Phiếu nhập / xuất / chuyển kho — Stock Entry của công ty hiện hành</span>
            <span style="font-variant-numeric:tabular-nums">{{ stockRows.length }} phiếu</span>
          </div>
        </div>
      </div>

      <div v-else style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <!-- Lỗi tải: chặn cả màn, có nút thử lại -->
        <div v-if="s.error" class="gm-block-err">
          <div style="font-size:14px;font-weight:600">Không tải được số liệu {{ modName.toLowerCase() }}</div>
          <div style="font-size:12.5px;color:var(--muted);margin-top:6px">Kiểm tra kết nối / quyền truy cập rồi thử lại.</div>
          <button class="gm-retry" @click="load">Thử lại</button>
        </div>

        <template v-else>
          <!-- Metrics: skeleton khi loading -->
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
            <template v-if="s.loading">
              <div v-for="i in 3" :key="'m-skel-' + i" class="gm-skel" style="height:70px;border-radius:10px"></div>
            </template>
            <div v-for="m in s.metrics" v-else :key="m.label" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:13px 16px;box-shadow:var(--shadow)">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                <span style="font-size:12.5px;font-weight:500;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{{ m.label }}</span>
                <span style="font-size:11px;color:var(--faint);white-space:nowrap">{{ asOf }} ↻</span>
              </div>
              <div style="display:flex;align-items:baseline;gap:8px;margin-top:6px">
                <span style="font-size:21px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.01em;white-space:nowrap" :style="{ color: m.cl }">{{ m.value }}</span>
                <span style="font-size:11.5px;color:var(--faint);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{{ m.sub }}</span>
              </div>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-top:14px;flex-wrap:wrap">
            <button class="gm-cta" @click="onCta">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ cfg.cta }}
            </button>
            <button class="gm-ghost" @click="onImport">Nhập từ Excel</button>
            <div style="display:flex;align-items:center;gap:7px;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);width:250px">
              <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
              <input v-model="q" placeholder="Tìm kiếm trong danh sách… (F3)" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
            </div>
            <div style="flex:1"></div>
            <button class="gm-export" @click="onExport">
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 12V3M6 8.5L10 12.5l4-4M4 16.5h12"></path></svg>Xuất Excel
            </button>
          </div>
          <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
            <div style="overflow:auto;max-height:calc(100vh - 396px);min-height:260px">
              <table style="width:100%;min-width:1050px;border-collapse:separate;border-spacing:0;font-size:13px">
                <thead>
                  <tr>
                    <th
                      v-for="col in cfg.cols"
                      :key="col.label"
                      style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap"
                      :style="{ textAlign: col.al, minWidth: col.w + 'px' }"
                    >{{ col.label }}</th>
                  </tr>
                </thead>
                <tbody>
                  <!-- Loading: hàng skeleton -->
                  <template v-if="s.loading">
                    <tr v-for="i in 6" :key="'r-skel-' + i">
                      <td v-for="col in cfg.cols" :key="col.label" style="padding:8px 12px;border-bottom:1px solid var(--border)">
                        <div class="gm-skel" style="height:13px;border-radius:4px"></div>
                      </td>
                    </tr>
                  </template>
                  <!-- Empty-state THẬT: có cột nhưng không có bản ghi -->
                  <tr v-else-if="!rows.length">
                    <td :colspan="cfg.cols.length" style="padding:0;border-bottom:none">
                      <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                        <div style="text-align:center;max-width:360px">
                          <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                            <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7"></path></svg>
                          </div>
                          <div style="font-size:13.5px;font-weight:600">{{ q.trim() ? 'Không tìm thấy kết quả' : cfg.emptyTitle }}</div>
                          <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">{{ q.trim() ? 'Thử từ khóa khác hoặc xóa bộ lọc.' : cfg.emptyText }}</div>
                          <div v-if="!q.trim()" style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                            <button class="gm-cta" @click="onCta">{{ cfg.cta }}</button>
                            <button class="gm-ghost" @click="onImport">Nhập từ Excel</button>
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                  <template v-else>
                  <tr v-for="(row, ri) in rows" :key="ri" class="gm-row" style="cursor:pointer" @click="onRow">
                    <td
                      v-for="(c, ci) in row"
                      :key="ci"
                      style="padding:8px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"
                      :style="{ textAlign: c.al, color: c.cl, fontWeight: c.fw, maxWidth: c.mw + 'px' }"
                    >
                      <template v-if="c.isText">{{ c.t }}</template>
                      <span v-else-if="c.isBadge" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: c.bg, color: c.bcl }">
                        <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ c.t }}
                      </span>
                      <span v-else-if="c.isBar" style="display:inline-flex;align-items:center;gap:8px">
                        <span style="width:86px;height:6px;border-radius:99px;background:var(--surface2);overflow:hidden;display:inline-block">
                          <span style="display:block;height:100%;border-radius:99px" :style="{ width: c.pct + '%', background: c.barCl }"></span>
                        </span>
                        <span style="font-size:12px;font-weight:600" :style="{ color: c.barCl }">{{ c.t }}</span>
                      </span>
                    </td>
                  </tr>
                  </template>
                </tbody>
              </table>
            </div>
            <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
              <span>{{ cfg.foot }}</span>
              <span style="font-variant-numeric:tabular-nums">{{ rows.length }} dòng · click dòng để xem chi tiết</span>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- Modal tạo phiếu Nhập / Xuất / Chuyển kho (chỉ dùng cho module Kho) -->
    <StockEntryModal v-if="isKho" />
  </div>
</template>

<style scoped>
.gm-tab{height:42px;padding:0 13px;border:none;background:transparent;border-bottom:2px solid transparent;color:var(--muted);font-size:13px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-tab:hover{color:var(--text)}
.gm-tab.on{border-bottom-color:var(--primary);color:var(--primary);font-weight:600}
.gm-tab.on:hover{color:var(--primary)}
.gm-cta{display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-cta:hover{background:var(--primary-h)}
.gm-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-ghost:hover{border-color:var(--border2)}
.gm-export{display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-export:hover{color:var(--text);border-color:var(--border2)}
.gm-row:hover{background:var(--surface2)}
.gm-skel{background:var(--surface2);position:relative;overflow:hidden}
.gm-skel::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,var(--surface),transparent);animation:gmShimmer 1.2s infinite}
@keyframes gmShimmer{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
.gm-block-err{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;background:var(--surface);border:1px dashed var(--border2);border-radius:10px;padding:40px 20px;text-align:center}
.gm-retry{margin-top:12px;height:28px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit}
.gm-retry:hover{border-color:var(--border2)}
.btn-primary{height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.btn-primary:hover{background:var(--primary-h)}
.btn-ghost{height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.btn-ghost:hover{border-color:var(--border2)}
</style>
