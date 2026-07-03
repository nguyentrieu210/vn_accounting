<template>
  <!-- Công cụ công nợ — 3 tab: Đối trừ chứng từ · Bù trừ 131↔331 · Nhắc nợ -->
  <div style="height:100%;overflow:auto">
    <div :style="{ maxWidth: '980px', margin: '0 auto', padding: embedded ? '16px 24px 40px' : '20px 24px 40px' }">
      <template v-if="!embedded">
        <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Công cụ công nợ</h1>
        <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Đối trừ chứng từ · Bù trừ công nợ 131 ↔ 331 · Nhắc nợ quá hạn</div>
      </template>

      <!-- Thanh tab -->
      <div style="display:flex;gap:4px;border-bottom:1px solid var(--border)" :style="{ marginTop: embedded ? '0' : '16px' }">
        <button v-for="t in TABS" :key="t.key" class="tab-btn" :class="{ on: tab === t.key }" @click="tab = t.key"
          :style="tabStyle(t.key)">{{ t.label }}</button>
      </div>

      <!-- ================= TAB 1 — ĐỐI TRỪ CHỨNG TỪ ================= -->
      <div v-show="tab === 'reconcile'" style="margin-top:16px">
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end">
          <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)">
            Loại đối tượng
            <select v-model="r.partyType" @change="onReconcilePartyTypeChange" style="height:32px;min-width:150px;border:1px solid var(--border);border-radius:7px;padding:0 8px;background:var(--surface);font-size:12.5px;color:var(--text)">
              <option value="Customer">Khách hàng (thu 131)</option>
              <option value="Supplier">Nhà cung cấp (trả 331)</option>
            </select>
          </label>
          <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted);flex:1;min-width:220px">
            Đối tượng
            <select v-model="r.party" @change="loadReconcileData" style="height:32px;border:1px solid var(--border);border-radius:7px;padding:0 8px;background:var(--surface);font-size:12.5px;color:var(--text)">
              <option value="">— chọn —</option>
              <option v-for="p in r.parties" :key="p.name" :value="p.name">{{ p.label }}</option>
            </select>
          </label>
        </div>

        <div v-if="r.loading" style="padding:24px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tải chứng từ & hóa đơn…</div>
        <div v-else-if="!r.party" style="padding:24px;text-align:center;font-size:12.5px;color:var(--faint)">Chọn đối tượng để xem chứng từ chưa phân bổ và hóa đơn còn nợ.</div>
        <template v-else>
          <!-- Chọn 1 chứng từ thanh toán chưa phân bổ -->
          <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
            <div style="padding:11px 14px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600">Chứng từ thanh toán chưa phân bổ</div>
            <div v-if="!r.payments.length" style="padding:18px 14px;font-size:12px;color:var(--faint)">Không có chứng từ nào còn số chưa phân bổ.</div>
            <table v-else style="width:100%;border-collapse:collapse;font-size:12.5px">
              <thead><tr style="color:var(--faint);text-align:left">
                <th style="padding:8px 14px;font-weight:500;width:40px"></th>
                <th style="padding:8px 14px;font-weight:500">Chứng từ</th>
                <th style="padding:8px 14px;font-weight:500">Ngày</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Số tiền</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Chưa phân bổ</th>
              </tr></thead>
              <tbody>
                <tr v-for="p in r.payments" :key="p.name" class="row" @click="selectPayment(p)" style="border-top:1px solid var(--border);cursor:pointer" :style="r.selectedPayment === p.name ? 'background:var(--primary-soft)' : ''">
                  <td style="padding:8px 14px"><input type="radio" :checked="r.selectedPayment === p.name" @change="selectPayment(p)"></td>
                  <td style="padding:8px 14px;font-variant-numeric:tabular-nums">{{ p.name }}</td>
                  <td style="padding:8px 14px">{{ fmtDate(p.posting_date) }}</td>
                  <td style="padding:8px 14px;text-align:right;font-variant-numeric:tabular-nums">{{ fmt(p.paid_amount) }}</td>
                  <td style="padding:8px 14px;text-align:right;font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums">{{ fmt(p.unallocated_amount) }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Hóa đơn còn nợ — nhập số đối trừ -->
          <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
            <div style="padding:11px 14px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600;display:flex;justify-content:space-between;align-items:center">
              <span>Hóa đơn còn nợ</span>
              <span style="font-size:11.5px;color:var(--faint)">Tổng đối trừ: <b style="color:var(--text)">{{ fmt(reconcileTotal) }}</b><template v-if="r.selectedPayment"> / còn {{ fmt(selectedUnalloc) }}</template></span>
            </div>
            <div v-if="!r.invoices.length" style="padding:18px 14px;font-size:12px;color:var(--faint)">Không có hóa đơn nào còn nợ.</div>
            <table v-else style="width:100%;border-collapse:collapse;font-size:12.5px">
              <thead><tr style="color:var(--faint);text-align:left">
                <th style="padding:8px 14px;font-weight:500">Hóa đơn</th>
                <th style="padding:8px 14px;font-weight:500">Ngày</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Còn nợ</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right;width:150px">Số đối trừ</th>
              </tr></thead>
              <tbody>
                <tr v-for="inv in r.invoices" :key="inv.name" style="border-top:1px solid var(--border)">
                  <td style="padding:8px 14px;font-variant-numeric:tabular-nums">{{ inv.name }}</td>
                  <td style="padding:8px 14px">{{ fmtDate(inv.posting_date) }}</td>
                  <td style="padding:8px 14px;text-align:right;font-variant-numeric:tabular-nums">{{ fmt(inv.outstanding_amount) }}</td>
                  <td style="padding:6px 14px;text-align:right">
                    <input type="number" min="0" :max="inv.outstanding_amount" v-model.number="r.alloc[inv.name]" style="width:130px;height:28px;border:1px solid var(--border);border-radius:6px;padding:0 8px;text-align:right;font-size:12.5px;background:var(--surface);color:var(--text)">
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div style="margin-top:14px;display:flex;gap:8px;align-items:center">
            <button class="btn-primary" :disabled="r.submitting || !r.selectedPayment || reconcileTotal <= 0" @click="doReconcile"
              style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ r.submitting ? 'Đang đối trừ…' : 'Đối trừ' }}</button>
            <span v-if="r.selectedPayment && reconcileTotal > selectedUnalloc" style="font-size:11.5px;color:var(--danger)">Tổng đối trừ vượt số chưa phân bổ của chứng từ.</span>
          </div>
        </template>
      </div>

      <!-- ================= TAB 2 — BÙ TRỪ 131 ↔ 331 ================= -->
      <div v-show="tab === 'offset'" style="margin-top:16px">
        <div v-if="o.loading" style="padding:24px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tìm đối tượng vừa là KH vừa là NCC…</div>
        <template v-else>
          <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
            <div style="padding:11px 14px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600">Đối tượng vừa là Khách hàng vừa là Nhà cung cấp</div>
            <div v-if="!o.pairs.length" style="padding:18px 14px;font-size:12px;color:var(--faint)">Không tìm thấy đối tượng nào trùng tên/MST giữa Khách hàng và Nhà cung cấp.</div>
            <table v-else style="width:100%;border-collapse:collapse;font-size:12.5px">
              <thead><tr style="color:var(--faint);text-align:left">
                <th style="padding:8px 14px;font-weight:500;width:40px"></th>
                <th style="padding:8px 14px;font-weight:500">Đối tượng</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Phải thu (131)</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Phải trả (331)</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Bù trừ tối đa</th>
              </tr></thead>
              <tbody>
                <tr v-for="(p, i) in o.pairs" :key="p.customer + p.supplier" class="row" @click="selectPair(i)" style="border-top:1px solid var(--border);cursor:pointer" :style="o.selected === i ? 'background:var(--primary-soft)' : ''">
                  <td style="padding:8px 14px"><input type="radio" :checked="o.selected === i" @change="selectPair(i)"></td>
                  <td style="padding:8px 14px">{{ p.customer_name || p.customer }}<span v-if="p.tax_id" style="color:var(--faint)"> · MST {{ p.tax_id }}</span></td>
                  <td style="padding:8px 14px;text-align:right;font-variant-numeric:tabular-nums">{{ fmt(p.receivable) }}</td>
                  <td style="padding:8px 14px;text-align:right;font-variant-numeric:tabular-nums">{{ fmt(p.payable) }}</td>
                  <td style="padding:8px 14px;text-align:right;font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums">{{ fmt(p.offsetable) }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div v-if="o.selected !== null" style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px">
            <div style="font-size:13px;font-weight:600;margin-bottom:10px">Bù trừ: {{ selectedPair.customer_name || selectedPair.customer }}</div>
            <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:flex-end">
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)">
                Số bù trừ (tối đa {{ fmt(selectedPair.offsetable) }})
                <input type="number" min="0" :max="selectedPair.offsetable" v-model.number="o.amount" style="width:180px;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 10px;text-align:right;font-size:12.5px;background:var(--surface);color:var(--text)">
              </label>
              <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)">
                Ngày hạch toán
                <input type="date" v-model="o.postingDate" style="height:32px;border:1px solid var(--border);border-radius:7px;padding:0 8px;font-size:12.5px;background:var(--surface);color:var(--text)">
              </label>
              <button class="btn-primary" :disabled="o.submitting || !(o.amount > 0) || o.amount > selectedPair.offsetable" @click="doOffset"
                style="height:32px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ o.submitting ? 'Đang bù trừ…' : 'Bù trừ' }}</button>
            </div>
            <div style="margin-top:10px;font-size:11.5px;color:var(--faint)">Bút toán: Nợ 331 (NCC {{ selectedPair.supplier }}) / Có 131 (KH {{ selectedPair.customer }}) — giảm công nợ cả 2 phía.</div>
          </div>
        </template>
      </div>

      <!-- ================= TAB 3 — NHẮC NỢ ================= -->
      <div v-show="tab === 'overdue'" style="margin-top:16px">
        <div style="display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap">
          <label style="display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)">
            Tính đến ngày
            <input type="date" v-model="d.asOf" @change="loadOverdue" style="height:32px;border:1px solid var(--border);border-radius:7px;padding:0 8px;font-size:12.5px;background:var(--surface);color:var(--text)">
          </label>
          <button class="btn-primary" disabled title="Cần cấu hình email (SMTP) trước khi gửi"
            style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--gray-soft);color:var(--faint);font-size:12.5px;font-weight:600;cursor:not-allowed">Gửi email nhắc nợ (cần cấu hình email)</button>
        </div>

        <div v-if="d.loading" style="padding:24px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tải công nợ quá hạn…</div>
        <template v-else>
          <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
            <div style="padding:11px 14px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600">Công nợ phải thu quá hạn</div>
            <div v-if="!d.rows.length" style="padding:18px 14px;font-size:12px;color:var(--faint)">Không có công nợ nào quá hạn tính đến ngày đã chọn.</div>
            <table v-else style="width:100%;border-collapse:collapse;font-size:12.5px">
              <thead><tr style="color:var(--faint);text-align:left">
                <th style="padding:8px 14px;font-weight:500">Khách hàng</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Số hóa đơn</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Quá hạn (ngày)</th>
                <th style="padding:8px 14px;font-weight:500;text-align:right">Nợ quá hạn</th>
              </tr></thead>
              <tbody>
                <tr v-for="g in d.rows" :key="g.customer" style="border-top:1px solid var(--border)">
                  <td style="padding:8px 14px">{{ g.customer_name }}</td>
                  <td style="padding:8px 14px;text-align:right;font-variant-numeric:tabular-nums">{{ g.invoice_count }}</td>
                  <td style="padding:8px 14px;text-align:right;font-variant-numeric:tabular-nums"><span :style="overdueChipStyle(g.max_overdue_days)">{{ g.max_overdue_days }}</span></td>
                  <td style="padding:8px 14px;text-align:right;font-weight:600;color:var(--danger);font-variant-numeric:tabular-nums">{{ fmt(g.outstanding) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { callMethod, getList, toast } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'
import { fmt, fmtDate, isoDate } from '../lib/format.js'

// Nhúng vào menu Tiện ích của ModuleWorkspace: embedded ẩn tiêu đề trang; initialTab
// mở sẵn 1 tab (reconcile|offset|overdue) theo item menu MISA (Đối trừ / Bù trừ).
const props = defineProps({
  embedded: { type: Boolean, default: false },
  initialTab: { type: String, default: '' }
})

const API = 'vn_accounting.api.debt_offset.'
const company = ref('')

const TABS = [
  { key: 'reconcile', label: 'Đối trừ chứng từ' },
  { key: 'offset', label: 'Bù trừ 131 ↔ 331' },
  { key: 'overdue', label: 'Nhắc nợ' }
]
const tab = ref(['reconcile', 'offset', 'overdue'].includes(props.initialTab) ? props.initialTab : 'reconcile')

function tabStyle(key) {
  const on = tab.value === key
  return `height:36px;padding:0 14px;border:none;background:transparent;font-size:13px;font-weight:${on ? 600 : 500};color:${on ? 'var(--primary)' : 'var(--muted)'};border-bottom:2px solid ${on ? 'var(--primary)' : 'transparent'};margin-bottom:-1px;cursor:pointer;font-family:inherit`
}

// ---------------- TAB 1 — Đối trừ chứng từ ----------------
const r = reactive({
  partyType: 'Customer',
  party: '',
  parties: [],
  payments: [],
  invoices: [],
  selectedPayment: '',
  alloc: {},
  loading: false,
  submitting: false
})

const reconcileTotal = computed(() =>
  r.invoices.reduce((s, inv) => s + (Number(r.alloc[inv.name]) || 0), 0)
)
const selectedUnalloc = computed(() => {
  const p = r.payments.find((x) => x.name === r.selectedPayment)
  return p ? p.unallocated_amount : 0
})

async function loadParties() {
  const dt = r.partyType === 'Customer' ? 'Customer' : 'Supplier'
  const nameField = r.partyType === 'Customer' ? 'customer_name' : 'supplier_name'
  const rows = await getList(dt, {}, ['name', nameField], 0, nameField)
  r.parties = (rows || []).map((x) => ({ name: x.name, label: x[nameField] || x.name }))
}

function onReconcilePartyTypeChange() {
  r.party = ''
  r.payments = []
  r.invoices = []
  r.selectedPayment = ''
  r.alloc = {}
  loadParties()
}

async function loadReconcileData() {
  r.payments = []
  r.invoices = []
  r.selectedPayment = ''
  r.alloc = {}
  if (!r.party) return
  r.loading = true
  try {
    const [pays, invs] = await Promise.all([
      callMethod(API + 'get_unallocated_payments', { company: company.value, party_type: r.partyType, party: r.party }),
      callMethod(API + 'get_outstanding_invoices', { company: company.value, party_type: r.partyType, party: r.party })
    ])
    r.payments = pays || []
    r.invoices = invs || []
  } catch (e) {
    toast('Không tải được dữ liệu đối trừ: ' + e.message, 'danger')
  } finally {
    r.loading = false
  }
}

function selectPayment(p) {
  r.selectedPayment = p.name
}

async function doReconcile() {
  const allocations = r.invoices
    .map((inv) => ({ invoice: inv.name, amount: Number(r.alloc[inv.name]) || 0 }))
    .filter((a) => a.amount > 0)
  if (!allocations.length) {
    toast('Chưa nhập số đối trừ cho hóa đơn nào', 'warning')
    return
  }
  r.submitting = true
  try {
    const res = await callMethod(API + 'reconcile', {
      company: company.value,
      party_type: r.partyType,
      party: r.party,
      payment_name: r.selectedPayment,
      allocations
    })
    toast(`Đã đối trừ ${fmt(res.allocated_total)} vào ${res.count} hóa đơn`, 'success')
    await loadReconcileData()
  } catch (e) {
    toast('Đối trừ thất bại: ' + e.message, 'danger')
  } finally {
    r.submitting = false
  }
}

// ---------------- TAB 2 — Bù trừ 131 ↔ 331 ----------------
const o = reactive({
  pairs: [],
  selected: null,
  amount: 0,
  postingDate: isoDate(new Date()),
  loading: false,
  submitting: false
})
const selectedPair = computed(() => (o.selected !== null ? o.pairs[o.selected] : {}))

async function loadPairs() {
  o.loading = true
  o.selected = null
  try {
    o.pairs = (await callMethod(API + 'get_mutual_parties', { company: company.value })) || []
  } catch (e) {
    o.pairs = []
    toast('Không tìm được cặp KH-NCC: ' + e.message, 'danger')
  } finally {
    o.loading = false
  }
}

function selectPair(i) {
  o.selected = i
  o.amount = o.pairs[i].offsetable
}

async function doOffset() {
  const p = selectedPair.value
  o.submitting = true
  try {
    const res = await callMethod(API + 'offset', {
      company: company.value,
      customer: p.customer,
      supplier: p.supplier,
      amount: o.amount,
      posting_date: o.postingDate
    })
    toast(`Đã bù trừ ${fmt(res.amount)} (JE ${res.journal_entry})`, 'success')
    await loadPairs()
  } catch (e) {
    toast('Bù trừ thất bại: ' + e.message, 'danger')
  } finally {
    o.submitting = false
  }
}

// ---------------- TAB 3 — Nhắc nợ ----------------
const d = reactive({
  asOf: isoDate(new Date()),
  rows: [],
  loading: false
})

function overdueChipStyle(days) {
  let bg = 'var(--warning-soft)'
  let cl = 'var(--warning)'
  if (days > 90) { bg = 'var(--danger-soft)'; cl = 'var(--danger)' }
  else if (days <= 30) { bg = 'var(--gray-soft)'; cl = 'var(--muted)' }
  return `display:inline-block;min-width:34px;padding:2px 8px;border-radius:99px;font-weight:600;background:${bg};color:${cl}`
}

async function loadOverdue() {
  d.loading = true
  try {
    d.rows = (await callMethod(API + 'get_overdue_receivables', { company: company.value, as_of: d.asOf })) || []
  } catch (e) {
    d.rows = []
    toast('Không tải được công nợ quá hạn: ' + e.message, 'danger')
  } finally {
    d.loading = false
  }
}

onMounted(async () => {
  company.value = await resolveCompany()
  await loadParties()
  loadPairs()
  loadOverdue()
})
</script>

<style scoped>
.btn-primary:hover:not(:disabled) { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
.row:hover { background: var(--surface2); }
.tab-btn:hover { color: var(--text) !important; }
</style>
