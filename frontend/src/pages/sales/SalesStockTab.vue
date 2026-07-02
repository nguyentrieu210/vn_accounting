<script setup>
// Tab "Phiếu xuất" — port pixel-faithful từ design dòng 953-987
// Hàng đồng bộ tự động từ tab Chứng từ ghi nợ (form.rows)
// WIRE THẬT: đơn giá vốn = api/utils.get_valuation_rate (Bin -> fallback Item),
// nạp theo mã hàng + kho hiện tại; state loading/empty/error thật (số liệu 100% từ server).
import { reactive, ref, watch } from 'vue'
import { fmt, getValuationRate } from './salesUtils.js'

const props = defineProps({ form: { type: Object, required: true } })

// cache đơn giá vốn theo khóa "ma@kho" để tránh gọi lại; giá trị:
// { state: 'loading'|'ready'|'error', rate: number, error: string }
const cache = reactive({})
const rowsView = ref([])

function keyOf(r) {
  return (r.ma || '').trim() + '@' + (r.kho || '')
}

async function ensureRate(ma, kho) {
  const k = ma + '@' + kho
  if (cache[k] && cache[k].state !== 'error') return
  cache[k] = { state: 'loading', rate: 0, error: '' }
  try {
    const rate = await getValuationRate(ma, kho || undefined)
    cache[k] = { state: 'ready', rate: Number(rate) || 0, error: '' }
  } catch (e) {
    cache[k] = { state: 'error', rate: 0, error: e && e.message ? e.message : 'lỗi tra giá vốn' }
  }
}

function rebuild() {
  const list = props.form.rows
    .filter((r) => r.ma && r.ma.trim())
    .map((r) => {
      const ma = r.ma.trim()
      const kho = r.kho || ''
      const k = ma + '@' + kho
      ensureRate(ma, kho)
      return { ma, ten: r.ten, kho, sl: r.sl, key: k }
    })
  rowsView.value = list
}

watch(
  () => props.form.rows.map((r) => keyOf(r) + ':' + r.sl).join('|'),
  rebuild,
  { immediate: true }
)

function cellState(k) {
  return cache[k] || { state: 'loading', rate: 0, error: '' }
}
function retry(k) {
  const [ma, kho] = k.split('@')
  delete cache[k]
  ensureRate(ma, kho)
}
</script>

<template>
  <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
    <div style="display:grid;grid-template-columns:170px 1fr 190px;gap:12px">
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Số phiếu xuất</label><input v-model="form.soPhieuXuat" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Kho xuất mặc định</label><input :value="form.khoXuat" readonly style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface2);color:var(--text);outline:none"></div>
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày xuất kho</label><input v-model="form.ngayXuat" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
    </div>
    <div style="display:flex;align-items:center;gap:7px;margin-top:12px;padding:8px 11px;background:var(--primary-soft);border-radius:8px;font-size:12px;color:var(--primary)">
      <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 9v5M10 6.2v.1M10 17.5a7.5 7.5 0 110-15 7.5 7.5 0 010 15"></path></svg>
      Danh sách hàng đồng bộ tự động từ tab Chứng từ ghi nợ — đơn giá vốn bình quân tức thời từ sổ kho — mẫu in 01-VT
    </div>
    <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px;margin-top:12px">
      <thead><tr>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Mã hàng</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Tên hàng</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Kho</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">SL xuất</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Đơn giá vốn</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Giá trị vốn (TK 632)</th>
      </tr></thead>
      <tbody>
        <!-- empty: chưa có dòng hàng -->
        <tr v-if="!rowsView.length">
          <td colspan="6" style="padding:28px 10px;text-align:center;color:var(--muted);font-size:12.5px">Chưa có dòng hàng nào — nhập mã hàng ở tab Chứng từ ghi nợ để xem giá trị vốn xuất kho</td>
        </tr>
        <tr v-for="r in rowsView" :key="r.key">
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums">{{ r.ma }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border)">{{ r.ten }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);color:var(--muted);font-size:12.5px">{{ r.kho }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(r.sl) }}</td>
          <!-- đơn giá vốn: loading / error / ready thật -->
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">
            <span v-if="cellState(r.key).state === 'loading'" class="bh-skc" style="display:inline-block;width:56px;height:11px;border-radius:6px;background:var(--surface2)"></span>
            <button v-else-if="cellState(r.key).state === 'error'" @click="retry(r.key)" :title="cellState(r.key).error" style="border:none;background:transparent;color:var(--danger);font-size:11.5px;font-weight:600;cursor:pointer;padding:0">Lỗi · thử lại</button>
            <span v-else>{{ fmt(cellState(r.key).rate) }}</span>
          </td>
          <!-- giá trị vốn = đơn giá vốn * SL -->
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">
            <span v-if="cellState(r.key).state === 'ready'">{{ fmt(Math.round(cellState(r.key).rate * r.sl)) }}</span>
            <span v-else style="color:var(--faint)">—</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.bh-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
.bh-skc { animation: bhPulse 1.2s ease-in-out infinite; }
@keyframes bhPulse {
  0%, 100% { opacity: 0.55; }
  50% { opacity: 1; }
}
</style>
