<script setup>
// FlowSidebar — Danh mục liên quan + Báo cáo hay dùng (design dòng 1962-1987)
// cats: hỗ trợ CẢ chuỗi (back-compat) LẪN object { label, route } (điều hướng thật).
defineProps({
  cats: { type: Array, required: true }, // string[] hoặc { label, route }[]
  reps: { type: Array, required: true } // { code, name }[]
})
defineEmits(['cat', 'rep', 'all-reps'])
// nhãn hiển thị: object → .label, string → chính nó
function catLabel(c) {
  return c && typeof c === 'object' ? c.label : c
}
</script>

<template>
  <div style="width:288px;flex:none;display:flex;flex-direction:column;gap:12px">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 15px;box-shadow:var(--shadow)">
      <div style="font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;font-size:11px">Danh mục liên quan</div>
      <div style="display:flex;flex-direction:column;gap:2px;margin-top:8px">
        <button
          v-for="(c, ci) in cats"
          :key="catLabel(c) + ':' + ci"
          class="side-item"
          style="display:flex;align-items:center;gap:9px;width:100%;padding:7px 8px;border:none;border-radius:7px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left"
          @click="$emit('cat', c)"
        >
          <svg viewBox="0 0 20 20" width="14" height="14" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 5.2a1.5 1.5 0 011.5-1.5h4L10 6h6a1.5 1.5 0 011.5 1.5v7.3a1.5 1.5 0 01-1.5 1.5H4a1.5 1.5 0 01-1.5-1.5z"></path></svg>
          <span style="flex:1">{{ catLabel(c) }}</span>
          <svg viewBox="0 0 20 20" width="13" height="13" style="color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 6l4 4-4 4"></path></svg>
        </button>
      </div>
    </div>
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 15px;box-shadow:var(--shadow)">
      <div style="font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;font-size:11px">Báo cáo hay dùng</div>
      <div style="display:flex;flex-direction:column;gap:2px;margin-top:8px">
        <button
          v-for="r in reps"
          :key="r.code"
          class="side-item"
          style="display:flex;align-items:center;gap:9px;width:100%;padding:7px 8px;border:none;border-radius:7px;background:transparent;cursor:pointer;text-align:left"
          @click="$emit('rep', r)"
        >
          <span style="font-size:10.5px;font-weight:600;color:var(--muted);background:var(--surface2);border:1px solid var(--border);border-radius:5px;padding:2px 6px;flex:none;font-variant-numeric:tabular-nums">{{ r.code }}</span>
          <span style="flex:1;font-size:12.5px;color:var(--text)">{{ r.name }}</span>
        </button>
      </div>
      <button class="all-reps" style="margin-top:8px;border:none;background:transparent;color:var(--primary);font-size:12px;font-weight:600;cursor:pointer;padding:2px 8px" @click="$emit('all-reps')">Tất cả báo cáo →</button>
    </div>
  </div>
</template>

<style scoped>
.side-item:hover { background: var(--surface2); }
.all-reps:hover { text-decoration: underline; }
</style>
