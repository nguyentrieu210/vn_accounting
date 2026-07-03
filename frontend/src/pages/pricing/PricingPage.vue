<script setup>
// PricingPage.vue — Chính sách giá (nhân bản MISA): 2 tab
//   1) Bảng giá   : list Price List + Item Price CRUD trong bảng giá đang chọn
//   2) Quy tắc giá: list Pricing Rule + form tạo Pricing Rule (giá/chiết khấu
//      theo khách hàng/nhóm/số lượng tối thiểu)
// WIRE THẬT qua api/pricing.py (whitelist + guard). Style inline + CSS vars.
import { onMounted, reactive, ref, computed } from 'vue'
import { callMethod, getList, toast } from '../../api.js'
import { resolveCompany } from '../sales/salesUtils.js'

// embedded: nhúng làm item "Chính sách giá" trong menu Tiện ích của ModuleWorkspace → ẩn tiêu đề trang.
const props = defineProps({ embedded: { type: Boolean, default: false } })

function fmt(n) {
  return (Number(n) || 0).toLocaleString('vi-VN')
}
function parseDigits(v) {
  const d = String(v == null ? '' : v).replace(/[^\d]/g, '')
  return d ? parseInt(d, 10) : 0
}

const company = ref('')
const tab = ref('bang-gia') // 'bang-gia' | 'quy-tac'

// ---------------- Tab Bảng giá ----------------
const priceLists = ref([])
const selectedPL = ref('')
const itemPrices = ref([])
const loadingPL = ref(false)
const loadingIP = ref(false)
// Form tạo bảng giá mới
const newPLName = ref('')
const creatingPL = ref(false)
// Form đặt giá mặt hàng
const ipForm = reactive({ item_code: '', rate: 0 })
const savingIP = ref(false)

async function loadPriceLists() {
  loadingPL.value = true
  try {
    priceLists.value = await callMethod('vn_accounting.api.pricing.list_price_lists', { selling: 1 })
    if (priceLists.value.length && !selectedPL.value) {
      selectedPL.value = priceLists.value[0].name
      await loadItemPrices()
    }
  } catch (e) {
    toast('Không tải được danh sách bảng giá: ' + (e.message || ''), 'danger')
  } finally {
    loadingPL.value = false
  }
}

async function loadItemPrices() {
  if (!selectedPL.value) {
    itemPrices.value = []
    return
  }
  loadingIP.value = true
  try {
    itemPrices.value = await callMethod('vn_accounting.api.pricing.list_item_prices', {
      price_list: selectedPL.value
    })
  } catch (e) {
    toast('Không tải được giá mặt hàng: ' + (e.message || ''), 'danger')
  } finally {
    loadingIP.value = false
  }
}

function selectPL(name) {
  selectedPL.value = name
  loadItemPrices()
}

async function createPL() {
  const name = newPLName.value.trim()
  if (!name) {
    toast('Nhập tên bảng giá', 'warning')
    return
  }
  creatingPL.value = true
  try {
    await callMethod('vn_accounting.api.pricing.create_price_list', { name, selling: 1 })
    toast('Đã tạo bảng giá ' + name, 'success')
    newPLName.value = ''
    await loadPriceLists()
    selectPL(name)
  } catch (e) {
    toast('Lỗi tạo bảng giá: ' + (e.message || ''), 'danger')
  } finally {
    creatingPL.value = false
  }
}

async function saveItemPrice() {
  const code = ipForm.item_code.trim()
  if (!code) {
    toast('Nhập mã hàng', 'warning')
    return
  }
  if (!selectedPL.value) {
    toast('Chọn bảng giá trước', 'warning')
    return
  }
  savingIP.value = true
  try {
    await callMethod('vn_accounting.api.pricing.set_item_price', {
      item_code: code,
      price_list: selectedPL.value,
      rate: ipForm.rate
    })
    toast(`Đã đặt giá ${code} = ${fmt(ipForm.rate)}`, 'success')
    ipForm.item_code = ''
    ipForm.rate = 0
    await loadItemPrices()
  } catch (e) {
    toast('Lỗi đặt giá: ' + (e.message || ''), 'danger')
  } finally {
    savingIP.value = false
  }
}

// ---------------- Tab Quy tắc giá ----------------
const rules = ref([])
const loadingRules = ref(false)
const creatingRule = ref(false)
// Form tạo Pricing Rule
const ruleForm = reactive({
  title: '',
  apply_on: 'Item Code', // 'Item Code' | 'Item Group'
  target: '', // mã hàng hoặc nhóm hàng
  price_or_product_discount: 'Discount', // 'Discount' | 'Price'
  discount_percentage: 10,
  rate: 0,
  customer: '',
  customer_group: '',
  min_qty: 0
})

async function loadRules() {
  if (!company.value) return
  loadingRules.value = true
  try {
    rules.value = await callMethod('vn_accounting.api.pricing.list_pricing_rules', {
      company: company.value
    })
  } catch (e) {
    toast('Không tải được quy tắc giá: ' + (e.message || ''), 'danger')
  } finally {
    loadingRules.value = false
  }
}

async function createRule() {
  if (!ruleForm.title.trim()) {
    toast('Nhập tên quy tắc', 'warning')
    return
  }
  if (!ruleForm.target.trim()) {
    toast(ruleForm.apply_on === 'Item Code' ? 'Nhập mã hàng áp dụng' : 'Nhập nhóm hàng áp dụng', 'warning')
    return
  }
  const payload = {
    title: ruleForm.title.trim(),
    company: company.value,
    apply_on: ruleForm.apply_on,
    price_or_product_discount: ruleForm.price_or_product_discount
  }
  if (ruleForm.apply_on === 'Item Code') payload.items = [ruleForm.target.trim()]
  else payload.item_groups = [ruleForm.target.trim()]
  if (ruleForm.price_or_product_discount === 'Price') payload.rate = ruleForm.rate
  else payload.discount_percentage = ruleForm.discount_percentage
  if (ruleForm.customer.trim()) payload.customer = ruleForm.customer.trim()
  else if (ruleForm.customer_group.trim()) payload.customer_group = ruleForm.customer_group.trim()
  if (Number(ruleForm.min_qty) > 0) payload.min_qty = Number(ruleForm.min_qty)

  creatingRule.value = true
  try {
    await callMethod('vn_accounting.api.pricing.create_pricing_rule', { payload })
    toast('Đã tạo quy tắc giá ' + payload.title, 'success')
    ruleForm.title = ''
    ruleForm.target = ''
    ruleForm.customer = ''
    ruleForm.customer_group = ''
    ruleForm.min_qty = 0
    await loadRules()
  } catch (e) {
    toast('Lỗi tạo quy tắc: ' + (e.message || ''), 'danger')
  } finally {
    creatingRule.value = false
  }
}

function ruleEffect(r) {
  if (r.price_or_product_discount === 'Price') return 'Đặt giá ' + fmt(r.rate)
  return 'Chiết khấu ' + fmt(r.discount_percentage) + '%'
}
function ruleCond(r) {
  const parts = []
  if (r.customer) parts.push('KH: ' + r.customer)
  else if (r.customer_group) parts.push('Nhóm KH: ' + r.customer_group)
  if (Number(r.min_qty) > 0) parts.push('SL ≥ ' + fmt(r.min_qty))
  return parts.length ? parts.join(' · ') : 'Mọi khách hàng'
}

const tabs = [
  { k: 'bang-gia', label: 'Bảng giá' },
  { k: 'quy-tac', label: 'Quy tắc giá' }
]

function switchTab(k) {
  tab.value = k
  if (k === 'quy-tac' && !rules.value.length) loadRules()
}

onMounted(async () => {
  company.value = await resolveCompany()
  await loadPriceLists()
})
</script>

<template>
  <div style="height:100%;overflow:auto">
    <div :style="{ maxWidth: '1080px', margin: '0 auto', padding: embedded ? '16px 24px 40px' : '20px 24px 40px' }">
      <template v-if="!embedded">
        <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Chính sách giá</h1>
        <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Bảng giá bán, giá theo mặt hàng và quy tắc giá/chiết khấu theo khách hàng · số lượng</div>
      </template>

      <!-- Tabs -->
      <div style="display:flex;align-items:center;gap:2px;border-bottom:1px solid var(--border)" :style="{ marginTop: embedded ? '0' : '16px' }">
        <button v-for="t in tabs" :key="t.k" @click="switchTab(t.k)" class="pr-tab" :style="{ borderBottom: '2px solid ' + (tab === t.k ? 'var(--primary)' : 'transparent'), color: tab === t.k ? 'var(--primary)' : 'var(--muted)', fontWeight: tab === t.k ? 600 : 500 }" style="height:38px;padding:0 16px;border:none;background:transparent;font-size:13px;cursor:pointer;font-family:inherit">{{ t.label }}</button>
      </div>

      <!-- ================= TAB BẢNG GIÁ ================= -->
      <div v-if="tab === 'bang-gia'" style="margin-top:16px;display:grid;grid-template-columns:300px 1fr;gap:16px">
        <!-- Cột trái: danh sách bảng giá + tạo mới -->
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="padding:12px 14px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600">Bảng giá bán</div>
          <div v-if="loadingPL" style="padding:18px 14px;font-size:12.5px;color:var(--faint);text-align:center">Đang tải…</div>
          <template v-else>
            <button v-for="pl in priceLists" :key="pl.name" @click="selectPL(pl.name)" class="pr-plrow" :style="{ background: selectedPL === pl.name ? 'var(--primary-soft)' : 'transparent' }" style="display:flex;align-items:center;gap:8px;width:100%;padding:10px 14px;border:none;border-bottom:1px solid var(--border);cursor:pointer;text-align:left;font-family:inherit">
              <span style="flex:1;font-size:12.5px;font-weight:500;color:var(--text)">{{ pl.price_list_name || pl.name }}</span>
              <span style="font-size:10.5px;color:var(--muted)">{{ pl.currency }}</span>
            </button>
            <div v-if="!priceLists.length" style="padding:18px 14px;font-size:12.5px;color:var(--faint);text-align:center">Chưa có bảng giá bán nào</div>
          </template>
          <div style="padding:12px 14px;border-top:1px solid var(--border);display:flex;gap:6px">
            <input v-model="newPLName" placeholder="Tên bảng giá mới" class="pr-input" style="flex:1;height:30px;border:1px solid var(--border);border-radius:6px;padding:0 8px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
            <button @click="createPL" :disabled="creatingPL" class="pr-primary" style="height:30px;padding:0 12px;border:none;border-radius:6px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit;white-space:nowrap">{{ creatingPL ? '…' : 'Tạo' }}</button>
          </div>
        </div>

        <!-- Cột phải: Item Price trong bảng giá đang chọn -->
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="padding:12px 14px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:8px">
            <span style="font-size:13px;font-weight:600">Giá theo mặt hàng</span>
            <span v-if="selectedPL" style="font-size:11.5px;color:var(--faint)">— {{ selectedPL }}</span>
          </div>
          <!-- Form đặt giá -->
          <div style="padding:12px 14px;border-bottom:1px solid var(--border);display:flex;gap:8px;align-items:flex-end">
            <div style="flex:1">
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Mã hàng</label>
              <input v-model="ipForm.item_code" placeholder="Mã hàng" class="pr-input" style="width:100%;height:30px;border:1px solid var(--border);border-radius:6px;padding:0 8px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--primary);font-weight:600;outline:none">
            </div>
            <div style="width:150px">
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Đơn giá</label>
              <input :value="fmt(ipForm.rate)" @change="ipForm.rate = parseDigits($event.target.value)" class="pr-input" style="width:100%;height:30px;border:1px solid var(--border);border-radius:6px;padding:0 8px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums">
            </div>
            <button @click="saveItemPrice" :disabled="savingIP || !selectedPL" class="pr-primary" style="height:30px;padding:0 14px;border:none;border-radius:6px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit">{{ savingIP ? 'Đang lưu…' : 'Đặt giá' }}</button>
          </div>
          <!-- Bảng giá mặt hàng -->
          <div v-if="loadingIP" style="padding:18px 14px;font-size:12.5px;color:var(--faint);text-align:center">Đang tải…</div>
          <div v-else style="overflow-x:auto">
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
              <thead><tr>
                <th style="padding:8px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Mã hàng</th>
                <th style="padding:8px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Tên hàng</th>
                <th style="padding:8px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Đơn giá</th>
              </tr></thead>
              <tbody>
                <tr v-for="ip in itemPrices" :key="ip.name" class="pr-row">
                  <td style="padding:8px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums">{{ ip.item_code }}</td>
                  <td style="padding:8px 14px;border-bottom:1px solid var(--border);color:var(--text)">{{ ip.item_name }}</td>
                  <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(ip.price_list_rate) }} <span style="font-size:10.5px;color:var(--faint);font-weight:400">{{ ip.currency }}</span></td>
                </tr>
                <tr v-if="!itemPrices.length"><td colspan="3" style="padding:20px 14px;text-align:center;font-size:12.5px;color:var(--faint)">{{ selectedPL ? 'Bảng giá này chưa có mặt hàng nào' : 'Chọn một bảng giá bên trái' }}</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- ================= TAB QUY TẮC GIÁ ================= -->
      <div v-if="tab === 'quy-tac'" style="margin-top:16px;display:grid;grid-template-columns:1fr;gap:16px">
        <!-- Form tạo quy tắc -->
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="padding:12px 14px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600">Tạo quy tắc giá</div>
          <div style="padding:14px;display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px">
            <div>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Tên quy tắc</label>
              <input v-model="ruleForm.title" placeholder="VD: Chiết khấu sỉ" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
            </div>
            <div>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Áp dụng theo</label>
              <select v-model="ruleForm.apply_on" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
                <option value="Item Code">Mặt hàng</option>
                <option value="Item Group">Nhóm hàng</option>
              </select>
            </div>
            <div>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">{{ ruleForm.apply_on === 'Item Code' ? 'Mã hàng' : 'Nhóm hàng' }}</label>
              <input v-model="ruleForm.target" :placeholder="ruleForm.apply_on === 'Item Code' ? 'Mã hàng' : 'Nhóm hàng'" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
            </div>
            <div>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Kiểu</label>
              <select v-model="ruleForm.price_or_product_discount" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
                <option value="Discount">Chiết khấu %</option>
                <option value="Price">Đặt giá cố định</option>
              </select>
            </div>
            <div v-if="ruleForm.price_or_product_discount === 'Discount'">
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Chiết khấu (%)</label>
              <input :value="ruleForm.discount_percentage" @change="ruleForm.discount_percentage = Math.min(100, parseDigits($event.target.value))" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums">
            </div>
            <div v-else>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Đơn giá cố định</label>
              <input :value="fmt(ruleForm.rate)" @change="ruleForm.rate = parseDigits($event.target.value)" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums">
            </div>
            <div>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Số lượng tối thiểu</label>
              <input :value="fmt(ruleForm.min_qty)" @change="ruleForm.min_qty = parseDigits($event.target.value)" placeholder="0 = không giới hạn" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums">
            </div>
            <div>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Khách hàng (tùy chọn)</label>
              <input v-model="ruleForm.customer" placeholder="Mã KH cụ thể" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
            </div>
            <div>
              <label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Nhóm khách hàng (tùy chọn)</label>
              <input v-model="ruleForm.customer_group" placeholder="Nhóm KH" class="pr-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
            </div>
          </div>
          <div style="padding:0 14px 14px;display:flex;justify-content:flex-end">
            <button @click="createRule" :disabled="creatingRule" class="pr-primary" style="height:34px;padding:0 18px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer;font-family:inherit">{{ creatingRule ? 'Đang tạo…' : 'Tạo quy tắc' }}</button>
          </div>
        </div>

        <!-- Danh sách quy tắc -->
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="padding:12px 14px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600">Quy tắc giá hiện có</div>
          <div v-if="loadingRules" style="padding:18px 14px;font-size:12.5px;color:var(--faint);text-align:center">Đang tải…</div>
          <div v-else style="overflow-x:auto">
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
              <thead><tr>
                <th style="padding:8px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Tên</th>
                <th style="padding:8px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Áp dụng</th>
                <th style="padding:8px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Hiệu lực</th>
                <th style="padding:8px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Điều kiện</th>
              </tr></thead>
              <tbody>
                <tr v-for="r in rules" :key="r.name" class="pr-row">
                  <td style="padding:8px 14px;border-bottom:1px solid var(--border);font-weight:500;color:var(--text)">{{ r.title || r.name }}</td>
                  <td style="padding:8px 14px;border-bottom:1px solid var(--border);color:var(--muted)">{{ r.apply_on === 'Item Code' ? 'Mặt hàng' : (r.apply_on === 'Item Group' ? 'Nhóm hàng' : r.apply_on) }}</td>
                  <td style="padding:8px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums">{{ ruleEffect(r) }}</td>
                  <td style="padding:8px 14px;border-bottom:1px solid var(--border);color:var(--muted)">{{ ruleCond(r) }}</td>
                </tr>
                <tr v-if="!rules.length"><td colspan="4" style="padding:20px 14px;text-align:center;font-size:12.5px;color:var(--faint)">Chưa có quy tắc giá nào cho công ty này</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.pr-tab:hover { color: var(--text); }
.pr-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
.pr-primary:hover { background: var(--primary-h); }
.pr-primary:disabled { opacity: 0.7; cursor: default; }
.pr-plrow:hover { background: var(--surface2); }
.pr-row:hover { background: var(--surface2); }
</style>
