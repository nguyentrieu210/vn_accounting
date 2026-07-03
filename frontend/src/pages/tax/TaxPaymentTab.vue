<script setup>
// TaxPaymentTab — tab "Giấy nộp tiền" phân hệ Thuế (nhân bản MISA).
// Bảng "Thuế phải nộp": số dư Có các TK thuế 333x lấy THẬT từ Sổ Cái qua
// vn_accounting.api.tax_extra.list_tax_payables({company}) → [{account, account_name, balance}].
// Mỗi dòng có nút "Lập giấy nộp tiền" mở form nhỏ (số tiền mặc định = số dư, ngày nộp,
// nguồn tiền 112 ngân hàng | 111 tiền mặt) → vn_accounting.api.tax_extra.pay_tax(...)
// tạo bút toán Nợ 333x / Có 112|111 → toast + hiện số JE + reload số dư.
import { reactive, ref, onMounted } from 'vue'
import { callMethod, toast } from '../../api.js'
import { fmt, accNo, resolveCompany } from '../gl/glUtil.js'

const company = ref('')
const loading = ref(true)
const error = ref('')
const rows = ref([])

// Form "Lập giấy nộp tiền" — mở inline dưới dòng TK đang chọn
const payingAcc = ref('') // account đang mở form ('' = đóng)
const form = reactive({ amount: 0, posting_date: '', mode: 'bank' })
const submitting = ref(false)
// Giấy nộp tiền vừa lập xong (hiện JE ngay trên đầu bảng)
const lastPaid = ref(null) // { je, account, amount }

function todayISO() {
  const d = new Date()
  const p = (x) => String(x).padStart(2, '0')
  return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate())
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    rows.value = (await callMethod('vn_accounting.api.tax_extra.list_tax_payables', { company: company.value })) || []
  } catch (e) {
    rows.value = []
    error.value = e.message || 'Lỗi không xác định'
  } finally {
    loading.value = false
  }
}

function openForm(r) {
  payingAcc.value = r.account
  form.amount = Number(r.balance) || 0
  form.posting_date = todayISO()
  form.mode = 'bank'
}

function closeForm() {
  if (submitting.value) return
  payingAcc.value = ''
}

async function submitPay(r) {
  const amt = Number(form.amount)
  if (!(amt > 0)) {
    toast('Số tiền nộp phải lớn hơn 0', 'warning')
    return
  }
  if (!form.posting_date) {
    toast('Chọn ngày nộp thuế', 'warning')
    return
  }
  submitting.value = true
  try {
    const res = await callMethod('vn_accounting.api.tax_extra.pay_tax', {
      company: company.value,
      tax_account: r.account,
      amount: amt,
      posting_date: form.posting_date,
      mode: form.mode
    })
    const je = (res && (res.journal_entry || res.je || res.name)) || ''
    lastPaid.value = { je, account: r.account, amount: amt }
    toast('Đã lập giấy nộp tiền ' + accNo(r.account) + (je ? ' — bút toán ' + je : ''), 'success')
    payingAcc.value = ''
    await load()
  } catch (e) {
    toast('Không lập được giấy nộp tiền: ' + e.message, 'danger')
  } finally {
    submitting.value = false
  }
}

onMounted(load)

const inp =
  'width:100%;height:32px;padding:0 9px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none'
</script>

<template>
  <div style="max-width:900px;margin:0 auto;padding:20px 24px 40px">
    <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Giấy nộp tiền</h1>
    <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Nộp thuế vào NSNN từ số dư phải nộp các TK 333x — bút toán Nợ 333x / Có 112|111 theo ngày nộp thực tế</div>

    <!-- Giấy nộp tiền vừa lập xong -->
    <div v-if="lastPaid" style="display:flex;align-items:center;gap:9px;margin-top:14px;padding:10px 14px;border:1px solid var(--border);border-radius:9px;background:var(--success-soft);color:var(--success);font-size:12.5px">
      <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
      <span style="font-weight:600">Đã lập giấy nộp tiền {{ accNo(lastPaid.account) }} · {{ fmt(lastPaid.amount) }} đ<template v-if="lastPaid.je"> · bút toán {{ lastPaid.je }}</template></span>
    </div>

    <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
        <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.5h14v9H3zM3 9.5h14M6 13h4"></path></svg>
        <span style="font-size:13.5px;font-weight:600">Thuế phải nộp</span>
        <span style="font-size:11.5px;color:var(--faint)">— số dư Có các TK 333x từ Sổ Cái{{ company ? ' · ' + company : '' }}</span>
      </div>

      <!-- Header cột -->
      <div style="display:flex;align-items:center;gap:12px;padding:8px 16px;border-bottom:1px solid var(--border);background:var(--surface2);font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.04em">
        <span style="width:64px;flex:none">TK</span>
        <span style="flex:1;min-width:0">Tên tài khoản</span>
        <span style="width:130px;flex:none;text-align:right">Số dư phải nộp</span>
        <span style="width:140px;flex:none"></span>
      </div>

      <div v-if="loading" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tải số dư thuế phải nộp…</div>

      <div v-else-if="error" style="padding:24px 16px;text-align:center">
        <div style="font-size:12.5px;font-weight:600">Không tải được số dư thuế phải nộp</div>
        <div style="font-size:12px;color:var(--faint);margin-top:3px">{{ error }}</div>
        <button class="tp-ghost" @click="load" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;font-family:inherit">Thử lại</button>
      </div>

      <template v-else-if="rows.length">
        <template v-for="r in rows" :key="r.account">
          <div style="display:flex;align-items:center;gap:12px;padding:12px 16px;border-bottom:1px solid var(--border)">
            <span style="width:64px;flex:none;font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 0;text-align:center;font-variant-numeric:tabular-nums">{{ accNo(r.account) }}</span>
            <div style="flex:1;min-width:0">
              <div style="font-size:13px;font-weight:500">{{ r.account_name || r.account }}</div>
              <div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ r.account }}</div>
            </div>
            <span style="width:130px;flex:none;text-align:right;font-size:13px;font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(r.balance) }}</span>
            <div style="width:140px;flex:none;text-align:right">
              <button
                v-if="payingAcc !== r.account"
                class="tp-prim"
                :disabled="submitting"
                @click="openForm(r)"
                style="height:30px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit"
              >Lập giấy nộp tiền</button>
              <button
                v-else
                class="tp-ghost"
                :disabled="submitting"
                @click="closeForm"
                style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;font-family:inherit"
              >Đóng</button>
            </div>
          </div>

          <!-- Form nhỏ lập giấy nộp tiền (inline dưới dòng TK) -->
          <div v-if="payingAcc === r.account" style="padding:14px 16px;border-bottom:1px solid var(--border);background:var(--surface2)">
            <div style="display:grid;grid-template-columns:1fr 160px 200px;gap:10px;align-items:end">
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số tiền nộp (mặc định = số dư {{ fmt(r.balance) }})</span>
                <input type="number" v-model.number="form.amount" min="0" :disabled="submitting" :style="inp" />
              </label>
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày nộp</span>
                <input type="date" v-model="form.posting_date" :disabled="submitting" :style="inp" />
              </label>
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Nguồn tiền</span>
                <select v-model="form.mode" :disabled="submitting" :style="inp">
                  <option value="bank">Tiền gửi ngân hàng (112)</option>
                  <option value="cash">Tiền mặt (111)</option>
                </select>
              </label>
            </div>
            <div style="display:flex;align-items:center;gap:8px;margin-top:12px">
              <button
                class="tp-prim"
                :disabled="submitting"
                @click="submitPay(r)"
                style="height:32px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit"
              >{{ submitting ? 'Đang nộp…' : 'Nộp thuế' }}</button>
              <button
                class="tp-ghost"
                :disabled="submitting"
                @click="closeForm"
                style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit"
              >Hủy</button>
              <span style="font-size:11.5px;color:var(--faint)">Bút toán: Nợ {{ accNo(r.account) }} / Có {{ form.mode === 'cash' ? '111' : '112' }} · {{ fmt(form.amount) }} đ</span>
            </div>
          </div>
        </template>
      </template>

      <div v-else style="padding:24px 16px;text-align:center">
        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);color:var(--faint);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></div>
        <div style="font-size:12.5px;font-weight:600">Không có số dư thuế phải nộp</div>
        <div style="font-size:12px;color:var(--faint);margin-top:3px">Các TK thuế 333x không còn số dư Có — số dư sẽ xuất hiện sau khi ghi sổ tờ khai / chứng từ có thuế</div>
      </div>
    </div>

    <div style="text-align:center;font-size:11.5px;color:var(--faint);margin-top:14px">Giấy nộp tiền vào NSNN — mỗi lần nộp tạo 1 bút toán Nợ 333x / Có 112|111 theo ngày nộp thực tế</div>
  </div>
</template>

<style scoped>
.tp-prim:hover { background: var(--primary-h) !important; }
.tp-prim:disabled { opacity: .6; cursor: default !important; }
.tp-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.tp-ghost:disabled { opacity: .6; cursor: default !important; }
</style>
