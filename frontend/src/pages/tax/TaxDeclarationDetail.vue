<template>
  <!-- Chi tiết Vietnam Tax Declaration — dựng bằng token/style chung của design.
       Lấy dữ liệu hóa đơn (run_doc_method fetch_invoices) → chỉ tiêu [21]-[43] + 2 bảng kê + In tờ khai 01/GTGT. -->
  <div>
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <button class="icon-btn" title="Về danh sách" @click="$emit('back')" style="display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l-6 6 6 6"></path></svg></button>
      <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Tờ khai {{ doc.name || name || '' }}</h1>
      <span v-if="doc.name" :style="{ background: status.bg, color: status.cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11px;font-weight:600;flex:none"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ status.label }}</span>
      <div style="flex:1"></div>
      <button v-if="doc.name && doc.docstatus === 0" class="btn-primary" :disabled="fetching || saving" @click="fetchData" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;flex:none">{{ fetching ? 'Đang lấy dữ liệu…' : fetchLabel }}</button>
      <button v-if="doc.name" class="btn-ghost" @click="printView" style="height:30px;padding:0 13px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;flex:none">In tờ khai ({{ doc.declaration_type || '01/GTGT' }})</button>
    </div>
    <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Khai thuế GTGT, TNCN, TNDN — nộp qua cổng Thuế điện tử</div>

    <!-- Loading -->
    <div v-if="loading" style="margin-top:16px;padding:40px 16px;text-align:center;color:var(--faint);font-size:12.5px">Đang tải tờ khai…</div>

    <!-- Error -->
    <div v-else-if="error" style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:28px 16px;text-align:center">
      <div style="width:44px;height:44px;border-radius:12px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 6v5M10 13.5v.1M10 2.5a7.5 7.5 0 100 15 7.5 7.5 0 000-15z"></path></svg></div>
      <div style="font-size:12.5px;font-weight:600">Không mở được tờ khai</div>
      <div style="font-size:12px;color:var(--faint);margin-top:3px">{{ error }}</div>
      <button class="btn-ghost" @click="load" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
    </div>

    <template v-else-if="doc.name">
      <!-- Thông tin tờ khai -->
      <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h10V17l-2.5-1.4L10 17l-2.5-1.4L5 17zM8 6.8h4.5M8 10h4.5"></path></svg>
          <span style="font-size:13.5px;font-weight:600">Thông tin tờ khai</span>
        </div>
        <div v-for="f in infoFields" :key="f.label" style="display:flex;gap:12px;padding:10px 16px;border-bottom:1px solid var(--border);font-size:12.5px">
          <span style="width:220px;flex:none;color:var(--muted)">{{ f.label }}</span>
          <span style="flex:1;min-width:0;font-weight:500;font-variant-numeric:tabular-nums;word-break:break-word">{{ f.value }}</span>
        </div>
      </div>

      <!-- Chỉ tiêu — nhãn/công thức theo từng loại tờ khai -->
      <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4h14M3 10h14M3 16h9"></path></svg>
          <span style="font-size:13.5px;font-weight:600">{{ indicatorTitle }}</span>
          <span style="font-size:11.5px;color:var(--faint)">— {{ indicatorHint }}</span>
        </div>
        <div v-for="i in indicators" :key="i.key" :style="{ background: i.strong ? 'var(--surface2)' : 'transparent' }" style="display:flex;gap:12px;padding:9px 16px;border-bottom:1px solid var(--border);font-size:12.5px">
          <span :style="{ fontWeight: i.strong ? 600 : 400 }" style="flex:1;min-width:0;color:var(--text)">{{ i.label }}</span>
          <span :style="{ fontWeight: i.strong ? 700 : 500 }" style="width:180px;flex:none;text-align:right;font-variant-numeric:tabular-nums">{{ i.value }}</span>
        </div>
      </div>

      <!-- Bảng kê hóa đơn — chỉ áp dụng cho 01/GTGT -->
      <template v-if="declType === '01/GTGT'">
        <RegisterTable
          title="Bảng kê hóa đơn HHDV mua vào (BKMV 01-2/GTGT)"
          empty-text="Chưa có hóa đơn mua vào trong kỳ — bấm “Lấy dữ liệu hóa đơn trong kỳ” để tổng hợp từ Hóa đơn mua hàng đã ghi sổ."
          :rows="doc.purchase_register || []"
          :editable="canEdit"
          :disabled="registerSaving"
          kind="purchase"
          @toggle-exclude="onToggle('purchase_register', $event)"
          @set-purpose="onSetPurpose('purchase_register', $event)"
        />
        <RegisterTable
          title="Bảng kê hóa đơn HHDV bán ra (BKBR 01-1/GTGT)"
          empty-text="Chưa có hóa đơn bán ra trong kỳ — bấm “Lấy dữ liệu hóa đơn trong kỳ” để tổng hợp từ Hóa đơn bán hàng đã ghi sổ."
          :rows="doc.sales_register || []"
          :editable="canEdit"
          :disabled="registerSaving"
          kind="sales"
          @toggle-exclude="onToggle('sales_register', $event)"
        />
        <div v-if="canEdit && (doc.purchase_register || []).length + (doc.sales_register || []).length" style="margin-top:8px;font-size:11.5px;color:var(--faint);text-align:right">
          <span v-if="registerSaving">Đang lưu và tính lại chỉ tiêu…</span>
          <span v-else>Thay đổi lựa chọn hóa đơn / mục đích sử dụng được lưu và tính lại chỉ tiêu ngay.</span>
        </div>
      </template>
    </template>

    <div style="text-align:center;font-size:11.5px;color:var(--faint);margin-top:14px">Tờ khai ở trạng thái Nháp → Đã nộp → Đã được chấp nhận · Căn cứ: Luật Quản lý thuế 38/2019/QH14 · Thông tư 80/2021/TT-BTC</div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { getDoc, updateDoc, callMethod, toast } from '../../api.js'
import RegisterTable from './RegisterTable.vue'

const props = defineProps({ name: { type: String, default: '' } })
defineEmits(['back'])

const doc = ref({})
const loading = ref(true)
const error = ref('')
const fetching = ref(false)
const saving = ref(false)
const registerSaving = ref(false)

// Chỉ cho chọn/loại hóa đơn khi tờ khai còn Nháp (docstatus 0).
const canEdit = computed(() => (doc.value || {}).docstatus === 0)

const FIELD_LABELS = {
  company: 'Công ty',
  declaration_type: 'Mẫu tờ khai',
  status: 'Trạng thái',
  period_type: 'Kỳ tính thuế theo',
  fiscal_year_number: 'Năm',
  period_number: 'Kỳ',
  from_date: 'Từ ngày',
  to_date: 'Đến ngày',
  taxpayer_name: '[04] Tên người nộp thuế',
  tax_id: '[05] Mã số thuế',
  is_first_time: '[02] Lần đầu',
  amendment_no: '[03] Bổ sung lần thứ'
}

// Chỉ tiêu 01/GTGT [21]-[43] theo đúng nhãn field JSON của doctype (config tĩnh hợp lệ — nhãn, KHÔNG phải số liệu)
const IND_DEFS_GTGT = [
  { key: 'ct21', label: '[21] Không phát sinh hoạt động mua, bán trong kỳ', check: true },
  { key: 'ct22', label: '[22] Thuế GTGT còn được khấu trừ kỳ trước chuyển sang' },
  { key: 'ct23', label: '[23] Giá trị của HHDV mua vào' },
  { key: 'ct24', label: '[24] Thuế GTGT của HHDV mua vào' },
  { key: 'ct25', label: '[25] Thuế GTGT của HHDV mua vào được khấu trừ kỳ này' },
  { key: 'ct26', label: '[26] HHDV bán ra không chịu thuế GTGT' },
  { key: 'ct27', label: '[27] HHDV bán ra chịu thuế GTGT ([29]+[30]+[32]+[32a])' },
  { key: 'ct28', label: '[28] Thuế GTGT của HHDV bán ra chịu thuế ([31]+[33])' },
  { key: 'ct29', label: '[29] HHDV bán ra chịu thuế suất 0%' },
  { key: 'ct30', label: '[30] HHDV bán ra chịu thuế suất 5%' },
  { key: 'ct31', label: '[31] Thuế GTGT của HHDV bán ra chịu thuế suất 5%' },
  { key: 'ct32', label: '[32] HHDV bán ra chịu thuế suất 10%' },
  { key: 'ct33', label: '[33] Thuế GTGT của HHDV bán ra chịu thuế suất 10%' },
  { key: 'ct32a', label: '[32a] HHDV bán ra không tính thuế' },
  { key: 'ct34', label: '[34] Tổng doanh thu HHDV bán ra ([26]+[27])', strong: true },
  { key: 'ct35', label: '[35] Tổng thuế GTGT của HHDV bán ra ([28])', strong: true },
  { key: 'ct36', label: '[36] Thuế GTGT phát sinh trong kỳ ([35]-[25])', strong: true },
  { key: 'ct37', label: '[37] Điều chỉnh giảm thuế GTGT còn khấu trừ kỳ trước' },
  { key: 'ct38', label: '[38] Điều chỉnh tăng thuế GTGT còn khấu trừ kỳ trước' },
  { key: 'ct39a', label: '[39a] Thuế GTGT nhận bàn giao được khấu trừ trong kỳ' },
  { key: 'ct40a', label: '[40a] Thuế GTGT phải nộp của hoạt động SXKD trong kỳ' },
  { key: 'ct40b', label: '[40b] Thuế GTGT mua vào dự án đầu tư bù trừ' },
  { key: 'ct40', label: '[40] Thuế GTGT còn phải nộp trong kỳ ([40a]-[40b])', strong: true },
  { key: 'ct41', label: '[41] Thuế GTGT chưa khấu trừ hết kỳ này' },
  { key: 'ct42', label: '[42] Thuế GTGT đề nghị hoàn' },
  { key: 'ct43', label: '[43] Thuế GTGT còn được khấu trừ chuyển kỳ sau ([41]-[42])', strong: true }
]

// Chỉ tiêu 03/TNDN — nhãn theo field JSON doctype (tndn_*)
const IND_DEFS_TNDN = [
  { key: 'tndn_revenue_sales', label: 'Doanh thu bán hàng và cung cấp dịch vụ (TK 511)' },
  { key: 'tndn_revenue_financial', label: 'Doanh thu hoạt động tài chính (TK 515)' },
  { key: 'tndn_revenue_other', label: 'Thu nhập khác (TK 711)' },
  { key: 'tndn_total_revenue', label: 'Tổng thu nhập (511 + 515 + 711)', strong: true },
  { key: 'tndn_cogs', label: 'Giá vốn hàng bán (TK 632)' },
  { key: 'tndn_expense_financial', label: 'Chi phí tài chính (TK 635)' },
  { key: 'tndn_expense_selling', label: 'Chi phí bán hàng (TK 641)' },
  { key: 'tndn_expense_admin', label: 'Chi phí quản lý doanh nghiệp (TK 642)' },
  { key: 'tndn_expense_other', label: 'Chi phí khác (TK 811)' },
  { key: 'tndn_total_expense', label: 'Tổng chi phí (632 + 635 + 641 + 642 + 811)', strong: true },
  { key: 'tndn_a1', label: '[A1] Tổng lợi nhuận kế toán trước thuế TNDN', strong: true },
  { key: 'tndn_adjust_increase', label: '[B] Điều chỉnh tăng tổng lợi nhuận trước thuế' },
  { key: 'tndn_adjust_decrease', label: '[B] Điều chỉnh giảm tổng lợi nhuận trước thuế' },
  { key: 'tndn_b_total', label: '[B] Tổng thu nhập chịu thuế ([A1] + tăng − giảm)', strong: true },
  { key: 'tndn_c1', label: '[C1] Thu nhập chịu thuế' },
  { key: 'tndn_loss_carried', label: '[C3a] Lỗ từ các năm trước được chuyển' },
  { key: 'tndn_c3', label: '[C3] Thu nhập tính thuế ([C1] − lỗ được chuyển)', strong: true },
  { key: 'tndn_tax_rate', label: '[C9] Thuế suất thuế TNDN (%)', pct: true },
  { key: 'tndn_tax_before_incentive', label: 'Thuế TNDN theo thuế suất ([C3] × thuế suất)' },
  { key: 'tndn_tax_incentive', label: '[C11] Thuế TNDN được miễn, giảm' },
  { key: 'tndn_tax_paid_abroad', label: 'Thuế TNDN đã nộp ở nước ngoài được trừ' },
  { key: 'tndn_c4', label: '[C4] Thuế TNDN phải nộp', strong: true },
  { key: 'tndn_tax_provisional', label: 'Thuế TNDN tạm nộp các quý trong năm' },
  { key: 'tndn_c17_payable', label: '[C17] Thuế TNDN còn phải nộp ([C4] − tạm nộp)', strong: true },
  { key: 'tndn_c17_overpaid', label: 'Thuế TNDN nộp thừa (tạm nộp − [C4])', strong: true }
]

// Chỉ tiêu 05/QTT-TNCN — nhãn theo field JSON doctype (tncn_*)
const IND_DEFS_TNCN = [
  { key: 'tncn_total_individuals', label: '[16] Tổng số cá nhân đã khấu trừ thuế trong năm', int: true },
  { key: 'tncn_total_income', label: '[17] Tổng thu nhập chịu thuế trả cho cá nhân (TK 334)' },
  { key: 'tncn_total_tax_withheld', label: '[20] Tổng số thuế TNCN đã khấu trừ (TK 3335)', strong: true },
  { key: 'tncn_tax_declared_paid', label: 'Số thuế TNCN đã khai/nộp trong năm' },
  { key: 'tncn_still_payable', label: '[21] Thuế TNCN còn phải nộp ([20] − đã nộp)', strong: true },
  { key: 'tncn_overpaid', label: 'Thuế TNCN nộp thừa / đề nghị hoàn (đã nộp − [20])', strong: true }
]

// Field số liệu server tính lại khi save — dùng để lưu doc đã mutate sau fetch_data.
const SAVE_FIELDS = {
  '01/GTGT': ['purchase_register', 'sales_register'],
  '03/TNDN': IND_DEFS_TNDN.map((i) => i.key),
  '05/QTT-TNCN': IND_DEFS_TNCN.map((i) => i.key)
}

const PRINT_FORMAT = {
  '01/GTGT': 'To Khai 01 GTGT',
  '03/TNDN': 'To Khai 03 TNDN',
  '05/QTT-TNCN': 'To Khai 05 QTT TNCN'
}

const declType = computed(() => (doc.value && doc.value.declaration_type) || '01/GTGT')

const IND_DEFS = computed(() => {
  if (declType.value === '03/TNDN') return IND_DEFS_TNDN
  if (declType.value === '05/QTT-TNCN') return IND_DEFS_TNCN
  return IND_DEFS_GTGT
})

const indicatorTitle = computed(() => {
  if (declType.value === '03/TNDN') return 'Chỉ tiêu tạm tính thuế TNDN'
  if (declType.value === '05/QTT-TNCN') return 'Chỉ tiêu khấu trừ thuế TNCN'
  return 'Chỉ tiêu tờ khai [21] – [43]'
})

const indicatorHint = computed(() => {
  if (declType.value === '03/TNDN') return 'kéo doanh thu/chi phí từ Sổ Cái, điều chỉnh nhập tay'
  if (declType.value === '05/QTT-TNCN') return 'kéo thu nhập TK 334 và thuế khấu trừ TK 3335 từ Sổ Cái'
  return 'tự tính từ 2 bảng kê hóa đơn trong kỳ'
})

const fetchLabel = computed(() =>
  declType.value === '01/GTGT' ? 'Lấy dữ liệu hóa đơn trong kỳ' : 'Lấy dữ liệu từ sổ kế toán'
)

const status = computed(() => {
  const d = doc.value || {}
  if (d.docstatus === 2) return { label: 'Đã hủy', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (d.docstatus === 1 || d.status === 'Đã nộp') return { label: 'Đã nộp', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { label: 'Nháp', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
})

function fmtDate(s) {
  if (!s) return '—'
  const [d] = String(s).split(' ')
  const [y, m, dd] = (d || '').split('-')
  if (!y) return s
  return `${dd}/${m}/${y}`
}

function fmtNum(v) {
  const n = Number(v || 0)
  return n.toLocaleString('vi-VN', { maximumFractionDigits: 0 })
}

const infoFields = computed(() => {
  const d = doc.value || {}
  const out = []
  const keys = ['company', 'declaration_type', 'status', 'period_type', 'fiscal_year_number', 'period_number', 'from_date', 'to_date', 'taxpayer_name', 'tax_id']
  for (const k of keys) {
    const v = d[k]
    if (v === null || v === undefined || v === '') continue
    const val = k === 'from_date' || k === 'to_date' ? fmtDate(v) : String(v)
    out.push({ label: FIELD_LABELS[k] || k, value: val })
  }
  out.push({ label: FIELD_LABELS.is_first_time, value: d.is_first_time ? 'Có' : 'Không' })
  if (!d.is_first_time && d.amendment_no) out.push({ label: FIELD_LABELS.amendment_no, value: String(d.amendment_no) })
  return out
})

function fmtPct(v) {
  const n = Number(v || 0)
  return n.toLocaleString('vi-VN', { maximumFractionDigits: 2 }) + '%'
}

const indicators = computed(() => {
  const d = doc.value || {}
  return IND_DEFS.value.map((i) => {
    let value
    if (i.check) value = d[i.key] ? 'Có' : 'Không'
    else if (i.pct) value = fmtPct(d[i.key])
    else if (i.int) value = Number(d[i.key] || 0).toLocaleString('vi-VN')
    else value = fmtNum(d[i.key])
    return { key: i.key, label: i.label, strong: !!i.strong, value }
  })
})

async function load() {
  if (!props.name) return
  loading.value = true
  error.value = ''
  try {
    doc.value = await getDoc('Vietnam Tax Declaration', props.name)
  } catch (e) {
    doc.value = {}
    error.value = e.message || 'Lỗi không xác định'
  } finally {
    loading.value = false
  }
}

async function fetchData() {
  const d = doc.value
  if (!d || !d.name || d.docstatus !== 0) return
  const type = d.declaration_type || '01/GTGT'
  fetching.value = true
  try {
    // run_doc_method (desk form utils) chạy fetch_data trên doc đọc từ DB theo dt/dn;
    // trả về doc đã mutate trong message.docs[0] — CHƯA lưu (giống desk: dirty rồi save).
    // fetch_data tự phân nhánh: 01/GTGT đổ bảng kê hóa đơn, 03/TNDN + 05/QTT-TNCN kéo từ Sổ Cái.
    const res = await callMethod('run_doc_method', {
      dt: 'Vietnam Tax Declaration',
      dn: d.name,
      method: 'fetch_data'
    })
    const updated = res && res.docs && res.docs.find((x) => x.name === d.name)
    if (!updated) {
      throw new Error('Máy chủ không trả về dữ liệu tờ khai sau khi lấy dữ liệu')
    }
    // Lưu các field server đã mutate; validate() server tự tính lại toàn bộ chỉ tiêu khi save.
    saving.value = true
    const payload = {}
    for (const f of SAVE_FIELDS[type] || []) {
      if (f === 'purchase_register' || f === 'sales_register') payload[f] = updated[f] || []
      else payload[f] = updated[f] ?? 0
    }
    await updateDoc('Vietnam Tax Declaration', d.name, payload)
    await load()
    if (type === '01/GTGT') {
      const p = (doc.value.purchase_register || []).length
      const s = (doc.value.sales_register || []).length
      toast(`Đã lấy ${p} hóa đơn mua vào, ${s} hóa đơn bán ra`, 'success')
    } else {
      toast('Đã lấy số liệu từ sổ kế toán (DRAFT — cần đối chiếu Phụ lục gốc)', 'success')
    }
  } catch (e) {
    toast('Không lấy được dữ liệu: ' + e.message, 'danger')
  } finally {
    fetching.value = false
    saving.value = false
  }
}

// ---- Chọn chứng từ thủ công cho bảng kê (loại / mục đích sử dụng) ----
// Mutate dòng bảng kê tương ứng rồi lưu cả 2 register; validate() server tính
// lại toàn bộ chỉ tiêu ([23]/[24]/[25]/[36]…) đã trừ hóa đơn bị loại.
async function persistRegisters() {
  const d = doc.value
  if (!d || !d.name || d.docstatus !== 0) return
  registerSaving.value = true
  try {
    await updateDoc('Vietnam Tax Declaration', d.name, {
      purchase_register: d.purchase_register || [],
      sales_register: d.sales_register || []
    })
    await load()
  } catch (e) {
    toast('Không lưu được lựa chọn hóa đơn: ' + e.message, 'danger')
    await load()
  } finally {
    registerSaving.value = false
  }
}

function onToggle(table, { index, exclude }) {
  const rows = doc.value[table]
  if (!rows || !rows[index]) return
  rows[index].exclude = exclude
  persistRegisters()
}

function onSetPurpose(table, { index, usage_purpose }) {
  const rows = doc.value[table]
  if (!rows || !rows[index]) return
  rows[index].usage_purpose = usage_purpose
  persistRegisters()
}

function printView() {
  if (!doc.value || !doc.value.name) return
  const type = doc.value.declaration_type || '01/GTGT'
  const url =
    '/printview?doctype=' +
    encodeURIComponent('Vietnam Tax Declaration') +
    '&name=' +
    encodeURIComponent(doc.value.name) +
    '&format=' +
    encodeURIComponent(PRINT_FORMAT[type] || 'To Khai 01 GTGT') +
    '&no_letterhead=0&_lang=vi'
  window.open(url, '_blank')
}

watch(() => props.name, load)
onMounted(load)
</script>

<style scoped>
.icon-btn:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
</style>
