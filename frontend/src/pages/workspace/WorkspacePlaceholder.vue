<script setup>
// WorkspacePlaceholder — empty-state TRUNG THỰC cho các tab chứng từ đã có trong cấu trúc
// MISA nhưng backend chưa dựng riêng (Hợp đồng, Tự động hạch toán HĐ, Giảm giá...).
// KHÔNG toast giả, KHÔNG khóa: hiện mô tả nghiệp vụ + shortcut sang luồng gần nhất.
defineProps({
  title: { type: String, default: '' },
  desc: { type: String, default: '' },
  wip: { type: String, default: '' }, // ghi chú giới hạn TRUNG THỰC (vd "Cần kết nối <đối tác> — chưa tích hợp")
  ctas: { type: Array, default: () => [] } // [{ label, to }]
})
const emit = defineEmits(['go'])
</script>

<template>
  <div style="display:grid;place-items:center;min-height:360px;padding:40px 20px">
    <div style="text-align:center;max-width:460px">
      <div style="width:54px;height:54px;border-radius:14px;background:var(--surface);border:1px solid var(--border);display:grid;place-items:center;margin:0 auto 16px;color:var(--faint)">
        <svg viewBox="0 0 20 20" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3 3V17.5H5zM12 2.5v3h3M7.5 9h5M7.5 12h5"></path></svg>
      </div>
      <div style="font-size:16px;font-weight:600;letter-spacing:-.01em">{{ title }}</div>
      <div style="font-size:12.5px;color:var(--muted);line-height:1.65;margin-top:8px">{{ desc }}</div>
      <div v-if="wip" style="display:inline-block;margin-top:12px;font-size:11px;color:var(--warning);background:var(--warning-soft);border-radius:6px;padding:4px 10px">{{ wip }}</div>
      <div v-if="ctas.length" style="display:flex;gap:8px;justify-content:center;margin-top:18px;flex-wrap:wrap">
        <button
          v-for="(c, i) in ctas"
          :key="i"
          @click="emit('go', c.to)"
          :style="{
            background: i === 0 ? 'var(--primary)' : 'var(--surface)',
            color: i === 0 ? '#fff' : 'var(--text)',
            border: i === 0 ? 'none' : '1px solid var(--border)'
          }"
          style="height:34px;padding:0 16px;border-radius:8px;font-size:13px;font-weight:600;cursor:pointer;font-family:inherit"
        >{{ c.label }}</button>
      </div>
    </div>
  </div>
</template>
