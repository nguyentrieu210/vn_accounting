<template>
  <!-- Bước 1: Chọn tệp — port từ design (dòng 1699-1720), upload thật qua /api/method/upload_file -->
  <div>
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;flex-wrap:wrap">
      <span style="font-size:12px;color:var(--muted);font-weight:500">Nhập danh mục:</span>
      <button
        v-for="d in doctypes"
        :key="d.value"
        class="dt-pill"
        :style="{ borderColor: d.value === doctype ? 'var(--primary)' : 'var(--border)', background: d.value === doctype ? 'var(--primary-soft)' : 'var(--surface)', color: d.value === doctype ? 'var(--primary)' : 'var(--muted)' }"
        style="height:28px;padding:0 12px;border:1px solid var(--border);border-radius:99px;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit"
        @click="$emit('doctype', d.value)"
      >{{ d.label }}</button>
    </div>

    <input ref="fileInput" type="file" accept=".xlsx" style="display:none" @change="onPick">
    <button
      class="drop-zone"
      :disabled="uploading"
      @click="fileInput && fileInput.click()"
      @dragover.prevent
      @drop.prevent="onDrop"
      :style="{ borderColor: fileName ? 'var(--success)' : 'var(--border2)', cursor: uploading ? 'progress' : 'pointer' }"
      style="display:block;width:100%;border:1.5px dashed var(--border2);border-radius:14px;background:var(--surface);padding:36px 20px;text-align:center;font-family:inherit"
    >
      <div style="width:46px;height:46px;border-radius:12px;background:var(--success-soft);color:var(--success);display:grid;place-items:center;margin:0 auto 12px"><svg viewBox="0 0 20 20" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 3h9l3 3v11H4zM7.5 9.5l5 5M12.5 9.5l-5 5"></path></svg></div>
      <template v-if="uploading"><div style="font-size:13.5px;font-weight:600;color:var(--text)">Đang tải tệp lên & đọc dữ liệu…</div><div style="font-size:12px;color:var(--faint);margin-top:4px">Máy chủ đang đọc dòng tiêu đề và gợi ý ghép cột</div></template>
      <template v-else-if="!fileName"><div style="font-size:13.5px;font-weight:600;color:var(--text)">Kéo thả tệp .xlsx vào đây hoặc bấm để chọn</div><div style="font-size:12px;color:var(--faint);margin-top:4px">Tối đa 5.000 dòng dữ liệu · giữ nguyên dòng tiêu đề để hệ thống ghép cột chính xác</div></template>
      <template v-else><div style="font-size:13.5px;font-weight:600;color:var(--success)">{{ fileName }}</div><div style="font-size:12px;color:var(--faint);margin-top:4px">{{ fileInfo }}</div></template>
    </button>

    <div style="display:flex;gap:8px;margin-top:12px">
      <button class="btn-ghost" :disabled="!!sampling" @click.stop="$emit('sample', 'basic')" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 12V3M6 8.5L10 12.5l4-4M4 16.5h12"></path></svg>{{ sampling === 'basic' ? 'Đang tạo file mẫu…' : 'Tải file mẫu cơ bản' }}</button>
      <button class="btn-ghost" :disabled="!!sampling" @click.stop="$emit('sample', 'full')" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 12V3M6 8.5L10 12.5l4-4M4 16.5h12"></path></svg>{{ sampling === 'full' ? 'Đang tạo file mẫu…' : 'Tải file mẫu đầy đủ' }}</button>
    </div>

    <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px">
      <button @click="$emit('mode-add')" :style="{ borderColor: mode === 'add' ? 'var(--primary)' : 'var(--border)', background: mode === 'add' ? 'var(--primary-soft)' : 'var(--surface)' }" style="display:flex;gap:10px;padding:12px 13px;border:1.5px solid var(--border);border-radius:10px;cursor:pointer;text-align:left;font-family:inherit">
        <span :style="{ borderColor: mode === 'add' ? 'var(--primary)' : 'var(--border)' }" style="width:16px;height:16px;border-radius:99px;border:1.5px solid var(--border);display:grid;place-items:center;flex:none;margin-top:1px"><span :style="{ background: mode === 'add' ? 'var(--primary)' : 'transparent' }" style="width:8px;height:8px;border-radius:99px"></span></span>
        <span><span style="display:block;font-size:13px;font-weight:600;color:var(--text)">Thêm mới</span><span style="display:block;font-size:11.5px;color:var(--muted);margin-top:2px;line-height:1.5">Mọi dòng tạo bản ghi mới. Trùng tên/mã đã có → báo lỗi ở bước Kiểm tra.</span></span>
      </button>
      <button @click="$emit('mode-upd')" :style="{ borderColor: mode === 'upd' ? 'var(--primary)' : 'var(--border)', background: mode === 'upd' ? 'var(--primary-soft)' : 'var(--surface)' }" style="display:flex;gap:10px;padding:12px 13px;border:1.5px solid var(--border);border-radius:10px;cursor:pointer;text-align:left;font-family:inherit">
        <span :style="{ borderColor: mode === 'upd' ? 'var(--primary)' : 'var(--border)' }" style="width:16px;height:16px;border-radius:99px;border:1.5px solid var(--border);display:grid;place-items:center;flex:none;margin-top:1px"><span :style="{ background: mode === 'upd' ? 'var(--primary)' : 'transparent' }" style="width:8px;height:8px;border-radius:99px"></span></span>
        <span><span style="display:block;font-size:13px;font-weight:600;color:var(--text)">Cập nhật</span><span style="display:block;font-size:11.5px;color:var(--muted);margin-top:2px;line-height:1.5">Khớp theo tên/mã: đã có thì ghi đè trường được ghép, chưa có thì tạo mới.</span></span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  doctypes: { type: Array, default: () => [] },
  doctype: { type: String, default: 'Customer' },
  uploading: { type: Boolean, default: false },
  fileName: { type: String, default: '' },
  fileInfo: { type: String, default: '' },
  mode: { type: String, default: 'add' },
  sampling: { type: String, default: '' }
})
const emit = defineEmits(['file', 'doctype', 'sample', 'mode-add', 'mode-upd'])

const fileInput = ref(null)

function onPick(e) {
  const f = e.target.files && e.target.files[0]
  if (f) emit('file', f)
  e.target.value = ''
}

function onDrop(e) {
  const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]
  if (f) emit('file', f)
}
</script>

<style scoped>
.drop-zone:not(:disabled):hover { border-color: var(--primary) !important; }
.btn-ghost:not(:disabled):hover { color: var(--text) !important; border-color: var(--border2) !important; }
.btn-ghost:disabled { opacity: .6; cursor: default; }
.dt-pill:hover { border-color: var(--primary) !important; }
</style>
