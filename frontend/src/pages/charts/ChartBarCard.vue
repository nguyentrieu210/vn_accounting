<script setup>
// ChartBarCard — thẻ bar ngang top-5 (SVG-less, dùng div width %) cho trang Biểu đồ.
// bars: [{ label, val, pct (0..100), cl }]. Rỗng → empty-state gọn.
defineProps({
  title: { type: String, required: true },
  bars: { type: Array, default: () => [] },
  asOf: { type: String, default: '' }
})
</script>

<template>
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:15px 18px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:baseline;justify-content:space-between">
      <span style="font-size:13.5px;font-weight:600">{{ title }}</span>
      <span v-if="asOf" style="font-size:11px;color:var(--faint)">Số liệu tính đến {{ asOf }} ↻</span>
    </div>
    <div v-if="bars.length" style="display:flex;flex-direction:column;gap:11px;margin-top:14px">
      <div v-for="b in bars" :key="b.label">
        <div style="display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:4px">
          <span style="font-size:12px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1">{{ b.label }}</span>
          <span style="font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;flex:none">{{ b.val }}</span>
        </div>
        <div style="height:8px;border-radius:5px;background:var(--surface2);overflow:hidden">
          <div :style="{ width: b.pct + '%', height: '100%', borderRadius: '5px', background: b.cl }"></div>
        </div>
      </div>
    </div>
    <div v-else style="display:grid;place-items:center;min-height:120px">
      <span style="font-size:12.5px;color:var(--muted)">Chưa có phát sinh trong kỳ</span>
    </div>
  </div>
</template>
