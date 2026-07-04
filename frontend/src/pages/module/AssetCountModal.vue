<script setup>
// AssetCountModal — Biên bản kiểm kê TSCĐ (Vietnam Asset Count). "Lấy danh sách
// tài sản" điền sẵn từ Asset đã ghi sổ; đánh dấu Có mặt / thiếu từng dòng rồi ghi
// sổ biên bản (KHÔNG sinh bút toán — chênh lệch xử lý bằng Ghi tăng / Ghi giảm).
import { computed } from 'vue'
import { ak, loadAssetRows, closeAssetCount, saveAssetCount, missingRows } from './assetCountStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !ak.saving && !ak.loading && !ak.defError && ak.rows.length > 0)
const missingCount = computed(() => missingRows().length)
function onSave() {
  saveAssetCount(() => emit('saved'))
}
</script>

<template>
  <div v-if="ak.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeAssetCount">
    <div style="width:880px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Biên bản kiểm kê tài sản cố định</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Đối chiếu hiện vật với Sổ tài sản · ghi sổ chỉ CHỐT biên bản (không sinh bút toán)</div>
        </div>
        <button class="ak-x" @click="closeAssetCount" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div style="display:flex;align-items:flex-end;gap:12px;margin-bottom:14px;flex-wrap:wrap">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày kiểm kê</span>
            <input v-model="ak.postingDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block;flex:1;min-width:220px">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Kết luận / diễn giải</span>
            <input v-model="ak.remarks" placeholder="VD: Kiểm kê định kỳ quý IV" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <button class="ak-ghost" @click="loadAssetRows" :disabled="ak.loading">{{ ak.loading ? 'Đang tải…' : 'Lấy danh sách tài sản' }}</button>
          <span v-if="missingCount" style="font-size:12px;color:var(--danger);font-weight:600">{{ missingCount }} tài sản thiếu</span>
        </div>

        <div v-if="ak.defError" style="padding:20px;text-align:center;color:var(--danger);font-size:12.5px">{{ ak.defError }}</div>
        <div v-else-if="ak.loading" style="padding:26px;text-align:center;color:var(--muted);font-size:12.5px">Đang tải danh sách tài sản theo sổ…</div>
        <div v-else-if="!ak.rows.length" style="padding:36px 20px;text-align:center;color:var(--muted);font-size:12.5px">Chưa có tài sản đã ghi sổ nào — ghi tăng tài sản trước khi kiểm kê.</div>
        <table v-else style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
          <thead>
            <tr>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Mã tài sản</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Tên tài sản</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Trạng thái theo sổ</th>
              <th style="text-align:center;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:70px">Có mặt</th>
              <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:220px">Ghi chú</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in ak.rows" :key="i">
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);white-space:nowrap">{{ r.asset }}</td>
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ r.asset_name }}</td>
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);color:var(--muted);white-space:nowrap">{{ r.book_status || '—' }}</td>
              <td style="padding:5px 10px;border-bottom:1px solid var(--border);text-align:center">
                <input v-model="r.physical_found" type="checkbox" style="width:15px;height:15px;accent-color:var(--primary);cursor:pointer">
              </td>
              <td style="padding:4px 10px;border-bottom:1px solid var(--border)">
                <input v-model="r.note" :placeholder="r.physical_found ? '' : 'Lý do thiếu / nơi thất lạc…'" style="width:100%;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;outline:none">
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <span style="flex:1;font-size:11.5px;color:var(--faint)">{{ ak.rows.length }} tài sản · tài sản thiếu xử lý bằng nghiệp vụ Ghi giảm sau khi chốt biên bản</span>
        <button class="ak-bd" @click="closeAssetCount" :disabled="ak.saving">Đóng</button>
        <button class="ak-prim" @click="onSave" :disabled="!canSave">{{ ak.saving ? 'Đang ghi sổ…' : 'Ghi sổ biên bản' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ak-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.ak-ghost:hover{border-color:var(--border2)}
.ak-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.ak-prim:hover{background:var(--primary-h)}
.ak-prim:disabled,.ak-bd:disabled{opacity:.55;cursor:not-allowed}
.ak-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.ak-bd:hover{border-color:var(--border2)}
.ak-x:hover{background:var(--gray-soft)}
</style>
