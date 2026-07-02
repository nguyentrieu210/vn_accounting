<template>
  <!-- Sidebar vai trò — port từ design (dòng 1625-1634) -->
  <div style="width:236px;flex:none;border-right:1px solid var(--border);overflow-y:auto;background:var(--surface);padding:10px 8px 24px">
    <div style="font-size:10.5px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.06em;padding:4px 10px 6px">Vai trò {{ pickHint }}</div>
    <button
      v-for="r in roles"
      :key="r.name"
      class="role-btn"
      :style="{ background: r.bg, '--hbg': r.hbg }"
      style="display:flex;align-items:center;gap:8px;width:100%;padding:7px 10px;border:none;border-radius:7px;cursor:pointer;text-align:left;font-family:inherit"
      @click="$emit('pick', r.name)"
    >
      <span :style="{ background: r.dot }" style="width:8px;height:8px;border-radius:3px;flex:none"></span>
      <span :style="{ fontWeight: r.fw }" style="flex:1;font-size:12.5px;color:var(--text)">{{ r.name }}</span>
      <span :style="{ color: r.tagCl }" style="font-size:10px;font-weight:700">{{ r.tag }}</span>
    </button>
  </div>
</template>

<script setup>
defineProps({
  roles: { type: Array, default: () => [] },
  pickHint: { type: String, default: '' }
})
defineEmits(['pick'])
</script>

<style scoped>
.role-btn:hover { background: var(--hbg) !important; }
</style>
