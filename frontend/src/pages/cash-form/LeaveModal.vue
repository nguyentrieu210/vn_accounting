<script setup>
// LeaveModal.vue — dialog rời form 3 nút (port design dòng 797-810)
import { state, meta, leaveDiscard, leaveSave } from './voucherFormStore'
</script>

<template>
  <div v-if="state.leaveModal" style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease">
    <div style="width:400px;background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);padding:20px;animation:popIn .15s ease">
      <div style="font-size:14.5px;font-weight:600">{{ meta.title }} {{ state.so || '(chưa cất)' }} có thay đổi chưa cất</div>
      <div style="font-size:12.5px;color:var(--muted);line-height:1.55;margin-top:5px">Bạn muốn làm gì với dữ liệu đang nhập dở? Ba lựa chọn rõ nghĩa — không còn "Có/Không" mơ hồ.</div>
      <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px">
        <button class="btn-stay" style="height:32px;padding:0 13px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer" @click="state.leaveModal = false">Tiếp tục sửa</button>
        <button class="btn-discard" style="height:32px;padding:0 13px;border:1px solid var(--danger);border-radius:7px;background:transparent;color:var(--danger);font-size:12.5px;font-weight:600;cursor:pointer" @click="leaveDiscard">Bỏ thay đổi</button>
        <button class="btn-save" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="leaveSave">Cất</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.btn-stay:hover { border-color: var(--border2); }
.btn-discard:hover { background: var(--danger-soft); }
.btn-save:hover { background: var(--primary-h); }
</style>
