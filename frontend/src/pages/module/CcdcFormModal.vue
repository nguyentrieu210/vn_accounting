<script setup>
// CcdcFormModal — WIRE THẬT ghi tăng CCDC (Vietnam Tool and Supplies — TK 242).
// Nhập tool_name, quantity, rate (→ total_value tự tính), allocation_periods,
// source_account (gợi ý 242), expense_account (627/641/642), cost_center;
// Cất (insert) / Cất và ghi sổ (submit). Trạng thái loading/error THẬT, toast kết quả THẬT.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { cc, ccTotal, closeCcdc, saveCcdc } from './ccdcStore.js'

const canSave = computed(() => !cc.saving && !cc.defLoading && !cc.defError)
const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name
</script>

<template>
  <div
    v-if="cc.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeCcdc"
  >
    <div style="width:760px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 117 0V9M4.5 9h11v7.5h-11z"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Ghi tăng CCDC — công cụ dụng cụ (TK 242)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Cất nháp rồi ghi sổ · phân bổ tự động vào chi phí hàng kỳ</div>
        </div>
        <button class="h-grayt" @click="closeCcdc" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="cc.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục tài khoản</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ cc.defError }}</div>
        </div>

        <template v-else>
          <!-- Ngày + tên CCDC -->
          <div style="display:grid;grid-template-columns:150px 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày ghi tăng</span>
              <input v-model="cc.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tên công cụ dụng cụ</span>
              <input v-model="cc.toolName" type="text" placeholder="VD: Máy khoan cầm tay Bosch" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <!-- Số lượng · đơn giá · thành tiền · số kỳ -->
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:12px;margin-bottom:16px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số lượng</span>
              <input v-model.number="cc.quantity" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Đơn giá</span>
              <input v-model.number="cc.rate" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Nguyên giá</span>
              <div style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface2);color:var(--text);font-size:12.5px;display:flex;align-items:center;justify-content:flex-end;font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(ccTotal) }}</div>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số kỳ phân bổ</span>
              <input v-model.number="cc.allocationPeriods" type="number" min="1" step="1" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
          </div>

          <!-- Tài khoản nguồn (242) · tài khoản chi phí (627/641/642) -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tài khoản nguồn (TK 242)</span>
              <select v-model="cc.sourceAccount" :disabled="cc.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="cc.defLoading" value="">Đang tải…</option>
                <option v-else-if="!cc.sourceAccounts.length" value="">Không có TK 242</option>
                <option v-for="a in cc.sourceAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tài khoản chi phí (627 / 641 / 642)</span>
              <select v-model="cc.expenseAccount" :disabled="cc.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="cc.defLoading" value="">Đang tải…</option>
                <option v-else-if="!cc.expenseAccounts.length" value="">Không có TK chi phí</option>
                <option v-for="a in cc.expenseAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
              </select>
            </label>
          </div>

          <!-- Trung tâm chi phí -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Trung tâm chi phí</span>
              <select v-model="cc.costCenter" :disabled="cc.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="cc.defLoading" value="">Đang tải…</option>
                <option value="">— không chọn —</option>
                <option v-for="c in cc.costCenters" :key="c.name" :value="c.name">{{ c.name }}</option>
              </select>
            </label>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeCcdc" :disabled="cc.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-bd" @click="saveCcdc(false)" :disabled="!canSave" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">{{ cc.saving ? 'Đang cất…' : 'Cất nháp' }}</button>
        <button class="h-prim" @click="saveCcdc(true)" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ cc.saving ? 'Đang xử lý…' : 'Cất và ghi sổ' }}</button>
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
