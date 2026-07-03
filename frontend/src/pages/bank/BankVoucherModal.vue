<script setup>
// BankVoucherModal — form nhỏ tạo chứng từ tiền gửi (Ủy nhiệm chi / Báo có) = Payment Entry.
// Thay cho việc điều hướng NHẦM sang form phiếu tiền mặt. Loading/error THẬT, toast THẬT.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  bv, isPay, isInternal, bvTitle, closeBankVoucher, saveBankVoucher,
  purposeCatalog, paymentMethods, purposePartyType, partyOptions, partyLabel,
  previewEntry, onPurposeChange
} from './bankVoucherStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !bv.saving && !bv.defLoading && !bv.defError)
const showParty = computed(() => !isInternal() && !!purposePartyType())
const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name
function onSave() {
  saveBankVoucher(() => emit('saved'))
}
</script>

<template>
  <div
    v-if="bv.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeBankVoucher"
  >
    <div style="width:640px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7.5l7-4 7 4M4.5 7.5v6.5M15.5 7.5v6.5M3 14h14M2 16.5h16"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">{{ bvTitle() }}</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Chứng từ qua ngân hàng (Payment Entry) · cất là ghi sổ ngay</div>
        </div>
        <button class="h-grayt" @click="closeBankVoucher" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div v-if="bv.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ bv.defError }}</div>
        </div>

        <template v-else>
          <!-- Loại lý do thu/chi + phương thức thanh toán (ẩn khi chuyển nội bộ) -->
          <div v-if="!isInternal()" style="display:grid;grid-template-columns:2fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">{{ isPay() ? 'Loại lý do chi' : 'Loại lý do thu' }}</span>
              <select v-model="bv.purpose" @change="onPurposeChange" :disabled="bv.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="p in purposeCatalog()" :key="p.code" :value="p.code">{{ p.code }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Phương thức</span>
              <select v-model="bv.paymentMethod" :disabled="bv.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="m in paymentMethods()" :key="m" :value="m">{{ m }}</option>
              </select>
            </label>
          </div>

          <!-- TK ngân hàng + đối tượng -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">{{ isInternal() ? 'Từ tài khoản (chuyển đi, Có 112)' : 'Tài khoản ngân hàng (TK 112)' }}</span>
              <select v-model="bv.bankAccount" :disabled="bv.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="bv.defLoading" value="">Đang tải…</option>
                <option v-else-if="!bv.bankAccounts.length" value="">Không có TK ngân hàng</option>
                <option v-for="a in bv.bankAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
              </select>
            </label>
            <!-- Nội bộ: TK đích là 1 TK ngân hàng khác -->
            <label v-if="isInternal()" style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Đến tài khoản (nhận về, Nợ 112)</span>
              <select v-model="bv.bankAccountTo" :disabled="bv.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option value="">— chọn —</option>
                <option v-for="a in bv.bankAccounts" :key="a.name" :value="a.name" :disabled="a.name === bv.bankAccount">{{ accLabel(a) }}</option>
              </select>
            </label>
            <!-- Đối tượng chỉ hiện với lý do có công nợ (NCC/KH/Nhân viên) -->
            <label v-else-if="showParty" style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">{{ partyLabel() }}</span>
              <select v-model="bv.party" :disabled="bv.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option value="">— chọn —</option>
                <option v-for="p in partyOptions()" :key="p.name" :value="p.name">{{ p.name }} — {{ p.label }}</option>
              </select>
            </label>
            <div v-else></div>
          </div>

          <!-- Số tiền + ngày -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số tiền</span>
              <input v-model.number="bv.amount" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày hạch toán</span>
              <input v-model="bv.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <!-- Số tham chiếu + diễn giải -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số UNC / tham chiếu</span>
              <input v-model="bv.referenceNo" type="text" placeholder="VD: UNC-2026-001" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Diễn giải</span>
              <input v-model="bv.remarks" type="text" placeholder="Nội dung thanh toán" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <div v-if="isInternal()" style="margin-top:14px;font-size:11.5px;color:var(--faint);line-height:1.6">
            Định khoản: Nợ 112 (TK nhận) / Có 112 (TK chuyển) — {{ fmt(Number(bv.amount) || 0) }}. Chuyển tiền nội bộ giữa 2 tài khoản ngân hàng của công ty, không phát sinh công nợ.
          </div>
          <div v-else style="margin-top:14px;font-size:11.5px;color:var(--faint);line-height:1.6">
            Định khoản: {{ previewEntry() }} — {{ fmt(Number(bv.amount) || 0) }}. <template v-if="showParty">TK công nợ gắn theo {{ partyLabel().toLowerCase() }} đã chọn.</template><template v-else>Chi/thu không gắn đối tượng công nợ.</template>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeBankVoucher" :disabled="bv.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-prim" @click="onSave" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ bv.saving ? 'Đang ghi sổ…' : 'Cất và ghi sổ' }}</button>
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
