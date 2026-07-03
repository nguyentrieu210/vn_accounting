<script setup>
// StockOpeningModal — nhập tồn kho ĐẦU KỲ (Stock Reconciliation 'Opening Stock').
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { os, addRow, delRow, onItemChange, closeOpeningStock, saveOpeningStock } from './openingStockStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !os.saving && !os.defLoading && !os.defError)
const total = computed(() => os.rows.reduce((a, r) => a + (Number(r.qty) || 0) * (Number(r.valuation_rate) || 0), 0))
function onSave() {
  saveOpeningStock(() => emit('saved'))
}
</script>

<template>
  <div v-if="os.open" style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeOpeningStock">
    <div style="width:820px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Tồn kho vật tư, hàng hóa đầu kỳ</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Nhập số lượng + đơn giá tồn đầu kỳ theo kho → tạo tồn thực (Stock Reconciliation)</div>
        </div>
        <button class="os-x" @click="closeOpeningStock" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div v-if="os.defError" style="padding:18px;text-align:center;color:var(--danger);font-size:12.5px">{{ os.defError }}</div>
        <template v-else>
          <div style="display:flex;align-items:flex-end;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Kho</span>
              <select v-model="os.warehouse" :disabled="os.defLoading" style="height:32px;min-width:220px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="w in os.warehouses" :key="w.name" :value="w.name">{{ w.name }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày đầu kỳ</span>
              <input v-model="os.postingDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead>
              <tr>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Mặt hàng</th>
                <th style="text-align:right;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:120px">Số lượng</th>
                <th style="text-align:right;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:150px">Đơn giá</th>
                <th style="text-align:right;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:150px">Giá trị</th>
                <th style="width:34px;border-bottom:1px solid var(--border)"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(r, i) in os.rows" :key="i">
                <td style="padding:5px 8px;border-bottom:1px solid var(--border)">
                  <select v-model="r.item_code" @change="onItemChange(r)" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                    <option value="">— chọn —</option>
                    <option v-for="it in os.itemList" :key="it.item_code" :value="it.item_code">{{ it.item_code }} — {{ it.item_name }}</option>
                  </select>
                </td>
                <td style="padding:5px 8px;border-bottom:1px solid var(--border)"><input v-model.number="r.qty" type="number" min="0" step="any" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;text-align:right;outline:none"></td>
                <td style="padding:5px 8px;border-bottom:1px solid var(--border)"><input v-model.number="r.valuation_rate" type="number" min="0" step="any" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;text-align:right;outline:none"></td>
                <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt((Number(r.qty)||0)*(Number(r.valuation_rate)||0)) }}</td>
                <td style="padding:5px 4px;border-bottom:1px solid var(--border);text-align:center"><button @click="delRow(i)" style="width:24px;height:24px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer">✕</button></td>
              </tr>
            </tbody>
          </table>
          <div style="display:flex;justify-content:space-between;margin-top:10px">
            <button class="os-ghost" @click="addRow">+ Thêm dòng</button>
            <span style="font-size:12.5px;color:var(--muted)">Tổng giá trị tồn: <b style="color:var(--primary);font-variant-numeric:tabular-nums">{{ fmt(total) }}</b></span>
          </div>
        </template>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
        <button class="os-bd" @click="closeOpeningStock" :disabled="os.saving">Đóng</button>
        <button class="os-prim" @click="onSave" :disabled="!canSave">{{ os.saving ? 'Đang nhập…' : 'Nhập tồn đầu kỳ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.os-ghost{height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.os-ghost:hover{border-color:var(--border2)}
.os-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.os-prim:hover{background:var(--primary-h)}
.os-prim:disabled,.os-bd:disabled{opacity:.55;cursor:not-allowed}
.os-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.os-bd:hover{border-color:var(--border2)}
.os-x:hover{background:var(--gray-soft)}
</style>
