<template>
  <!-- Tab 3 — Nhật ký truy cập (Activity Log + Access Log của Frappe) -->
  <div>
    <div style="display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end;margin-bottom:12px">
      <div>
        <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Người dùng</label>
        <input v-model="logTab.user" placeholder="email — bỏ trống = tất cả" style="width:230px;height:32px;border:1px solid var(--border);border-radius:8px;padding:0 10px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
      </div>
      <div>
        <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Từ ngày</label>
        <input v-model="logTab.fromDate" type="date" style="height:32px;border:1px solid var(--border);border-radius:8px;padding:0 10px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
      </div>
      <div>
        <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Đến ngày</label>
        <input v-model="logTab.toDate" type="date" style="height:32px;border:1px solid var(--border);border-radius:8px;padding:0 10px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
      </div>
      <button class="btn-primary" :disabled="logTab.loading" @click="loadActivityLog" style="height:32px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ logTab.loading ? 'Đang tải…' : 'Lọc' }}</button>
      <span style="font-size:11.5px;color:var(--faint)">Gộp Activity Log (đăng nhập / thao tác) + Access Log (xuất file, in) — tối đa {{ logTab.limit }} dòng mới nhất</span>
    </div>

    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div v-if="logTab.loading" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tải nhật ký truy cập…</div>
      <div v-else-if="logTab.error" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--danger)">{{ logTab.error }}</div>
      <div v-else-if="!logTab.rows.length" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Không có dòng nhật ký nào khớp bộ lọc</div>
      <div v-else style="max-height:520px;overflow:auto">
        <table style="width:100%;border-collapse:collapse;font-size:12.5px">
          <thead>
            <tr style="background:var(--surface2);position:sticky;top:0">
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Thời gian</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Người dùng</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Thao tác</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Nội dung</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">IP</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in logTab.rows" :key="i" style="border-top:1px solid var(--border)">
              <td style="padding:8px 14px;white-space:nowrap;font-variant-numeric:tabular-nums;color:var(--muted)">{{ toDMYHM(r.time) }}</td>
              <td style="padding:8px 14px;white-space:nowrap;font-weight:500">{{ r.user }}</td>
              <td style="padding:8px 14px;white-space:nowrap">{{ r.operation }}</td>
              <td style="padding:8px 14px;max-width:380px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted)" :title="r.subject">{{ r.subject || '—' }}</td>
              <td style="padding:8px 14px;white-space:nowrap;color:var(--faint);font-variant-numeric:tabular-nums">{{ r.ip || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { logTab, loadActivityLog } from './adminStore.js'
import { toDMYHM } from '../gl/glUtil.js'

onMounted(() => {
  if (!logTab.rows.length) loadActivityLog()
})
</script>

<style scoped>
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
</style>
