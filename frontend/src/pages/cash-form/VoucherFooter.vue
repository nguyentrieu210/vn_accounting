<script setup>
// VoucherFooter.vue — footer sticky: đính kèm THẬT + tổng tiền/bằng chữ + Hủy/Cất▾
// (port design dòng 766-794). Đính kèm: uploadFile + getList File thật; 3 trạng thái
// loading / empty / error thay cho dữ liệu mẫu HD002206.pdf của design.
import { ref, computed } from 'vue'
import {
  state, tong, bangChu, fmt, save, tryLeave, locked,
  addFiles, removeFile, removePending, retryFiles
} from './voucherFormStore'
import { fmtSize } from './voucher-utils'

// design chiSaveOpts dòng 3378-3382
const saveOpts = [
  { label: 'Cất và Thêm', k: 'them' },
  { label: 'Cất và In', k: 'in' },
  { label: 'Cất và Đóng', k: 'dong' }
]

const fileInput = ref(null)
const dragOver = ref(false)

function pickFiles() {
  if (locked.value) return
  if (fileInput.value) fileInput.value.click()
}
function onFileInput(e) {
  addFiles(e.target.files)
  e.target.value = '' // cho phép chọn lại cùng tệp
}
function onDrop(e) {
  dragOver.value = false
  if (locked.value) return
  addFiles(e.dataTransfer && e.dataTransfer.files)
}
function onDragOver() {
  if (!locked.value) dragOver.value = true
}

// Danh sách đính kèm THẬT: File đã lưu + tệp chờ upload (chưa Cất) — không còn số mẫu
const showEmpty = computed(
  () => state.filesState !== 'loading' && state.filesState !== 'error' && !state.files.length && !state.pendingFiles.length
)
</script>

<template>
  <div style="position:sticky;bottom:0;margin-top:16px;background:var(--surface);border-top:1px solid var(--border);box-shadow:0 -4px 16px -8px rgba(16,24,40,.1);z-index:20">
    <div style="max-width:1280px;margin:0 auto;padding:12px 24px;display:flex;align-items:center;gap:18px;flex-wrap:wrap">
      <div style="display:flex;align-items:center;gap:8px;flex:1;min-width:280px;flex-wrap:wrap">
        <input ref="fileInput" type="file" multiple style="display:none" @change="onFileInput">
        <!-- Drop-zone THẬT: mở hộp chọn tệp / kéo thả → api.uploadFile -->
        <div
          class="drop-zone"
          :class="{ 'drop-active': dragOver, 'drop-disabled': locked }"
          style="display:flex;align-items:center;gap:8px;border:1.5px dashed var(--border2);border-radius:9px;padding:7px 12px;color:var(--faint);font-size:12px;cursor:pointer"
          @click="pickFiles"
          @dragover.prevent="onDragOver"
          @dragleave.prevent="dragOver = false"
          @drop.prevent="onDrop"
        >
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12.5 5.5l-5.4 5.4a1.9 1.9 0 002.7 2.7l6-6a3.2 3.2 0 00-4.5-4.5l-6 6a4.5 4.5 0 006.4 6.4l5.3-5.3"></path></svg>
          {{ state.uploading ? 'Đang tải lên…' : 'Kéo thả tệp — tối đa 25MB, chụp từ mobile' }}
        </div>

        <!-- loading: đang tải danh sách đính kèm của chứng từ đã lưu -->
        <span v-if="state.filesState === 'loading'" style="display:inline-flex;align-items:center;gap:7px;height:26px;padding:0 9px;font-size:11.5px;color:var(--faint)">
          <span class="spin" style="width:12px;height:12px;border:2px solid var(--border);border-top-color:var(--primary);border-radius:99px"></span>Đang tải đính kèm…
        </span>

        <!-- error: không tải được danh sách + nút thử lại -->
        <span v-else-if="state.filesState === 'error'" style="display:inline-flex;align-items:center;gap:7px;height:26px;padding:0 9px;border:1px solid var(--danger);border-radius:7px;background:var(--danger-soft);font-size:11.5px;color:var(--danger)">
          Lỗi tải đính kèm
          <button class="btn-retry-file" style="border:none;background:transparent;color:var(--danger);font-size:11.5px;font-weight:600;cursor:pointer;text-decoration:underline;padding:0" @click="retryFiles">Thử lại</button>
        </span>

        <template v-else>
          <!-- File đã lưu (thật) -->
          <span
            v-for="f in state.files"
            :key="f.name"
            style="display:inline-flex;align-items:center;gap:6px;height:26px;padding:0 9px;border:1px solid var(--border);border-radius:7px;background:var(--surface2);font-size:11.5px;color:var(--text)"
          >
            <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--danger)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3 3V17.5H5zM12 2.5V6h3"></path></svg>
            <a :href="f.file_url" target="_blank" rel="noopener" style="color:var(--text);text-decoration:none;max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" @click.stop>{{ f.file_name || f.name }}</a>
            <span style="color:var(--faint)">{{ fmtSize(f.file_size) }}</span>
            <span v-if="!locked" style="color:var(--faint);cursor:pointer" title="Gỡ đính kèm" @click="removeFile(f)">✕</span>
          </span>

          <!-- Tệp chờ upload (chưa Cất) — nhãn rõ trạng thái, không giả thành công -->
          <span
            v-for="(f, i) in state.pendingFiles"
            :key="'p' + i"
            style="display:inline-flex;align-items:center;gap:6px;height:26px;padding:0 9px;border:1px dashed var(--warning);border-radius:7px;background:var(--surface2);font-size:11.5px;color:var(--muted)"
            title="Sẽ tải lên sau khi Cất chứng từ"
          >
            <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--warning)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3 3V17.5H5zM12 2.5V6h3"></path></svg>
            {{ f.name }} <span style="color:var(--faint)">{{ fmtSize(f.size) }} · chờ Cất</span>
            <span v-if="!locked" style="color:var(--faint);cursor:pointer" title="Bỏ tệp" @click="removePending(i)">✕</span>
          </span>

          <!-- empty: chưa có tệp nào (không phải số mẫu) -->
          <span v-if="showEmpty" style="font-size:11.5px;color:var(--faint)">Chưa có chứng từ gốc đính kèm</span>
        </template>
      </div>
      <div style="text-align:right">
        <div style="display:flex;align-items:baseline;gap:10px;justify-content:flex-end"><span style="font-size:12px;color:var(--muted)">Tổng tiền</span><span style="font-size:24px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.02em">{{ fmt(tong) }}</span></div>
        <div style="font-size:11.5px;color:var(--faint);margin-top:2px;max-width:420px">Bằng chữ: <i>{{ bangChu }}</i></div>
      </div>
      <div style="display:flex;align-items:center;gap:8px">
        <button class="btn-cancel" style="height:36px;padding:0 16px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer" @click="tryLeave">Hủy</button>
        <div style="position:relative;display:flex">
          <button class="btn-save" title="Ctrl+S" :disabled="state.saving || locked" style="display:flex;align-items:center;gap:7px;height:36px;padding:0 18px;border:none;border-radius:8px 0 0 8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="save()">Cất <kbd style="font-family:inherit;font-size:10px;font-weight:600;padding:1px 5px;border:1px solid rgba(255,255,255,.4);border-radius:4px">Ctrl+S</kbd></button>
          <button class="btn-save" :disabled="locked" style="display:grid;place-items:center;width:28px;height:36px;border:none;border-left:1px solid rgba(255,255,255,.28);border-radius:0 8px 8px 0;background:var(--primary);color:#fff;cursor:pointer" @click.stop="state.menuOpen = state.menuOpen === 'mSave' ? null : 'mSave'"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
          <div v-if="state.menuOpen === 'mSave'" style="position:absolute;bottom:42px;right:0;width:190px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease" @click.stop>
            <button v-for="o in saveOpts" :key="o.k" class="hv-surface2" style="display:block;width:100%;padding:8px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500;font-family:inherit" @click="save(o.k)">{{ o.label }}</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.drop-zone:hover { border-color: var(--primary); color: var(--muted); }
.drop-zone.drop-active { border-color: var(--primary); color: var(--primary); background: var(--primary-soft); }
.drop-zone.drop-disabled { opacity: .5; cursor: not-allowed; }
.btn-cancel:hover { border-color: var(--border2); }
.btn-save:hover:not(:disabled) { background: var(--primary-h) !important; }
.btn-save:disabled { opacity: .55; cursor: not-allowed; }
.btn-retry-file:hover { opacity: .8; }
.hv-surface2:hover { background: var(--surface2) !important; }
.spin { animation: vf-spin .8s linear infinite; }
@keyframes vf-spin { to { transform: rotate(360deg); } }
</style>
