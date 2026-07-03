<script setup>
// NvkTab — Chứng từ nghiệp vụ khác (Journal Entry đa dòng Nợ/Có tự do).
// Bù gap MISA P0: trước đây tab này disabled "sắp có" — người dùng KHÔNG lập được
// bút toán tổng hợp (phân bổ, điều chỉnh, kết chuyển thủ công...). Nay: danh sách JE
// tự do THẬT + form lưới cân Nợ=Có → insert + submit (ghi sổ) Journal Entry thật.
import { reactive, ref, computed, onMounted } from 'vue'
import { getList, insertDoc, submitDoc, toast } from '../../api.js'
import { fmt, fmtDate, isoDate } from '../../lib/format.js'
import { resolveCompany } from './glUtil.js'

const company = ref('')
const accounts = ref([]) // [{name, account_number, account_name}]

// ---------- Danh sách chứng từ NVK (Journal Entry voucher_type='Journal Entry') ----------
const listState = reactive({ loading: true, error: '', rows: [] })
async function loadList() {
  listState.loading = true
  listState.error = ''
  try {
    const rows = await getList(
      'Journal Entry',
      { company: company.value, voucher_type: 'Journal Entry' },
      ['name', 'posting_date', 'total_debit', 'user_remark', 'docstatus'],
      30,
      'posting_date desc'
    )
    listState.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    listState.error = e.message || 'Không tải được danh sách chứng từ'
  } finally {
    listState.loading = false
  }
}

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
  }
}

const accLabel = (a) =>
  (a.account_number ? a.account_number + ' — ' : '') + (a.account_name || a.name)

// ---------- Form lập chứng từ ----------
const form = reactive({
  open: false,
  saving: false,
  postingDate: isoDate(new Date()),
  remark: '',
  rows: []
})
function blankRow() {
  return { account: '', debit: 0, credit: 0, party: '', remark: '' }
}
function openForm() {
  form.open = true
  form.saving = false
  form.postingDate = isoDate(new Date())
  form.remark = ''
  form.rows = [blankRow(), blankRow()]
}
function closeForm() {
  if (form.saving) return
  form.open = false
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

// Party bắt buộc cho TK công nợ 131/331 (JE của ERPNext yêu cầu)
function partyTypeFor(accNo) {
  const s = String(accNo || '')
  if (s.startsWith('131')) return 'Customer'
  if (s.startsWith('331')) return 'Supplier'
  return null
}
function accNoOf(name) {
  const a = accounts.value.find((x) => x.name === name)
  return a ? String(a.account_number || name.split(' - ')[0]) : String(name || '').split(' - ')[0]
}

async function save() {
  if (form.saving) return
  const lines = form.rows.filter((r) => r.account && ((Number(r.debit) || 0) > 0 || (Number(r.credit) || 0) > 0))
  if (lines.length < 2) {
    toast('Chứng từ cần ít nhất 2 dòng có tài khoản và số tiền', 'warning')
    return
  }
  if (!balanced.value) {
    toast('Tổng Nợ phải bằng tổng Có (đang lệch ' + fmt(Math.abs(diff.value)) + ')', 'warning')
    return
  }
  const accRows = []
  for (const r of lines) {
    const pt = partyTypeFor(accNoOf(r.account))
    if (pt && !r.party) {
      toast('Dòng tài khoản công nợ ' + accNoOf(r.account) + ' cần chọn Đối tượng', 'warning')
      return
    }
    const row = {
      account: r.account,
      debit_in_account_currency: Number(r.debit) || 0,
      credit_in_account_currency: Number(r.credit) || 0,
      user_remark: r.remark || form.remark
    }
    if (pt && r.party) {
      row.party_type = pt
      row.party = r.party
    }
    accRows.push(row)
  }
  form.saving = true
  try {
    const doc = {
      doctype: 'Journal Entry',
      voucher_type: 'Journal Entry',
      company: company.value,
      posting_date: form.postingDate,
      user_remark: form.remark || 'Chứng từ nghiệp vụ khác',
      accounts: accRows
    }
    const inserted = await insertDoc(doc)
    let name = (inserted && inserted.name) || ''
    try {
      const sub = await submitDoc({ ...inserted })
      name = (sub && sub.name) || name
      toast('Đã ghi sổ chứng từ nghiệp vụ khác ' + name, 'success')
    } catch (e) {
      toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
      await loadList()
      return
    }
    form.open = false
    await loadList()
  } catch (e) {
    toast('Không cất được chứng từ: ' + (e.message || ''), 'danger')
  } finally {
    form.saving = false
  }
}

const ST = { 0: ['gray', 'Nháp'], 1: ['success', 'Đã ghi sổ'], 2: ['danger', 'Đã hủy'] }

onMounted(async () => {
  company.value = await resolveCompany()
  await Promise.all([loadList(), loadAccounts()])
})
</script>

<template>
  <div style="flex:1;overflow:auto">
    <div style="padding:18px 24px 60px;max-width:1280px;margin:0 auto">
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:14px;flex-wrap:wrap">
        <button class="nvk-cta" @click="openForm">
          <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Lập chứng từ nghiệp vụ khác
        </button>
        <div style="flex:1"></div>
        <button class="nvk-ghost" @click="loadList" :disabled="listState.loading">{{ listState.loading ? 'Đang tải…' : 'Tải lại' }}</button>
      </div>

      <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <div style="overflow:auto;max-height:calc(100vh - 260px);min-height:220px">
          <table style="width:100%;min-width:720px;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead>
              <tr>
                <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số chứng từ</th>
                <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày</th>
                <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Diễn giải</th>
                <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Số tiền</th>
                <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
              </tr>
            </thead>
            <tbody>
              <template v-if="listState.loading">
                <tr v-for="i in 5" :key="'sk' + i"><td v-for="c in 5" :key="c" style="padding:9px 12px;border-bottom:1px solid var(--border)"><div style="height:13px;border-radius:4px;background:var(--surface2)"></div></td></tr>
              </template>
              <tr v-else-if="listState.error"><td colspan="5" style="padding:24px;text-align:center;color:var(--danger);font-size:12.5px">{{ listState.error }}</td></tr>
              <tr v-else-if="!listState.rows.length"><td colspan="5" style="padding:40px 20px;text-align:center;color:var(--muted);font-size:12.5px">Chưa có chứng từ nghiệp vụ khác — bấm "Lập chứng từ nghiệp vụ khác" để tạo bút toán tổng hợp đầu tiên.</td></tr>
              <tr v-for="r in listState.rows" v-else :key="r.name" class="nvk-row">
                <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);white-space:nowrap">{{ fmtDate(r.posting_date) }}</td>
                <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:420px">{{ r.user_remark || '—' }}</td>
                <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(Number(r.total_debit) || 0) }}</td>
                <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                  <span :style="{ background: 'var(--' + (ST[r.docstatus] || ST[0])[0] + '-soft)', color: (ST[r.docstatus] || ST[0])[0] === 'gray' ? 'var(--muted)' : 'var(--' + (ST[r.docstatus] || ST[0])[0] + ')' }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ (ST[r.docstatus] || ST[0])[1] }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
          <span>Chứng từ nghiệp vụ khác — Journal Entry đa dòng Nợ/Có của công ty hiện hành</span>
          <span style="font-variant-numeric:tabular-nums">{{ listState.rows.length }} chứng từ</span>
        </div>
      </div>
    </div>

    <!-- Modal lập chứng từ NVK -->
    <div v-if="form.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeForm">
      <div style="width:920px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <div style="flex:1">
            <div style="font-size:15px;font-weight:600">Lập chứng từ nghiệp vụ khác</div>
            <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Bút toán đa dòng Nợ/Có tự do — cất là ghi sổ (Journal Entry)</div>
          </div>
          <button class="nvk-x" @click="closeForm" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
        </div>

        <div style="flex:1;overflow:auto;padding:16px 18px">
          <div style="display:grid;grid-template-columns:170px 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày hạch toán</span>
              <input v-model="form.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Diễn giải</span>
              <input v-model="form.remark" type="text" placeholder="Nội dung nghiệp vụ" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead>
              <tr>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Tài khoản</th>
                <th style="text-align:right;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:150px">Nợ</th>
                <th style="text-align:right;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:150px">Có</th>
                <th style="text-align:left;padding:6px 8px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:160px">Đối tượng (131/331)</th>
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
                <td style="padding:5px 8px;border-bottom:1px solid var(--border)"><input v-model="r.party" type="text" placeholder="mã KH/NCC" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;outline:none"></td>
                <td style="padding:5px 4px;border-bottom:1px solid var(--border);text-align:center"><button @click="delRow(i)" style="width:24px;height:24px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer" title="Xóa dòng">✕</button></td>
              </tr>
            </tbody>
          </table>
          <button class="nvk-ghost" @click="addRow" style="margin-top:10px">+ Thêm dòng</button>

          <div style="display:flex;gap:26px;justify-content:flex-end;margin-top:14px;font-size:12.5px">
            <span style="color:var(--muted)">Tổng Nợ <b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(totalDebit) }}</b></span>
            <span style="color:var(--muted)">Tổng Có <b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(totalCredit) }}</b></span>
            <span :style="{ color: diff === 0 ? 'var(--success)' : 'var(--danger)' }">Chênh lệch <b style="font-variant-numeric:tabular-nums">{{ fmt(diff) }}</b></span>
          </div>
        </div>

        <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
          <div style="flex:1"></div>
          <button class="nvk-bd" @click="closeForm" :disabled="form.saving">Đóng</button>
          <button class="nvk-prim" @click="save" :disabled="form.saving || !balanced">{{ form.saving ? 'Đang ghi sổ…' : 'Cất và ghi sổ' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.nvk-cta{display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.nvk-cta:hover{background:var(--primary-h)}
.nvk-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.nvk-ghost:hover{border-color:var(--border2)}
.nvk-row:hover{background:var(--surface2)}
.nvk-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.nvk-prim:hover{background:var(--primary-h)}
.nvk-prim:disabled,.nvk-bd:disabled{opacity:.55;cursor:not-allowed}
.nvk-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.nvk-bd:hover{border-color:var(--border2)}
.nvk-x:hover{background:var(--gray-soft)}
</style>
