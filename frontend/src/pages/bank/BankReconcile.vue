<script setup>
// BankReconcile — Đối chiếu ngân hàng offline (mẫu I–VI) — SỐ LIỆU THẬT.
// Gọi api/misc.get_bank_reconciliation_data(company, bank_account, from_date, to_date):
//   - closing_balance = số dư theo sổ kế toán TK 112 đến hết to_date  → chỉ tiêu I
//   - entries = chứng từ thu/chi qua TK trong kỳ (bảng chi tiết)
// Người dùng nhập:
//   - Số dư theo sao kê ngân hàng (V)
//   - Đánh dấu các chứng từ "chưa thể hiện trên sao kê" (tiền đang chuyển):
//       + khoản THU sổ đã ghi nhưng sao kê chưa có (II, cộng vào sổ để khớp sao kê... )
//       + khoản CHI sổ đã ghi nhưng sao kê chưa có (III)
// Chênh lệch (VI) = (I + II - III) - V  → =0 là khớp.
// Chỉ ĐỌC — không ghi DB (đúng bản chất API misc).
import { computed, ref, watch } from 'vue'
import { callMethod } from '../../api.js'

const props = defineProps({
  company: { type: String, default: '' },
  accts: { type: Array, required: true } // { account, account_name, account_number }
})

function fmt(n) {
  const v = Number(n) || 0
  const neg = v < 0
  const s = Math.round(Math.abs(v)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}
function pad(x) { return String(x).padStart(2, '0') }
function toDMY(iso) {
  if (!iso) return ''
  const p = String(iso).slice(0, 10).split('-')
  return p.length === 3 ? pad(p[2]) + '/' + pad(p[1]) + '/' + p[0] : String(iso)
}
function monthStartISO() {
  const d = new Date()
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-01'
}
function todayISO() {
  const d = new Date()
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate())
}

// ---------- bộ lọc ----------
const bankAccount = ref('')
const fromDate = ref(monthStartISO())
const toDate = ref(todayISO())

// mặc định chọn TK ngân hàng đầu tiên khi có danh sách
watch(
  () => props.accts,
  (list) => {
    if (!bankAccount.value && list && list.length) bankAccount.value = list[0].account
  },
  { immediate: true }
)

const acctLabel = computed(() => {
  const a = props.accts.find((x) => x.account === bankAccount.value)
  return a ? (a.account_name || a.account) + (a.account_number ? ' · ' + a.account_number : '') : ''
})

// ---------- dữ liệu đối chiếu THẬT ----------
const loading = ref(false)
const error = ref('')
const data = ref(null) // { opening_balance, closing_balance, total_debit, total_credit, entries: [...] }
const loaded = ref(false)

// chứng từ người dùng đánh dấu "chưa thể hiện trên sao kê" (theo voucher_no)
const marked = ref({}) // { voucher_no: true }
// số dư theo sao kê ngân hàng do người dùng nhập (V)
const stmtBalance = ref('')

async function run() {
  if (!props.company) { error.value = 'Chưa xác định được công ty làm việc'; return }
  if (!bankAccount.value) { error.value = 'Hãy chọn tài khoản ngân hàng cần đối chiếu'; return }
  if (!fromDate.value || !toDate.value) { error.value = 'Vui lòng nhập đầy đủ Từ ngày và Đến ngày'; return }
  loading.value = true
  error.value = ''
  try {
    const res = await callMethod('vn_accounting.api.misc.get_bank_reconciliation_data', {
      company: props.company,
      bank_account: bankAccount.value,
      from_date: fromDate.value,
      to_date: toDate.value
    })
    data.value = res || null
    marked.value = {}
    loaded.value = true
  } catch (e) {
    data.value = null
    error.value = e.message || 'Lỗi không xác định'
  }
  loading.value = false
}

// ---------- bảng chi tiết chứng từ ----------
const entries = computed(() => (data.value && data.value.entries) || [])

function toggleMark(vno) {
  marked.value = Object.assign({}, marked.value, { [vno]: !marked.value[vno] })
}

// II = tổng THU (debit) của các chứng từ đã đánh dấu (sổ đã ghi, sao kê chưa có)
const pendingDebit = computed(() =>
  entries.value.filter((e) => marked.value[e.voucher_no] && (Number(e.debit) || 0) > 0)
    .reduce((a, e) => a + (Number(e.debit) || 0), 0)
)
// III = tổng CHI (credit) của các chứng từ đã đánh dấu
const pendingCredit = computed(() =>
  entries.value.filter((e) => marked.value[e.voucher_no] && (Number(e.credit) || 0) > 0)
    .reduce((a, e) => a + (Number(e.credit) || 0), 0)
)

// I — số dư theo sổ kế toán (closing_balance THẬT)
const bookBalance = computed(() => (data.value ? Number(data.value.closing_balance) || 0 : 0))
// IV = I + II - III (số dư sổ đã điều chỉnh các khoản đang chuyển)
const adjustedBook = computed(() => bookBalance.value + pendingDebit.value - pendingCredit.value)
// V — số dư sao kê nhập tay
const stmtNum = computed(() => {
  const raw = String(stmtBalance.value).replace(/[.\s]/g, '').replace(/,/g, '.')
  const n = parseFloat(raw)
  return isNaN(n) ? null : n
})
// VI = IV - V (chênh lệch còn lại; =0 là khớp)
const diff = computed(() => (stmtNum.value === null ? null : adjustedBook.value - stmtNum.value))
const matched = computed(() => diff.value !== null && Math.abs(diff.value) < 0.5)

// các dòng chỉ tiêu I–VI để render
const lines = computed(() => [
  { rn: 'I', label: 'Số dư theo sổ kế toán (TK 112)', sub: 'Số dư đến hết ' + toDMY(toDate.value) + ' — từ GL Entry', val: bookBalance.value, strong: true },
  { rn: 'II', label: 'Cộng: khoản THU sổ đã ghi, sao kê chưa thể hiện', sub: 'Chọn ở bảng chi tiết bên dưới', val: pendingDebit.value },
  { rn: 'III', label: 'Trừ: khoản CHI sổ đã ghi, sao kê chưa thể hiện', sub: 'Chọn ở bảng chi tiết bên dưới', val: -pendingCredit.value },
  { rn: 'IV', label: 'Số dư sổ đã điều chỉnh (I + II − III)', sub: 'Số dư kỳ vọng khớp với sao kê', val: adjustedBook.value, strong: true },
  { rn: 'V', label: 'Số dư theo sao kê ngân hàng', sub: 'Nhập từ sao kê / sổ phụ ngân hàng', input: true },
  { rn: 'VI', label: 'Chênh lệch còn lại (IV − V)', sub: matched.value ? 'Đã khớp — chênh lệch bằng 0' : 'Khác 0: còn khoản chưa đối chiếu', val: diff.value, isDiff: true }
])
</script>

<template>
  <div style="margin-top:14px;display:flex;flex-direction:column;gap:14px">
    <!-- thanh lọc: chọn TK + kỳ + chạy -->
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 16px;box-shadow:var(--shadow);display:flex;align-items:flex-end;gap:12px;flex-wrap:wrap">
      <div style="display:flex;flex-direction:column;gap:5px;min-width:220px;flex:1">
        <label style="font-size:11.5px;font-weight:600;color:var(--muted)">Tài khoản ngân hàng</label>
        <select v-model="bankAccount" class="inp" style="height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
          <option v-if="!accts.length" value="">Chưa có tài khoản ngân hàng</option>
          <option v-for="a in accts" :key="a.account" :value="a.account">{{ (a.account_name || a.account) + (a.account_number ? ' · ' + a.account_number : '') }}</option>
        </select>
      </div>
      <div style="display:flex;flex-direction:column;gap:5px">
        <label style="font-size:11.5px;font-weight:600;color:var(--muted)">Từ ngày</label>
        <input v-model="fromDate" type="date" class="inp" style="height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
      </div>
      <div style="display:flex;flex-direction:column;gap:5px">
        <label style="font-size:11.5px;font-weight:600;color:var(--muted)">Đến ngày</label>
        <input v-model="toDate" type="date" class="inp" style="height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
      </div>
      <button
        class="btn-primary"
        :disabled="loading || !bankAccount"
        :style="{ opacity: loading || !bankAccount ? .5 : 1, cursor: loading || !bankAccount ? 'not-allowed' : 'pointer' }"
        style="height:32px;padding:0 15px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;white-space:nowrap"
        @click="run"
      >{{ loading ? 'Đang tính…' : 'Đối chiếu' }}</button>
    </div>

    <!-- error -->
    <div v-if="error" style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:20px;box-shadow:var(--shadow);display:flex;align-items:center;gap:12px">
      <div style="width:34px;height:34px;border-radius:9px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg></div>
      <div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:600">Không tính được số liệu đối chiếu</div><div style="font-size:11.5px;color:var(--muted);margin-top:2px">{{ error }}</div></div>
      <button class="btn-retry" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer" @click="run">Thử lại</button>
    </div>

    <!-- chưa chạy lần nào -->
    <div v-else-if="!loaded && !loading" style="background:var(--surface);border:1px dashed var(--border2);border-radius:12px;padding:34px 20px;display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center">
      <div style="width:40px;height:40px;border-radius:11px;background:var(--primary-soft);color:var(--primary);display:grid;place-items:center"><svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h14M3 10h14M3 14h9M15.5 13l1.5 1.5-1.5 1.5"></path></svg></div>
      <div style="font-size:13.5px;font-weight:600">Đối chiếu ngân hàng offline (mẫu I–VI)</div>
      <div style="font-size:12px;color:var(--muted);max-width:520px;line-height:1.6">Chọn tài khoản ngân hàng và kỳ, bấm <b>Đối chiếu</b>: hệ thống lấy số dư theo sổ kế toán (TK 112) và các chứng từ thu/chi trong kỳ từ sổ cái, để so khớp với sao kê ngân hàng.</div>
    </div>

    <!-- kết quả -->
    <template v-else-if="data">
      <!-- bảng chỉ tiêu I–VI -->
      <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);overflow:hidden">
        <div style="padding:11px 16px;border-bottom:1px solid var(--border);background:var(--surface2);display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <span style="font-size:13px;font-weight:600">Bảng đối chiếu số dư ngân hàng</span>
          <span style="font-size:11.5px;color:var(--faint)">{{ acctLabel }} · {{ toDMY(fromDate) }} → {{ toDMY(toDate) }}</span>
          <div style="flex:1"></div>
          <span
            :style="{ background: matched ? 'var(--success-soft)' : (diff === null ? 'var(--gray-soft)' : 'var(--warning-soft)'), color: matched ? 'var(--success)' : (diff === null ? 'var(--muted)' : 'var(--warning)') }"
            style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 10px;border-radius:99px;font-size:11.5px;font-weight:600"
          ><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ diff === null ? 'Chưa nhập sao kê' : (matched ? 'Đã khớp' : 'Còn chênh lệch') }}</span>
        </div>
        <div style="padding:6px 0">
          <div v-for="ln in lines" :key="ln.rn" :style="{ background: ln.strong ? 'var(--surface2)' : 'transparent' }" style="display:flex;align-items:center;gap:12px;padding:9px 16px;border-bottom:1px solid var(--border)">
            <span style="width:26px;font-size:12px;font-weight:700;color:var(--muted);font-variant-numeric:tabular-nums">{{ ln.rn }}</span>
            <div style="flex:1;min-width:0"><div :style="{ fontWeight: ln.strong ? 600 : 500 }" style="font-size:13px">{{ ln.label }}</div><div style="font-size:11px;color:var(--faint);margin-top:1px">{{ ln.sub }}</div></div>
            <input
              v-if="ln.input"
              v-model="stmtBalance"
              inputmode="decimal"
              placeholder="Nhập số dư sao kê"
              class="inp"
              style="width:180px;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums"
            >
            <span
              v-else
              :style="{ color: ln.isDiff ? (matched ? 'var(--success)' : (ln.val === null ? 'var(--faint)' : 'var(--warning)')) : (ln.val < 0 ? 'var(--danger)' : 'var(--text)'), fontWeight: ln.strong || ln.isDiff ? 700 : 500 }"
              style="width:180px;text-align:right;font-size:13.5px;font-variant-numeric:tabular-nums"
            >{{ ln.val === null ? '—' : fmt(ln.val) }}</span>
          </div>
        </div>
        <div style="padding:9px 16px;background:var(--surface2);font-size:11.5px;color:var(--muted);line-height:1.5">Đối chiếu offline: đánh dấu các chứng từ "tiền đang chuyển" (sổ đã ghi nhưng sao kê chưa thể hiện) ở bảng dưới để tự cộng vào II/III. Số dư sổ (I) &amp; chứng từ là số liệu THẬT từ sổ cái — không sửa được ở đây.</div>
      </div>

      <!-- bảng chi tiết chứng từ trong kỳ -->
      <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);overflow:hidden">
        <div style="padding:11px 16px;border-bottom:1px solid var(--border);background:var(--surface2);font-size:13px;font-weight:600">Chứng từ thu/chi qua tài khoản trong kỳ ({{ entries.length }})</div>
        <div style="overflow:auto;max-height:340px">
          <table style="width:100%;min-width:820px;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead><tr>
              <th style="position:sticky;top:0;z-index:2;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:center;font-size:11px;font-weight:600;color:var(--muted);white-space:nowrap">Đang chuyển</th>
              <th style="position:sticky;top:0;z-index:2;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Ngày</th>
              <th style="position:sticky;top:0;z-index:2;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Chứng từ</th>
              <th style="position:sticky;top:0;z-index:2;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Diễn giải</th>
              <th style="position:sticky;top:0;z-index:2;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Thu (Nợ)</th>
              <th style="position:sticky;top:0;z-index:2;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Chi (Có)</th>
            </tr></thead>
            <tbody>
              <tr v-if="!entries.length"><td colspan="6" style="padding:22px 12px;text-align:center;color:var(--faint);font-size:12.5px">Không có chứng từ nào qua tài khoản này trong kỳ đã chọn</td></tr>
              <tr v-for="(e, i) in entries" :key="e.voucher_no + '-' + i" style="border-bottom:1px solid var(--border)">
                <td style="padding:7px 12px;text-align:center;border-bottom:1px solid var(--border)"><input type="checkbox" :checked="!!marked[e.voucher_no]" style="cursor:pointer" @change="toggleMark(e.voucher_no)"></td>
                <td style="padding:7px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ toDMY(e.posting_date) }}</td>
                <td style="padding:7px 12px;border-bottom:1px solid var(--border);font-weight:500;color:var(--primary);white-space:nowrap">{{ e.voucher_no }}</td>
                <td style="padding:7px 12px;border-bottom:1px solid var(--border);max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted)">{{ e.remarks || e.against || '—' }}</td>
                <td style="padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--success);font-weight:500">{{ Number(e.debit) ? fmt(e.debit) : '' }}</td>
                <td style="padding:7px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ Number(e.credit) ? fmt(e.credit) : '' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px">
          <span style="color:var(--muted)">Số dư đầu kỳ (trước {{ toDMY(fromDate) }}): <b style="font-weight:600;color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(data.opening_balance) }}</b></span>
          <span style="display:flex;gap:16px;font-variant-numeric:tabular-nums"><span style="color:var(--muted)">Tổng thu: <b style="font-weight:600;color:var(--success)">{{ fmt(data.total_debit) }}</b></span><span style="color:var(--muted)">Tổng chi: <b style="font-weight:600;color:var(--text)">{{ fmt(data.total_credit) }}</b></span></span>
        </div>
      </div>
    </template>

    <!-- ghi chú: đối chiếu ONLINE là external thật — chưa kết nối -->
    <div style="display:flex;align-items:center;gap:12px;padding:11px 14px;border:1px solid var(--border);border-radius:10px;background:var(--surface)">
      <div style="width:30px;height:30px;border-radius:8px;background:var(--gray-soft);color:var(--muted);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 8L10 3l7.5 5v1.5h-15zM4 10.5v5M8 10.5v5M12 10.5v5M16 10.5v5M2.5 17h15"></path></svg></div>
      <div style="flex:1;min-width:0"><div style="font-size:12.5px;font-weight:500">Đối chiếu ngân hàng online (Open Banking)</div><div style="font-size:11px;color:var(--faint);margin-top:1px">Tự động đồng bộ sao kê cần kết nối API ngân hàng — thuộc giai đoạn sau</div></div>
      <button disabled title="Chưa kết nối ngân hàng online — giai đoạn sau" style="height:30px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;opacity:.5;cursor:not-allowed;white-space:nowrap">Kết nối ngân hàng online</button>
    </div>
  </div>
</template>

<style scoped>
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-retry:hover { border-color: var(--border2) !important; }
.inp:focus { border-color: var(--primary) !important; box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
