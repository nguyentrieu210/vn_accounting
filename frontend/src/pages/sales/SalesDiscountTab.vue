<script setup>
// Tab Giảm giá hàng bán — chiết khấu SAU bán (không kèm trả hàng). Nhân bản MISA.
// WIRE THẬT: form (Khách hàng + số tiền giảm chưa thuế + thuế GTGT) gọi
// api.sales_chain.create_sales_discount -> Journal Entry:
//   Nợ 5213 (giảm trừ doanh thu) + Nợ 3331 (giảm thuế đầu ra, nếu có) / Có 131
//   (party Customer, giảm phải thu). Sau khi ghi sổ, hiện JE tạo ra + toast.
import { reactive, ref } from 'vue'
import { callMethod, toast } from '../../api.js'
import { fmt, toISO, todayDMY, parseDigits, resolveCompany } from './salesUtils.js'

const company = ref('')
const saving = ref(false)
const lastJE = ref(null) // { journal_entry, amount, vat_amount, total } sau khi ghi sổ

const form = reactive({ kh: '', ngay: todayDMY(), amount: 0, vat: 0 })

function total() {
  return (Number(form.amount) || 0) + (Number(form.vat) || 0)
}

async function save() {
  if (saving.value) return
  if (!form.kh.trim()) {
    toast('Chưa nhập mã khách hàng', 'warning')
    return
  }
  if (!(Number(form.amount) > 0)) {
    toast('Số tiền giảm (chưa thuế) phải lớn hơn 0', 'warning')
    return
  }
  saving.value = true
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) throw new Error('Chưa có Công ty nào trên hệ thống')
    const res = await callMethod('vn_accounting.api.sales_chain.create_sales_discount', {
      company: company.value,
      customer: form.kh.trim(),
      amount: Number(form.amount) || 0,
      vat_amount: Number(form.vat) || 0,
      posting_date: toISO(form.ngay)
    })
    lastJE.value = res
    toast(
      `Đã ghi sổ giảm giá — bút toán ${res.journal_entry} (giảm phải thu ${fmt(res.total)})`,
      'success'
    )
    // Giữ khách hàng để lập tiếp; reset số tiền.
    form.amount = 0
    form.vat = 0
  } catch (e) {
    toast('Lỗi lập giảm giá hàng bán: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div style="flex:1;overflow:auto;min-height:0">
    <div style="max-width:760px;margin:0 auto;padding:20px 24px 32px">
      <div style="font-size:12.5px;color:var(--muted);margin-bottom:14px">
        Chiết khấu/giảm giá SAU bán cho khách hàng — không kèm trả hàng. Bút toán ghi sổ:
        <b style="color:var(--text)">Nợ 5213 (giảm trừ doanh thu)</b> + <b style="color:var(--text)">Nợ 3331 (giảm thuế đầu ra)</b>
        / <b style="color:var(--text)">Có 131 (giảm phải thu, theo khách hàng)</b>.
      </div>

      <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);padding:18px 20px">
        <div style="display:grid;grid-template-columns:1fr 150px;gap:14px">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Mã khách hàng
            <input v-model="form.kh" placeholder="VD: KH-DEMO-001" style="margin-top:5px;display:block;width:100%;height:34px;padding:0 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;box-sizing:border-box" />
          </label>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày hạch toán
            <input v-model="form.ngay" placeholder="dd/mm/yyyy" style="margin-top:5px;display:block;width:100%;height:34px;padding:0 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-variant-numeric:tabular-nums;box-sizing:border-box" />
          </label>
        </div>

        <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Số tiền giảm (chưa thuế)
            <input :value="fmt(form.amount)" @input="form.amount = parseDigits($event.target.value)" style="margin-top:5px;display:block;width:100%;height:34px;padding:0 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;text-align:right;font-variant-numeric:tabular-nums;box-sizing:border-box" />
          </label>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Thuế GTGT giảm (tùy chọn)
            <input :value="fmt(form.vat)" @input="form.vat = parseDigits($event.target.value)" style="margin-top:5px;display:block;width:100%;height:34px;padding:0 10px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;text-align:right;font-variant-numeric:tabular-nums;box-sizing:border-box" />
          </label>
        </div>

        <div style="display:flex;align-items:center;gap:14px;margin-top:18px;padding-top:14px;border-top:1px solid var(--border)">
          <span style="font-size:11px;color:var(--faint)">Backend: Journal Entry (5213/3331/131) — ghi sổ ngay</span>
          <div style="flex:1"></div>
          <span style="font-size:12px;color:var(--muted)">Tổng giảm phải thu <b style="font-size:16px;font-weight:600;color:var(--danger);font-variant-numeric:tabular-nums;margin-left:6px">−{{ fmt(total()) }}</b></span>
          <button @click="save" :disabled="saving" class="sd-primary" style="height:36px;padding:0 18px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang ghi sổ…' : 'Ghi sổ giảm giá' }}</button>
        </div>
      </div>

      <!-- Bút toán vừa tạo -->
      <div v-if="lastJE" style="margin-top:16px;background:var(--success-soft);border:1px solid var(--success);border-radius:12px;padding:14px 18px">
        <div style="display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--text)">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--success)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
          Đã ghi sổ bút toán <b style="font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums">{{ lastJE.journal_entry }}</b>
        </div>
        <div style="display:flex;gap:22px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin-top:8px">
          <span>Nợ 5213: <b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(lastJE.amount) }}</b></span>
          <span v-if="Number(lastJE.vat_amount) > 0">Nợ 3331: <b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(lastJE.vat_amount) }}</b></span>
          <span>Có 131: <b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(lastJE.total) }}</b></span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sd-primary:hover { background: var(--primary-h); }
.sd-primary:disabled { opacity: 0.7; cursor: default; }
</style>
