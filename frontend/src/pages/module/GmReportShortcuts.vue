<script setup>
// GmReportShortcuts — panel tab "Báo cáo" của workspace phân hệ (Kho / CCDC / TSCĐ /
// Tiền lương / Giá thành). CHỈ hiện báo cáo THẬT đã wire trong reportCatalog.js
// (item có `report`) — click → /bao-cao?bcSel=<code> (ReportCenterPage chọn sẵn).
// Báo cáo MISA có nhưng app chưa dựng → ghi chú `note` trung thực, KHÔNG bịa nút chết.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { findReport } from '../reports/reportCatalog.js'

const props = defineProps({
  codes: { type: Array, default: () => [] }, // mã báo cáo trong reportCatalog.js
  note: { type: String, default: '' } // ghi chú báo cáo MISA chưa có trong app
})
const router = useRouter()

// Đối chiếu code với catalog — chỉ giữ báo cáo có Report thật (wire runReport)
const items = computed(() =>
  props.codes.map((c) => findReport(c)).filter((r) => r && r.report)
)

function open(code) {
  router.push({ path: '/bao-cao', query: { bcSel: code } })
}
function openAll() {
  router.push('/bao-cao')
}
</script>

<template>
  <div style="padding:22px 24px 60px;max-width:980px;margin:0 auto">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px">
      <div>
        <div style="font-size:15px;font-weight:600">Báo cáo hay dùng</div>
        <div style="font-size:12px;color:var(--muted);margin-top:3px">Chọn báo cáo — mở Trung tâm báo cáo với báo cáo được chọn sẵn</div>
      </div>
      <button class="grs-all" @click="openAll">Tất cả báo cáo →</button>
    </div>

    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px">
      <button v-for="it in items" :key="it.code" class="grs-card" @click="open(it.code)">
        <span style="flex:none;font-size:10.5px;font-weight:700;color:var(--primary);background:var(--primary-soft);border-radius:6px;padding:3px 8px;letter-spacing:.02em;white-space:nowrap">{{ it.code }}</span>
        <span style="font-size:13px;font-weight:500;color:var(--text);text-align:left;line-height:1.45">{{ it.name }}</span>
        <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;margin-left:auto;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7.5 4.5L13 10l-5.5 5.5"></path></svg>
      </button>
    </div>

    <div v-if="!items.length" style="margin-top:4px;font-size:12.5px;color:var(--muted);background:var(--surface);border:1px dashed var(--border2);border-radius:10px;padding:22px 18px;text-align:center">
      Chưa có báo cáo nào của phân hệ này được wire trong Trung tâm báo cáo.
    </div>

    <div v-if="note" style="margin-top:14px;font-size:12px;color:var(--muted);background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:10px 12px;line-height:1.65">{{ note }}</div>
  </div>
</template>

<style scoped>
.grs-card{display:flex;align-items:center;gap:10px;padding:13px 14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);cursor:pointer;font-family:inherit}
.grs-card:hover{border-color:var(--primary);background:var(--primary-soft)}
.grs-all{height:32px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--primary);font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap;font-family:inherit}
.grs-all:hover{border-color:var(--primary)}
</style>
