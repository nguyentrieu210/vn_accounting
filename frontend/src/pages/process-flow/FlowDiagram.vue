<script setup>
// FlowDiagram — sơ đồ node quy trình Bán/Mua (design dòng 1945-1960)
defineProps({
  nodes: { type: Array, required: true }, // { d, icBg, icCl, title, sub, subCl, arrow, onClick }
  ctaLabel: { type: String, required: true },
  legal: { type: String, default: '' }
})
defineEmits(['cta', 'import'])
</script>

<template>
  <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:12px">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:40px 26px;box-shadow:var(--shadow)">
      <div style="display:flex;align-items:center;justify-content:center;gap:12px;flex-wrap:wrap">
        <template v-for="n in nodes" :key="n.title">
          <button class="flow-node" style="display:flex;align-items:center;gap:11px;padding:13px 16px;border:1px solid var(--border);border-radius:12px;background:var(--surface);cursor:pointer;text-align:left;box-shadow:var(--shadow)" @click="n.onClick && n.onClick()">
            <div :style="{ background: n.icBg, color: n.icCl }" style="width:34px;height:34px;border-radius:9px;display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path :d="n.d"></path></svg></div>
            <div><div style="font-size:13.5px;font-weight:600;white-space:nowrap">{{ n.title }}</div><div :style="{ color: n.subCl }" style="font-size:11.5px;margin-top:2px;font-weight:500;white-space:nowrap">{{ n.sub }}</div></div>
          </button>
          <svg v-if="n.arrow" width="34" height="12" viewBox="0 0 34 12" style="flex:none"><path d="M1 6h27M24 2l5 4-5 4" stroke="var(--border2)" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"></path></svg>
        </template>
      </div>
      <div style="display:flex;justify-content:center;gap:8px;margin-top:26px">
        <button class="btn-primary" style="display:flex;align-items:center;gap:7px;height:34px;padding:0 15px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="$emit('cta')"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ ctaLabel }}</button>
        <button class="btn-outline" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer" @click="$emit('import')">Nhập từ Excel</button>
      </div>
    </div>
    <div style="text-align:center;font-size:11.5px;color:var(--faint)">{{ legal }}</div>
  </div>
</template>

<style scoped>
.flow-node:hover { border-color: var(--primary) !important; box-shadow: 0 0 0 3px var(--primary-ring) !important; }
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-outline:hover { border-color: var(--border2) !important; }
</style>
