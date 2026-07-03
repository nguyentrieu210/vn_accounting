<script setup>
// Side panel xem nhanh chứng từ — port pixel-faithful từ design "Toka Kế Toán.dc.html" (dòng 554-593)
import { computed } from 'vue'
import { state, closePanel, goForm, fmt, fmtDate, stMap, printVoucher, amendDoc, loadVersions } from './cashStore'
import { toast } from '../../api'

// Dòng danh sách tương ứng (đã map từ Journal Entry thật)
const row = computed(() => state.docs.find((d) => String(d.id) === String(state.panelName)) || null)
const meta = computed(() => (row.value ? stMap[row.value.st] : stMap.nhap))
const locked = computed(() => !!row.value && row.value.st === 'khoa')
const cancelled = computed(() => !!row.value && row.value.st === 'huy')
const lockText = computed(
  () => 'Chứng từ thuộc kỳ đã khóa sổ (đến ' + fmtDate(state.closingDate) + ') — chỉ xem, không sửa được'
)

// WIRE THẬT: bảng định khoản dựng từ child table accounts của Journal Entry (getDoc trong cashStore.openPanel)
const accCode = (acc) => String(acc || '').split(' - ')[0].trim()
const gl = computed(() => {
  const doc = state.panelDoc
  if (!doc || !Array.isArray(doc.accounts) || !doc.accounts.length) return []
  const isThu = doc.vn_voucher_kind === 'Phiếu thu'
  const dgFallback = doc.vn_voucher_purpose || (row.value ? row.value.dg : '')
  const cash = doc.accounts.find((r) => accCode(r.account).indexOf('111') === 0)
  const others = doc.accounts.filter((r) => r !== cash)
  if (cash && others.length) {
    return others.map((r) => ({
      dg: r.user_remark || dgFallback,
      no: isThu ? accCode(cash.account) : accCode(r.account),
      co: isThu ? accCode(r.account) : accCode(cash.account),
      tien: fmt(isThu ? r.credit || r.debit || 0 : r.debit || r.credit || 0)
    }))
  }
  return doc.accounts.map((r) => ({
    dg: r.user_remark || dgFallback,
    no: r.debit ? accCode(r.account) : '',
    co: r.credit ? accCode(r.account) : '',
    tien: fmt(r.debit || r.credit || 0)
  }))
})

const tong = computed(() => {
  const doc = state.panelDoc
  if (doc && doc.total_debit != null) return fmt(doc.total_debit)
  return row.value ? fmt(row.value.thu || row.value.chi) : ''
})

// WIRE THẬT: audit trail từ owner/modified của Journal Entry
function fmtDT(v) {
  if (!v) return ''
  const s = String(v)
  const p = s.slice(0, 10).split('-')
  const hm = s.slice(11, 16)
  return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]} ${hm}` : s
}
const audit = computed(() => {
  const doc = state.panelDoc
  if (!doc) return null
  return { owner: doc.owner || '', modified: fmtDT(doc.modified) }
})

function openFull() {
  if (!row.value) return
  goForm(row.value.id)
}
// In mẫu 01-TT/02-TT qua printview thật của Frappe (theo loại phiếu thu/chi)
function doPrint() {
  if (!row.value) return
  printVoucher(row.value.id, !!row.value.thu)
}
// Lập bản sửa (amend): tạo Journal Entry Nháp mới copy dữ liệu từ chứng từ Đã hủy, rồi mở form
function doAmend() {
  if (!row.value) return
  amendDoc(row.value.id)
}
// Lịch sử sửa đổi: WIRE THẬT getList Version (ref_doctype Journal Entry) → tóm tắt lần sửa gần nhất
async function doVersions() {
  if (!row.value) return
  try {
    const rows = await loadVersions(row.value.id)
    const n = Array.isArray(rows) ? rows.length : 0
    const a = audit.value
    const created = a && a.owner ? 'tạo bởi ' + a.owner : ''
    if (!n) {
      toast('Lịch sử ' + row.value.so + ': ' + (created ? created + ' · ' : '') + 'chưa có lần sửa nào ghi nhận', 'info')
      return
    }
    toast(
      'Lịch sử ' + row.value.so + ': ' + (created ? created + ' · ' : '') +
        n + ' lần sửa, gần nhất ' + fmtDT(rows[0].creation) + ' bởi ' + rows[0].owner,
      'info'
    )
  } catch (e) {
    toast('Không tải được lịch sử sửa đổi: ' + (e.message || ''), 'danger')
  }
}
</script>

<template>
  <div v-if="row" style="position:fixed;top:52px;right:0;bottom:0;width:400px;background:var(--surface);border-left:1px solid var(--border);box-shadow:var(--shadow-lg);z-index:50;display:flex;flex-direction:column;animation:popIn .16s ease">
    <div style="display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--border)">
      <svg v-if="locked" viewBox="0 0 20 20" width="15" height="15" style="color:var(--locked)" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 017 0V9M5 9h10v7.5H5z"></path></svg>
      <span style="font-size:15px;font-weight:600;font-variant-numeric:tabular-nums">{{ row.so }}</span>
      <span :style="`display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:${meta.bg};color:${meta.cl};font-size:11px;font-weight:700;letter-spacing:.03em;text-transform:uppercase`"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ meta.l }}</span>
      <div style="flex:1"></div>
      <button class="h-grayt" @click="closePanel" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
    </div>
    <div v-if="locked" style="display:flex;align-items:center;gap:8px;padding:9px 16px;background:var(--locked-soft);border-bottom:1px solid var(--border);font-size:12px;color:var(--locked);font-weight:500">
      <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 017 0V9M5 9h10v7.5H5z"></path></svg>
      {{ lockText }}
    </div>
    <div style="flex:1;overflow:auto;padding:16px">
      <div style="display:grid;grid-template-columns:110px 1fr;gap:9px 12px;font-size:12.5px">
        <span style="color:var(--faint)">Đối tượng</span><span style="font-weight:500">{{ row.dt }}</span>
        <span style="color:var(--faint)">Ngày hạch toán</span><span style="font-variant-numeric:tabular-nums">{{ row.ngay }}</span>
        <span style="color:var(--faint)">Loại nghiệp vụ</span><span>{{ row.loai }}</span>
        <span style="color:var(--faint)">Lý do</span><span>{{ row.dg }}</span>
      </div>
      <div style="margin-top:16px;border:1px solid var(--border);border-radius:9px;overflow:hidden">
        <div style="display:grid;grid-template-columns:1fr 64px 64px 110px;gap:0;padding:7px 12px;background:var(--surface2);font-size:11px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border)"><span>Diễn giải</span><span>TK Nợ</span><span>TK Có</span><span style="text-align:right">Số tiền</span></div>
        <div v-for="(g, gi) in gl" :key="gi" style="display:grid;grid-template-columns:1fr 64px 64px 110px;gap:0;padding:8px 12px;font-size:12.5px;border-bottom:1px solid var(--border)"><span style="color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ g.dg }}</span><span style="font-variant-numeric:tabular-nums;font-weight:500">{{ g.no }}</span><span style="font-variant-numeric:tabular-nums;font-weight:500">{{ g.co }}</span><span style="text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ g.tien }}</span></div>
        <div style="display:flex;justify-content:space-between;padding:9px 12px;background:var(--surface2);font-size:12.5px"><span style="color:var(--muted);font-weight:500">Tổng tiền</span><span style="font-weight:600;font-variant-numeric:tabular-nums;font-size:14px">{{ tong }}</span></div>
      </div>
      <div style="margin-top:14px;font-size:11.5px;color:var(--faint);display:flex;align-items:center;gap:6px">
        <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 5.5V10l3 2M10 17.5a7.5 7.5 0 110-15 7.5 7.5 0 010 15"></path></svg>
        <template v-if="audit">Tạo bởi {{ audit.owner }} · sửa lần cuối {{ audit.modified }} · <span @click="doVersions" style="color:var(--primary);cursor:pointer">Lịch sử sửa đổi</span></template>
        <template v-else>Đang tải chứng từ… · <span @click="doVersions" style="color:var(--primary);cursor:pointer">Lịch sử sửa đổi</span></template>
      </div>
    </div>
    <div style="display:flex;gap:8px;padding:12px 16px;border-top:1px solid var(--border)">
      <!-- Chứng từ Đã hủy: không sửa trực tiếp — chỉ Lập bản sửa (amend) tạo bản Nháp mới -->
      <button v-if="cancelled" class="h-prim" @click="doAmend" style="flex:1;height:34px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Lập bản sửa (amend) →</button>
      <button v-else class="h-prim" @click="openFull" style="flex:1;height:34px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Mở trang đầy đủ →</button>
      <button class="h-bd" @click="doPrint" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">In</button>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
</style>
