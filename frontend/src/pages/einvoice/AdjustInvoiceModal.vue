<script setup>
// AdjustInvoiceModal — form nhỏ lập HĐ điều chỉnh / thay thế / chiết khấu từ 1
// hóa đơn gốc. Giữ liên kết ngược (vn_original_invoice) và chuyển trạng thái HĐ
// gốc qua backend. HĐ mới là NHÁP — kế toán rà soát số liệu rồi mới ghi sổ.
import { computed } from 'vue'
import { adj, ADJ_TYPES, closeAdjustInvoice, saveAdjustInvoice } from './adjustInvoiceStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !adj.saving && !!adj.original)
const currentHint = computed(() => (ADJ_TYPES.find((t) => t.v === adj.adjType) || {}).hint || '')

function onSave() {
  saveAdjustInvoice((res) => emit('saved', res))
}
</script>

<template>
  <div
    v-if="adj.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeAdjustInvoice"
  >
    <div style="width:560px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--warning-soft, var(--surface2));color:var(--warning);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 13.5V16h2.5L15 7.5 12.5 5 4 13.5zM11.5 6l2.5 2.5"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Lập hóa đơn điều chỉnh / thay thế</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Giữ liên kết hóa đơn gốc · tạo bản nháp chờ rà soát</div>
        </div>
        <button class="h-grayt" @click="closeAdjustInvoice" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Hóa đơn gốc -->
        <div style="margin-bottom:14px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Hóa đơn gốc</span>
          <div style="height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface2);color:var(--text);font-size:12.5px;display:flex;align-items:center;font-weight:600;font-variant-numeric:tabular-nums">{{ adj.original || '—' }}</div>
        </div>

        <!-- Loại hóa đơn -->
        <div style="margin-bottom:14px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Loại hóa đơn</span>
          <select v-model="adj.adjType" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            <option v-for="t in ADJ_TYPES" :key="t.v" :value="t.v">{{ t.label }}</option>
          </select>
          <div style="font-size:11px;color:var(--faint);margin-top:5px;line-height:1.5">{{ currentHint }}</div>
        </div>

        <!-- Lý do -->
        <div>
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Lý do điều chỉnh / thay thế</span>
          <textarea v-model="adj.reason" rows="3" placeholder="VD: Sai đơn giá dòng 1; điều chỉnh giảm theo biên bản ngày…" style="width:100%;padding:7px 9px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;resize:vertical"></textarea>
        </div>

        <div style="margin-top:14px;font-size:11.5px;color:var(--faint);line-height:1.6">
          Hệ thống tạo hóa đơn <b>nháp mới</b> sao chép khách hàng và các dòng hàng của HĐ gốc, giữ liên kết ngược. Kế toán rà soát/điều chỉnh số liệu (VD nhập số âm cho điều chỉnh giảm) rồi mới ghi sổ và phát hành.
        </div>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeAdjustInvoice" :disabled="adj.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-prim" @click="onSave" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ adj.saving ? 'Đang lập…' : 'Lập hóa đơn' }}</button>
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
