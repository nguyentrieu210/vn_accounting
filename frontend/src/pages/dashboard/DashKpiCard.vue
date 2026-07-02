<script setup>
// DashKpiCard — 1 KPI card + sparkline, port pixel-faithful từ design (dòng 171-180)
defineProps({ k: { type: Object, required: true } })
</script>

<template>
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px 16px 12px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:center;justify-content:space-between">
      <span style="font-size:12.5px;font-weight:500;color:var(--muted)">{{ k.label }}</span>
      <span style="font-size:11px;font-weight:600;padding:2px 7px;border-radius:99px" :style="{ color: k.dCl, background: k.dBg }">{{ k.dTxt }}</span>
    </div>
    <div style="font-size:23px;font-weight:600;letter-spacing:-.02em;margin-top:7px;font-variant-numeric:tabular-nums">{{ k.value }}</div>
    <div style="display:flex;align-items:flex-end;justify-content:space-between;gap:10px;margin-top:6px">
      <span style="font-size:11.5px;color:var(--faint)">{{ k.note }}</span>
      <svg viewBox="0 0 88 30" width="88" height="30" style="flex:none">
        <polyline :points="k.pts" fill="none" :stroke="k.sCl" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"></polyline>
        <circle :cx="k.dx" :cy="k.dy" r="2.4" :fill="k.sCl"></circle>
      </svg>
    </div>
  </div>
</template>
