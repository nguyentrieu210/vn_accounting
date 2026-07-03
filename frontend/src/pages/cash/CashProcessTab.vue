<script setup>
// 02a Quy trình Tiền mặt — port pixel-faithful từ design "Toka Kế Toán.dc.html" (dòng 337-399)
// Dữ liệu 100% server: tồn quỹ = số dư TK 111 (api/utils.get_account_balance), số chứng từ
// chờ ghi sổ = frappe.client.get_count (docstatus 0). Không còn số mẫu/hardcode.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { state, fmt, reloadCards, openCashCount } from './cashStore'

const router = useRouter()

// Node sống: click Thu/Chi → chuyển sang tab Danh sách (như design cashNodeThu/cashNodeChi)
function nodeThu() {
  state.tab = 'thuchi'
  state.fStatus = 'all'
}
function nodeChi() {
  state.tab = 'thuchi'
  state.fStatus = 'all'
}
function nodeSQ() {
  router.push('/bao-cao')
}

// Phụ đề node Thu/Chi — số chứng từ Nháp chờ ghi sổ (thật, đã tải qua loadStats)
const choThuSub = computed(() => {
  if (state.pendThu == null) return state.statsLoading ? 'đang tải…' : 'lỗi tải — bấm ↻'
  return state.pendThu + ' chứng từ chờ ghi sổ'
})
const choChiSub = computed(() => {
  if (state.pendChi == null) return state.statsLoading ? 'đang tải…' : 'lỗi tải — bấm ↻'
  return state.pendChi + ' chứng từ chờ ghi sổ'
})
// Tồn quỹ hiển thị trong node trung tâm — số dư TK 111 thật (as-of hôm nay)
const tonQuyText = computed(() => {
  if (state.balLoading) return '…'
  return state.balance == null ? '—' : fmt(state.balance)
})
const tonQuySub = computed(() => {
  if (state.balLoading) return 'đang tải số dư TK 111'
  if (state.balance == null) return state.balError || 'lỗi tải — bấm ↻'
  return 'Tồn quỹ đến ' + state.asOf + ' ↻'
})

const cats = ['Khách hàng', 'Nhà cung cấp', 'Nhân viên', 'Khoản mục chi phí']
const reps = [
  { code: 'S03a1-DN', name: 'Sổ nhật ký thu tiền' },
  { code: 'S03a2-DN', name: 'Sổ nhật ký chi tiền' },
  { code: 'S07-DN', name: 'Sổ quỹ tiền mặt' }
]
</script>

<template>
  <div style="flex:1;overflow:auto">
    <div style="display:flex;gap:18px;padding:22px 24px 30px;max-width:1440px;margin:0 auto;align-items:stretch">
      <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:12px">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:36px 26px 30px;box-shadow:var(--shadow)">
          <div style="display:flex;align-items:center;justify-content:center;gap:14px;flex-wrap:wrap">
            <button class="h-node" @click="nodeThu" style="display:flex;align-items:center;gap:11px;padding:13px 16px;border:1px solid var(--border);border-radius:12px;background:var(--surface);cursor:pointer;text-align:left;box-shadow:var(--shadow)">
              <div style="width:34px;height:34px;border-radius:9px;background:var(--success-soft);color:var(--success);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3v10M5.5 8.5L10 13l4.5-4.5M4 17h12"></path></svg></div>
              <div><div style="font-size:13.5px;font-weight:600">Thu tiền</div><div style="font-size:11.5px;margin-top:2px;color:var(--warning);font-weight:500">{{ choThuSub }}</div></div>
            </button>
            <svg width="44" height="12" viewBox="0 0 44 12" style="flex:none"><path d="M1 6h37M34 2l5 4-5 4" stroke="var(--border2)" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"></path></svg>
            <div style="padding:16px 26px;border:1.5px solid var(--primary);border-radius:14px;background:var(--primary-soft);text-align:center;box-shadow:var(--shadow)">
              <div style="font-size:11.5px;font-weight:600;color:var(--primary);text-transform:uppercase;letter-spacing:.05em">Quỹ tiền mặt</div>
              <div style="font-size:22px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.01em;margin-top:4px">{{ tonQuyText }}</div>
              <div @click="reloadCards" title="Tải lại" style="font-size:11px;color:var(--muted);margin-top:2px;cursor:pointer">{{ tonQuySub }}</div>
            </div>
            <svg width="44" height="12" viewBox="0 0 44 12" style="flex:none;transform:rotate(180deg)"><path d="M1 6h37M34 2l5 4-5 4" stroke="var(--border2)" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"></path></svg>
            <button class="h-node" @click="nodeChi" style="display:flex;align-items:center;gap:11px;padding:13px 16px;border:1px solid var(--border);border-radius:12px;background:var(--surface);cursor:pointer;text-align:left;box-shadow:var(--shadow)">
              <div style="width:34px;height:34px;border-radius:9px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13V3M5.5 7.5L10 3l4.5 4.5M4 17h12"></path></svg></div>
              <div><div style="font-size:13.5px;font-weight:600">Chi tiền</div><div style="font-size:11.5px;margin-top:2px;color:var(--warning);font-weight:500">{{ choChiSub }}</div></div>
            </button>
          </div>
          <div style="display:flex;justify-content:center;margin:6px 0"><svg width="12" height="30" viewBox="0 0 12 30"><path d="M6 0v24M2 21l4 5 4-5" stroke="var(--border2)" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"></path></svg></div>
          <div style="display:flex;justify-content:center;gap:14px;flex-wrap:wrap">
            <!-- Kiểm kê quỹ: WIRE THẬT → mở modal Vietnam Cash Count (list + tạo mới + in biên bản) -->
            <button class="h-node" @click="openCashCount" style="display:flex;align-items:center;gap:11px;padding:12px 15px;border:1px solid var(--border);border-radius:12px;background:var(--surface);cursor:pointer;text-align:left;box-shadow:var(--shadow)" title="Mở kiểm kê quỹ tiền mặt (biên bản kiểm kê TK 111)">
              <div style="width:32px;height:32px;border-radius:9px;background:var(--warning-soft);color:var(--warning);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h12v13H4zM7 8h6M7 11.5h6M7 15h3.5"></path></svg></div>
              <div><div style="font-size:13px;font-weight:600">Kiểm kê quỹ</div><div style="font-size:11.5px;color:var(--muted);margin-top:2px">Biên bản kiểm kê TK 111</div></div>
            </button>
            <button class="h-node" @click="nodeSQ" style="display:flex;align-items:center;gap:11px;padding:12px 15px;border:1px solid var(--border);border-radius:12px;background:var(--surface);cursor:pointer;text-align:left;box-shadow:var(--shadow)">
              <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft);color:var(--primary);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 16.5v-6M9.5 16.5v-12M14.5 16.5v-8.5M2.5 18.2h15"></path></svg></div>
              <div><div style="font-size:13px;font-weight:600">Sổ quỹ tiền mặt</div><div style="font-size:11.5px;color:var(--muted);margin-top:2px">S07-DN · xem báo cáo</div></div>
            </button>
          </div>
        </div>
        <div style="text-align:center;font-size:11.5px;color:var(--faint)">Căn cứ pháp lý: Thông tư 200/2014/TT-BTC · Mẫu phiếu thu 01-TT, phiếu chi 02-TT · Sổ quỹ S07-DN</div>
      </div>
      <div style="width:288px;flex:none;display:flex;flex-direction:column;gap:12px">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 15px;box-shadow:var(--shadow)">
          <div style="font-size:12px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;font-size:11px">Danh mục liên quan</div>
          <div style="display:flex;flex-direction:column;gap:2px;margin-top:8px">
            <button v-for="c in cats" :key="c" class="h-s2" @click="router.push('/danh-muc')" style="display:flex;align-items:center;gap:9px;width:100%;padding:7px 8px;border:none;border-radius:7px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left">
              <svg viewBox="0 0 20 20" width="14" height="14" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 5.2a1.5 1.5 0 011.5-1.5h4L10 6h6a1.5 1.5 0 011.5 1.5v7.3a1.5 1.5 0 01-1.5 1.5H4a1.5 1.5 0 01-1.5-1.5z"></path></svg>
              <span style="flex:1">{{ c }}</span>
              <svg viewBox="0 0 20 20" width="13" height="13" style="color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 6l4 4-4 4"></path></svg>
            </button>
          </div>
        </div>
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 15px;box-shadow:var(--shadow)">
          <div style="font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;font-size:11px">Báo cáo hay dùng</div>
          <div style="display:flex;flex-direction:column;gap:2px;margin-top:8px">
            <button v-for="r in reps" :key="r.code" class="h-s2" @click="router.push('/bao-cao')" style="display:flex;align-items:center;gap:9px;width:100%;padding:7px 8px;border:none;border-radius:7px;background:transparent;cursor:pointer;text-align:left">
              <span style="font-size:10.5px;font-weight:600;color:var(--muted);background:var(--surface2);border:1px solid var(--border);border-radius:5px;padding:2px 6px;flex:none;font-variant-numeric:tabular-nums">{{ r.code }}</span>
              <span style="flex:1;font-size:12.5px;color:var(--text)">{{ r.name }}</span>
            </button>
          </div>
          <button class="h-underline" @click="router.push('/bao-cao')" style="margin-top:8px;border:none;background:transparent;color:var(--primary);font-size:12px;font-weight:600;cursor:pointer;padding:2px 8px">Tất cả báo cáo →</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* port từ style-hover của design */
.h-node:hover{border-color:var(--primary)!important;box-shadow:0 0 0 3px var(--primary-ring)!important}
.h-s2:hover{background:var(--surface2)!important}
.h-underline:hover{text-decoration:underline}
</style>
