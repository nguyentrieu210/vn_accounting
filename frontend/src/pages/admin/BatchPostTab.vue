<template>
  <!-- Tab 2 — Ghi sổ / Bỏ ghi theo lô (nhân bản MISA Tiện ích Ghi sổ/Bỏ ghi sổ theo lô) -->
  <div>
    <div style="font-size:12.5px;color:var(--faint);margin-bottom:12px">Ghi sổ hoặc bỏ ghi hàng loạt chứng từ theo kỳ — từng chứng từ chạy độc lập, chứng từ bị khóa sổ / lỗi nghiệp vụ sẽ báo riêng, không kéo cả lô</div>

    <!-- Bộ lọc kỳ + phân hệ -->
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:14px 16px">
      <div style="display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end">
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Thao tác</label>
          <div style="display:inline-flex;border:1px solid var(--border);border-radius:8px;overflow:hidden">
            <button @click="setMode('submit')" :style="modeBtn('submit')" style="height:32px;padding:0 14px;border:none;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit">Ghi sổ (chứng từ nháp)</button>
            <button @click="setMode('cancel')" :style="modeBtn('cancel')" style="height:32px;padding:0 14px;border:none;border-left:1px solid var(--border);font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit">Bỏ ghi (đã ghi sổ)</button>
          </div>
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Từ ngày</label>
          <input v-model="batchTab.fromDate" type="date" style="height:32px;border:1px solid var(--border);border-radius:8px;padding:0 10px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Đến ngày</label>
          <input v-model="batchTab.toDate" type="date" style="height:32px;border:1px solid var(--border);border-radius:8px;padding:0 10px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
        </div>
        <button class="btn-primary" :disabled="batchTab.listLoading" @click="loadBatchVouchers" style="height:32px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ batchTab.listLoading ? 'Đang lấy…' : 'Lấy chứng từ' }}</button>
      </div>

      <div style="margin-top:12px">
        <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:6px">Phân hệ</label>
        <div v-if="batchTab.groupsLoading" style="font-size:12px;color:var(--faint)">Đang tải danh sách phân hệ…</div>
        <div v-else-if="batchTab.groupsError" style="font-size:12px;color:var(--danger)">{{ batchTab.groupsError }}</div>
        <div v-else style="display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:5px 14px">
          <label v-for="g in batchTab.groups" :key="g.label" style="display:flex;align-items:center;gap:7px;font-size:12.5px;cursor:pointer">
            <input type="checkbox" v-model="batchTab.checked[g.label]" style="accent-color:var(--primary)">
            <span>{{ g.label }}</span>
          </label>
        </div>
      </div>
    </div>

    <!-- Danh sách chứng từ -->
    <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div style="display:flex;align-items:center;gap:10px;padding:11px 16px;border-bottom:1px solid var(--border)">
        <span style="font-size:13px;font-weight:600">Chứng từ trong kỳ</span>
        <span v-if="batchTab.rows.length" style="font-size:11.5px;color:var(--faint)">{{ selCount }}/{{ batchTab.rows.length }} chứng từ được chọn<template v-if="batchTab.truncated"> · tổng {{ batchTab.total }} CT — chỉ hiện 200 đầu, chia nhỏ kỳ để xử lý hết</template></span>
        <span style="flex:1"></span>
        <button v-if="batchTab.rows.length" class="btn-ghost" @click="toggleAll" style="height:28px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:11.5px;font-weight:600;cursor:pointer;font-family:inherit">{{ allSelected ? 'Bỏ chọn tất cả' : 'Chọn tất cả' }}</button>
        <button v-if="batchTab.rows.length" class="btn-primary" :disabled="batchTab.running || !selCount" @click="runBatch" :style="{ background: batchTab.mode === 'submit' ? 'var(--primary)' : 'var(--danger)' }" style="height:28px;padding:0 14px;border:none;border-radius:7px;color:#fff;font-size:11.5px;font-weight:600;cursor:pointer">{{ batchTab.running ? 'Đang xử lý…' : batchTab.mode === 'submit' ? 'Ghi sổ ' + selCount + ' CT' : 'Bỏ ghi ' + selCount + ' CT' }}</button>
      </div>

      <div v-if="batchTab.listLoading" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Đang lấy chứng từ theo kỳ…</div>
      <div v-else-if="batchTab.listError" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--danger)">{{ batchTab.listError }}</div>
      <div v-else-if="!batchTab.rows.length" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Chọn kỳ + phân hệ rồi bấm "Lấy chứng từ" — chỉ hiện chứng từ {{ batchTab.mode === 'submit' ? 'nháp' : 'đã ghi sổ' }}</div>
      <div v-else style="max-height:420px;overflow:auto">
        <table style="width:100%;border-collapse:collapse;font-size:12.5px">
          <tbody>
            <tr v-for="r in batchTab.rows" :key="r.doctype + r.name" style="border-top:1px solid var(--border)">
              <td style="padding:8px 14px;width:34px"><input type="checkbox" v-model="r._sel" style="accent-color:var(--primary)"></td>
              <td style="padding:8px 6px;white-space:nowrap;font-weight:500">{{ r.name }}</td>
              <td style="padding:8px 14px;color:var(--muted);white-space:nowrap">{{ r.doctype }}</td>
              <td style="padding:8px 14px;color:var(--faint);white-space:nowrap;font-variant-numeric:tabular-nums">{{ toDMY(r.date) }}</td>
              <td style="padding:8px 14px;text-align:right">
                <template v-if="resultOf(r)">
                  <span v-if="resultOf(r).ok" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--success-soft);color:var(--success);font-size:11px;font-weight:600"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ batchTab.mode === 'submit' ? 'Đã ghi sổ' : 'Đã bỏ ghi' }}</span>
                  <span v-else :title="resultOf(r).error" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--danger-soft);color:var(--danger);font-size:11px;font-weight:600;max-width:340px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"><span style="width:6px;height:6px;border-radius:99px;background:currentColor;flex:none"></span>{{ resultOf(r).error }}</span>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Bảng kết quả lượt chạy gần nhất -->
    <div v-if="batchTab.result" style="margin-top:12px;font-size:12.5px;color:var(--muted)">
      Kết quả: <b style="color:var(--success)">{{ batchTab.result.ok.length }}</b> thành công ·
      <b :style="{ color: batchTab.result.failed.length ? 'var(--danger)' : 'var(--muted)' }">{{ batchTab.result.failed.length }}</b> lỗi
      <div v-for="f in batchTab.result.failed" :key="f.doctype + f.name" style="margin-top:4px;color:var(--danger)">
        {{ f.name }} ({{ f.doctype }}): {{ f.error }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { batchTab, loadBatchGroups, loadBatchVouchers, runBatch } from './adminStore.js'
import { toDMY } from '../gl/glUtil.js'

const selCount = computed(() => batchTab.rows.filter((r) => r._sel).length)
const allSelected = computed(() => batchTab.rows.length && selCount.value === batchTab.rows.length)

function toggleAll() {
  const next = !allSelected.value
  for (const r of batchTab.rows) r._sel = next
}

function setMode(m) {
  if (batchTab.mode === m) return
  batchTab.mode = m
  batchTab.rows = []
  batchTab.result = null
  batchTab.total = 0
}

function modeBtn(m) {
  const active = batchTab.mode === m
  return {
    background: active ? 'var(--primary)' : 'var(--surface)',
    color: active ? '#fff' : 'var(--muted)'
  }
}

// Kết quả lượt chạy gần nhất của từng dòng (badge cột phải)
function resultOf(r) {
  const res = batchTab.result
  if (!res) return null
  if (res.ok.some((x) => x.doctype === r.doctype && x.name === r.name)) return { ok: true }
  const f = res.failed.find((x) => x.doctype === r.doctype && x.name === r.name)
  return f ? { ok: false, error: f.error } : null
}

onMounted(loadBatchGroups)
</script>

<style scoped>
.btn-primary:hover { filter: brightness(.95); }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
</style>
