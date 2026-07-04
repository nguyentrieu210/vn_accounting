<script setup>
// DocDetailPanel — side-panel PHẢI hiển thị chi tiết BẤT KỲ chứng từ nào của màn
// 19 "Module nghiệp vụ" (Kho / CCDC / TSCĐ + sắp có payroll/costing) NGAY trong
// SPA, thay stub toast "Chi tiết mở trang riêng / side-panel" của GenericModuleScreen.
// KHÔNG đá người dùng sang Frappe Desk.
//
// Nguồn dữ liệu: vn_accounting.api.detail.get_doc_detail(doctype, name) — server-side
// frappe.get_doc(...).as_dict() lọc field rỗng (Frappe v16 chặn đọc nhiều field
// nghiệp vụ qua /api/resource nên FE KHÔNG đọc trực tiếp full doc được). Guard
// require_accounting_read + has_permission read trên chính chứng từ.
//
// CHỈ ĐỌC: panel không sửa/xóa; chỉ nút In (mở /printview) + Đóng. Idiom side-panel
// nhân bản BankVoucherDetailPanel.vue (overlay phải + slideInR).
//
// prop inline (mặc định false): true = render như BLOCK THƯỜNG (không fixed/overlay)
// để nhúng vào panel Chi tiết dưới bảng của ListDetailShell (master-detail MISA);
// false giữ nguyên 100% hành vi side-panel overlay cũ.
import { ref, watch, computed } from 'vue'
import { callMethod } from '../../api.js'
import { fmt, fmtDate } from '../../lib/format.js'

const props = defineProps({
  // Bật/tắt + chứng từ cần xem (từ row _doctype/_name của GenericModuleScreen)
  doctype: { type: String, default: '' },
  name: { type: String, default: '' },
  // true = render inline trong khung cha (không position:fixed, không backdrop)
  inline: { type: Boolean, default: false }
})
const emit = defineEmits(['close'])

const loading = ref(false)
const error = ref('')
const detail = ref(null) // { doctype, name, docstatus, title, fields:[], tables:{} }

async function load() {
  if (!props.doctype || !props.name) return
  loading.value = true
  error.value = ''
  detail.value = null
  try {
    detail.value = await callMethod('vn_accounting.api.detail.get_doc_detail', {
      doctype: props.doctype,
      name: props.name
    })
  } catch (e) {
    error.value = e.message || 'Lỗi không xác định'
  }
  loading.value = false
}

// Nạp lại mỗi lần đổi chứng từ / mở panel
watch(
  () => [props.doctype, props.name],
  () => {
    if (props.doctype && props.name) load()
  },
  { immediate: true }
)

function close() {
  emit('close')
}
// Click backdrop chỉ đóng ở chế độ overlay (inline không có backdrop)
function onBackdrop() {
  if (!props.inline) close()
}

// ---- Badge trạng thái docstatus (0 Nháp / 1 Đã ghi sổ / 2 Đã hủy) ----
function statusBadge() {
  const s = detail.value ? detail.value.docstatus : 0
  if (s === 2) return { l: 'Đã hủy', cl: 'var(--danger)', bg: 'var(--danger-soft)' }
  if (s === 1) return { l: 'Đã ghi sổ', cl: 'var(--success)', bg: 'var(--success-soft)' }
  return { l: 'Nháp', cl: 'var(--muted)', bg: 'var(--gray-soft)' }
}

// ---- Nhãn tiếng Việt tiêu đề panel theo doctype phổ biến ----
const DOCTYPE_VI = {
  'Stock Entry': 'Phiếu nhập / xuất kho',
  'Stock Reconciliation': 'Phiếu kiểm kê kho',
  Asset: 'Tài sản cố định',
  'Vietnam Tool and Supplies': 'Công cụ dụng cụ',
  'Journal Entry': 'Chứng từ nghiệp vụ khác',
  'Payment Entry': 'Chứng từ thanh toán',
  Budget: 'Ngân sách',
  'Vietnam Salary Sheet': 'Bảng lương',
  'Vietnam Costing Period': 'Kỳ tính giá thành',
  'Sales Invoice': 'Hóa đơn bán hàng',
  'Purchase Invoice': 'Hóa đơn mua hàng'
}
const doctypeLabel = computed(() => DOCTYPE_VI[props.doctype] || props.doctype)

// ---- In: chỉ bật với doctype có mẫu in; mở /printview (đọc-only, tab mới) ----
// Với doctype có Print Format riêng của app dùng luôn format đó; còn lại mở bản in
// mặc định ERPNext (không truyền format). Stock Entry cần phân biệt 01-VT/02-VT theo
// chiều phiếu nên ở panel này để bản in mặc định (không ép format).
const PRINT_FORMAT = {
  Asset: 'The Tai San Co Dinh S23-DN',
  'Sales Invoice': 'Hoa Don Ban Hang Noi Bo'
}
const PRINTABLE = new Set([
  'Stock Entry',
  'Stock Reconciliation',
  'Asset',
  'Journal Entry',
  'Payment Entry',
  'Sales Invoice',
  'Purchase Invoice'
])
const canPrint = computed(() => PRINTABLE.has(props.doctype))

function doPrint() {
  if (!canPrint.value || !props.name) return
  let url =
    '/printview?doctype=' +
    encodeURIComponent(props.doctype) +
    '&name=' +
    encodeURIComponent(props.name) +
    '&_lang=vi&trigger_print=1'
  const fmtName = PRINT_FORMAT[props.doctype]
  if (fmtName) url += '&format=' + encodeURIComponent(fmtName)
  window.open(url, '_blank')
}

// ---- Hiển thị 1 giá trị field theo fieldtype ----
// Tiền/số: fmt (dấu chấm ngăn nghìn); Date/Datetime: DD/MM/YYYY; Check: Có/Không;
// còn lại: chuỗi thô. Trả '' nếu rỗng (đã bị backend lọc phần lớn field rỗng).
const MONEY_TYPES = new Set(['Currency', 'Float', 'Int'])
function fmtValue(f) {
  const v = f && f.value
  if (v === null || v === undefined || v === '') return '—'
  const ft = f.fieldtype
  if (ft === 'Date' || ft === 'Datetime') return fmtDate(v)
  if (ft === 'Check') return Number(v) ? 'Có' : 'Không'
  if (MONEY_TYPES.has(ft) && typeof v === 'number') return fmt(v)
  // Link/Data/Select/Small Text/Text… hiển thị nguyên văn
  return String(v)
}

// Field số căn phải cho dễ đọc (tiền/số lượng)
function isNumeric(f) {
  return f && MONEY_TYPES.has(f.fieldtype) && typeof f.value === 'number'
}

// ---- Ô bảng con ----
function fmtCell(col, val) {
  if (val === null || val === undefined || val === '') return ''
  const ft = col.fieldtype
  if (ft === 'Date' || ft === 'Datetime') return fmtDate(val)
  if (ft === 'Check') return Number(val) ? 'Có' : 'Không'
  if (MONEY_TYPES.has(ft) && typeof val === 'number') return fmt(val)
  return String(val)
}
function isNumericCol(col) {
  return col && MONEY_TYPES.has(col.fieldtype)
}

// Danh sách bảng con (object → mảng để v-for ổn định)
const tableList = computed(() => {
  const t = (detail.value && detail.value.tables) || {}
  return Object.keys(t).map((k) => ({ key: k, ...t[k] }))
})
</script>

<template>
  <!-- inline=false: overlay + side-panel phải (nhân bản BankVoucherDetailPanel: inset 0, z cao)
       inline=true : block thường lấp đầy khung cha (nhúng trong ListDetailShell #detail) -->
  <div
    v-if="doctype && name"
    :style="inline
      ? 'height:100%;display:flex;flex-direction:column;background:var(--surface)'
      : 'position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.4);display:flex;justify-content:flex-end;animation:fadeIn .12s ease'"
    @click.self="onBackdrop"
  >
    <div
      :style="inline
        ? 'flex:1;min-height:0;width:100%;background:var(--surface);display:flex;flex-direction:column'
        : 'width:460px;max-width:calc(100vw - 40px);height:100%;background:var(--surface);border-left:1px solid var(--border);box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:slideInR .16s ease'"
    >
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border);flex:none">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 3.5h7l3 3v10H5zM12 3.5V7h3M7.5 10.5h5M7.5 13h5"></path></svg>
        </div>
        <div style="flex:1;min-width:0">
          <div style="font-size:15px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ name }}</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ doctypeLabel }} · chỉ xem</div>
        </div>
        <button class="dd-grayt" @click="close" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- loading -->
        <div v-if="loading" style="padding:40px 16px;text-align:center;color:var(--faint);font-size:12.5px">Đang tải chứng từ…</div>

        <!-- error (thử lại) -->
        <div v-else-if="error" style="padding:30px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được chứng từ</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ error }}</div>
          <button class="dd-bd" @click="load" style="margin-top:14px;height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Thử lại</button>
        </div>

        <!-- loaded -->
        <template v-else-if="detail">
          <!-- Tiêu đề + trạng thái -->
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <div style="flex:1;min-width:0">
              <div style="font-size:12.5px;font-weight:600;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ detail.title || detail.name }}</div>
              <div style="font-size:11.5px;color:var(--faint);margin-top:2px">{{ doctypeLabel }}</div>
            </div>
            <span :style="{ color: statusBadge().cl, background: statusBadge().bg }" style="font-size:11px;font-weight:600;padding:3px 9px;border-radius:20px;white-space:nowrap">{{ statusBadge().l }}</span>
          </div>

          <!-- Field chính (label : value) -->
          <div v-if="detail.fields && detail.fields.length" style="display:grid;grid-template-columns:140px 1fr;row-gap:10px;column-gap:12px;font-size:12.5px">
            <template v-for="f in detail.fields" :key="f.fieldname">
              <div style="color:var(--faint);overflow:hidden;text-overflow:ellipsis">{{ f.label }}</div>
              <div :style="{ color: 'var(--text)', textAlign: isNumeric(f) ? 'right' : 'left', fontVariantNumeric: isNumeric(f) ? 'tabular-nums' : 'normal', fontWeight: isNumeric(f) ? 600 : 400 }" style="white-space:pre-line;word-break:break-word">{{ fmtValue(f) }}</div>
            </template>
          </div>
          <div v-else style="font-size:12px;color:var(--faint);text-align:center;padding:12px 0">Chứng từ không có trường dữ liệu để hiển thị.</div>

          <!-- Bảng con (items / accounts…) -->
          <div v-for="tb in tableList" :key="tb.key" style="margin-top:18px">
            <div style="font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:6px">{{ tb.label }} <span style="color:var(--faint);font-weight:400">({{ tb.total_rows }} dòng)</span></div>
            <div style="border:1px solid var(--border);border-radius:9px;overflow:hidden">
              <div style="overflow-x:auto">
                <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:11.5px">
                  <thead>
                    <tr>
                      <th
                        v-for="col in tb.columns"
                        :key="col.fieldname"
                        style="padding:6px 9px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11px;font-weight:600;color:var(--muted);white-space:nowrap"
                        :style="{ textAlign: isNumericCol(col) ? 'right' : 'left' }"
                      >{{ col.label }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(r, ri) in tb.rows" :key="ri">
                      <td
                        v-for="col in tb.columns"
                        :key="col.fieldname"
                        style="padding:6px 9px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:180px"
                        :style="{ textAlign: isNumericCol(col) ? 'right' : 'left', fontVariantNumeric: isNumericCol(col) ? 'tabular-nums' : 'normal', color: 'var(--text)' }"
                      >{{ fmtCell(col, r[col.fieldname]) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-if="tb.total_rows > tb.rows.length" style="padding:5px 9px;background:var(--surface2);border-top:1px solid var(--border);font-size:11px;color:var(--faint);text-align:center">… và {{ tb.total_rows - tb.rows.length }} dòng nữa (mở bản in để xem đầy đủ)</div>
            </div>
          </div>
        </template>
      </div>

      <!-- Footer: In (nếu doctype in được) + Đóng -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border);flex:none">
        <button v-if="canPrint && detail" class="dd-bd" @click="doPrint" title="Mở bản in (tab mới)" style="display:flex;align-items:center;gap:6px;height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">
          <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7.5V3.5h8v4M6 15h8v2.5H6zM6 15H4.5v-4a1.5 1.5 0 011.5-1.5h8a1.5 1.5 0 011.5 1.5v4H14M14 12.5h.01"></path></svg>In
        </button>
        <div style="flex:1"></div>
        <button class="dd-bd" @click="close" style="height:34px;padding:0 16px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dd-bd:hover { border-color: var(--border2) !important; }
.dd-grayt:hover { background: var(--gray-soft) !important; color: var(--text) !important; }
@keyframes slideInR { from { transform: translateX(24px); opacity: .6; } to { transform: translateX(0); opacity: 1; } }
</style>
