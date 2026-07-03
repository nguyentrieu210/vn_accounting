<script setup>
// Tab "Giảm giá hàng mua" — WIRE THẬT qua api.purchase_extra.create_purchase_discount:
//   form (NCC + số tiền giảm + thuế GTGT theo giảm) -> Journal Entry
//   Nợ 331 (party Supplier = giảm + thuế) / Có 156,152,632 (= giảm) + Có 1331 (= thuế).
//   Giảm công nợ phải trả NCC và giảm giá trị hàng / chi phí. je cân Nợ = Có.
import { onMounted, ref } from 'vue'
import { getList, callMethod, toast } from '../../api.js'
import { fmt, parseDigits, resolveCompany } from './purchaseUtils.js'

const company = ref('')
const suppliers = ref([])
const loadingSup = ref(true)
const saving = ref(false)
const form = ref({ supplier: '', amount: 0, vat: 0 })
const lastJe = ref('')

async function init() {
  loadingSup.value = true
  try {
    company.value = await resolveCompany()
    suppliers.value = await getList('Supplier', {}, ['name', 'supplier_name'], 500, 'supplier_name asc')
  } catch (e) {
    toast('Không tải được danh sách nhà cung cấp: ' + (e.message || 'lỗi'), 'danger')
  } finally {
    loadingSup.value = false
  }
}
onMounted(init)

function setAmount(v) {
  form.value.amount = parseDigits(v)
}
function setVat(v) {
  form.value.vat = parseDigits(v)
}

async function save() {
  if (saving.value) return
  if (!form.value.supplier) {
    toast('Chưa chọn nhà cung cấp', 'warning')
    return
  }
  if (!(Number(form.value.amount) > 0)) {
    toast('Số tiền giảm giá phải lớn hơn 0', 'warning')
    return
  }
  saving.value = true
  try {
    const res = await callMethod('vn_accounting.api.purchase_extra.create_purchase_discount', {
      company: company.value,
      supplier: form.value.supplier,
      amount: Number(form.value.amount),
      vat_amount: Number(form.value.vat) || 0
    })
    lastJe.value = res.journal_entry
    toast(
      `Đã ghi sổ giảm giá hàng mua ${res.journal_entry}: Nợ 331 ${fmt(Number(res.amount) + Number(res.vat_amount))} / Có hàng ${fmt(res.amount)}${Number(res.vat_amount) > 0 ? ' + Có 1331 ' + fmt(res.vat_amount) : ''}`,
      'success'
    )
    form.value = { supplier: '', amount: 0, vat: 0 }
  } catch (e) {
    toast('Lỗi giảm giá hàng mua: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <span style="color:var(--muted)">Mua hàng</span><span>/</span>
        <span style="color:var(--text);font-weight:600">Giảm giá hàng mua</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">JE: Nợ 331 / Có 156,152,632 (+ Có 1331) — giảm công nợ phải trả</span>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:640px;margin:0 auto;padding:24px">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);padding:20px 22px">
          <div style="font-size:13px;font-weight:600;color:var(--text);margin-bottom:4px">Ghi nhận giảm giá hàng mua</div>
          <div style="font-size:11.5px;color:var(--faint);margin-bottom:18px">NCC giảm giá / chiết khấu SAU khi mua. Bút toán giảm công nợ 331 và giảm giá trị hàng tồn (156/152) hoặc giá vốn (632).</div>

          <label style="display:block;font-size:12px;color:var(--muted);margin-bottom:14px">Nhà cung cấp
            <select v-model="form.supplier" :disabled="loadingSup" style="margin-top:5px;width:100%;height:34px;padding:0 9px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px">
              <option value="">{{ loadingSup ? 'Đang tải…' : '— Chọn nhà cung cấp —' }}</option>
              <option v-for="s in suppliers" :key="s.name" :value="s.name">{{ s.supplier_name || s.name }}</option>
            </select>
          </label>

          <div style="display:flex;gap:14px;flex-wrap:wrap">
            <label style="flex:1;min-width:200px;font-size:12px;color:var(--muted)">Số tiền giảm (chưa thuế)
              <input :value="fmt(form.amount)" @input="setAmount($event.target.value)" inputmode="numeric" placeholder="0" style="margin-top:5px;width:100%;height:34px;padding:0 9px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;text-align:right;font-variant-numeric:tabular-nums;box-sizing:border-box" />
            </label>
            <label style="flex:1;min-width:200px;font-size:12px;color:var(--muted)">Thuế GTGT bị giảm theo
              <input :value="fmt(form.vat)" @input="setVat($event.target.value)" inputmode="numeric" placeholder="0" style="margin-top:5px;width:100%;height:34px;padding:0 9px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;text-align:right;font-variant-numeric:tabular-nums;box-sizing:border-box" />
            </label>
          </div>

          <div style="margin-top:18px;padding:12px 14px;background:var(--surface2);border:1px solid var(--border);border-radius:9px;font-size:12px;color:var(--muted)">
            <div style="font-weight:600;color:var(--text);margin-bottom:6px">Định khoản dự kiến</div>
            <div style="display:flex;justify-content:space-between;padding:2px 0"><span>Nợ TK 331 (phải trả NCC)</span><b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(Number(form.amount) + Number(form.vat)) }}</b></div>
            <div style="display:flex;justify-content:space-between;padding:2px 0"><span>Có TK 156/152/632 (giá trị hàng)</span><b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(form.amount) }}</b></div>
            <div v-if="Number(form.vat) > 0" style="display:flex;justify-content:space-between;padding:2px 0"><span>Có TK 1331 (GTGT khấu trừ)</span><b style="color:var(--text);font-variant-numeric:tabular-nums">{{ fmt(form.vat) }}</b></div>
          </div>

          <div style="display:flex;align-items:center;gap:12px;margin-top:18px">
            <span v-if="lastJe" style="font-size:11.5px;color:var(--success)">Đã ghi sổ: {{ lastJe }}</span>
            <div style="flex:1"></div>
            <button @click="save" :disabled="saving" class="bh-primary" style="height:36px;padding:0 18px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang ghi sổ…' : 'Ghi sổ giảm giá' }}</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bh-primary:hover { filter: brightness(0.96); }
.bh-primary:disabled { opacity: 0.6; cursor: default; }
</style>
