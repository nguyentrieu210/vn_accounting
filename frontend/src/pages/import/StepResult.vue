<template>
  <!-- Bước 4: Kết quả — port từ design (dòng 1793-1806). Số liệu thật từ do_import / undo_import. -->
  <div style="text-align:center;padding:34px 20px 10px">
    <div :style="{ background: iconBg, color: iconCl }" style="width:54px;height:54px;border-radius:99px;display:grid;place-items:center;margin:0 auto 14px">
      <svg v-if="!undone" viewBox="0 0 20 20" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
      <svg v-else viewBox="0 0 20 20" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h9a4 4 0 010 8H7M4 8l3-3M4 8l3 3"></path></svg>
    </div>

    <template v-if="!undone">
      <div style="font-size:17px;font-weight:600;letter-spacing:-.01em">Đã nhập {{ okN }} bản ghi {{ dtLabel }}</div>
      <div style="font-size:12.5px;color:var(--muted);margin-top:5px">{{ resultSub }}</div>
    </template>
    <template v-else>
      <div style="font-size:17px;font-weight:600;letter-spacing:-.01em">Đã hoàn tác đợt nhập — xóa {{ undoDeleted }} bản ghi</div>
      <div style="font-size:12.5px;color:var(--muted);margin-top:5px">Đợt nhập {{ dtLabel }} vừa rồi đã được gỡ khỏi hệ thống.</div>
    </template>

    <!-- Danh sách dòng lỗi (nếu có) -->
    <div v-if="failed.length" style="max-width:620px;margin:16px auto 0;text-align:left;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
      <div style="padding:9px 14px;background:var(--danger-soft);color:var(--danger);font-size:12px;font-weight:600;border-bottom:1px solid var(--border)">{{ failed.length }} dòng lỗi bị bỏ qua</div>
      <div style="max-height:180px;overflow:auto">
        <div v-for="f in failed" :key="f.row_no" style="display:flex;gap:10px;padding:7px 14px;border-bottom:1px solid var(--border);font-size:12px">
          <span style="flex:none;color:var(--danger);font-weight:600;font-variant-numeric:tabular-nums">#{{ f.row_no }}</span>
          <span style="flex:1;color:var(--text);line-height:1.5">{{ f.error }}</span>
        </div>
      </div>
    </div>

    <div style="display:flex;justify-content:center;gap:8px;margin-top:18px;flex-wrap:wrap">
      <button v-if="failed.length" class="btn-ghost" @click="$emit('download-err')" style="height:32px;padding:0 13px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit">Tải file dòng lỗi (.csv)</button>
      <button v-if="createdN > 0 && !undone" class="btn-danger" :disabled="undoing" @click="$emit('undo')" style="height:32px;padding:0 13px;border:1px solid var(--danger);border-radius:7px;background:transparent;color:var(--danger);font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit">{{ undoing ? 'Đang hoàn tác…' : 'Hoàn tác đợt nhập này' }}</button>
      <button class="btn-primary" @click="$emit('go-list')" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit">Xem danh sách →</button>
    </div>
    <div v-if="!undone" style="font-size:11.5px;color:var(--faint);margin-top:16px">Bản ghi được gắn dấu vết đợt nhập để có thể hoàn tác. Chỉ hoàn tác được khi chưa có chứng từ khác liên kết.</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  dtLabel: { type: String, default: '' },
  createdN: { type: Number, default: 0 },
  updatedN: { type: Number, default: 0 },
  failed: { type: Array, default: () => [] }, // [{row_no, error}]
  undone: { type: Boolean, default: false },
  undoing: { type: Boolean, default: false },
  undoDeleted: { type: Number, default: 0 }
})
defineEmits(['download-err', 'undo', 'go-list'])

const okN = computed(() => props.createdN + props.updatedN)
const iconBg = computed(() => (props.undone ? 'var(--gray-soft)' : 'var(--success-soft)'))
const iconCl = computed(() => (props.undone ? 'var(--muted)' : 'var(--success)'))
const resultSub = computed(() => {
  const parts = []
  if (props.createdN) parts.push(`${props.createdN} thêm mới`)
  if (props.updatedN) parts.push(`${props.updatedN} cập nhật`)
  if (props.failed.length) parts.push(`${props.failed.length} dòng lỗi bị bỏ qua`)
  return parts.length ? parts.join(' · ') : 'Không có bản ghi nào được ghi'
})
</script>

<style scoped>
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.btn-danger:not(:disabled):hover { background: var(--danger-soft) !important; }
.btn-danger:disabled { opacity: .6; cursor: default; }
.btn-primary:hover { background: var(--primary-h) !important; }
</style>
