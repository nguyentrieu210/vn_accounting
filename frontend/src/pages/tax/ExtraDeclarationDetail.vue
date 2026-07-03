<template>
  <!-- Chi tiết tờ khai thuế MỞ RỘNG (01/TTĐB · 01/TAIN · 02/GTGT · 03/GTGT) —
       component generic theo config từng mẫu, cùng token/style TaxDeclarationDetail.
       Nhập liệu dòng khi còn Nháp → Lưu: server validate() tự tính lại toàn bộ. -->
  <div>
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <button class="icon-btn" title="Về danh sách" @click="$emit('back')" style="display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l-6 6 6 6"></path></svg></button>
      <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Tờ khai {{ doc.name || name || '' }}</h1>
      <span v-if="doc.name" :style="{ background: status.bg, color: status.cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11px;font-weight:600;flex:none"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ status.label }}</span>
      <div style="flex:1"></div>
      <button v-if="doc.name && canEdit" class="btn-primary" :disabled="saving" @click="save" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;flex:none">{{ saving ? 'Đang lưu…' : 'Lưu và tính lại' }}</button>
      <button v-if="doc.name" class="btn-ghost" @click="printView" style="height:30px;padding:0 13px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;flex:none">In tờ khai ({{ code }})</button>
    </div>
    <div style="font-size:12.5px;color:var(--faint);margin-top:2px">{{ cfg.subtitle }}</div>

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

      <!-- Bảng dòng nhập liệu -->
      <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4h14M3 10h14M3 16h9"></path></svg>
          <span style="font-size:13.5px;font-weight:600">{{ cfg.linesTitle }}</span>
          <span style="font-size:11.5px;color:var(--faint)">— {{ canEdit ? 'nhập liệu rồi bấm Lưu và tính lại; cột tự tính do máy chủ tính khi lưu' : 'tờ khai đã ghi sổ — chỉ xem' }}</span>
        </div>
        <div style="overflow-x:auto">
          <table style="width:100%;border-collapse:collapse;font-size:12px">
            <thead>
              <tr>
                <th style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;color:var(--muted);font-weight:600;white-space:nowrap">#</th>
                <th v-for="c in cfg.columns" :key="c.key" :style="{ textAlign: c.type === 'number' ? 'right' : 'left' }" style="padding:8px 10px;border-bottom:1px solid var(--border);color:var(--muted);font-weight:600;white-space:nowrap">{{ c.label }}</th>
                <th v-if="canEdit" style="padding:8px 10px;border-bottom:1px solid var(--border)"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, idx) in doc.lines || []" :key="idx">
                <td style="padding:6px 10px;border-bottom:1px solid var(--border);color:var(--faint)">{{ idx + 1 }}</td>
                <td v-for="c in cfg.columns" :key="c.key" style="padding:4px 6px;border-bottom:1px solid var(--border)">
                  <!-- Cột tự tính (server) — chỉ hiển thị -->
                  <span v-if="c.readonly" style="display:block;text-align:right;font-variant-numeric:tabular-nums;padding:4px">{{ fmtNum(row[c.key]) }}</span>
                  <template v-else-if="canEdit">
                    <select v-if="c.type === 'select'" v-model="row[c.key]" style="width:100%;min-width:160px;height:27px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;padding:0 6px">
                      <option value=""></option>
                      <option v-for="o in c.options" :key="o" :value="o">{{ o }}</option>
                    </select>
                    <input v-else-if="c.type === 'number'" type="number" v-model.number="row[c.key]" :style="{ minWidth: c.wide ? '120px' : '90px' }" style="width:100%;height:27px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;padding:0 6px;text-align:right" />
                    <input v-else-if="c.type === 'date'" type="date" v-model="row[c.key]" style="width:100%;min-width:120px;height:27px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;padding:0 6px" />
                    <input v-else type="text" v-model="row[c.key]" :style="{ minWidth: c.wide ? '160px' : '90px' }" style="width:100%;height:27px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;padding:0 6px" />
                  </template>
                  <span v-else :style="{ textAlign: c.type === 'number' ? 'right' : 'left' }" style="display:block;font-variant-numeric:tabular-nums;padding:4px">{{ c.type === 'number' ? fmtNum(row[c.key]) : (row[c.key] || '') }}</span>
                </td>
                <td v-if="canEdit" style="padding:4px 6px;border-bottom:1px solid var(--border);text-align:center">
                  <button class="icon-btn" title="Xóa dòng" @click="removeLine(idx)" style="display:grid;place-items:center;width:24px;height:24px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--danger);cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
                </td>
              </tr>
              <tr v-if="!(doc.lines || []).length">
                <td :colspan="cfg.columns.length + 2" style="padding:18px 16px;text-align:center;color:var(--faint);font-size:12px">{{ cfg.emptyText }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="canEdit" style="padding:10px 16px;border-top:1px solid var(--border)">
          <button class="btn-ghost" @click="addLine" style="height:28px;padding:0 12px;border:1px dashed var(--border2);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer">+ Thêm dòng</button>
        </div>
      </div>

      <!-- Tổng hợp nghĩa vụ thuế: field nhập tay + field tự tính -->
      <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h12v13H4zM7 8h6M7 11.5h6"></path></svg>
          <span style="font-size:13.5px;font-weight:600">{{ cfg.totalsTitle }}</span>
          <span style="font-size:11.5px;color:var(--faint)">— số tự tính do máy chủ tính khi lưu</span>
        </div>
        <div v-for="t in cfg.totals" :key="t.key" :style="{ background: t.strong ? 'var(--surface2)' : 'transparent' }" style="display:flex;align-items:center;gap:12px;padding:9px 16px;border-bottom:1px solid var(--border);font-size:12.5px">
          <span :style="{ fontWeight: t.strong ? 600 : 400 }" style="flex:1;min-width:0;color:var(--text)">{{ t.label }}</span>
          <input v-if="t.manual && canEdit" type="number" v-model.number="doc[t.key]" style="width:180px;flex:none;height:27px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;padding:0 8px;text-align:right" />
          <span v-else :style="{ fontWeight: t.strong ? 700 : 500 }" style="width:180px;flex:none;text-align:right;font-variant-numeric:tabular-nums">{{ fmtNum(doc[t.key]) }}</span>
        </div>
      </div>
    </template>

    <div style="text-align:center;font-size:11.5px;color:var(--faint);margin-top:14px">Tờ khai ở trạng thái Nháp → Đã nộp · Căn cứ: Luật Quản lý thuế 38/2019/QH14 · Thông tư 80/2021/TT-BTC</div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { callMethod, updateDoc, toast } from '../../api.js'

const props = defineProps({
  code: { type: String, default: '01/TTĐB' },
  name: { type: String, default: '' }
})
defineEmits(['back'])

const doc = ref({})
const loading = ref(true)
const error = ref('')
const saving = ref(false)

// Nhóm ngành 03/GTGT — phải khớp CHÍNH XÁC options của Vietnam VAT Direct Line
// (utils/tax_extra_common.DIRECT_VAT_GROUPS); server gán tỷ lệ % khi lưu.
const DIRECT_GROUPS = [
  'Phân phối, cung cấp hàng hóa (1%)',
  'Dịch vụ, xây dựng không bao thầu nguyên vật liệu (5%)',
  'Sản xuất, vận tải, dịch vụ có gắn với hàng hóa, xây dựng có bao thầu nguyên vật liệu (3%)',
  'Hoạt động kinh doanh khác (2%)'
]

// Config generic theo mẫu tờ khai: doctype + cột dòng + field tổng (manual = nhập tay).
const CONFIG = {
  '01/TTĐB': {
    doctype: 'Vietnam Excise Tax Declaration',
    printFormat: 'To Khai Thue TTDB 01TTDB',
    subtitle: 'Tờ khai thuế tiêu thụ đặc biệt 01/TTĐB — giá tính thuế TTĐB = giá bán chưa VAT/(1+thuế suất)',
    linesTitle: 'Hàng hóa, dịch vụ chịu thuế TTĐB',
    emptyText: 'Chưa có dòng nào — bấm “+ Thêm dòng” để kê hàng hóa, dịch vụ chịu thuế TTĐB.',
    totalsTitle: 'Tổng hợp nghĩa vụ thuế TTĐB',
    columns: [
      { key: 'item_name', label: 'Tên HHDV chịu TTĐB', type: 'text', wide: true },
      { key: 'uom', label: 'ĐVT', type: 'text' },
      { key: 'quantity', label: 'Sản lượng', type: 'number' },
      { key: 'unit_price_excl_vat', label: 'Đơn giá chưa VAT', type: 'number', wide: true },
      { key: 'excise_rate', label: 'Thuế suất TTĐB (%)', type: 'number' },
      { key: 'revenue_excl_vat', label: 'Doanh thu chưa VAT', readonly: true },
      { key: 'taxable_value', label: 'Giá tính thuế TTĐB', readonly: true },
      { key: 'excise_amount', label: 'Tiền thuế TTĐB', readonly: true }
    ],
    newLine: () => ({ item_name: '', uom: '', quantity: 0, unit_price_excl_vat: 0, excise_rate: 0 }),
    totals: [
      { key: 'total_revenue_excl_vat', label: 'Tổng doanh thu bán chưa có thuế GTGT' },
      { key: 'total_taxable_value', label: 'Tổng giá tính thuế TTĐB' },
      { key: 'total_excise_tax', label: 'Tổng thuế TTĐB phát sinh trong kỳ', strong: true },
      { key: 'excise_deductible', label: 'Thuế TTĐB được khấu trừ (nhập tay)', manual: true },
      { key: 'excise_payable', label: 'Thuế TTĐB phải nộp trong kỳ (= phát sinh − khấu trừ)', strong: true }
    ]
  },
  '01/TAIN': {
    doctype: 'Vietnam Resource Tax Declaration',
    printFormat: 'To Khai Thue Tai Nguyen 01TAIN',
    subtitle: 'Tờ khai thuế tài nguyên 01/TAIN — thuế phát sinh = sản lượng × giá tính thuế đơn vị × thuế suất',
    linesTitle: 'Tài nguyên khai thác trong kỳ',
    emptyText: 'Chưa có dòng nào — bấm “+ Thêm dòng” để kê loại tài nguyên tính thuế.',
    totalsTitle: 'Tổng hợp nghĩa vụ thuế tài nguyên',
    columns: [
      { key: 'resource_name', label: 'Tên loại tài nguyên', type: 'text', wide: true },
      { key: 'uom', label: 'ĐVT', type: 'text' },
      { key: 'quantity', label: 'Sản lượng tính thuế', type: 'number' },
      { key: 'unit_price', label: 'Giá tính thuế đơn vị', type: 'number', wide: true },
      { key: 'tax_rate', label: 'Thuế suất (%)', type: 'number' },
      { key: 'tax_amount', label: 'Thuế phát sinh', readonly: true }
    ],
    newLine: () => ({ resource_name: '', uom: '', quantity: 0, unit_price: 0, tax_rate: 0 }),
    totals: [
      { key: 'total_resource_tax', label: 'Tổng thuế tài nguyên phát sinh trong kỳ', strong: true },
      { key: 'resource_tax_exemption', label: 'Thuế tài nguyên được miễn, giảm (nhập tay)', manual: true },
      { key: 'resource_tax_payable', label: 'Thuế tài nguyên phải nộp trong kỳ (= phát sinh − miễn giảm)', strong: true }
    ]
  },
  '02/GTGT': {
    doctype: 'Vietnam VAT Investment Declaration',
    printFormat: 'To Khai 02 GTGT',
    subtitle: 'Tờ khai thuế GTGT dự án đầu tư 02/GTGT — VAT đầu vào của dự án đầu tư đề nghị hoàn, chỉ tiêu [21]-[32] rút gọn',
    linesTitle: 'Bảng kê hóa đơn HHDV mua vào của dự án đầu tư',
    emptyText: 'Chưa có hóa đơn nào — bấm “+ Thêm dòng” để kê hóa đơn đầu vào của dự án đầu tư.',
    totalsTitle: 'Chỉ tiêu [21] - [32] (rút gọn)',
    columns: [
      { key: 'invoice_no', label: 'Số hóa đơn', type: 'text' },
      { key: 'invoice_date', label: 'Ngày hóa đơn', type: 'date' },
      { key: 'supplier_name', label: 'Tên người bán', type: 'text', wide: true },
      { key: 'supplier_tax_id', label: 'MST người bán', type: 'text' },
      { key: 'taxable_value', label: 'Giá trị chưa thuế', type: 'number', wide: true },
      { key: 'vat_amount', label: 'Thuế GTGT đầu vào', type: 'number', wide: true }
    ],
    newLine: () => ({ invoice_no: '', invoice_date: '', supplier_name: '', supplier_tax_id: '', taxable_value: 0, vat_amount: 0 }),
    totals: [
      { key: 'ct21_carried_forward', label: '[21] VAT đầu vào DAĐT chưa hoàn kỳ trước chuyển sang (nhập tay)', manual: true },
      { key: 'ct22_total_taxable', label: '[22] Giá trị HHDV mua vào của DAĐT (chưa có thuế)' },
      { key: 'ct23_total_vat', label: '[23] Thuế GTGT đầu vào của DAĐT phát sinh trong kỳ', strong: true },
      { key: 'ct28a_cumulative_vat', label: '[28a] VAT đầu vào DAĐT lũy kế chưa hoàn ([21]+[23])', strong: true },
      { key: 'ct30_refund_requested', label: '[30] VAT đủ điều kiện đề nghị hoàn (nhập tay, ≤ [28a])', manual: true },
      { key: 'ct32_carry_forward', label: '[32] VAT chưa hoàn chuyển kỳ sau ([28a]−[30])', strong: true }
    ]
  },
  '03/GTGT': {
    doctype: 'Vietnam VAT Direct Declaration',
    printFormat: 'To Khai 03 GTGT',
    subtitle: 'Tờ khai thuế GTGT 03/GTGT — phương pháp trực tiếp trên doanh thu: thuế = doanh thu × tỷ lệ % theo nhóm ngành',
    linesTitle: 'Doanh thu theo nhóm ngành nghề',
    emptyText: 'Chưa có dòng nào — bấm “+ Thêm dòng” để kê doanh thu theo nhóm ngành nghề.',
    totalsTitle: 'Tổng hợp nghĩa vụ thuế GTGT',
    columns: [
      { key: 'business_group', label: 'Nhóm ngành nghề', type: 'select', options: DIRECT_GROUPS },
      { key: 'revenue', label: 'Doanh thu chịu thuế', type: 'number', wide: true },
      { key: 'tax_rate', label: 'Tỷ lệ (%)', readonly: true },
      { key: 'tax_amount', label: 'Thuế GTGT phải nộp', readonly: true }
    ],
    newLine: () => ({ business_group: '', revenue: 0 }),
    totals: [
      { key: 'total_revenue', label: 'Tổng doanh thu HHDV chịu thuế trong kỳ', strong: true },
      { key: 'total_direct_vat', label: 'Tổng thuế GTGT phải nộp trong kỳ', strong: true }
    ]
  }
}

const cfg = computed(() => CONFIG[props.code] || CONFIG['01/TTĐB'])
const code = computed(() => props.code)
const canEdit = computed(() => (doc.value || {}).docstatus === 0)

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
  return n.toLocaleString('vi-VN', { maximumFractionDigits: 2 })
}

const infoFields = computed(() => {
  const d = doc.value || {}
  const out = [
    { label: 'Công ty', value: d.company || '—' },
    { label: 'Mẫu tờ khai', value: props.code },
    { label: 'Kỳ tính thuế theo', value: d.period_type || '—' },
    { label: 'Kỳ / Năm', value: `${d.period_number || '—'} / ${d.fiscal_year_number || '—'}` },
    { label: 'Từ ngày — Đến ngày', value: `${fmtDate(d.from_date)} — ${fmtDate(d.to_date)}` },
    { label: '[04] Tên người nộp thuế', value: d.taxpayer_name || '—' },
    { label: '[05] Mã số thuế', value: d.tax_id || '—' },
    { label: '[02] Lần đầu', value: d.is_first_time ? 'Có' : 'Không' }
  ]
  if (!d.is_first_time && d.amendment_no) out.push({ label: '[03] Bổ sung lần thứ', value: String(d.amendment_no) })
  if (props.code === '02/GTGT' && (d.project || d.project_name)) out.push({ label: 'Dự án đầu tư', value: d.project_name || d.project })
  return out
})

async function load() {
  if (!props.name) return
  loading.value = true
  error.value = ''
  try {
    // Đọc server-side qua api/tax_extra.get_extra_declaration (guard company + role).
    doc.value = await callMethod('vn_accounting.api.tax_extra.get_extra_declaration', {
      code: props.code,
      name: props.name
    })
  } catch (e) {
    doc.value = {}
    error.value = e.message || 'Lỗi không xác định'
  } finally {
    loading.value = false
  }
}

function addLine() {
  if (!doc.value.lines) doc.value.lines = []
  doc.value.lines.push(cfg.value.newLine())
}

function removeLine(idx) {
  ;(doc.value.lines || []).splice(idx, 1)
}

async function save() {
  const d = doc.value
  if (!d || !d.name || d.docstatus !== 0) return
  saving.value = true
  try {
    // Lưu dòng + field nhập tay; validate() server tự tính lại toàn bộ số tự tính.
    const payload = { lines: d.lines || [] }
    for (const t of cfg.value.totals) {
      if (t.manual) payload[t.key] = Number(d[t.key] || 0)
    }
    await updateDoc(cfg.value.doctype, d.name, payload)
    await load()
    toast('Đã lưu và tính lại tờ khai ' + props.code, 'success')
  } catch (e) {
    toast('Không lưu được tờ khai: ' + e.message, 'danger')
  } finally {
    saving.value = false
  }
}

function printView() {
  if (!doc.value || !doc.value.name) return
  const url =
    '/printview?doctype=' +
    encodeURIComponent(cfg.value.doctype) +
    '&name=' +
    encodeURIComponent(doc.value.name) +
    '&format=' +
    encodeURIComponent(cfg.value.printFormat) +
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
