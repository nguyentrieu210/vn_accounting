<script setup>
// StockCountModal — Kiểm kê kho (Stock Reconciliation). Chọn kho → tự điền tồn THEO SỔ →
// nhập số THEO KIỂM KÊ → tính chênh lệch → ghi sổ (bút toán điều chỉnh tự sinh).
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { kk, loadStock, onWarehouseChange, closeStockCount, saveStockCount, diffRows } from './stockCountStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !kk.saving && !kk.loading && !kk.defError && kk.rows.length > 0)
const diffCount = computed(() => diffRows().length)
function qtyDiff(r) {
  return (Number(r.counted_qty) || 0) - (Number(r.book_qty) || 0)
}
function onSave() {
  saveStockCount(() => emit('saved'))
}
</script>

<template>
  <div v-if="kk.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeStockCount">
    <div style="width:920px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Kiểm kê kho (Bảng kiểm kê vật tư, hàng hóa)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">So tồn theo sổ với thực tế · ghi sổ sinh bút toán điều chỉnh chênh lệch (TK 1381/632)</div>
        </div>
        <button class="kk-x" @click="closeStockCount" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div style="display:flex;align-items:flex-end;gap:12px;margin-bottom:14px;flex-wrap:wrap">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Kho kiểm kê</span>
            <select v-model="kk.warehouse" @change="onWarehouseChange" style="height:32px;min-width:220px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              <option v-for="w in kk.warehouses" :key="w.name" :value="w.name">{{ w.name }}</option>
            </select>
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày kiểm kê</span>
            <input v-model="kk.postingDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <button class="kk-ghost" @click="loadStock" :disabled="kk.loading">{{ kk.loading ? 'Đang tải…' : 'Lấy lại số tồn theo sổ' }}</button>
          <div style="flex:1"></div>
          <span v-if="diffCount" style="font-size:12px;color:var(--warning);font-weight:600">{{ diffCount }} mặt hàng chênh lệch</span>
        </div>

        <div v-if="kk.defError" style="padding:20px;text-align:center;color:var(--danger);font-size:12.5px">{{ kk.defError }}</div>
        <div v-else-if="kk.loading" style="padding:26px;text-align:center;color:var(--muted);font-size:12.5px">Đang tải tồn kho theo sổ…</div>
        <div v-else-if="!kk.rows.length" style="padding:36px 20px;text-align:center;color:var(--muted);font-size:12.5px">Kho này chưa có mặt hàng tồn nào.</div>
        <table v-else style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
          <thead>
            <tr>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Mã hàng</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Tên hàng</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">ĐVT</th>
              <th style="text-align:right;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Theo sổ</th>
              <th style="text-align:right;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:130px">Theo kiểm kê</th>
              <th style="text-align:right;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Chênh lệch</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in kk.rows" :key="i">
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary)">{{ r.item_code }}</td>
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ r.item_name }}</td>
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);color:var(--muted)">{{ r.stock_uom }}</td>
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.book_qty) }}</td>
              <td style="padding:4px 10px;border-bottom:1px solid var(--border)"><input v-model.number="r.counted_qty" type="number" step="any" style="width:100%;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;text-align:right;outline:none"></td>
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600" :style="{ color: qtyDiff(r) === 0 ? 'var(--muted)' : qtyDiff(r) > 0 ? 'var(--success)' : 'var(--danger)' }">{{ qtyDiff(r) > 0 ? '+' : '' }}{{ fmt(qtyDiff(r)) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <span style="flex:1;font-size:11.5px;color:var(--faint)">{{ kk.rows.length }} mặt hàng · thừa → Nợ kho/Có 1381; thiếu → Nợ 1381/Có kho</span>
        <button class="kk-bd" @click="closeStockCount" :disabled="kk.saving">Đóng</button>
        <button class="kk-prim" @click="onSave" :disabled="!canSave">{{ kk.saving ? 'Đang ghi sổ…' : 'Ghi sổ kiểm kê' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.kk-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.kk-ghost:hover{border-color:var(--border2)}
.kk-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.kk-prim:hover{background:var(--primary-h)}
.kk-prim:disabled,.kk-bd:disabled{opacity:.55;cursor:not-allowed}
.kk-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.kk-bd:hover{border-color:var(--border2)}
.kk-x:hover{background:var(--gray-soft)}
</style>
