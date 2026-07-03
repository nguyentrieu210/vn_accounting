<script setup>
// AdvanceSettleModal — "Quyết toán tạm ứng nhân viên" (MISA AMIS).
// Chọn nhân viên → hiện số dư tạm ứng còn lại (TK 141) → nhập các dòng chi phí
// (627/641/642) + tiền thu hồi (nếu chi < tạm ứng) → tạo Journal Entry ghi sổ.
// Định khoản: Nợ chi phí / Có 141 (party Employee) + (thu hồi) Nợ 111 / Có 141.
// Loading/error/toast THẬT. Style theo PayByInvoiceModal (batch 25).
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  adv,
  expenseTotal,
  settledTotal,
  remaining,
  addLine,
  removeLine,
  loadBalance,
  closeSettle,
  doSettle
} from './advanceSettleStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(
  () => !adv.saving && !adv.loadingDefaults && adv.employee && settledTotal() > 0
)
const total = computed(() => settledTotal())

function onSave() {
  doSettle(() => emit('saved'))
}
</script>

<template>
  <div
    v-if="adv.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeSettle"
  >
    <div style="width:780px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5a3 3 0 100 6 3 3 0 000-6zM4 16c0-2.7 2.7-4.5 6-4.5s6 1.8 6 4.5"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Quyết toán tạm ứng nhân viên</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Nợ TK chi phí (627/641/642) / Có 141 (nhân viên); tiền thừa thu hồi Nợ 111 / Có 141 · cất là ghi sổ ngay</div>
        </div>
        <button class="h-grayt" @click="closeSettle" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Nhân viên + ngày + số dư -->
        <div style="display:grid;grid-template-columns:1.4fr 1fr;gap:12px;margin-bottom:12px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Nhân viên</span>
            <select v-model="adv.employee" :disabled="adv.loadingDefaults" @change="loadBalance" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              <option v-if="adv.loadingDefaults" value="">Đang tải…</option>
              <option v-else value="">— chọn nhân viên —</option>
              <option v-for="e in adv.employees" :key="e.name" :value="e.name">{{ e.employee_name || e.name }} ({{ e.name }})</option>
            </select>
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày quyết toán</span>
            <input v-model="adv.settleDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
        </div>

        <!-- Số dư tạm ứng còn lại -->
        <div style="display:flex;align-items:center;gap:10px;padding:9px 12px;margin-bottom:14px;border:1px solid var(--border);border-radius:9px;background:var(--surface2)">
          <span style="font-size:12px;color:var(--muted)">Số dư tạm ứng còn lại (TK 141):</span>
          <b v-if="adv.balanceLoading" style="font-size:12.5px;color:var(--faint)">Đang tải…</b>
          <b v-else style="font-size:14px;color:var(--primary);font-variant-numeric:tabular-nums">{{ adv.employee ? fmt(adv.balance) : '—' }}</b>
        </div>

        <!-- Bảng dòng chi phí -->
        <div style="font-size:11.5px;color:var(--muted);margin-bottom:6px">Các khoản chi phí đã chi (theo chứng từ nhân viên nộp)</div>
        <div style="border:1px solid var(--border);border-radius:9px;overflow:hidden">
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead>
              <tr>
                <th style="background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">TK chi phí</th>
                <th style="background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);width:150px">Số tiền</th>
                <th style="background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);width:170px">Bộ phận (CC)</th>
                <th style="background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Diễn giải</th>
                <th style="background:var(--surface2);padding:7px 6px;border-bottom:1px solid var(--border);width:34px"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(r, idx) in adv.lines" :key="idx">
                <td style="padding:5px 10px;border-bottom:1px solid var(--border)">
                  <select v-model="r.account" style="width:100%;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                    <option value="">— chọn TK —</option>
                    <option v-for="a in adv.expenseAccounts" :key="a.name" :value="a.name">{{ a.account_number }} — {{ a.account_name }}</option>
                  </select>
                </td>
                <td style="padding:5px 10px;border-bottom:1px solid var(--border);text-align:right">
                  <input v-model.number="r.amount" type="number" min="0" step="any" style="width:130px;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                </td>
                <td style="padding:5px 10px;border-bottom:1px solid var(--border)">
                  <select v-model="r.cost_center" style="width:100%;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                    <option value="">—</option>
                    <option v-for="c in adv.costCenters" :key="c.name" :value="c.name">{{ c.name }}</option>
                  </select>
                </td>
                <td style="padding:5px 10px;border-bottom:1px solid var(--border)">
                  <input v-model="r.description" type="text" placeholder="(tùy chọn)" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                </td>
                <td style="padding:5px 6px;border-bottom:1px solid var(--border);text-align:center">
                  <button class="h-grayt" @click="removeLine(idx)" title="Xóa dòng" style="display:grid;place-items:center;width:24px;height:24px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
                </td>
              </tr>
            </tbody>
          </table>
          <button class="h-s2" @click="addLine" style="display:flex;align-items:center;gap:6px;width:100%;padding:8px 12px;border:none;border-top:1px solid var(--border);background:transparent;cursor:pointer;font-size:12px;color:var(--primary);font-weight:600"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm dòng chi phí</button>
        </div>

        <!-- Thu hồi tiền thừa -->
        <div style="display:grid;grid-template-columns:1fr 1.4fr;gap:12px;margin-top:14px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tiền thu hồi (chi &lt; tạm ứng)</span>
            <input v-model.number="adv.refundAmount" type="number" min="0" step="any" placeholder="0" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">TK nhận tiền thu hồi (111) {{ Number(adv.refundAmount) > 0 ? '' : '(khi có thu hồi)' }}</span>
            <select v-model="adv.refundAccount" :disabled="!(Number(adv.refundAmount) > 0)" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              <option value="">— chọn TK 111 —</option>
              <option v-for="a in adv.refundAccounts" :key="a.name" :value="a.name">{{ a.account_number }} — {{ a.account_name }}</option>
            </select>
          </label>
        </div>

        <div style="margin-top:12px;font-size:11.5px;color:var(--faint);line-height:1.6">
          Định khoản: Nợ TK chi phí <b style="color:var(--muted)">{{ fmt(expenseTotal()) }}</b>{{ Number(adv.refundAmount) > 0 ? ' + Nợ 111 ' + fmt(adv.refundAmount) : '' }} / Có 141 (nhân viên) <b style="color:var(--muted)">{{ fmt(total) }}</b>.
          <span v-if="adv.employee && remaining() < 0" style="color:var(--danger)"> Cảnh báo: tổng quyết toán vượt số dư tạm ứng {{ fmt(-remaining()) }}.</span>
          <span v-else-if="adv.employee && remaining() > 0"> Còn lại chưa quyết toán: {{ fmt(remaining()) }}.</span>
        </div>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1;font-size:12.5px;color:var(--muted)">Tổng quyết toán (Có 141) <b style="color:var(--primary);font-variant-numeric:tabular-nums">{{ fmt(total) }}</b></div>
        <button class="h-bd" @click="closeSettle" :disabled="adv.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-prim" @click="onSave" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ adv.saving ? 'Đang ghi sổ…' : 'Cất và ghi sổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.h-s2:hover{background:var(--surface2)!important}
.h-prim:disabled,.h-bd:disabled{opacity:.55;cursor:not-allowed}
</style>
