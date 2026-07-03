<script setup>
// SavedTab — tab "Đã lưu" (port design dòng 1352-1365)
// WIRE THẬT: danh sách bộ lọc đã lưu từ nút "Lưu bộ lọc" của viewer — lưu CỤC BỘ
// localStorage trên trình duyệt này (chưa đồng bộ server), xóa được từng mục.
import { ref } from 'vue'
import { loadSavedFilters, removeSavedFilter } from './savedFilters.js'

const emit = defineEmits(['open'])
const saved = ref(loadSavedFilters())

function toDMY(isoStr) {
  const d = new Date(isoStr)
  if (isNaN(d)) return ''
  const p = (n) => String(n).padStart(2, '0')
  return p(d.getDate()) + '/' + p(d.getMonth() + 1) + '/' + d.getFullYear()
}

function descOf(i) {
  const f = i.filters || {}
  const parts = []
  if (i.savedAt) parts.push('Lưu ' + toDMY(i.savedAt))
  const ky = f.from_date ? toDMY(f.from_date) + ' → ' + toDMY(f.to_date) : f.to_date ? 'đến ' + toDMY(f.to_date) : ''
  if (ky) parts.push('kỳ ' + ky)
  if (f.account) parts.push('TK ' + f.account)
  if (f.item_code) parts.push('Mã hàng ' + f.item_code)
  if (f.company) parts.push(f.company)
  return parts.join(' · ')
}

function del(id) {
  saved.value = removeSavedFilter(id)
}
</script>

<template>
  <div style="flex:1;overflow:auto;padding:20px 24px">
    <div style="max-width:760px">
      <!-- empty state: chưa lưu bộ lọc nào -->
      <div v-if="!saved.length" style="border:1.5px dashed var(--border2);border-radius:12px;padding:44px 20px;text-align:center">
        <div style="width:46px;height:46px;border-radius:12px;background:var(--primary-soft);color:var(--primary);display:grid;place-items:center;margin:0 auto 12px"><svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 3.5h10v13l-5-3-5 3z"></path></svg></div>
        <div style="font-size:13.5px;font-weight:600">Chưa có bộ lọc nào được lưu</div>
        <div style="font-size:12.5px;color:var(--muted);margin-top:4px">Mở một báo cáo ở tab Tất cả, chọn kỳ / tài khoản rồi bấm "Lưu bộ lọc".</div>
        <button class="bc-cta" style="margin-top:14px;height:32px;padding:0 15px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="emit('open', null)">Mở tab Tất cả</button>
      </div>

      <template v-else>
        <div
          v-for="i in saved"
          :key="i.id"
          class="bc-saved"
          style="display:flex;align-items:center;gap:12px;width:100%;padding:13px 15px;border:1px solid var(--border);border-radius:10px;background:var(--surface);cursor:pointer;text-align:left;margin-bottom:9px;box-shadow:var(--shadow)"
          @click="emit('open', i)"
        >
          <span style="font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 8px;flex:none;font-variant-numeric:tabular-nums">{{ i.code }}</span>
          <span style="flex:1;min-width:0"><span style="display:block;font-size:13px;font-weight:600">{{ i.name }}</span><span style="display:block;font-size:11.5px;color:var(--faint);margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ descOf(i) }}</span></span>
          <button class="bc-del" title="Xóa bộ lọc đã lưu" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer;flex:none" @click.stop="del(i.id)"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
          <svg viewBox="0 0 20 20" width="14" height="14" style="color:var(--faint);flex:none" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 6l4 4-4 4"></path></svg>
        </div>
      </template>

      <div style="font-size:12px;color:var(--faint);margin-top:6px">Lưu bộ lọc từ report viewer để tạo báo cáo đã lưu — mở lại 1 click, không phải chọn lại tham số. Danh sách lưu cục bộ trên trình duyệt này.</div>
    </div>
  </div>
</template>

<style scoped>
.bc-saved:hover { border-color: var(--primary) !important; }
.bc-del:hover { background: var(--gray-soft); color: var(--danger); }
.bc-cta:hover { background: var(--primary-h); }
</style>
