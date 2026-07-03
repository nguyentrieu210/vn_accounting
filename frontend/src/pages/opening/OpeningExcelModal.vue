<script setup>
// OpeningExcelModal — nhập SỐ DƯ BAN ĐẦU từ Excel: 4 bước (tệp → ghép cột →
// kiểm tra → ghi sổ) + hoàn tác. Số liệu THẬT từ api/import_opening — không mock.
import { computed, ref } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  OPENING_FIELD_OPTIONS,
  closeOpeningImport,
  downloadTemplate,
  oi,
  pickFile,
  runImport,
  runUndo,
  runValidate
} from './openingImportStore.js'

const emit = defineEmits(['saved'])
const fileInput = ref(null)

const STEPS = ['Tệp Excel', 'Ghép cột', 'Kiểm tra', 'Ghi sổ']

function onFileChange(e) {
  const f = e.target.files && e.target.files[0]
  if (f) pickFile(f)
  e.target.value = ''
}

const errorRows = computed(() => ((oi.check && oi.check.rows) || []).filter((r) => r.status === 'error').slice(0, 30))
const usedFields = computed(() => new Set(Object.values(oi.mapping).filter(Boolean)))

function onImport() {
  runImport(() => emit('saved'))
}
function onUndo() {
  runUndo(() => emit('saved'))
}
</script>

<template>
  <div v-if="oi.open" style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeOpeningImport">
    <div style="width:860px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Nhập số dư ban đầu từ Excel</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">TK công nợ (131/331…) khai theo TỪNG đối tượng — mỗi khách hàng/NCC/nhân viên 1 dòng · ghi 1 bút toán mở sổ, hoàn tác được</div>
        </div>
        <button class="oi-x" @click="closeOpeningImport" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <!-- thanh bước -->
      <div style="display:flex;gap:6px;padding:10px 18px;border-bottom:1px solid var(--border)">
        <div v-for="(s, i) in STEPS" :key="s" style="display:flex;align-items:center;gap:6px">
          <span :style="{ width: '20px', height: '20px', borderRadius: '99px', display: 'grid', placeItems: 'center', fontSize: '11px', fontWeight: 600, background: oi.step > i ? 'var(--primary)' : 'var(--surface2)', color: oi.step > i ? '#fff' : 'var(--muted)' }">{{ i + 1 }}</span>
          <span :style="{ fontSize: '12px', fontWeight: oi.step === i + 1 ? 600 : 400, color: oi.step === i + 1 ? 'var(--text)' : 'var(--faint)' }">{{ s }}</span>
          <span v-if="i < STEPS.length - 1" style="width:18px;height:1px;background:var(--border);margin:0 2px"></span>
        </div>
      </div>

      <div style="flex:1;min-height:0;overflow:auto;padding:16px 18px">
        <div v-if="oi.error" style="margin-bottom:12px;padding:9px 12px;border:1px solid var(--danger);border-radius:8px;color:var(--danger);font-size:12.5px;white-space:pre-wrap">{{ oi.error }}</div>

        <!-- Bước 1: tải mẫu + upload -->
        <template v-if="oi.step === 1">
          <div style="font-size:12.5px;color:var(--muted);margin-bottom:12px">Cột file: <b>Số tài khoản (*)</b>, Loại đối tượng, Mã đối tượng, Dư Nợ, Dư Có, Diễn giải. Chênh lệch Nợ/Có sẽ tự đối ứng vào TK 3388.</div>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button class="oi-ghost" :disabled="oi.busy" @click="downloadTemplate">⬇ Tải file mẫu</button>
            <button class="oi-prim" :disabled="oi.busy" @click="fileInput && fileInput.click()">{{ oi.busy ? 'Đang đọc…' : 'Chọn tệp .xlsx' }}</button>
            <input ref="fileInput" type="file" accept=".xlsx" style="display:none" @change="onFileChange">
          </div>
        </template>

        <!-- Bước 2: xem trước + ghép cột -->
        <template v-else-if="oi.step === 2">
          <div style="font-size:12.5px;color:var(--muted);margin-bottom:10px">Tệp <b>{{ oi.fileName }}</b> — {{ oi.totalRows }} dòng dữ liệu. Ghép mỗi cột Excel với trường hệ thống (đã gợi ý sẵn theo tên cột):</div>
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead>
              <tr>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Cột trong file</th>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:220px">Trường hệ thống</th>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Dữ liệu mẫu</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(col, ci) in oi.columns" :key="col">
                <td style="padding:5px 8px;border-bottom:1px solid var(--border);font-weight:500">{{ col }}</td>
                <td style="padding:5px 8px;border-bottom:1px solid var(--border)">
                  <select v-model="oi.mapping[col]" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                    <option :value="''">— Bỏ qua cột —</option>
                    <option v-for="f in OPENING_FIELD_OPTIONS" :key="f.fieldname" :value="f.fieldname" :disabled="usedFields.has(f.fieldname) && oi.mapping[col] !== f.fieldname">{{ f.label }}{{ f.reqd ? ' (*)' : '' }}</option>
                  </select>
                </td>
                <td style="padding:5px 8px;border-bottom:1px solid var(--border);color:var(--faint);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:240px">{{ oi.rows.slice(0, 3).map((r) => r[ci]).filter((v) => v !== null && v !== undefined && v !== '').join(' · ') }}</td>
              </tr>
            </tbody>
          </table>
        </template>

        <!-- Bước 3: kết quả kiểm tra -->
        <template v-else-if="oi.step === 3 && oi.check">
          <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px">
            <div class="oi-stat"><div class="oi-stat-l">Tổng dòng</div><div class="oi-stat-v">{{ oi.check.total }}</div></div>
            <div class="oi-stat"><div class="oi-stat-l">Hợp lệ</div><div class="oi-stat-v" style="color:var(--success)">{{ oi.check.ok }}</div></div>
            <div class="oi-stat"><div class="oi-stat-l">Lỗi</div><div class="oi-stat-v" :style="{ color: oi.check.error ? 'var(--danger)' : 'var(--muted)' }">{{ oi.check.error }}</div></div>
            <div class="oi-stat"><div class="oi-stat-l">Tổng Nợ</div><div class="oi-stat-v">{{ fmt(oi.check.total_debit) }}</div></div>
            <div class="oi-stat"><div class="oi-stat-l">Tổng Có</div><div class="oi-stat-v">{{ fmt(oi.check.total_credit) }}</div></div>
          </div>
          <div v-if="oi.check.counter_account" style="margin-bottom:12px;padding:9px 12px;border:1px solid var(--warning, var(--border));border-radius:8px;font-size:12.5px;color:var(--muted)">Chênh lệch Nợ/Có <b>{{ fmt(Math.abs(oi.check.difference)) }}</b> sẽ đối ứng vào <b>{{ oi.check.counter_account }}</b> khi ghi sổ.</div>
          <table v-if="errorRows.length" style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead>
              <tr>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:80px">Dòng</th>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Lỗi</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in errorRows" :key="r.row_no">
                <td style="padding:5px 8px;border-bottom:1px solid var(--border)">{{ r.row_no }}</td>
                <td style="padding:5px 8px;border-bottom:1px solid var(--border);color:var(--danger)">{{ r.messages.join('; ') }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else style="font-size:12.5px;color:var(--success)">Toàn bộ dòng hợp lệ — chọn ngày mở sổ rồi Ghi sổ.</div>
          <label v-if="!oi.check.error" style="display:block;margin-top:14px">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày mở sổ</span>
            <input v-model="oi.postingDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
        </template>

        <!-- Bước 4: kết quả ghi sổ + hoàn tác -->
        <template v-else-if="oi.step === 4 && oi.result">
          <div style="text-align:center;padding:18px 10px">
            <div style="font-size:14px;font-weight:600;margin-bottom:6px" :style="{ color: oi.undone ? 'var(--muted)' : 'var(--success)' }">{{ oi.undone ? 'Đã hoàn tác bút toán mở sổ' : 'Đã ghi số dư ban đầu' }}</div>
            <div style="font-size:12.5px;color:var(--muted)">Bút toán <b>{{ oi.result.journal_entry }}</b> — {{ oi.result.line_count }} dòng · Nợ {{ fmt(oi.result.total_debit) }} / Có {{ fmt(oi.result.total_credit) }}</div>
            <div v-if="oi.result.counter_account && !oi.undone" style="font-size:12px;color:var(--faint);margin-top:4px">Đối ứng chênh lệch {{ fmt(oi.result.counter_amount) }} vào {{ oi.result.counter_account }}</div>
            <button v-if="!oi.undone" class="oi-ghost" style="margin-top:14px" :disabled="oi.busy" @click="onUndo">{{ oi.busy ? 'Đang hoàn tác…' : '↩ Hoàn tác (hủy + xóa bút toán)' }}</button>
          </div>
        </template>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
        <button v-if="oi.step === 2" class="oi-bd" :disabled="oi.busy" @click="oi.step = 1">← Chọn tệp khác</button>
        <button v-if="oi.step === 3" class="oi-bd" :disabled="oi.busy" @click="oi.step = 2">← Sửa ghép cột</button>
        <button class="oi-bd" :disabled="oi.busy" @click="closeOpeningImport">Đóng</button>
        <button v-if="oi.step === 2" class="oi-prim" :disabled="oi.busy" @click="runValidate">{{ oi.busy ? 'Đang kiểm tra…' : 'Kiểm tra dữ liệu →' }}</button>
        <button v-if="oi.step === 3" class="oi-prim" :disabled="oi.busy || !oi.check || oi.check.error > 0 || !oi.check.ok" @click="onImport">{{ oi.busy ? 'Đang ghi sổ…' : 'Ghi sổ (' + ((oi.check && oi.check.ok) || 0) + ' dòng)' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.oi-stat{min-width:110px;padding:8px 12px;border:1px solid var(--border);border-radius:9px;background:var(--surface2)}
.oi-stat-l{font-size:11px;color:var(--faint)}
.oi-stat-v{font-size:14px;font-weight:600;font-variant-numeric:tabular-nums}
.oi-ghost{height:32px;padding:0 13px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.oi-ghost:hover{border-color:var(--border2)}
.oi-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.oi-prim:hover{background:var(--primary-h)}
.oi-prim:disabled,.oi-bd:disabled,.oi-ghost:disabled{opacity:.55;cursor:not-allowed}
.oi-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.oi-bd:hover{border-color:var(--border2)}
.oi-x:hover{background:var(--gray-soft)}
</style>
