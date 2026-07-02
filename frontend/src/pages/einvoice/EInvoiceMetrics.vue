<script setup>
// EInvoiceMetrics — 3 thẻ chỉ số hóa đơn (design dòng 2315-2322)
defineProps({
  metrics: { type: Array, required: true },
  asOf: { type: String, default: '' }
})
defineEmits(['refresh'])
</script>

<template>
  <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
    <div
      v-for="m in metrics"
      :key="m.label"
      style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:13px 16px;box-shadow:var(--shadow)"
    >
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><span style="font-size:12.5px;font-weight:500;color:var(--muted);white-space:nowrap">{{ m.label }}</span><button class="mtc-ref" title="Tải lại số liệu" style="border:none;background:transparent;padding:0;font-size:11px;color:var(--faint);white-space:nowrap;cursor:pointer;font-family:inherit" @click="$emit('refresh')">{{ asOf }} ↻</button></div>
      <div style="display:flex;align-items:baseline;gap:8px;margin-top:6px"><span :style="{ color: m.cl }" style="font-size:21px;font-weight:600;font-variant-numeric:tabular-nums">{{ m.value }}</span><span style="font-size:11.5px;color:var(--faint)">{{ m.sub }}</span></div>
    </div>
  </div>
</template>

<style scoped>
.mtc-ref:hover { color: var(--text); }
</style>
