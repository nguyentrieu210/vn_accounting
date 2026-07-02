<script setup>
// DashAgingCard — aging nợ (phải thu / phải trả) progress bar, port từ design (dòng 209-227)
defineProps({
  ag: { type: Object, required: true }, // { title, total, segs: [{ label, val, pct, w, cl }] }
  asOf: { type: String, required: true }
})
</script>

<template>
  <div style="flex:1;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:15px 16px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:baseline;justify-content:space-between">
      <span style="font-size:13.5px;font-weight:600">{{ ag.title }}</span>
      <span style="font-size:11px;color:var(--faint)">{{ asOf }} ↻</span>
    </div>
    <div style="font-size:19px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.01em;margin-top:6px">{{ ag.total }}</div>
    <!-- Empty-state thật: không có hóa đơn còn nợ -->
    <div v-if="ag.isEmpty" style="display:grid;place-items:center;padding:18px 0 10px">
      <span style="font-size:12px;color:var(--muted)">Không có công nợ tồn đọng — toàn bộ hóa đơn đã tất toán.</span>
    </div>
    <template v-else>
      <div style="display:flex;height:8px;border-radius:99px;overflow:hidden;margin-top:9px;gap:2px">
        <div v-for="sg in ag.segs" :key="sg.label" :style="{ width: sg.w + '%', background: sg.cl }" :title="sg.label"></div>
      </div>
      <div style="display:flex;flex-direction:column;gap:5px;margin-top:10px">
        <div v-for="sg in ag.segs" :key="sg.label" style="display:flex;align-items:center;gap:7px;font-size:12px">
          <span style="width:7px;height:7px;border-radius:2px;flex:none" :style="{ background: sg.cl }"></span>
          <span style="color:var(--muted);flex:1">{{ sg.label }}</span>
          <span style="font-variant-numeric:tabular-nums;font-weight:500">{{ sg.val }}</span>
          <span style="color:var(--faint);font-variant-numeric:tabular-nums;width:34px;text-align:right">{{ sg.pct }}</span>
        </div>
      </div>
    </template>
  </div>
</template>
