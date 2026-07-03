<template>
  <!-- Tab 4 — Phục hồi chứng từ đã xóa (Deleted Document của Frappe, nhân bản MISA) -->
  <div>
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px">
      <div style="flex:1;font-size:12.5px;color:var(--faint)">Chứng từ / danh mục đã xóa được Frappe lưu lại — phục hồi sẽ tạo lại bản ghi ở trạng thái nháp</div>
      <button class="btn-ghost" :disabled="deletedTab.loading" @click="loadDeleted" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;font-family:inherit">Tải lại</button>
    </div>

    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div v-if="deletedTab.loading" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tải danh sách chứng từ đã xóa…</div>
      <div v-else-if="deletedTab.error" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--danger)">{{ deletedTab.error }}</div>
      <div v-else-if="!deletedTab.rows.length" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Chưa có chứng từ nào bị xóa — thùng rác trống</div>
      <div v-else style="max-height:520px;overflow:auto">
        <table style="width:100%;border-collapse:collapse;font-size:12.5px">
          <thead>
            <tr style="background:var(--surface2);position:sticky;top:0">
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Loại chứng từ</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Số chứng từ</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Người xóa</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Thời điểm xóa</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Trạng thái</th>
              <th style="padding:9px 14px"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in deletedTab.rows" :key="r.name" style="border-top:1px solid var(--border)">
              <td style="padding:9px 14px;white-space:nowrap;color:var(--muted)">{{ r.deleted_doctype }}</td>
              <td style="padding:9px 14px;white-space:nowrap;font-weight:500">{{ r.deleted_name }}</td>
              <td style="padding:9px 14px;white-space:nowrap;color:var(--muted)">{{ r.owner }}</td>
              <td style="padding:9px 14px;white-space:nowrap;color:var(--faint);font-variant-numeric:tabular-nums">{{ toDMYHM(r.creation) }}</td>
              <td style="padding:9px 14px;white-space:nowrap">
                <span v-if="r.restored" :title="'Đã phục hồi thành ' + (r.new_name || '')" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--success-soft);color:var(--success);font-size:11px;font-weight:600"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>Đã phục hồi{{ r.new_name ? ' → ' + r.new_name : '' }}</span>
                <span v-else style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:600"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>Đã xóa</span>
              </td>
              <td style="padding:9px 14px;text-align:right">
                <button v-if="!r.restored" class="btn-primary" :disabled="deletedTab.restoring !== ''" @click="restoreDeleted(r)" style="height:26px;padding:0 12px;border:none;border-radius:6px;background:var(--primary);color:#fff;font-size:11.5px;font-weight:600;cursor:pointer">{{ deletedTab.restoring === r.name ? 'Đang phục hồi…' : 'Phục hồi' }}</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { deletedTab, loadDeleted, restoreDeleted } from './adminStore.js'
import { toDMYHM } from '../gl/glUtil.js'

onMounted(() => {
  if (!deletedTab.rows.length) loadDeleted()
})
</script>

<style scoped>
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
</style>
