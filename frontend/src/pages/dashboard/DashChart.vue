<script setup>
// DashChart — chart cột (doanh thu/chi phí) + đường (lợi nhuận) 12 tháng, SVG thuần
// port pixel-faithful từ design (dòng 184-207)
defineProps({
  chart: { type: Object, required: true }, // { chartTicks, chartBars, chartDots, chartLine }
  costColor: { type: String, required: true },
  asOf: { type: String, required: true },
  // Chú thích đơn vị thật (tỷ/triệu/nghìn đồng) theo độ lớn dữ liệu
  sub: { type: String, default: '12 tháng gần nhất · đơn vị: tỷ đồng' }
})
</script>

<template>
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px 18px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:6px">
      <div style="flex:1">
        <div style="font-size:14px;font-weight:600">Doanh thu — Chi phí — Lợi nhuận</div>
        <div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ sub }}</div>
      </div>
      <div style="display:flex;gap:12px;font-size:11.5px;color:var(--muted)">
        <span style="display:flex;align-items:center;gap:5px"><span style="width:8px;height:8px;border-radius:2px;background:var(--primary)"></span>Doanh thu</span>
        <span style="display:flex;align-items:center;gap:5px"><span style="width:8px;height:8px;border-radius:2px" :style="{ background: costColor }"></span>Chi phí</span>
        <span style="display:flex;align-items:center;gap:5px"><span style="width:10px;height:2px;border-radius:2px;background:var(--success)"></span>Lợi nhuận</span>
      </div>
      <span style="font-size:11px;color:var(--faint)">Số liệu tính đến {{ asOf }} ↻</span>
    </div>
    <svg viewBox="0 0 760 232" width="100%" style="display:block">
      <template v-for="t in chart.chartTicks" :key="'tick-' + t.label">
        <line x1="40" x2="756" :y1="t.y" :y2="t.y" stroke="var(--border)" stroke-width="1" :stroke-dasharray="t.dash"></line>
        <text x="34" :y="t.ty" text-anchor="end" font-size="10" fill="var(--faint)">{{ t.label }}</text>
      </template>
      <template v-for="b in chart.chartBars" :key="'bar-' + b.label">
        <rect :x="b.xr" :y="b.yr" width="13" :height="b.hr" rx="2.5" fill="var(--primary)" opacity=".92"><title>{{ b.tipR }}</title></rect>
        <rect :x="b.xc" :y="b.yc" width="13" :height="b.hc" rx="2.5" :fill="costColor" opacity=".55"><title>{{ b.tipC }}</title></rect>
        <text :x="b.lx" y="226" text-anchor="middle" font-size="10" fill="var(--faint)">{{ b.label }}</text>
      </template>
      <polyline :points="chart.chartLine" fill="none" stroke="var(--success)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polyline>
      <circle v-for="(d, i) in chart.chartDots" :key="'dot-' + i" :cx="d.x" :cy="d.y" r="2.6" fill="var(--surface)" stroke="var(--success)" stroke-width="1.8"><title>{{ d.tip }}</title></circle>
    </svg>
  </div>
</template>
