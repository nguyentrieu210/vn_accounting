<script setup>
// PayByInvoiceModal — "Trả tiền theo hóa đơn" / "Thu tiền theo hóa đơn" (MISA AMIS).
// Chọn đối tượng (NCC/KH) → bảng hóa đơn còn nợ (tick + phân bổ) → tiền mặt/chuyển khoản
// → tạo Payment Entry allocate. Loading/error THẬT, toast THẬT. Style theo BankVoucherModal.
import { computed } from 'vue'
import { fmt, fmtDate } from '../../lib/format.js'
import {
  pbi,
  isPay,
  pbiTitle,
  allocatedTotal,
  selectedCount,
  setPartyType,
  loadInvoices,
  toggleInvoice,
  clampAlloc,
  closePayByInvoice,
  savePayByInvoice
} from './payByInvoiceStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !pbi.saving && !pbi.invLoading && selectedCount() > 0)
const total = computed(() => allocatedTotal())

function onSave() {
  savePayByInvoice(() => emit('saved'))
}
</script>

<template>
  <div
    v-if="pbi.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closePayByInvoice"
  >
    <div style="width:760px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h10V17l-2.5-1.4L10 17l-2.5-1.4L5 17zM8 6.8h4.5M8 10h4.5"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">{{ pbiTitle() }}</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Đối trừ công nợ theo từng hóa đơn (Payment Entry) · cất là ghi sổ ngay</div>
        </div>
        <button class="h-grayt" @click="closePayByInvoice" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Loại đối tượng + đối tượng + hình thức + ngày -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Đối tượng</span>
            <div style="display:flex;gap:6px">
              <button
                class="h-seg" :class="{ 'seg-on': isPay() }"
                @click="setPartyType('Supplier')"
                :style="`flex:1;height:32px;border:1px solid ${isPay() ? 'var(--primary)' : 'var(--border)'};border-radius:7px;background:${isPay() ? 'var(--primary-soft)' : 'var(--surface)'};color:${isPay() ? 'var(--primary)' : 'var(--muted)'};font-size:12px;font-weight:600;cursor:pointer`"
              >Nhà cung cấp</button>
              <button
                class="h-seg" :class="{ 'seg-on': !isPay() }"
                @click="setPartyType('Customer')"
                :style="`flex:1;height:32px;border:1px solid ${!isPay() ? 'var(--primary)' : 'var(--border)'};border-radius:7px;background:${!isPay() ? 'var(--primary-soft)' : 'var(--surface)'};color:${!isPay() ? 'var(--primary)' : 'var(--muted)'};font-size:12px;font-weight:600;cursor:pointer`"
              >Khách hàng</button>
            </div>
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">{{ isPay() ? 'Nhà cung cấp (chi trả)' : 'Khách hàng (thu về)' }}</span>
            <select v-model="pbi.party" :disabled="pbi.partyLoading" @change="loadInvoices" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              <option v-if="pbi.partyLoading" value="">Đang tải…</option>
              <option v-else value="">— chọn —</option>
              <option v-for="p in pbi.parties" :key="p.name" :value="p.name">{{ p.name }} — {{ p.label }}</option>
            </select>
          </label>
        </div>

        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:14px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Hình thức</span>
            <select v-model="pbi.mode" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              <option value="cash">Tiền mặt (TK 111)</option>
              <option value="bank">Chuyển khoản (TK 112)</option>
            </select>
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày hạch toán</span>
            <input v-model="pbi.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số UNC / tham chiếu {{ pbi.mode === 'bank' ? '(bắt buộc)' : '' }}</span>
            <input v-model="pbi.referenceNo" type="text" :placeholder="pbi.mode === 'bank' ? 'VD: UNC-2026-001' : '(tùy chọn)'" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
        </div>

        <!-- Bảng hóa đơn còn nợ -->
        <div style="border:1px solid var(--border);border-radius:9px;overflow:hidden">
          <div style="max-height:300px;overflow:auto">
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:2;background:var(--surface2);width:36px;padding:7px 0 7px 12px;border-bottom:1px solid var(--border);text-align:left"></th>
                  <th style="position:sticky;top:0;z-index:2;background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số hóa đơn</th>
                  <th style="position:sticky;top:0;z-index:2;background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày HĐ</th>
                  <th style="position:sticky;top:0;z-index:2;background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Tổng tiền</th>
                  <th style="position:sticky;top:0;z-index:2;background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Còn nợ</th>
                  <th style="position:sticky;top:0;z-index:2;background:var(--surface2);padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);width:140px">Phân bổ</th>
                </tr>
              </thead>
              <tbody v-if="pbi.invLoading">
                <tr><td colspan="6" style="padding:26px 16px;text-align:center;color:var(--faint);font-size:12.5px">Đang tải hóa đơn còn nợ…</td></tr>
              </tbody>
              <tbody v-else-if="pbi.invError">
                <tr><td colspan="6" style="padding:24px 16px;text-align:center"><div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được hóa đơn</div><div style="font-size:12px;color:var(--faint);margin-top:4px">{{ pbi.invError }}</div></td></tr>
              </tbody>
              <tbody v-else-if="!pbi.invoices.length">
                <tr><td colspan="6" style="padding:26px 16px;text-align:center;color:var(--faint);font-size:12.5px">{{ pbi.party ? 'Đối tượng này không còn hóa đơn nợ nào.' : 'Chọn đối tượng để xem hóa đơn còn nợ.' }}</td></tr>
              </tbody>
              <tbody v-else>
                <tr v-for="r in pbi.invoices" :key="r.name" :style="`background:${r.sel ? 'var(--primary-soft)' : 'var(--surface)'}`">
                  <td style="padding:7px 0 7px 12px;border-bottom:1px solid var(--border)"><input type="checkbox" :checked="r.sel" @change="toggleInvoice(r)" style="accent-color:var(--primary);width:14px;height:14px;cursor:pointer"></td>
                  <td style="padding:7px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums">{{ r.name }}</td>
                  <td style="padding:7px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums">{{ fmtDate(r.posting_date) }}</td>
                  <td style="padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.grand_total) }}</td>
                  <td style="padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(r.outstanding) }}</td>
                  <td style="padding:5px 12px;border-bottom:1px solid var(--border);text-align:right"><input v-model.number="r.alloc" @input="clampAlloc(r)" type="number" min="0" step="any" :max="r.outstanding" style="width:120px;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right"></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div style="margin-top:12px;font-size:11.5px;color:var(--faint);line-height:1.6">
          Định khoản: {{ isPay() ? 'Nợ 331 (công nợ NCC) / Có ' + (pbi.mode === 'bank' ? '112' : '111') : 'Nợ ' + (pbi.mode === 'bank' ? '112' : '111') + ' / Có 131 (công nợ KH)' }} — {{ fmt(total) }}. TK công nợ do hệ thống tự điền theo đối tượng; số tiền phân bổ vào đúng các hóa đơn đã chọn.
        </div>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1;font-size:12.5px;color:var(--muted)">Đã chọn <b style="color:var(--text)">{{ selectedCount() }}</b> hóa đơn · Tổng phân bổ <b style="color:var(--primary);font-variant-numeric:tabular-nums">{{ fmt(total) }}</b></div>
        <button class="h-bd" @click="closePayByInvoice" :disabled="pbi.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-prim" @click="onSave" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ pbi.saving ? 'Đang ghi sổ…' : 'Cất và ghi sổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.h-seg:hover{border-color:var(--border2)!important}
.h-prim:disabled,.h-bd:disabled{opacity:.55;cursor:not-allowed}
</style>
