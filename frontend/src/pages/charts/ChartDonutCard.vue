<script setup>
// ChartDonutCard — donut SVG thuần (giá trị tồn theo kho...) cho trang Biểu đồ.
// dn: null → empty-state; ngược lại { center, segs: [{cl,label,val,pctTxt,da,off,tip}] }.
defineProps({
  title: { type: String, required: true },
  dn: { type: Object, default: null },
  asOf: { type: String, default: '' }
})
</script>

<template>
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:15px 18px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:baseline;justify-content:space-between">
      <span style="font-size:13.5px;font-weight:600">{{ title }}</span>
      <span v-if="asOf" style="font-size:11px;color:var(--faint)">Số liệu tính đến {{ asOf }} ↻</span>
    </div>
    <div v-if="dn" style="display:flex;align-items:center;gap:20px;margin-top:10px">
      <svg viewBox="0 0 132 132" width="128" height="128" style="flex:none">
        <circle cx="66" cy="66" r="52" fill="none" stroke="var(--surface2)" stroke-width="17"></circle>
        <circle
          v-for="sg in dn.segs"
          :key="sg.label"
          cx="66" cy="66" r="52" fill="none"
          :stroke="sg.cl" stroke-width="17"
          :stroke-dasharray="sg.da" :stroke-dashoffset="sg.off"
          transform="rotate(-90 66 66)"
        ><title>{{ sg.tip }}</title></circle>
        <text x="66" y="70" text-anchor="middle" font-size="15" font-weight="600" fill="var(--text)" font-family="Inter">{{ dn.center }}</text>
      </svg>
      <div style="flex:1;display:flex;flex-direction:column;gap:6px">
        <div v-for="sg in dn.segs" :key="sg.label" style="display:flex;align-items:center;gap:8px;font-size:12px">
          <span style="width:8px;height:8px;border-radius:2px;flex:none" :style="{ background: sg.cl }"></span>
          <span style="color:var(--muted);flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ sg.label }}</span>
          <span style="font-variant-numeric:tabular-nums;font-weight:500">{{ sg.val }}</span>
          <span style="color:var(--faint);font-variant-numeric:tabular-nums;width:32px;text-align:right">{{ sg.pctTxt }}</span>
        </div>
      </div>
    </div>
    <div v-else style="display:grid;place-items:center;min-height:120px">
      <span style="font-size:12.5px;color:var(--muted)">Chưa có phát sinh trong kỳ</span>
    </div>
  </div>
</template>
