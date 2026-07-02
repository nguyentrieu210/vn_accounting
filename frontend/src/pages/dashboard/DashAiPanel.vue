<script setup>
// DashAiPanel — panel Trợ lý AI 3 cột trong Dashboard, port từ design (dòng 259-277)
defineProps({
  items: { type: Array, required: true }, // [{ t, cl, br, txt }]
  asOf: { type: String, required: true }
})
defineEmits(['deep'])
</script>

<template>
  <div style="margin-top:14px;border-radius:11px;padding:1px;background:var(--ai-grad)">
    <div style="background:var(--surface);border-radius:10px;padding:15px 18px">
      <div style="display:flex;align-items:center;gap:9px">
        <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="url(#aigrad)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><defs><linearGradient id="aigrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7A5AF8"></stop><stop offset="1" stop-color="#1B4DFF"></stop></linearGradient></defs><path d="M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8zM16.5 2v3M18 3.5h-3"></path></svg>
        <span style="font-size:13.5px;font-weight:600;background:var(--ai-grad);-webkit-background-clip:text;background-clip:text;color:transparent">Trợ lý AI</span>
        <span style="font-size:11.5px;color:var(--faint)">Nhận định tự động theo dữ liệu đến {{ asOf }} — không tự bật popup, chỉ nằm tại đây</span>
        <div style="flex:1"></div>
        <button class="ai-deep" @click="$emit('deep')">Phân tích chuyên sâu →</button>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:0;margin-top:12px">
        <div v-for="a in items" :key="a.t" style="padding:2px 18px 2px 0;margin-right:18px" :style="{ borderRight: a.br }">
          <div style="font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.06em" :style="{ color: a.cl }">{{ a.t }}</div>
          <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:6px">{{ a.txt }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ai-deep{height:28px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:transparent;color:var(--text);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit}
.ai-deep:hover{border-color:var(--locked);color:var(--locked)}
</style>
