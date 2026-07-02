<template>
  <!-- Bảng kê hóa đơn (mua vào / bán ra) — cột theo doctype Vietnam VAT *Register Line -->
  <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
    <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
      <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3h14v14H3zM3 8h14M8 8v9"></path></svg>
      <span style="font-size:13.5px;font-weight:600">{{ title }}</span>
      <span style="font-size:11.5px;color:var(--faint)">— {{ rows.length }} dòng</span>
    </div>

    <div v-if="!rows.length" style="padding:24px 16px;text-align:center">
      <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);color:var(--faint);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 5h14M3 10h14M3 15h9"></path></svg></div>
      <div style="font-size:12.5px;color:var(--muted);max-width:520px;margin:0 auto;line-height:1.55">{{ emptyText }}</div>
    </div>

    <div v-else style="overflow-x:auto">
      <table style="width:100%;min-width:760px;border-collapse:separate;border-spacing:0;font-size:12px">
        <thead>
          <tr>
            <th v-for="c in COLS" :key="c.key" :style="{ textAlign: c.num ? 'right' : 'left', width: c.w }" style="padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11px;font-weight:600;color:var(--muted);white-space:nowrap">{{ c.label }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in rows" :key="i">
            <td v-for="c in COLS" :key="c.key" :style="{ textAlign: c.num ? 'right' : 'left' }" style="padding:7px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;white-space:nowrap">{{ cellVal(r, c) }}</td>
          </tr>
        </tbody>
        <tfoot>
          <tr style="background:var(--surface2)">
            <td :colspan="COLS.length - 3" style="padding:8px 12px;font-weight:600;color:var(--muted)">Tổng cộng</td>
            <td style="padding:8px 12px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums">{{ fmtNum(totalTaxable) }}</td>
            <td style="padding:8px 12px"></td>
            <td style="padding:8px 12px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums">{{ fmtNum(totalVat) }}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  title: { type: String, default: '' },
  emptyText: { type: String, default: '' },
  rows: { type: Array, default: () => [] }
})

// Cột theo fieldname doctype Vietnam VAT Purchase/Sales Register Line
const COLS = [
  { key: 'einvoice_form_no', label: 'Mẫu số', w: '70px' },
  { key: 'einvoice_serial', label: 'Ký hiệu', w: '80px' },
  { key: 'einvoice_number', label: 'Số HĐ', w: '90px' },
  { key: 'invoice_date', label: 'Ngày HĐ', w: '90px', date: true },
  { key: 'party_name', label: 'Tên đối tác' },
  { key: 'party_tax_id', label: 'MST', w: '110px' },
  { key: 'taxable_value', label: 'Giá trị chưa thuế', w: '130px', num: true },
  { key: 'vat_rate', label: 'Thuế suất', w: '80px' },
  { key: 'vat_amount', label: 'Tiền thuế', w: '120px', num: true }
]

function fmtDate(s) {
  if (!s) return '—'
  const [d] = String(s).split(' ')
  const [y, m, dd] = (d || '').split('-')
  if (!y) return s
  return `${dd}/${m}/${y}`
}

function fmtNum(v) {
  return Number(v || 0).toLocaleString('vi-VN', { maximumFractionDigits: 0 })
}

function cellVal(r, c) {
  const v = r[c.key]
  if (c.date) return fmtDate(v)
  if (c.num) return fmtNum(v)
  return v === null || v === undefined || v === '' ? '—' : String(v)
}

const totalTaxable = computed(() => props.rows.reduce((s, r) => s + Number(r.taxable_value || 0), 0))
const totalVat = computed(() => props.rows.reduce((s, r) => s + Number(r.vat_amount || 0), 0))
</script>
