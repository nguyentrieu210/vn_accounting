<script setup>
// SettingsNav — trục dọc nhóm thiết lập (design dòng 2387-2394)
defineProps({
  secs: { type: Array, required: true }, // { k, label, d }
  active: { type: String, required: true }
})
defineEmits(['select'])
</script>

<template>
  <div style="width:230px;flex:none;border-right:1px solid var(--border);overflow-y:auto;background:var(--surface);padding:10px 8px 24px">
    <button
      v-for="s in secs"
      :key="s.k"
      class="cfg-sec"
      :style="{ background: active === s.k ? 'var(--primary-soft)' : 'transparent', '--hbg': active === s.k ? 'var(--primary-soft)' : 'var(--surface2)' }"
      style="display:flex;align-items:center;gap:9px;width:100%;padding:8px 10px;border:none;border-radius:7px;cursor:pointer;text-align:left"
      @click="$emit('select', s.k)"
    >
      <svg viewBox="0 0 20 20" width="15" height="15" :style="{ color: active === s.k ? 'var(--primary)' : 'var(--faint)' }" style="flex:none" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path :d="s.d"></path></svg>
      <span :style="{ fontWeight: active === s.k ? 600 : 500 }" style="flex:1;font-size:12.5px;color:var(--text)">{{ s.label }}</span>
    </button>
  </div>
</template>

<style scoped>
.cfg-sec:hover { background: var(--hbg) !important; }
</style>
