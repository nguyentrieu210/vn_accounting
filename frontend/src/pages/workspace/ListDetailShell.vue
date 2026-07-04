<script setup>
// ListDetailShell — khung MASTER-DETAIL chuẩn MISA cho các màn danh sách chính.
// Học từ audit (docs/MISA_Tab_Structure_Audit.md): toolbar 1 hàng
//   [Thực hiện hàng loạt ▼ (khi có dòng check)] [Lọc kỳ ▼] … [Tìm] [Xuất Excel] [nút chính]
// và panel "Chi tiết" NGAY DƯỚI bảng khi click 1 dòng (collapsible, ~40% chiều cao).
//
// Wrapper THUẦN LAYOUT: nội dung toolbar / bảng / chi tiết do màn cha bơm qua slot,
// shell chỉ lo khung flex-column + panel dưới (thanh tiêu đề, nút thu gọn, nút đóng).
//
// Slots:
//   #toolbar — nội dung thanh công cụ (shell bọc sẵn padding + border-bottom;
//              cha tự đặt spacer flex:1 để chia trái/phải theo chuẩn MISA).
//   #table   — vùng bảng master (shell cho cuộn, chiếm toàn bộ phần còn lại).
//   #detail  — nội dung panel Chi tiết, hiện khi prop selectedRow truthy.
// Emits: select-row(null) khi người dùng đóng panel bằng nút ✕ trên thanh tiêu đề.
import { ref, watch } from 'vue'

const props = defineProps({
  // Dòng đang chọn (object hoặc name) — truthy thì hiện panel Chi tiết dưới bảng
  selectedRow: { type: [Object, String, Number], default: null },
  // Tiêu đề thanh panel Chi tiết (VD "Chi tiết chứng từ BH00012")
  detailTitle: { type: String, default: 'Chi tiết' }
})
const emit = defineEmits(['select-row'])

// Thu gọn panel (chỉ còn thanh tiêu đề) — tự mở lại khi chọn dòng khác
const collapsed = ref(false)
watch(
  () => props.selectedRow,
  (v) => {
    if (v) collapsed.value = false
  }
)
function closeDetail() {
  emit('select-row', null)
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column;min-height:0">
    <!-- Toolbar chuẩn MISA (1 hàng, cha bơm nội dung) -->
    <div
      v-if="$slots.toolbar"
      style="flex:none;display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);position:relative;z-index:30"
    >
      <slot name="toolbar" />
    </div>

    <!-- Vùng bảng master (cuộn riêng, chiếm phần còn lại) -->
    <div style="flex:1;min-height:0;overflow:auto">
      <slot name="table" />
    </div>

    <!-- Panel CHI TIẾT ngay dưới bảng (master-detail kiểu MISA) -->
    <div
      v-if="selectedRow"
      :style="{ height: collapsed ? 'auto' : '40%', minHeight: collapsed ? '0' : '230px' }"
      style="flex:none;display:flex;flex-direction:column;border-top:2px solid var(--primary);background:var(--surface);box-shadow:0 -4px 14px rgba(16,24,40,.08)"
    >
      <!-- Thanh tiêu đề panel: thu gọn + tên + đóng -->
      <div style="flex:none;display:flex;align-items:center;gap:8px;padding:6px 16px;border-bottom:1px solid var(--border);background:var(--surface2)">
        <button
          class="lds-gray"
          @click="collapsed = !collapsed"
          :title="collapsed ? 'Mở rộng panel chi tiết' : 'Thu gọn panel chi tiết'"
          style="display:grid;place-items:center;width:24px;height:24px;border:none;border-radius:6px;background:transparent;color:var(--muted);cursor:pointer"
        >
          <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" :style="{ transform: collapsed ? 'rotate(180deg)' : 'none', transition: 'transform .15s' }"><path d="M6 8l4 4 4-4"></path></svg>
        </button>
        <span style="font-size:12px;font-weight:600;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ detailTitle }}</span>
        <div style="flex:1"></div>
        <button
          class="lds-gray"
          @click="closeDetail"
          title="Đóng panel chi tiết"
          style="display:grid;place-items:center;width:24px;height:24px;border:none;border-radius:6px;background:transparent;color:var(--muted);cursor:pointer"
        >
          <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg>
        </button>
      </div>
      <!-- Nội dung chi tiết (ẩn khi thu gọn — giữ mounted để không nạp lại) -->
      <div v-show="!collapsed" style="flex:1;min-height:0;overflow:auto">
        <slot name="detail" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.lds-gray:hover { background: var(--gray-soft); color: var(--text); }
</style>
