<script setup>
// OpeningItemCard.vue — card 1 mục số dư ban đầu: icon + trạng thái + 3 cách nhập
// Port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1560-1571)
defineProps({
  item: { type: Object, required: true } // { name, sub, d, st, stBg, stCl, icBg, icCl, hasPrevYear }
})
const emit = defineEmits(['tay', 'excel', 'nam-truoc'])
</script>

<template>
  <div style="display:flex;align-items:center;gap:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px 14px;box-shadow:var(--shadow)">
    <div :style="{ width: '34px', height: '34px', borderRadius: '9px', background: item.icBg, color: item.icCl, display: 'grid', placeItems: 'center', flex: 'none' }"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path :d="item.d"></path></svg></div>
    <div style="flex:1;min-width:0">
      <div style="display:flex;align-items:center;gap:8px"><span style="font-size:13px;font-weight:600">{{ item.name }}</span><span :style="{ display: 'inline-flex', alignItems: 'center', gap: '5px', height: '19px', padding: '0 8px', borderRadius: '99px', background: item.stBg, color: item.stCl, fontSize: '10.5px', fontWeight: 600 }"><span style="width:5px;height:5px;border-radius:99px;background:currentColor"></span>{{ item.st }}</span></div>
      <div style="font-size:11.5px;color:var(--faint);margin-top:2px;font-variant-numeric:tabular-nums">{{ item.sub }}</div>
    </div>
    <div style="display:flex;gap:4px;flex:none">
      <button class="op-btn" title="Nhập thủ công" @click="emit('tay')" style="height:26px;padding:0 9px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--muted);font-size:11.5px;font-weight:500;cursor:pointer">Nhập tay</button>
      <button class="op-btn" title="Nhập từ Excel" @click="emit('excel')" style="height:26px;padding:0 9px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--muted);font-size:11.5px;font-weight:500;cursor:pointer">Excel</button>
      <button
        class="op-btn"
        :disabled="!item.hasPrevYear"
        :title="item.hasPrevYear ? 'Chuyển số dư từ dữ liệu năm trước' : 'Chưa kết nối chuyển số dư năm trước — chưa có kỳ kế toán trước / chưa có hạ tầng kết chuyển'"
        @click="item.hasPrevYear && emit('nam-truoc')"
        :style="{ height: '26px', padding: '0 9px', border: '1px solid var(--border)', borderRadius: '6px', background: item.hasPrevYear ? 'var(--surface)' : 'var(--surface2)', color: item.hasPrevYear ? 'var(--muted)' : 'var(--faint)', fontSize: '11.5px', fontWeight: 500, cursor: item.hasPrevYear ? 'pointer' : 'not-allowed' }"
      >Từ năm trước</button>
    </div>
  </div>
</template>

<style scoped>
.op-btn:not(:disabled):hover { color: var(--primary); border-color: var(--primary); }
</style>
