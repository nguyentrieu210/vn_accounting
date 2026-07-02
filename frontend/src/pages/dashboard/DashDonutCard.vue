<script setup>
// DashDonutCard — donut SVG thuần (doanh thu / chi phí theo khoản mục), port từ design (dòng 232-256)
defineProps({
  dn: { type: Object, required: true }, // { title, center, sub, segs: [{ cl, label, val, pctTxt, da, off, tip }] }
  asOf: { type: String, required: true }
})
</script>

<template>
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:15px 18px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:baseline;justify-content:space-between">
      <span style="font-size:13.5px;font-weight:600">{{ dn.title }}</span>
      <span style="font-size:11px;color:var(--faint)">Số liệu tính đến {{ asOf }} ↻</span>
    </div>
    <div style="display:flex;align-items:center;gap:20px;margin-top:10px">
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
        <text x="66" y="62" text-anchor="middle" font-size="17" font-weight="600" fill="var(--text)" font-family="Inter">{{ dn.center }}</text>
        <text x="66" y="78" text-anchor="middle" font-size="10" fill="var(--faint)" font-family="Inter">{{ dn.sub }}</text>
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
  </div>
</template>
