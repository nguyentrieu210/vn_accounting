<script setup>
// OpeningManualModal.vue — Nhập tay 1 bút toán mở sổ (Journal Entry is_opening='Yes')
// NGAY TRONG SPA, thay cho việc đá sang /app/journal-entry/new trên Frappe Desk.
// Tái dùng pattern lưới đa dòng Nợ/Có cân của pages/gl/NvkTab.vue + suy party_type
// theo tiền tố TK như voucherFormStore.applyParty (131→Customer, 331/341/338/1388→
// Supplier, 141/334→Employee). Doc ghi giống api/import_opening.import_opening_balances:
// voucher_type 'Opening Entry' + is_opening 'Yes'.
import { reactive, ref, computed, watch } from 'vue'
import { getList, insertDoc, submitDoc, toast } from '../../api.js'
import { fmt, isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

const props = defineProps({
  open: { type: Boolean, default: false },
  company: { type: String, default: '' }, // công ty hiện hành (từ trang cha)
  // Ngày mở sổ gợi ý (ISO) — trang cha có thể truyền đầu năm tài chính; rỗng → 01/01 năm nay
  defaultDate: { type: String, default: '' },
  // Nhóm số dư đang chọn ở card ('cash'|'bank'|'receivable'|'payable'|...) — chỉ để
  // gợi ý 1 dòng trống hợp lý, KHÔNG bắt buộc. Prefill số dư sổ vẫn theo đường Excel.
  group: { type: String, default: '' }
})
const emit = defineEmits(['close', 'saved'])

// ---------- Company + danh mục tài khoản/đối tượng ----------
const company = ref('')
const accounts = ref([]) // [{name, account_number, account_name}]
const parties = reactive({ Customer: [], Supplier: [], Employee: [] }) // lookup đối tượng theo loại
const loadingRefs = ref(false)

async function loadAccounts() {
  try {
    const rows = await getList(
      'Account',
      { company: company.value, is_group: 0 },
      ['name', 'account_number', 'account_name'],
      400,
      'account_number'
    )
    accounts.value = Array.isArray(rows) ? rows : []
  } catch (e) {
    accounts.value = []
    toast('Không tải được danh mục tài khoản: ' + (e.message || ''), 'danger')
  }
}

// Đối tượng công nợ để chọn (mã + tên) — dùng cho ô Đối tượng khi TK là 131/331/141/334
async function loadParties() {
  const jobs = [
    ['Customer', 'customer_name'],
    ['Supplier', 'supplier_name'],
    ['Employee', 'employee_name']
  ]
  await Promise.allSettled(
    jobs.map(async ([dt, nameField]) => {
      try {
        const rows = await getList(dt, dt === 'Employee' ? { status: 'Active' } : {}, ['name', nameField], 200)
        parties[dt] = (Array.isArray(rows) ? rows : []).map((r) => ({ code: r.name, name: r[nameField] || r.name }))
      } catch (e) {
        parties[dt] = []
      }
    })
  )
}

// ---------- Form lưới ----------
const form = reactive({
  saving: false,
  postingDate: '',
  remark: '',
  rows: []
})
function blankRow() {
  return { account: '', debit: 0, credit: 0, party: '' }
}
// Dòng gợi ý theo nhóm card đang chọn — chỉ đặt sẵn ô trống hợp lý, người dùng vẫn nhập số.
function seedRows() {
  form.rows = [blankRow(), blankRow()]
}

const accLabel = (a) => (a.account_number ? a.account_number + ' — ' : '') + (a.account_name || a.name)

function accNoOf(name) {
  const a = accounts.value.find((x) => x.name === name)
  return a ? String(a.account_number || name.split(' - ')[0]) : String(name || '').split(' - ')[0]
}

// party_type suy theo tiền tố số hiệu TK (đồng bộ voucherFormStore.applyParty):
// 131→Customer; 331/341/338/1388→Supplier; 141/334→Employee. Các TK khác → không cần party.
function partyTypeFor(accNo) {
  const s = String(accNo || '')
  if (s.indexOf('131') === 0) return 'Customer'
  if (s.indexOf('331') === 0 || s.indexOf('341') === 0 || s.indexOf('338') === 0 || s.indexOf('1388') === 0) return 'Supplier'
  if (s.indexOf('141') === 0 || s.indexOf('334') === 0) return 'Employee'
  return null
}
// party BẮT BUỘC (JE chặn khi thiếu) cho TK account_type Receivable/Payable: 131/331/141/334/341.
// 338/1388 gắn party "mềm" — có thì gắn, không thì thôi (account_type có thể rỗng).
function partyRequired(accNo) {
  const s = String(accNo || '')
  return s.indexOf('131') === 0 || s.indexOf('331') === 0 || s.indexOf('141') === 0 || s.indexOf('334') === 0 || s.indexOf('341') === 0
}

// Loại đối tượng của 1 dòng (để đổ đúng danh sách lookup vào ô Đối tượng)
function rowPartyType(r) {
  return partyTypeFor(accNoOf(r.account))
}
function partyOptions(r) {
  const pt = rowPartyType(r)
  return pt ? parties[pt] || [] : []
}
function needsParty(r) {
  return !!rowPartyType(r)
}

function addRow() {
  form.rows.push(blankRow())
}
function delRow(i) {
  form.rows.splice(i, 1)
  if (!form.rows.length) form.rows.push(blankRow())
}

const totalDebit = computed(() => form.rows.reduce((a, r) => a + (Number(r.debit) || 0), 0))
const totalCredit = computed(() => form.rows.reduce((a, r) => a + (Number(r.credit) || 0), 0))
const diff = computed(() => Math.round((totalDebit.value - totalCredit.value) * 100) / 100)
const balanced = computed(() => totalDebit.value > 0 && diff.value === 0)

// ---------- Mở/đóng modal + nạp danh mục lần đầu ----------
function fyStartISO() {
  // Đầu năm tài chính mặc định VN: 01/01 năm hiện tại (fallback khi trang cha không truyền)
  const d = new Date()
  return isoDate(new Date(d.getFullYear(), 0, 1))
}

async function onOpen() {
  form.saving = false
  form.remark = ''
  form.postingDate = props.defaultDate || fyStartISO()
  seedRows()
  if (!company.value) company.value = props.company || (await resolveCompany())
  if (!accounts.value.length || loadingRefs.value === false) {
    loadingRefs.value = true
    await Promise.all([loadAccounts(), loadParties()])
    loadingRefs.value = false
  }
}

// Đồng bộ khi trang cha bật/tắt modal (dùng v-if bên cha nên watch open cho chắc)
watch(
  () => props.open,
  (v) => {
    if (v) onOpen()
  },
  { immediate: true }
)

function close() {
  if (form.saving) return
  emit('close')
}

// ---------- Dựng doc + Cất / Cất & Ghi sổ ----------
// build danh sách dòng con accounts hợp lệ (đã kiểm party bắt buộc). Trả null nếu lỗi.
function buildAccounts() {
  const lines = form.rows.filter((r) => r.account && ((Number(r.debit) || 0) > 0 || (Number(r.credit) || 0) > 0))
  if (lines.length < 2) {
    toast('Bút toán mở sổ cần ít nhất 2 dòng có tài khoản và số tiền', 'warning')
    return null
  }
  const accRows = []
  for (const r of lines) {
    const no = accNoOf(r.account)
    const pt = partyTypeFor(no)
    if (partyRequired(no) && !r.party) {
      toast('Dòng tài khoản công nợ ' + no + ' bắt buộc chọn Đối tượng', 'warning')
      return null
    }
    const row = {
      account: r.account,
      debit_in_account_currency: Number(r.debit) || 0,
      credit_in_account_currency: Number(r.credit) || 0,
      user_remark: form.remark || undefined
    }
    if (pt && r.party) {
      row.party_type = pt
      row.party = r.party
    }
    accRows.push(row)
  }
  return accRows
}

function buildDoc() {
  const accRows = buildAccounts()
  if (!accRows) return null
  return {
    doctype: 'Journal Entry',
    voucher_type: 'Opening Entry', // giống api/import_opening — JE mở sổ
    is_opening: 'Yes',
    company: company.value,
    posting_date: form.postingDate,
    user_remark: form.remark || 'Số dư ban đầu (nhập tay)',
    accounts: accRows
  }
}

// Cất nháp (insert, KHÔNG submit) — cho phép lệch để nhập tiếp sau
async function saveDraft() {
  if (form.saving) return
  const doc = buildDoc()
  if (!doc) return
  form.saving = true
  try {
    const inserted = await insertDoc(doc)
    const name = (inserted && inserted.name) || ''
    toast('Đã cất nháp bút toán mở sổ ' + name, 'success')
    emit('saved')
    emit('close')
  } catch (e) {
    toast('Không cất được bút toán mở sổ: ' + (e.message || ''), 'danger')
  } finally {
    form.saving = false
  }
}

// Cất & Ghi sổ (insert + submit) — CHẶN khi Nợ ≠ Có
async function saveSubmit() {
  if (form.saving) return
  if (!balanced.value) {
    toast('Tổng Nợ phải bằng tổng Có mới ghi sổ được (đang lệch ' + fmt(Math.abs(diff.value)) + ')', 'warning')
    return
  }
  const doc = buildDoc()
  if (!doc) return
  form.saving = true
  try {
    const inserted = await insertDoc(doc)
    let name = (inserted && inserted.name) || ''
    try {
      const sub = await submitDoc({ ...inserted })
      name = (sub && sub.name) || name
      toast('Đã ghi sổ bút toán mở sổ ' + name, 'success')
    } catch (e) {
      toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
      emit('saved')
      return
    }
    emit('saved')
    emit('close')
  } catch (e) {
    toast('Không cất được bút toán mở sổ: ' + (e.message || ''), 'danger')
  } finally {
    form.saving = false
  }
}
</script>

<template>
  <div v-if="open" style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="close">
    <div style="width:960px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Nhập tay số dư ban đầu</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Bút toán mở sổ (is_opening) đa dòng Nợ/Có — dòng công nợ 131/331/141/334 phải gắn đối tượng</div>
        </div>
        <button class="om-x" @click="close" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div style="display:grid;grid-template-columns:170px 1fr;gap:12px;margin-bottom:14px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày mở sổ</span>
            <input v-model="form.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Diễn giải</span>
            <input v-model="form.remark" type="text" placeholder="Số dư ban đầu" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
        </div>

        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
          <thead>
            <tr>
              <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Tài khoản</th>
              <th style="text-align:right;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:140px">Nợ</th>
              <th style="text-align:right;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:140px">Có</th>
              <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:220px">Đối tượng (131/331/141/334)</th>
              <th style="width:34px;border-bottom:1px solid var(--border)"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in form.rows" :key="i">
              <td style="padding:5px 8px;border-bottom:1px solid var(--border)">
                <select v-model="r.account" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                  <option value="">— chọn tài khoản —</option>
                  <option v-for="a in accounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
                </select>
              </td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border)"><input v-model.number="r.debit" type="number" min="0" step="any" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;text-align:right;outline:none"></td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border)"><input v-model.number="r.credit" type="number" min="0" step="any" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;text-align:right;outline:none"></td>
              <td style="padding:5px 8px;border-bottom:1px solid var(--border)">
                <select v-if="needsParty(r)" v-model="r.party" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                  <option value="">— {{ rowPartyType(r) === 'Customer' ? 'chọn khách hàng' : rowPartyType(r) === 'Employee' ? 'chọn nhân viên' : 'chọn NCC/đối tượng' }} —</option>
                  <option v-for="p in partyOptions(r)" :key="p.code" :value="p.code">{{ p.code }} — {{ p.name }}</option>
                </select>
                <span v-else style="font-size:11px;color:var(--faint)">—</span>
              </td>
              <td style="padding:5px 4px;border-bottom:1px solid var(--border);text-align:center"><button @click="delRow(i)" style="width:24px;height:24px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer" title="Xóa dòng">✕</button></td>
            </tr>
          </tbody>
        </table>
        <button class="om-ghost" @click="addRow" style="margin-top:10px">+ Thêm dòng</button>

        <div style="display:flex;gap:26px;justify-content:flex-end;margin-top:14px;font-size:12.5px">
          <span style="color:var(--muted)">Tổng Nợ <b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(totalDebit) }}</b></span>
          <span style="color:var(--muted)">Tổng Có <b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(totalCredit) }}</b></span>
          <span :style="{ color: diff === 0 ? 'var(--success)' : 'var(--danger)' }">
            {{ diff === 0 ? 'Cân đối ✓' : 'Lệch' }} <b style="font-variant-numeric:tabular-nums">{{ fmt(diff) }}</b>
          </span>
        </div>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="font-size:11.5px;color:var(--faint);flex:1">Cất & Ghi sổ chỉ bật khi Tổng Nợ = Tổng Có</div>
        <button class="om-bd" @click="close" :disabled="form.saving">Đóng</button>
        <button class="om-bd" @click="saveDraft" :disabled="form.saving">{{ form.saving ? 'Đang cất…' : 'Cất (nháp)' }}</button>
        <button class="om-prim" @click="saveSubmit" :disabled="form.saving || !balanced">{{ form.saving ? 'Đang ghi sổ…' : 'Cất & Ghi sổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.om-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.om-ghost:hover{border-color:var(--border2)}
.om-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.om-prim:hover{background:var(--primary-h)}
.om-prim:disabled,.om-bd:disabled{opacity:.55;cursor:not-allowed}
.om-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.om-bd:hover{border-color:var(--border2)}
.om-x:hover{background:var(--gray-soft)}
</style>
