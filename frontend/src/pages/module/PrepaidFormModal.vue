<script setup>
// PrepaidFormModal — WIRE THẬT ghi tăng Chi phí trả trước (Vietnam Prepaid Expense — TK 242).
// Nhập tên khoản, ngày bắt đầu, tổng giá trị, số kỳ phân bổ, TK 242 nguồn, TK chi phí,
// cost center → insert + submit. Phân bổ hàng kỳ qua màn "Phân bổ chi phí kỳ này".
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { pp, closePrepaid, savePrepaid } from './prepaidStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !pp.saving && !pp.defLoading && !pp.defError)
const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name
function onSave() {
  savePrepaid(() => emit('saved'))
}
</script>

<template>
  <div v-if="pp.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease" @click.self="closePrepaid">
    <div style="width:720px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h12v10H4zM4 8h12M8 5v10"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Ghi tăng Chi phí trả trước (TK 242)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Treo 242 · phân bổ dần vào chi phí qua màn "Phân bổ chi phí kỳ này"</div>
        </div>
        <button class="h-grayt" @click="closePrepaid" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div v-if="pp.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục tài khoản</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ pp.defError }}</div>
        </div>

        <template v-else>
          <div style="display:grid;grid-template-columns:150px 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày bắt đầu</span>
              <input v-model="pp.startDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tên khoản chi phí trả trước</span>
              <input v-model="pp.expenseName" type="text" placeholder="VD: Thuê văn phòng trả trước 12 tháng" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:16px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tổng giá trị</span>
              <input v-model.number="pp.totalValue" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số kỳ phân bổ</span>
              <input v-model.number="pp.allocationPeriods" type="number" min="1" step="1" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tài khoản nguồn (TK 242)</span>
              <select v-model="pp.sourceAccount" :disabled="pp.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="pp.defLoading" value="">Đang tải…</option>
                <option v-else-if="!pp.sourceAccounts.length" value="">Không có TK 242</option>
                <option v-for="a in pp.sourceAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tài khoản chi phí (627 / 641 / 642)</span>
              <select v-model="pp.expenseAccount" :disabled="pp.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="pp.defLoading" value="">Đang tải…</option>
                <option v-else-if="!pp.expenseAccounts.length" value="">Không có TK chi phí</option>
                <option v-for="a in pp.expenseAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
              </select>
            </label>
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Trung tâm chi phí</span>
              <select v-model="pp.costCenter" :disabled="pp.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="pp.defLoading" value="">Đang tải…</option>
                <option value="">— không chọn —</option>
                <option v-for="c in pp.costCenters" :key="c.name" :value="c.name">{{ c.name }}</option>
              </select>
            </label>
            <div style="display:flex;align-items:flex-end;padding-bottom:6px">
              <span style="font-size:11.5px;color:var(--faint)">Phân bổ mỗi kỳ ≈ {{ fmt(Math.round((Number(pp.totalValue) || 0) / (Number(pp.allocationPeriods) || 1))) }}</span>
            </div>
          </div>
        </template>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closePrepaid" :disabled="pp.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-prim" @click="onSave" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ pp.saving ? 'Đang ghi sổ…' : 'Cất và ghi sổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.h-prim:disabled,.h-bd:disabled{opacity:.55;cursor:not-allowed}
</style>
