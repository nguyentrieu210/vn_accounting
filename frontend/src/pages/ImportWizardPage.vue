<template>
  <!-- 11 Wizard nhập từ Excel — port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1680-1819),
       wire API thật vn_accounting.api.import_excel (upload → preview → validate_rows → do_import → undo_import) -->
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button class="icon-btn" title="Về danh mục" @click="goBack" style="display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l-6 6 6 6"></path></svg></button>
      <span style="font-size:14.5px;font-weight:600">Nhập từ Excel — {{ dtLabel }}</span>
      <div style="flex:1"></div>
      <div style="display:flex;align-items:center;gap:0">
        <div v-for="st in steps" :key="st.label" style="display:flex;align-items:center">
          <span :style="{ background: st.bg }" style="display:flex;align-items:center;gap:7px;padding:4px 10px;border-radius:99px"><span :style="{ background: st.numBg, color: st.numCl }" style="width:18px;height:18px;border-radius:99px;display:grid;place-items:center;font-size:10.5px;font-weight:700">{{ st.num }}</span><span :style="{ fontWeight: st.fw, color: st.cl }" style="font-size:12px">{{ st.label }}</span></span>
          <svg v-if="st.arrow" viewBox="0 0 20 20" width="13" height="13" style="color:var(--border2);margin:0 2px" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 6l4 4-4 4"></path></svg>
        </div>
      </div>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:900px;margin:0 auto;padding:20px 24px 32px">
        <StepFile
          v-if="step === 1"
          :doctypes="doctypes"
          :doctype="doctype"
          :uploading="uploading"
          :file-name="uploaded ? uploaded.file_name : ''"
          :file-info="fileInfo"
          :mode="mode"
          :sampling="sampling"
          @file="onFile"
          @doctype="changeDoctype"
          @sample="downloadSample"
          @mode-add="mode = 'add'"
          @mode-upd="mode = 'upd'"
        />
        <StepMap v-else-if="step === 2" :maps="maps" :auto-n="autoN" :total-n="previewData ? previewData.columns.length : 0" @menu="toggleMenu" @pick="pickField" />
        <StepCheck v-else-if="step === 3" :total="valid ? valid.total : 0" :ok-n="valid ? valid.ok : 0" :err-n="valid ? valid.error : 0" :rows="errRows" />
        <StepResult
          v-else-if="step === 4"
          :dt-label="dtLabel"
          :created-n="result ? result.created.length : 0"
          :updated-n="result ? result.updated.length : 0"
          :failed="result ? result.failed : []"
          :undone="undone"
          :undoing="undoing"
          :undo-deleted="undoRes ? undoRes.deleted.length : 0"
          @download-err="downloadErr"
          @undo="undo"
          @go-list="goList"
        />
      </div>
    </div>

    <div style="flex:none;border-top:1px solid var(--border);background:var(--surface)">
      <div style="max-width:900px;margin:0 auto;padding:11px 24px;display:flex;align-items:center;gap:8px">
        <span style="font-size:11.5px;color:var(--faint)">{{ footHint }}</span>
        <div style="flex:1"></div>
        <button v-if="canBack" class="btn-back" @click="step -= 1" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">← Quay lại</button>
        <button v-if="canNext" class="btn-next" :disabled="nextDisabled" @click="next" :style="{ background: nextDisabled ? 'var(--border2)' : 'var(--primary)', cursor: nextDisabled ? 'not-allowed' : 'pointer' }" style="height:34px;padding:0 16px;border:none;border-radius:8px;color:#fff;font-size:12.5px;font-weight:600">{{ nextLabel }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from '../api.js'
import {
  IMPORT_DOCTYPES,
  FIELD_OPTIONS,
  SKIP_LABEL,
  fieldLabel,
  getTemplate,
  previewFile,
  validateRows,
  doImport,
  undoImport,
  uploadXlsx,
  colLetter,
  downloadCsv
} from './import/wizardApi.js'
import StepFile from './import/StepFile.vue'
import StepMap from './import/StepMap.vue'
import StepCheck from './import/StepCheck.vue'
import StepResult from './import/StepResult.vue'

const route = useRoute()
const router = useRouter()

const doctypes = IMPORT_DOCTYPES
const qDt = String(route.query.doctype || '')
const doctype = ref(IMPORT_DOCTYPES.some((d) => d.value === qDt) ? qDt : 'Customer')

const step = ref(1)
const mode = ref('add') // add -> do_import mode "insert", upd -> "update"
const uploading = ref(false)
const uploaded = ref(null) // {file_url, file_name} từ /api/method/upload_file
const previewData = ref(null) // {columns, rows, total_rows, suggested_mapping} từ preview()
const mapping = ref({}) // {tên cột Excel -> fieldname | ''}
const menuOpen = ref(null)
const validating = ref(false)
const valid = ref(null) // kết quả validate_rows
const importing = ref(false)
const result = ref(null) // kết quả do_import
const undoing = ref(false)
const undone = ref(false)
const undoRes = ref(null)
const sampling = ref('')

const STEP_DEFS = ['Chọn tệp', 'Ghép cột', 'Kiểm tra', 'Kết quả']

const dtLabel = computed(() => (IMPORT_DOCTYPES.find((d) => d.value === doctype.value) || {}).label || doctype.value)

const fileInfo = computed(() => {
  if (!uploaded.value || !previewData.value) return ''
  return `${previewData.value.total_rows} dòng dữ liệu · ${previewData.value.columns.length} cột — bấm để chọn tệp khác`
})

const steps = computed(() =>
  STEP_DEFS.map((label, i) => {
    const n = i + 1
    const done = n < step.value
    const active = n === step.value
    return {
      label, num: done ? '✓' : String(n), arrow: n < 4,
      bg: active ? 'var(--primary-soft)' : 'transparent',
      numBg: done ? 'var(--success)' : active ? 'var(--primary)' : 'var(--surface2)',
      numCl: done || active ? '#fff' : 'var(--faint)',
      cl: active ? 'var(--primary)' : done ? 'var(--text)' : 'var(--faint)',
      fw: active ? 600 : 500
    }
  })
)

// ---------------- Bước 2: Ghép cột (mapping thật từ preview.suggested_mapping) ----------------
const autoN = computed(() => {
  if (!previewData.value) return 0
  const sg = previewData.value.suggested_mapping || {}
  return previewData.value.columns.filter((c) => sg[c] && mapping.value[c] === sg[c]).length
})

const maps = computed(() => {
  if (!previewData.value) return []
  const pv = previewData.value
  const firstRow = pv.rows[0] || []
  const fields = FIELD_OPTIONS[doctype.value] || []
  return pv.columns.map((col, i) => {
    const dest = mapping.value[col] || ''
    const skip = !dest
    const label = fieldLabel(doctype.value, dest)
    const sampleVal = firstRow[i]
    return {
      key: 'c' + i,
      src: `Cột ${colLetter(i)} — "${col}"`,
      sample: sampleVal === null || sampleVal === undefined || sampleVal === '' ? '—' : String(sampleVal),
      dest: label,
      ai: !!dest && (pv.suggested_mapping || {})[col] === dest,
      bd: skip ? 'var(--warning)' : 'var(--border)',
      bg: skip ? 'var(--warning-soft)' : 'var(--surface)',
      cl: skip ? 'var(--warning)' : 'var(--text)',
      open: menuOpen.value === 'mMap' + i,
      opts: fields
        .map((f) => ({ label: f.label + (f.reqd ? ' (*)' : ''), value: f.fieldname, fw: f.fieldname === dest ? 600 : 400 }))
        .concat([{ label: SKIP_LABEL, value: '', fw: skip ? 600 : 400 }]),
      col
    }
  })
})

// ---------------- Bước 3: lỗi thật theo dòng từ validate_rows ----------------
const errRows = computed(() => {
  if (!valid.value) return []
  return valid.value.rows
    .filter((r) => r.status === 'error')
    .map((r) => ({ row: r.row_no, msg: r.messages.join(' · ') }))
})

const canBack = computed(() => step.value > 1 && step.value < 4 && !validating.value && !importing.value)
const canNext = computed(() => step.value < 4)
const nextDisabled = computed(() => {
  if (uploading.value || validating.value || importing.value) return true
  if (step.value === 1) return !uploaded.value
  if (step.value === 3) return !valid.value || valid.value.ok === 0
  return false
})
const nextLabel = computed(() => {
  if (step.value === 1) return uploading.value ? 'Đang tải tệp lên…' : 'Tiếp tục — Ghép cột'
  if (step.value === 2) return validating.value ? 'Đang kiểm tra…' : 'Tiếp tục — Kiểm tra dữ liệu'
  if (importing.value) return 'Đang nhập…'
  if (!valid.value) return 'Nhập dữ liệu'
  return valid.value.error > 0
    ? `Nhập ${valid.value.ok} dòng hợp lệ (bỏ qua ${valid.value.error} lỗi)`
    : `Nhập toàn bộ ${valid.value.total} dòng`
})
const footHint = computed(
  () => 'Bước ' + step.value + '/4 · ' + STEP_DEFS[step.value - 1] + (step.value === 3 ? ' · lỗi đọc từ máy chủ theo từng dòng — sửa trong file Excel gốc rồi tải lại ở bước 1' : '')
)

function resetData() {
  uploaded.value = null
  previewData.value = null
  mapping.value = {}
  valid.value = null
  result.value = null
  undone.value = false
  undoRes.value = null
}

function changeDoctype(dt) {
  if (dt === doctype.value) return
  doctype.value = dt
  resetData()
}

async function onFile(file) {
  if (!file) return
  if (!/\.xlsx$/i.test(file.name)) {
    toast('Chỉ hỗ trợ tệp định dạng .xlsx', 'warning')
    return
  }
  uploading.value = true
  try {
    const f = await uploadXlsx(file)
    const pv = await previewFile(f.file_url, doctype.value)
    uploaded.value = { file_url: f.file_url, file_name: f.file_name || file.name }
    previewData.value = pv
    const m = {}
    for (const col of pv.columns) m[col] = (pv.suggested_mapping || {})[col] || ''
    mapping.value = m
    valid.value = null
    result.value = null
    undone.value = false
    undoRes.value = null
    toast(`Đã đọc ${uploaded.value.file_name} — ${pv.total_rows} dòng, ${pv.columns.length} cột`, 'success')
  } catch (e) {
    uploaded.value = null
    previewData.value = null
    toast('Không đọc được tệp: ' + e.message, 'danger')
  } finally {
    uploading.value = false
  }
}

async function downloadSample(variant) {
  sampling.value = variant
  try {
    const r = await getTemplate(doctype.value, variant)
    window.open(r.file_url, '_blank')
    toast(`Đã tạo file mẫu ${r.file_name}`, 'success')
  } catch (e) {
    toast('Không tạo được file mẫu: ' + e.message, 'danger')
  } finally {
    sampling.value = ''
  }
}

function toggleMenu(i) {
  menuOpen.value = menuOpen.value === 'mMap' + i ? null : 'mMap' + i
}

function pickField({ col, value }) {
  mapping.value = { ...mapping.value, [col]: value }
  menuOpen.value = null
}

async function next() {
  if (nextDisabled.value) return
  if (step.value === 1) {
    step.value = 2
    return
  }
  if (step.value === 2) {
    validating.value = true
    try {
      valid.value = await validateRows(uploaded.value.file_url, doctype.value, mapping.value)
      step.value = 3
      toast(
        `Đã kiểm tra ${valid.value.total} dòng — phát hiện ${valid.value.error} lỗi`,
        valid.value.error ? 'warning' : 'success'
      )
    } catch (e) {
      toast('Không kiểm tra được dữ liệu: ' + e.message, 'danger')
    } finally {
      validating.value = false
    }
    return
  }
  if (step.value === 3) {
    importing.value = true
    try {
      result.value = await doImport(
        uploaded.value.file_url,
        doctype.value,
        mapping.value,
        mode.value === 'add' ? 'insert' : 'update'
      )
      undone.value = false
      undoRes.value = null
      step.value = 4
      const okTotal = result.value.created.length + result.value.updated.length
      toast(
        `Đã nhập ${okTotal} bản ghi ${dtLabel.value}` + (result.value.failed.length ? ` — ${result.value.failed.length} dòng lỗi bị bỏ qua` : ''),
        result.value.failed.length ? 'warning' : 'success'
      )
    } catch (e) {
      toast('Không nhập được dữ liệu: ' + e.message, 'danger')
    } finally {
      importing.value = false
    }
  }
}

function downloadErr() {
  const failed = (result.value && result.value.failed) || []
  if (!failed.length) {
    toast('Không có dòng lỗi nào trong đợt nhập này', 'info')
    return
  }
  downloadCsv(
    `loi-nhap-${doctype.value.toLowerCase()}.csv`,
    ['Dòng trong file', 'Lỗi'],
    failed.map((f) => [f.row_no, f.error])
  )
}

async function undo() {
  if (!result.value || !result.value.created.length || undone.value || undoing.value) return
  undoing.value = true
  try {
    const r = await undoImport(result.value.created, doctype.value)
    undoRes.value = r
    undone.value = true
    if (r.failed.length) {
      toast(`Đã xóa ${r.deleted.length} bản ghi — ${r.failed.length} bản ghi không xóa được (đã có chứng từ liên kết)`, 'warning')
    } else {
      toast(`Đã hoàn tác — xóa ${r.deleted.length} bản ghi vừa nhập`, 'success')
    }
  } catch (e) {
    toast('Không hoàn tác được: ' + e.message, 'danger')
  } finally {
    undoing.value = false
  }
}

function goBack() {
  router.push('/danh-muc')
}
function goList() {
  router.push('/danh-muc')
}
</script>

<style scoped>
.icon-btn:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.btn-back:hover { border-color: var(--border2) !important; }
.btn-next:not(:disabled):hover { opacity: .94; }
</style>
