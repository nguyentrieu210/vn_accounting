<script setup>
// GmGuideBlock — card hướng dẫn nghiệp vụ TRUNG THỰC cho các tab MISA mà thao tác
// thực hiện qua modal / màn khác (Kiểm kê kho, Ghi tăng TSCĐ, Đánh giá lại, Hạch toán
// chi phí lương...). KHÔNG toast giả: title + desc + note pháp lý/nghiệp vụ, nút hành
// động do trang cha truyền vào qua slot (giữ nguyên handler modal/store hiện có).
defineProps({
  title: { type: String, default: '' },
  desc: { type: String, default: '' },
  note: { type: String, default: '' } // ghi chú nghiệp vụ (bút toán, nơi xem kết quả...)
})
</script>

<template>
  <div style="max-width:760px;margin:28px auto 0;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);padding:26px 30px">
    <div style="display:flex;align-items:flex-start;gap:14px">
      <div style="width:44px;height:44px;flex:none;border-radius:12px;background:var(--surface2);display:grid;place-items:center;color:var(--faint)">
        <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3 3V17.5H5zM12 2.5v3h3M7.5 9h5M7.5 12h5"></path></svg>
      </div>
      <div style="min-width:0">
        <div style="font-size:15.5px;font-weight:600;letter-spacing:-.01em">{{ title }}</div>
        <div style="font-size:12.5px;color:var(--muted);line-height:1.7;margin-top:6px">{{ desc }}</div>
      </div>
    </div>
    <div v-if="note" style="margin-top:14px;font-size:12px;color:var(--muted);background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:10px 12px;line-height:1.65">{{ note }}</div>
    <div style="display:flex;gap:8px;margin-top:16px;flex-wrap:wrap">
      <slot />
    </div>
  </div>
</template>
