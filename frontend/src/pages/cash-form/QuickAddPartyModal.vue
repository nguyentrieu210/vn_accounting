<script setup>
// QuickAddPartyModal.vue — mini-form F9 thêm nhanh Khách hàng/Nhà cung cấp
// (insertDoc thật, không rời form). Cùng ngôn ngữ hình ảnh dialog của design
// (khung 400px, popIn, 2 nút phải) — design chỉ có toast nên modal này theo idiom modal LeaveModal.
import { computed } from 'vue'
import { state, quickAddSave, closeQuickAdd } from './voucherFormStore'

const label = computed(() => (state.mode === 'pt' ? 'khách hàng' : 'nhà cung cấp'))
</script>

<template>
  <div v-if="state.quickAdd" style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease" @click.self="closeQuickAdd">
    <div style="width:400px;background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);padding:20px;animation:popIn .15s ease" @click.stop>
      <div style="font-size:14.5px;font-weight:600">Thêm nhanh {{ label }}</div>
      <div style="font-size:12.5px;color:var(--muted);line-height:1.55;margin-top:5px">Tạo {{ label }} mới ngay trên form — mã do hệ thống tự cấp, bổ sung chi tiết sau ở Danh mục.</div>
      <div style="margin-top:14px">
        <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Tên {{ label }}</label>
        <input
          :value="state.quickAdd.name"
          class="inp-focus"
          :placeholder="'VD: ' + (state.mode === 'pt' ? 'Công ty TNHH An Phát' : 'Văn phòng phẩm Á Châu')"
          style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"
          @input="state.quickAdd.name = $event.target.value"
          @keydown.enter.prevent="quickAddSave"
        >
      </div>
      <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px">
        <button class="btn-stay" style="height:32px;padding:0 13px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer" @click="closeQuickAdd">Hủy</button>
        <button class="btn-save" :disabled="state.quickAdd.saving" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="quickAddSave">{{ state.quickAdd.saving ? 'Đang thêm…' : 'Thêm vào danh mục' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.btn-stay:hover { border-color: var(--border2); }
.btn-save:hover { background: var(--primary-h); }
.inp-focus:focus { border-color: var(--primary) !important; box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
