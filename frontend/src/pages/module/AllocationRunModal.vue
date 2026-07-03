<script setup>
// AllocationRunModal — Phân bổ chi phí kỳ này (CCDC TK 242 + Chi phí trả trước).
// Xem trước khoản chờ phân bổ (get_pending_allocations) rồi ghi sổ (Vietnam Tool
// Allocation Entry submit → JE Nợ chi phí / Có 242). Loading/error/toast THẬT.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { al, alTotal, reloadPending, closeAllocation, saveAllocation } from './allocationStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !al.saving && !al.loading && !al.error && al.rows.length > 0)
const accNo = (name) => String(name || '').split(' - ')[0]
function onSave() {
  saveAllocation(() => emit('saved'))
}
</script>

<template>
  <div v-if="al.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeAllocation">
    <div style="width:860px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Phân bổ chi phí kỳ này (CCDC + Chi phí trả trước)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Tự gom khoản chờ phân bổ · ghi sổ Nợ chi phí (627/641/642) / Có 242</div>
        </div>
        <button class="al-x" @click="closeAllocation" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div style="display:flex;align-items:flex-end;gap:12px;margin-bottom:14px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày phân bổ (kỳ)</span>
            <input v-model="al.postingDate" type="date" @change="reloadPending" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <button class="al-ghost" @click="reloadPending" :disabled="al.loading">{{ al.loading ? 'Đang tải…' : 'Tải lại khoản chờ phân bổ' }}</button>
        </div>

        <div v-if="al.error" style="padding:20px;text-align:center;color:var(--danger);font-size:12.5px">{{ al.error }}</div>
        <div v-else-if="al.loading" style="padding:26px;text-align:center;color:var(--muted);font-size:12.5px">Đang gom khoản chờ phân bổ…</div>
        <div v-else-if="!al.rows.length" style="padding:36px 20px;text-align:center;color:var(--muted);font-size:12.5px">Kỳ này không có CCDC / chi phí trả trước nào cần phân bổ.</div>
        <table v-else style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
          <thead>
            <tr>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Loại</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Chứng từ nguồn</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">TK Nợ (chi phí)</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">TK Có</th>
              <th style="text-align:right;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Số tiền phân bổ</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in al.rows" :key="i">
              <td style="padding:7px 10px;border-bottom:1px solid var(--border)">{{ r.source_type }}</td>
              <td style="padding:7px 10px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary)">{{ r.source_document }}</td>
              <td style="padding:7px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ accNo(r.debit_account) }}</td>
              <td style="padding:7px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;color:var(--muted)">{{ accNo(r.credit_account) }}</td>
              <td style="padding:7px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(Number(r.amount) || 0) }}</td>
            </tr>
          </tbody>
        </table>

        <div v-if="al.rows.length" style="display:flex;justify-content:flex-end;gap:8px;margin-top:12px;font-size:13px">
          <span style="color:var(--muted)">Tổng phân bổ kỳ này</span>
          <b style="font-variant-numeric:tabular-nums;color:var(--primary)">{{ fmt(alTotal()) }}</b>
        </div>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="al-bd" @click="closeAllocation" :disabled="al.saving">Đóng</button>
        <button class="al-prim" @click="onSave" :disabled="!canSave">{{ al.saving ? 'Đang ghi sổ…' : 'Ghi sổ phân bổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.al-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.al-ghost:hover{border-color:var(--border2)}
.al-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.al-prim:hover{background:var(--primary-h)}
.al-prim:disabled,.al-bd:disabled{opacity:.55;cursor:not-allowed}
.al-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.al-bd:hover{border-color:var(--border2)}
.al-x:hover{background:var(--gray-soft)}
</style>
