<script setup>
// VatClosingModal — WIRE THẬT Kết chuyển thuế GTGT cuối kỳ.
// Chọn ngày cuối kỳ → preview_vat_closing hiển thị dư Có 33311 (đầu ra) + dư Nợ
// 1331 (đầu vào) + số kết chuyển = min(2 số dư). Nút "Thực hiện" gọi
// close_vat_period → sinh Journal Entry Nợ 33311 / Có 1331 = offset. Toast THẬT.
import { fmt } from '../../lib/format.js'
import { vs, closeVatClosing, loadPreview, doVatClosing } from './vatClosingStore.js'
</script>

<template>
  <div
    v-if="vs.open"
    style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeVatClosing"
  >
    <div style="width:520px;max-width:calc(100vw - 40px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);animation:popIn .15s ease">
      <!-- Header -->
      <div style="padding:16px 18px;border-bottom:1px solid var(--border)">
        <div style="font-size:15px;font-weight:600">Kết chuyển thuế GTGT cuối kỳ</div>
        <div style="font-size:12px;color:var(--faint);margin-top:2px">Bù trừ GTGT đầu vào được khấu trừ (133/1331) với GTGT đầu ra phải nộp (3331/33311).</div>
      </div>

      <!-- Body -->
      <div style="padding:16px 18px">
        <!-- Ngày cuối kỳ -->
        <label style="display:block;margin-bottom:14px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày cuối kỳ (kết chuyển đến hết ngày)</span>
          <input v-model="vs.toDate" type="date" @change="loadPreview" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
        </label>

        <!-- Đang tính -->
        <div v-if="vs.previewLoading" style="padding:22px 8px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tính số dư thuế GTGT…</div>

        <!-- Lỗi -->
        <div v-else-if="vs.previewError" style="padding:12px 13px;border-radius:8px;background:var(--danger-soft);color:var(--danger);font-size:12px;line-height:1.55">{{ vs.previewError }}</div>

        <template v-else-if="vs.loaded">
          <!-- Hai số dư -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div style="padding:11px 12px;border:1px solid var(--border);border-radius:9px;background:var(--surface2)">
              <div style="font-size:11px;color:var(--muted)">GTGT đầu ra phải nộp (dư Có 33311)</div>
              <div style="font-size:16px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:3px">{{ fmt(vs.outputVat) }}</div>
            </div>
            <div style="padding:11px 12px;border:1px solid var(--border);border-radius:9px;background:var(--surface2)">
              <div style="font-size:11px;color:var(--muted)">GTGT đầu vào được khấu trừ (dư Nợ 133)</div>
              <div style="font-size:16px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:3px">{{ fmt(vs.inputVat) }}</div>
            </div>
          </div>

          <!-- Số kết chuyển -->
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border-radius:9px;margin-bottom:12px" :style="{ background: vs.offset > 0 ? 'var(--primary-soft)' : 'var(--surface2)' }">
            <span style="font-size:12.5px;font-weight:600" :style="{ color: vs.offset > 0 ? 'var(--primary)' : 'var(--muted)' }">Số kết chuyển (bù trừ)</span>
            <span style="font-size:17px;font-weight:800;font-variant-numeric:tabular-nums" :style="{ color: vs.offset > 0 ? 'var(--primary)' : 'var(--muted)' }">{{ fmt(vs.offset) }}</span>
          </div>

          <!-- Sau kết chuyển -->
          <div style="display:flex;flex-direction:column;gap:7px;font-size:12px;margin-bottom:12px">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:10px">
              <span style="color:var(--muted)">Sau kết chuyển — còn phải nộp (dư Có 33311)</span>
              <span style="font-weight:700;font-variant-numeric:tabular-nums" :style="{ color: vs.remainingPayable > 0 ? 'var(--danger)' : 'var(--text)' }">{{ fmt(vs.remainingPayable) }}</span>
            </div>
            <div style="display:flex;align-items:center;justify-content:space-between;gap:10px">
              <span style="color:var(--muted)">Sau kết chuyển — còn khấu trừ chuyển kỳ sau (dư Nợ 133)</span>
              <span style="font-weight:700;font-variant-numeric:tabular-nums" :style="{ color: vs.remainingDeductible > 0 ? 'var(--success)' : 'var(--text)' }">{{ fmt(vs.remainingDeductible) }}</span>
            </div>
          </div>

          <!-- Bút toán -->
          <div v-if="vs.offset > 0" style="font-size:11.5px;color:var(--faint);line-height:1.6">
            Sinh bút toán kết chuyển: <b>Nợ {{ vs.outputAccount }}</b> / <b>Có {{ vs.inputAccount }}</b> = <b>{{ fmt(vs.offset) }}</b>.
          </div>
          <div v-else style="padding:9px 11px;border-radius:8px;background:var(--warning-soft);font-size:11.5px;color:var(--warning);line-height:1.55">
            Số kết chuyển bằng 0 — một trong hai bên (đầu ra / đầu vào) không có số dư để bù trừ. Không tạo bút toán.
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
        <button class="gm-ghost" @click="closeVatClosing" :disabled="vs.saving">Đóng</button>
        <button class="gm-cta" @click="doVatClosing" :disabled="vs.saving || vs.previewLoading || !(vs.offset > 0)">{{ vs.saving ? 'Đang xử lý…' : 'Thực hiện kết chuyển' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.gm-cta{display:flex;align-items:center;gap:6px;height:34px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-cta:hover{background:var(--primary-h)}
.gm-cta:disabled{opacity:.55;cursor:not-allowed}
.gm-ghost{height:34px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-ghost:hover{border-color:var(--border2)}
.gm-ghost:disabled{opacity:.55;cursor:not-allowed}
</style>
