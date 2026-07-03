<script setup>
// AssetRevalueModal — WIRE THẬT đánh giá lại TSCĐ (ERPNext Asset).
// Chọn tài sản đang mở (từ danh sách), nhập giá trị mới + ngày. Gọi
// vn_accounting.api.asset_ccdc.revalue_asset → sinh Journal Entry chênh lệch qua
// TK 412: tăng → Nợ 211 / Có 412; giảm → Nợ 412 / Có 211. Toast kết quả THẬT.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { as, closeRevalue, doRevalue } from './assetStore.js'

// Chênh lệch = giá trị mới − giá trị hiện tại
const diff = computed(() => (Number(as.revalNewValue) || 0) - (Number(as.revalOldValue) || 0))
const canSave = computed(
  () => !as.revalSaving && Number(as.revalNewValue) > 0 && diff.value !== 0
)
</script>

<template>
  <div
    v-if="as.revalOpen"
    style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeRevalue"
  >
    <div style="width:480px;max-width:calc(100vw - 40px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);animation:popIn .15s ease">
      <!-- Header -->
      <div style="padding:16px 18px;border-bottom:1px solid var(--border)">
        <div style="font-size:15px;font-weight:600">Đánh giá lại tài sản cố định</div>
        <div style="font-size:12px;color:var(--faint);margin-top:2px">{{ as.revalAsset }} — {{ as.revalAssetName }}</div>
      </div>

      <!-- Body -->
      <div style="padding:16px 18px">
        <!-- Giá trị hiện tại (chỉ đọc) -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Giá trị hiện tại (còn lại)</span>
            <div style="height:32px;display:flex;align-items:center;justify-content:flex-end;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface2);color:var(--muted);font-size:12.5px;font-variant-numeric:tabular-nums">{{ fmt(Number(as.revalOldValue) || 0) }}</div>
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Giá trị đánh giá lại</span>
            <input v-model.number="as.revalNewValue" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
          </label>
        </div>

        <!-- Ngày đánh giá lại -->
        <label style="display:block;margin-bottom:12px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày đánh giá lại</span>
          <input v-model="as.revalDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
        </label>

        <!-- Chênh lệch dự kiến -->
        <div v-if="diff !== 0" style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:9px 11px;border-radius:8px;margin-bottom:10px" :style="{ background: diff > 0 ? 'var(--success-soft)' : 'var(--danger-soft)' }">
          <span style="font-size:12px;font-weight:600" :style="{ color: diff > 0 ? 'var(--success)' : 'var(--danger)' }">
            {{ diff > 0 ? 'Tăng giá trị' : 'Giảm giá trị' }} · chênh lệch
          </span>
          <span style="font-size:13px;font-weight:700;font-variant-numeric:tabular-nums" :style="{ color: diff > 0 ? 'var(--success)' : 'var(--danger)' }">
            {{ diff > 0 ? '+' : '−' }}{{ fmt(Math.abs(diff)) }}
          </span>
        </div>

        <!-- Bút toán -->
        <div style="font-size:11.5px;color:var(--faint);line-height:1.6">
          Sinh bút toán chênh lệch đánh giá lại qua TK 412:
          <template v-if="diff >= 0"><b>Nợ 211</b> (nguyên giá) / <b>Có 412</b> (chênh lệch đánh giá lại tài sản).</template>
          <template v-else><b>Nợ 412</b> / <b>Có 211</b>.</template>
        </div>

        <!-- Cảnh báo tài sản có khấu hao -->
        <div v-if="as.revalCalcDep" style="margin-top:10px;padding:9px 11px;border-radius:8px;background:var(--warning-soft);font-size:11.5px;color:var(--warning);line-height:1.55">
          Tài sản này <b>có tính khấu hao</b>: hệ thống chỉ ghi bút toán chênh lệch, <b>không</b> sửa giá trị & lịch khấu hao (tránh phá kế hoạch khấu hao). Cần điều chỉnh lịch khấu hao thủ công nếu muốn.
        </div>
      </div>

      <!-- Footer -->
      <div style="display:flex;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
        <button class="gm-ghost" @click="closeRevalue" :disabled="as.revalSaving">Đóng</button>
        <button class="gm-cta" @click="doRevalue" :disabled="!canSave">{{ as.revalSaving ? 'Đang xử lý…' : 'Đánh giá lại' }}</button>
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
