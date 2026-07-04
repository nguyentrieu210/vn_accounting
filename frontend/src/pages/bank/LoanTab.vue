<script setup>
// LoanTab — tab "Khế ước đi vay" / "Khế ước cho vay" của phân hệ Tiền gửi (MISA BA
// docs/MISA_Tab_Structure_Audit.md mục 2) — thay WorkspacePlaceholder cũ.
// Số liệu THẬT từ vn_accounting.api.loans (DocType Vietnam Loan Contract):
//   - Bảng khế ước: list_loans(company, loan_type) — số, đối tượng, số tiền, lãi suất,
//     ngày vay, kỳ đã trả, trạng thái. 3 state thật: loading / error (thử lại) / empty (CTA).
//   - "Lập khế ước": form modal (get_loan_defaults → TK 112/341 hoặc 1283 mặc định) →
//     create_loan (cất là ghi sổ ngay — JE nhận vốn: Đi vay Nợ 112/Có 341; Cho vay Nợ 1283/Có 112).
//   - Click khế ước → panel lịch trả nợ (get_loan) + nút "Trả kỳ này"/"Thu kỳ này" → repay
//     (Đi vay: Nợ 341 gốc + Nợ 635 lãi / Có 112; Cho vay: Nợ 112 / Có 1283 gốc + Có 515 lãi).
import { computed, onMounted, reactive, ref } from 'vue'
import { callMethod, toast } from '../../api.js'
import { fmt, fmtDate, isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

const props = defineProps({ loanType: { type: String, required: true } }) // 'Đi vay' | 'Cho vay'
const isBorrow = computed(() => props.loanType === 'Đi vay')
const title = computed(() => (isBorrow.value ? 'Khế ước đi vay' : 'Khế ước cho vay'))
const subtitle = computed(() =>
  isBorrow.value
    ? 'Theo dõi từng khế ước vay ngân hàng/đối tượng khác: số tiền, lãi suất, kỳ trả gốc + lãi (TK 341, lãi 635).'
    : 'Theo dõi từng khế ước cho vay: đối tượng, số tiền, lãi suất, kỳ thu gốc + lãi (TK 1283/138x, lãi 515).'
)
const repayLabel = computed(() => (isBorrow.value ? 'Trả kỳ này' : 'Thu kỳ này'))
const paidLabel = computed(() => (isBorrow.value ? 'Đã trả' : 'Đã thu'))

const ST_MAP = {
  'Nháp': { cl: 'var(--muted)', bg: 'var(--gray-soft)' },
  'Đang vay': { cl: 'var(--warning)', bg: 'var(--warning-soft)' },
  'Đã tất toán': { cl: 'var(--success)', bg: 'var(--success-soft)' },
  'Đã hủy': { cl: 'var(--danger)', bg: 'var(--danger-soft)' }
}
const stStyle = (st) => ST_MAP[st] || ST_MAP['Nháp']

// ---------- danh sách khế ước THẬT ----------
const company = ref('')
const loading = ref(true)
const error = ref('')
const loans = ref([])

async function loadLoans() {
  loading.value = true
  error.value = ''
  try {
    const rows = await callMethod('vn_accounting.api.loans.list_loans', {
      company: company.value,
      loan_type: props.loanType
    })
    loans.value = rows || []
  } catch (e) {
    loans.value = []
    error.value = e.message || 'Lỗi không xác định'
  }
  loading.value = false
}

onMounted(async () => {
  company.value = await resolveCompany()
  if (!company.value) {
    loading.value = false
    error.value = 'Chưa xác định được công ty làm việc'
    return
  }
  loadLoans()
})

// ---------- panel lịch trả nợ (get_loan) ----------
const detail = ref(null) // payload get_loan
const detailLoading = ref(false)
const detailError = ref('')
const repayingLine = ref('') // name dòng đang ghi sổ trả nợ

async function openLoan(name) {
  detail.value = null
  detailError.value = ''
  detailLoading.value = true
  try {
    detail.value = await callMethod('vn_accounting.api.loans.get_loan', { name })
  } catch (e) {
    detailError.value = e.message || 'Lỗi không xác định'
  }
  detailLoading.value = false
}
function closeDetail() {
  if (repayingLine.value) return
  detail.value = null
  detailError.value = ''
  detailLoading.value = false
}

async function repayLine(line) {
  if (repayingLine.value || !detail.value) return
  repayingLine.value = line.name
  try {
    const res = await callMethod('vn_accounting.api.loans.repay', {
      loan: detail.value.name,
      line_name: line.name,
      posting_date: isoDate(new Date())
    })
    toast(
      (isBorrow.value ? 'Đã ghi sổ trả nợ kỳ ' : 'Đã ghi sổ thu nợ kỳ ') +
        res.ky + ' — ' + res.journal_entry +
        (res.status === 'Đã tất toán' ? ' · Khế ước đã tất toán' : ''),
      'success'
    )
    const name = detail.value.name
    await Promise.all([openLoan(name), loadLoans()])
  } catch (e) {
    toast('Không ghi sổ được kỳ trả nợ: ' + (e.message || ''), 'danger')
  } finally {
    repayingLine.value = ''
  }
}

const detailPaidCount = computed(() =>
  detail.value ? detail.value.lines.filter((l) => l.paid).length : 0
)

// ---------- form "Lập khế ước" (get_loan_defaults + create_loan) ----------
const PARTY_TYPES = [
  { k: 'Khác', label: 'Khác (tự do)' },
  { k: 'Customer', label: 'Khách hàng (Customer)' },
  { k: 'Supplier', label: 'Nhà cung cấp (Supplier)' },
  { k: 'Employee', label: 'Nhân viên (Employee)' }
]

const form = reactive({
  open: false,
  saving: false,
  defLoading: false,
  defError: '',
  bankAccounts: [],
  loanAccounts: [],
  interestAccount: '',
  partyType: 'Khác',
  partyName: '',
  amount: 0,
  rate: 0,
  startDate: isoDate(new Date()),
  months: 12,
  bankAccount: '',
  loanAccount: ''
})
const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name

async function openForm() {
  form.open = true
  form.saving = false
  form.defError = ''
  form.partyType = 'Khác'
  form.partyName = ''
  form.amount = 0
  form.rate = 0
  form.startDate = isoDate(new Date())
  form.months = 12
  form.defLoading = true
  try {
    const defs = await callMethod('vn_accounting.api.loans.get_loan_defaults', {
      company: company.value,
      loan_type: props.loanType
    })
    form.bankAccounts = (defs && defs.bank_accounts) || []
    form.loanAccounts = (defs && defs.loan_accounts) || []
    form.interestAccount = (defs && defs.interest_account) || ''
    form.bankAccount = (defs && defs.default_bank_account) || ''
    form.loanAccount = (defs && defs.default_loan_account) || ''
  } catch (e) {
    form.defError = e.message || 'Không tải được danh mục tài khoản'
  } finally {
    form.defLoading = false
  }
}
function closeForm() {
  if (form.saving) return
  form.open = false
}

const previewEntry = computed(() =>
  isBorrow.value
    ? 'Nhận vốn: Nợ 112 / Có 341 · Trả kỳ: Nợ 341 (gốc) + Nợ 635 (lãi) / Có 112'
    : 'Giải ngân: Nợ 1283 / Có 112 · Thu kỳ: Nợ 112 / Có 1283 (gốc) + Có 515 (lãi)'
)

async function saveForm() {
  if (form.saving) return
  const amount = Number(form.amount) || 0
  const months = Number(form.months) || 0
  if (!(amount > 0)) {
    toast('Số tiền vay phải lớn hơn 0', 'warning')
    return
  }
  if (!(months > 0)) {
    toast('Số kỳ (tháng) phải lớn hơn 0', 'warning')
    return
  }
  if (!form.startDate) {
    toast('Chọn ngày vay trước khi cất', 'warning')
    return
  }
  form.saving = true
  try {
    const res = await callMethod('vn_accounting.api.loans.create_loan', {
      payload: {
        company: company.value,
        loan_type: props.loanType,
        party_type: form.partyType,
        party_name: form.partyName,
        amount,
        interest_rate: Number(form.rate) || 0,
        start_date: form.startDate,
        months,
        bank_account: form.bankAccount,
        loan_account: form.loanAccount
      }
    })
    toast('Đã ghi sổ khế ước ' + res.name + ' — JE nhận vốn ' + (res.journal_entry || ''), 'success')
    form.open = false
    loadLoans()
  } catch (e) {
    toast('Không lập được khế ước: ' + (e.message || ''), 'danger')
  } finally {
    form.saving = false
  }
}
</script>

<template>
  <div style="padding:18px 24px 90px;max-width:1240px;margin:0 auto">
    <!-- Header + hành động -->
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <div>
        <div style="font-size:15px;font-weight:600;letter-spacing:-.01em">{{ title }}</div>
        <div style="font-size:12px;color:var(--faint);margin-top:2px">{{ subtitle }}</div>
      </div>
      <div style="flex:1"></div>
      <button class="btn-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="openForm"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Lập khế ước</button>
    </div>

    <!-- Bảng khế ước -->
    <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div style="overflow:auto;max-height:calc(100vh - 320px);min-height:240px">
        <table style="width:100%;min-width:980px;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead><tr>
            <th style="position:sticky;top:0;z-index:3;padding:7px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số khế ước</th>
            <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Đối tượng</th>
            <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Số tiền</th>
            <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Lãi suất (%/năm)</th>
            <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày vay</th>
            <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:center;font-size:11.5px;font-weight:600;color:var(--muted)">Kỳ đã trả</th>
            <th style="position:sticky;top:0;z-index:3;padding:7px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
          </tr></thead>
          <tbody>
            <tr v-if="loading">
              <td colspan="7" style="padding:18px 14px;color:var(--faint);font-size:12.5px"><span class="spin" style="display:inline-block;width:12px;height:12px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;vertical-align:-2px;margin-right:7px"></span>Đang tải dữ liệu…</td>
            </tr>
            <tr v-else-if="error">
              <td colspan="7" style="padding:24px 14px;text-align:center">
                <div style="font-size:13px;font-weight:600;color:var(--danger)">Không tải được danh sách khế ước</div>
                <div style="font-size:11.5px;color:var(--muted);margin-top:3px">{{ error }}</div>
                <button class="btn-retry" style="margin-top:9px;height:29px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer" @click="loadLoans">Thử lại</button>
              </td>
            </tr>
            <tr v-else-if="!loans.length">
              <td colspan="7" style="padding:26px 14px;text-align:center">
                <div style="font-size:13px;font-weight:600;color:var(--text)">Chưa có {{ title.toLowerCase() }} nào</div>
                <div style="font-size:11.5px;color:var(--muted);margin-top:3px">Lập khế ước đầu tiên — hệ thống tự sinh lịch trả nợ gốc + lãi và ghi sổ nhận vốn</div>
                <button class="btn-cta" style="margin-top:9px;height:29px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="openForm">Lập khế ước</button>
              </td>
            </tr>
            <tr v-for="l in loans" :key="l.name" class="loan-row" style="cursor:pointer" @click="openLoan(l.name)">
              <td style="padding:8px 14px;border-bottom:1px solid var(--border)"><span style="font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;font-size:12.5px">{{ l.name }}</span></td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500">{{ l.party_name || '—' }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ fmt(l.amount || 0) }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ l.interest_rate || 0 }}%</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;font-size:12.5px">{{ fmtDate(l.start_date) }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:center;font-variant-numeric:tabular-nums;color:var(--muted)">{{ l.paid_periods || 0 }}/{{ l.total_periods || l.months || 0 }}</td>
              <td style="padding:8px 14px;border-bottom:1px solid var(--border)"><span :style="{ background: stStyle(l.status).bg, color: stStyle(l.status).cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ l.status }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12.5px">
        <span style="color:var(--muted)">{{ loans.length }} khế ước</span>
        <span style="color:var(--faint)">{{ previewEntry }}</span>
      </div>
    </div>

    <!-- Panel lịch trả nợ (side-panel phải) -->
    <div v-if="detail || detailLoading || detailError" style="position:fixed;inset:0;z-index:110;background:rgba(16,24,40,.42);animation:fadeIn .12s ease" @click.self="closeDetail">
      <div style="position:absolute;top:0;right:0;bottom:0;width:620px;max-width:calc(100vw - 30px);background:var(--surface);border-left:1px solid var(--border);box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
            <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4.5h12v11H4zM4 8h12M7.5 11.5h5"></path></svg>
          </div>
          <div style="flex:1;min-width:0">
            <div style="font-size:15px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ detail ? detail.name : title }}</div>
            <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Lịch trả nợ gốc + lãi · {{ detail ? detailPaidCount + '/' + detail.lines.length + ' kỳ ' + paidLabel.toLowerCase() : 'đang tải' }}</div>
          </div>
          <span v-if="detail" :style="{ background: stStyle(detail.status).bg, color: stStyle(detail.status).cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap;flex:none"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ detail.status }}</span>
          <button class="h-grayt" @click="closeDetail" title="Đóng" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer;flex:none"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>

        <div style="flex:1;overflow:auto;padding:16px 18px">
          <div v-if="detailLoading" style="padding:24px 0;color:var(--faint);font-size:12.5px"><span class="spin" style="display:inline-block;width:12px;height:12px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;vertical-align:-2px;margin-right:7px"></span>Đang tải khế ước…</div>
          <div v-else-if="detailError" style="padding:24px 0;text-align:center">
            <div style="font-size:13px;font-weight:600;color:var(--danger)">Không tải được khế ước</div>
            <div style="font-size:11.5px;color:var(--muted);margin-top:3px">{{ detailError }}</div>
          </div>
          <template v-else-if="detail">
            <!-- Thông tin chung -->
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px 16px;font-size:12.5px">
              <div><span style="color:var(--faint)">Đối tượng</span><div style="font-weight:600;margin-top:2px">{{ detail.party_name || '—' }}</div></div>
              <div><span style="color:var(--faint)">Số tiền vay</span><div style="font-weight:600;margin-top:2px;font-variant-numeric:tabular-nums">{{ fmt(detail.amount) }}</div></div>
              <div><span style="color:var(--faint)">Lãi suất</span><div style="font-weight:600;margin-top:2px">{{ detail.interest_rate }}%/năm · {{ detail.months }} kỳ</div></div>
              <div><span style="color:var(--faint)">Ngày vay</span><div style="font-weight:600;margin-top:2px;font-variant-numeric:tabular-nums">{{ fmtDate(detail.start_date) }}</div></div>
              <div><span style="color:var(--faint)">TK ngân hàng</span><div style="font-weight:500;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" :title="detail.bank_account">{{ detail.bank_account }}</div></div>
              <div><span style="color:var(--faint)">TK khoản vay</span><div style="font-weight:500;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" :title="detail.loan_account">{{ detail.loan_account }}</div></div>
              <div v-if="detail.journal_entry" style="grid-column:1/-1"><span style="color:var(--faint)">Chứng từ nhận vốn</span><div style="font-weight:600;margin-top:2px;color:var(--primary)">{{ detail.journal_entry }}</div></div>
            </div>

            <!-- Lịch trả nợ -->
            <div style="margin-top:14px;border:1px solid var(--border);border-radius:10px;overflow:hidden">
              <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
                <thead><tr>
                  <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Kỳ</th>
                  <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Đến hạn</th>
                  <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Gốc</th>
                  <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Lãi</th>
                  <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Tổng</th>
                  <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)"></th>
                </tr></thead>
                <tbody>
                  <tr v-for="line in detail.lines" :key="line.name">
                    <td style="padding:7px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;font-weight:600">{{ line.ky }}</td>
                    <td style="padding:7px 10px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums">{{ fmtDate(line.due_date) }}</td>
                    <td style="padding:7px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(line.principal_amount) }}</td>
                    <td style="padding:7px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(line.interest_amount) }}</td>
                    <td style="padding:7px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(line.principal_amount + line.interest_amount) }}</td>
                    <td style="padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;white-space:nowrap">
                      <span v-if="line.paid" style="display:inline-flex;align-items:center;gap:5px;color:var(--success);font-size:11.5px;font-weight:600" :title="line.journal_entry || ''"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>{{ paidLabel }}<span v-if="line.journal_entry" style="color:var(--faint);font-weight:500"> · {{ line.journal_entry }}</span></span>
                      <button
                        v-else-if="detail.docstatus === 1 && detail.status !== 'Đã hủy'"
                        class="btn-repay"
                        :disabled="!!repayingLine"
                        style="height:26px;padding:0 10px;border:1px solid var(--primary);border-radius:6px;background:var(--primary-soft);color:var(--primary);font-size:11.5px;font-weight:600;cursor:pointer;font-family:inherit"
                        @click="repayLine(line)"
                      >{{ repayingLine === line.name ? 'Đang ghi sổ…' : repayLabel }}</button>
                      <span v-else style="color:var(--faint);font-size:11.5px">—</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div style="margin-top:12px;font-size:11.5px;color:var(--faint);line-height:1.6">
              Định khoản kỳ trả: {{ isBorrow ? 'Nợ 341 (gốc) + Nợ 635 (lãi) / Có 112 (gốc + lãi)' : 'Nợ 112 (gốc + lãi) / Có 1283 (gốc) + Có 515 (lãi)' }} — ghi sổ ngay khi bấm "{{ repayLabel }}".
            </div>
          </template>
        </div>
      </div>
    </div>

    <!-- Modal Lập khế ước -->
    <div v-if="form.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease" @click.self="closeForm">
      <div style="width:640px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
            <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4.5h12v11H4zM4 8h12M7.5 11.5h5"></path></svg>
          </div>
          <div style="flex:1">
            <div style="font-size:15px;font-weight:600">Lập {{ title.toLowerCase() }}</div>
            <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Tự sinh lịch trả nợ gốc + lãi · cất là ghi sổ nhận vốn ngay</div>
          </div>
          <button class="h-grayt" @click="closeForm" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>

        <div style="flex:1;overflow:auto;padding:16px 18px">
          <div v-if="form.defError" style="padding:26px 16px;text-align:center">
            <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục tài khoản</div>
            <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ form.defError }}</div>
          </div>
          <template v-else>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Loại đối tượng</span>
                <select v-model="form.partyType" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                  <option v-for="p in PARTY_TYPES" :key="p.k" :value="p.k">{{ p.label }}</option>
                </select>
              </label>
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Đối tượng {{ isBorrow ? '(bên cho vay)' : '(bên vay)' }}</span>
                <input v-model="form.partyName" type="text" placeholder="VD: Ngân hàng ACB" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              </label>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số tiền vay</span>
                <input v-model.number="form.amount" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
              </label>
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Lãi suất (%/năm)</span>
                <input v-model.number="form.rate" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
              </label>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày vay (nhận vốn/giải ngân)</span>
                <input v-model="form.startDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              </label>
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số kỳ (tháng)</span>
                <input v-model.number="form.months" type="number" min="1" step="1" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
              </label>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">TK ngân hàng (112)</span>
                <select v-model="form.bankAccount" :disabled="form.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                  <option v-if="form.defLoading" value="">Đang tải…</option>
                  <option v-else-if="!form.bankAccounts.length" value="">Không có TK 112</option>
                  <option v-for="a in form.bankAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
                </select>
              </label>
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">TK khoản vay ({{ isBorrow ? '341' : '1283/138x' }})</span>
                <select v-model="form.loanAccount" :disabled="form.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                  <option v-if="form.defLoading" value="">Đang tải…</option>
                  <option v-else-if="!form.loanAccounts.length" value="">Không có TK khoản vay</option>
                  <option v-for="a in form.loanAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
                </select>
              </label>
            </div>
            <div style="margin-top:14px;font-size:11.5px;color:var(--faint);line-height:1.6">
              Định khoản: {{ previewEntry }} — {{ fmt(Number(form.amount) || 0) }}. Lịch trả nợ: gốc chia đều {{ Number(form.months) > 0 ? fmt(Math.round((Number(form.amount) || 0) / Number(form.months))) + '/kỳ' : '—' }}, lãi theo dư nợ giảm dần.
            </div>
          </template>
        </div>

        <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
          <div style="flex:1"></div>
          <button class="h-bd" @click="closeForm" :disabled="form.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
          <button class="h-prim" @click="saveForm" :disabled="form.saving || form.defLoading || !!form.defError" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ form.saving ? 'Đang ghi sổ…' : 'Cất và ghi sổ' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.loan-row:hover { background: var(--surface2); }
.spin { animation: spinKf .8s linear infinite; }
@keyframes spinKf { to { transform: rotate(360deg); } }
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-retry:hover { border-color: var(--border2) !important; }
.btn-cta:hover { background: var(--primary-h) !important; }
.btn-repay:hover { background: var(--primary-ring) !important; }
.btn-repay:disabled { opacity: .55; cursor: not-allowed; }
.h-prim:hover { background: var(--primary-h) !important; }
.h-bd:hover { border-color: var(--border2) !important; }
.h-grayt:hover { background: var(--gray-soft) !important; color: var(--text) !important; }
.h-prim:disabled, .h-bd:disabled { opacity: .55; cursor: not-allowed; }
</style>
