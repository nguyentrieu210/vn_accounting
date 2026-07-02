<script setup>
// ReportListPanel — cột trái Trung tâm báo cáo (port design dòng 1251-1265)
defineProps({
  groups: { type: Array, required: true }, // [{name, star, items:[{code,name,report?}]}]
  selected: { type: String, default: '' },
  favs: { type: Object, required: true },
  q: { type: String, default: '' },
  noResult: { type: Boolean, default: false }
})
const emit = defineEmits(['select', 'star'])
</script>

<template>
  <div style="width:348px;flex:none;border-right:1px solid var(--border);overflow-y:auto;background:var(--surface);padding:12px 10px 24px">
    <template v-for="g in groups" :key="g.name">
      <div style="font-size:10.5px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.06em;padding:11px 10px 5px;display:flex;align-items:center;gap:6px">
        <svg v-if="g.star" viewBox="0 0 20 20" width="12" height="12" fill="var(--warning)" stroke="var(--warning)" stroke-width="1"><path d="M10 2.5l2.3 4.9 5.2.7-3.8 3.7.9 5.2-4.6-2.5-4.6 2.5.9-5.2L2.5 8.1l5.2-.7z"></path></svg>{{ g.name }}
      </div>
      <button
        v-for="i in g.items"
        :key="g.name + ':' + i.code"
        class="bc-item"
        :class="{ active: i.code === selected }"
        @click="emit('select', i)"
        :style="{
          display: 'flex', alignItems: 'center', gap: '9px', width: '100%', padding: '7px 10px',
          border: 'none', borderRadius: '8px',
          background: i.code === selected ? 'var(--primary-soft)' : 'transparent',
          cursor: i.report ? 'pointer' : 'default',
          textAlign: 'left',
          opacity: i.report ? 1 : 0.55
        }"
      >
        <span :style="{
          fontSize: '10.5px', fontWeight: 600,
          color: i.code === selected ? 'var(--primary)' : 'var(--muted)',
          background: i.code === selected ? 'transparent' : 'var(--surface2)',
          border: '1px solid ' + (i.code === selected ? 'var(--primary)' : 'var(--border)'),
          borderRadius: '5px', padding: '2px 6px', flex: 'none', minWidth: '60px',
          textAlign: 'center', fontVariantNumeric: 'tabular-nums'
        }">{{ i.code }}</span>
        <span :style="{ flex: 1, fontSize: '12.5px', color: 'var(--text)', fontWeight: i.code === selected ? 600 : 400, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }">{{ i.name }}</span>
        <span v-if="!i.report" style="font-size:10px;color:var(--faint);border:1px solid var(--border);border-radius:99px;padding:1px 7px;flex:none;white-space:nowrap">sắp có</span>
        <span
          class="bc-star"
          title="Yêu thích"
          @click.stop="emit('star', i.code)"
          :style="{ color: favs[i.code] ? 'var(--warning)' : 'var(--faint)', display: 'grid', placeItems: 'center', width: '20px', height: '20px', borderRadius: '5px', cursor: 'pointer' }"
        ><svg viewBox="0 0 20 20" width="13" height="13" :fill="favs[i.code] ? 'var(--warning)' : 'none'" stroke="currentColor" stroke-width="1.4"><path d="M10 2.5l2.3 4.9 5.2.7-3.8 3.7.9 5.2-4.6-2.5-4.6 2.5.9-5.2L2.5 8.1l5.2-.7z"></path></svg></span>
      </button>
    </template>
    <div v-if="noResult" style="padding:30px 16px;text-align:center;color:var(--faint);font-size:12.5px">Không có báo cáo khớp "{{ q }}"</div>
  </div>
</template>

<style scoped>
/* style-hover từ design → class :hover */
.bc-item:hover { background: var(--surface2) !important; }
.bc-item.active:hover { background: var(--primary-soft) !important; }
.bc-star:hover { background: var(--gray-soft); }
</style>
