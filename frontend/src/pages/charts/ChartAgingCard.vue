<script setup>
// ChartAgingCard — thẻ aging tuổi nợ 4 bucket (thanh ngang xếp chồng) cho trang Biểu đồ.
// ag: { total, isEmpty, segs: [{label, val, pct, w, cl}] }.
defineProps({
  title: { type: String, required: true },
  ag: { type: Object, required: true },
  asOf: { type: String, default: '' }
})
</script>

<template>
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:15px 18px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:baseline;justify-content:space-between">
      <span style="font-size:13.5px;font-weight:600">{{ title }}</span>
      <span style="font-size:12px;font-weight:600;font-variant-numeric:tabular-nums">{{ ag.total }}</span>
    </div>
    <template v-if="!ag.isEmpty">
      <!-- Thanh xếp chồng tỉ lệ -->
      <div style="display:flex;height:10px;border-radius:6px;overflow:hidden;margin-top:12px;background:var(--surface2)">
        <div
          v-for="sg in ag.segs"
          :key="sg.label"
          :style="{ width: sg.w + '%', height: '100%', background: sg.cl }"
        ><title>{{ sg.label }}</title></div>
      </div>
      <!-- Chú thích từng bucket -->
      <div style="display:flex;flex-direction:column;gap:7px;margin-top:12px">
        <div v-for="sg in ag.segs" :key="sg.label" style="display:flex;align-items:center;gap:8px;font-size:12px">
          <span style="width:8px;height:8px;border-radius:2px;flex:none" :style="{ background: sg.cl }"></span>
          <span style="color:var(--muted);flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ sg.label }}</span>
          <span style="font-variant-numeric:tabular-nums;font-weight:500">{{ sg.val }}</span>
          <span style="color:var(--faint);font-variant-numeric:tabular-nums;width:32px;text-align:right">{{ sg.pct }}%</span>
        </div>
      </div>
    </template>
    <div v-else style="display:grid;place-items:center;min-height:100px">
      <span style="font-size:12.5px;color:var(--muted)">Không có công nợ tồn đọng</span>
    </div>
  </div>
</template>
