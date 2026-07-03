<script setup>
// PeriodicValuationModal — Tính giá xuất kho bình quân gia quyền CUỐI KỲ (Vietnam
// Periodic Valuation). Chọn kỳ (từ/đến ngày, TK giá vốn 632) → "Tính giá BQGQ"
// (insert nháp + collect → bảng item/kho: tồn đầu, nhập, đơn giá BQGQ, xuất, giá trị
// BQGQ, đã ghi, chênh lệch + tổng chênh lệch) → "Cất & Kết chuyển" (submit → JE điều chỉnh).
// Khuôn giống StockCountModal / CostingPeriodModal (inline style + CSS vars).
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { pv, collectValuation, closePeriodicVal, saveValuation } from './periodicValStore.js'

const emit = defineEmits(['saved'])
const canCollect = computed(() => !pv.collecting && !pv.saving && !pv.defLoading && pv.fromDate && pv.toDate)
const canSave = computed(() => !pv.saving && !pv.collecting && pv.collected && pv.rows.length > 0)
const diffCount = computed(() => pv.rows.filter((r) => Math.abs(Number(r.diff) || 0) > 0.005).length)
function onSave() {
  saveValuation(() => emit('saved'))
}
</script>

<template>
  <div v-if="pv.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closePeriodicVal">
    <div style="width:1080px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Tính giá xuất kho (Bình quân gia quyền cuối kỳ)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Tính lại đơn giá BQGQ cả kỳ theo (Mã hàng, Kho) · kết chuyển sinh JE điều chỉnh giá vốn (Nợ 632/Có 15x)</div>
        </div>
        <button class="pv-x" @click="closePeriodicVal" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div style="display:flex;align-items:flex-end;gap:12px;margin-bottom:14px;flex-wrap:wrap">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Từ ngày</span>
            <input v-model="pv.fromDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Đến ngày</span>
            <input v-model="pv.toDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày hạch toán</span>
            <input v-model="pv.postingDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">TK giá vốn (632)</span>
            <select v-model="pv.cogsAccount" style="height:32px;min-width:220px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              <option v-for="a in pv.cogsAccounts" :key="a.name" :value="a.name">{{ a.account_number }} — {{ a.account_name }}</option>
            </select>
          </label>
          <button class="pv-cta" @click="collectValuation" :disabled="!canCollect">{{ pv.collecting ? 'Đang tính…' : 'Tính giá BQGQ' }}</button>
          <div style="flex:1"></div>
          <span v-if="pv.collected && diffCount" style="font-size:12px;color:var(--warning);font-weight:600">{{ diffCount }} dòng chênh lệch</span>
        </div>

        <div v-if="pv.defError" style="padding:20px;text-align:center;color:var(--danger);font-size:12.5px">{{ pv.defError }}</div>
        <div v-else-if="pv.collectError" style="padding:20px;text-align:center;color:var(--danger);font-size:12.5px">{{ pv.collectError }}</div>
        <div v-else-if="pv.collecting" style="padding:26px;text-align:center;color:var(--muted);font-size:12.5px">Đang tính giá xuất kho BQGQ từ sổ kho…</div>
        <div v-else-if="!pv.collected" style="padding:36px 20px;text-align:center;color:var(--muted);font-size:12.5px">Chọn kỳ rồi bấm "Tính giá BQGQ" để đổ số liệu theo mặt hàng / kho.</div>
        <div v-else-if="!pv.rows.length" style="padding:36px 20px;text-align:center;color:var(--muted);font-size:12.5px">Kỳ này không có mặt hàng nào có phát sinh nhập/xuất.</div>
        <table v-else style="width:100%;border-collapse:separate;border-spacing:0;font-size:12px">
          <thead>
            <tr>
              <th style="text-align:left;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Mã hàng</th>
              <th style="text-align:left;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Kho</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">SL tồn đầu</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">GT tồn đầu</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">SL nhập</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Đơn giá BQGQ</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">SL xuất</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">GT xuất BQGQ</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Đã ghi</th>
              <th style="text-align:right;padding:7px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Chênh lệch</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in pv.rows" :key="i">
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary)">{{ r.item_code }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);color:var(--muted);max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ r.warehouse }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.open_qty) }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.open_val) }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.in_qty) }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(r.avg_rate) }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(r.out_qty) }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(r.out_val_bqgq) }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.out_val_booked) }}</td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600" :style="{ color: Math.abs(Number(r.diff) || 0) <= 0.005 ? 'var(--muted)' : (Number(r.diff) > 0 ? 'var(--danger)' : 'var(--success)') }">{{ (Number(r.diff) || 0) > 0 ? '+' : '' }}{{ fmt(r.diff) }}</td>
            </tr>
          </tbody>
          <tfoot v-if="pv.rows.length">
            <tr>
              <td colspan="7" style="padding:8px;text-align:right;font-size:11.5px;color:var(--muted);font-weight:600">Tổng cộng</td>
              <td style="padding:8px;text-align:right;font-variant-numeric:tabular-nums;font-weight:700">{{ fmt(pv.totalBqgq) }}</td>
              <td style="padding:8px;text-align:right;font-variant-numeric:tabular-nums;font-weight:700;color:var(--muted)">{{ fmt(pv.totalBooked) }}</td>
              <td style="padding:8px;text-align:right;font-variant-numeric:tabular-nums;font-weight:700" :style="{ color: Math.abs(Number(pv.totalDiff) || 0) <= 0.005 ? 'var(--muted)' : (Number(pv.totalDiff) > 0 ? 'var(--danger)' : 'var(--success)') }">{{ (Number(pv.totalDiff) || 0) > 0 ? '+' : '' }}{{ fmt(pv.totalDiff) }}</td>
            </tr>
          </tfoot>
        </table>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <span style="flex:1;font-size:11.5px;color:var(--faint)">{{ pv.rows.length }} dòng · chênh lệch dương → Nợ 632/Có 15x; âm → Nợ 15x/Có 632. Tổng ≈ 0 → không tạo JE.</span>
        <button class="pv-bd" @click="closePeriodicVal" :disabled="pv.saving || pv.collecting">Đóng</button>
        <button class="pv-prim" @click="onSave" :disabled="!canSave">{{ pv.saving ? 'Đang kết chuyển…' : 'Cất & Kết chuyển' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.pv-cta{height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.pv-cta:hover{background:var(--primary-h)}
.pv-cta:disabled,.pv-prim:disabled,.pv-bd:disabled{opacity:.55;cursor:not-allowed}
.pv-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--success);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.pv-prim:hover{filter:brightness(1.05)}
.pv-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.pv-bd:hover{border-color:var(--border2)}
.pv-x:hover{background:var(--gray-soft)}
</style>
