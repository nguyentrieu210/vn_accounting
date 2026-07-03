<script setup>
// Tab "Hợp đồng bán hàng" — WIRE THẬT qua api.contract (Blanket Order Selling):
//   list_sales_contracts (bảng) + form "Lập hợp đồng bán" (chọn KH + kỳ hiệu lực
//   từ/đến ngày + dòng mặt hàng qty/rate) -> create_sales_contract (submit); mỗi
//   hợp đồng đã ghi sổ có nút "Lập đơn hàng" -> make_so_from_contract (Sales Order
//   nháp) rồi emit 'open-so' để trang cha chuyển sang tab Đơn đặt hàng.
// Hợp đồng khung KHÔNG sinh bút toán — chỉ ràng buộc giá/số lượng/kỳ hạn.
import { onMounted, ref } from 'vue'
import { getList, callMethod, toast } from '../../api.js'
import { fmt, fromISO, toISO, todayDMY, addDaysDMY, resolveCompany } from './salesUtils.js'

const emit = defineEmits(['open-so'])

const state = ref('loading') // loading | ready | error
const error = ref('')
const company = ref('')
const contracts = ref([])
const busy = ref('') // tên hợp đồng đang lập đơn

const showForm = ref(false)
const customers = ref([])
const saving = ref(false)
const form = ref(blankForm())

function blankForm() {
  return {
    customer: '',
    from_date: todayDMY(),
    to_date: addDaysDMY(todayDMY(), 365),
    rows: [blankRow()]
  }
}
function blankRow() {
  return { item_code: '', item_name: '', qty: 1, rate: 0 }
}

async function loadContracts() {
  state.value = 'loading'
  error.value = ''
  try {
    company.value = await resolveCompany()
    contracts.value = await callMethod('vn_accounting.api.contract.list_sales_contracts', {
      company: company.value
    })
    state.value = 'ready'
  } catch (e) {
    state.value = 'error'
    error.value = 'Không tải được hợp đồng bán: ' + (e.message || 'lỗi không xác định')
  }
}
onMounted(loadContracts)

async function openForm() {
  form.value = blankForm()
  showForm.value = true
  if (!customers.value.length) {
    try {
      customers.value = await getList('Customer', {}, ['name', 'customer_name'], 500, 'customer_name asc')
    } catch (e) {
      toast('Không tải được danh sách khách hàng: ' + (e.message || 'lỗi'), 'danger')
    }
  }
}

function addRow() {
  form.value.rows.push(blankRow())
}
function removeRow(i) {
  if (form.value.rows.length > 1) form.value.rows.splice(i, 1)
}

async function pickItem(row) {
  const code = (row.item_code || '').trim()
  if (!code) return
  try {
    const list = await getList('Item', { name: code }, ['name', 'item_name', 'standard_rate'], 1)
    if (list && list.length) {
      row.item_name = list[0].item_name || ''
      if (!Number(row.rate) && Number(list[0].standard_rate)) row.rate = Number(list[0].standard_rate)
    }
  } catch (e) {
    /* để trống — người dùng tự nhập tên/giá */
  }
}

function formTotal() {
  return form.value.rows.reduce((a, r) => a + (Number(r.qty) || 0) * (Number(r.rate) || 0), 0)
}

async function save() {
  if (saving.value) return
  if (!form.value.customer) {
    toast('Chưa chọn khách hàng', 'warning')
    return
  }
  const rows = form.value.rows
    .filter((r) => (r.item_code || '').trim() && Number(r.qty) > 0)
    .map((r) => ({ item_code: r.item_code.trim(), qty: Number(r.qty), rate: Number(r.rate) || 0 }))
  if (!rows.length) {
    toast('Chưa có dòng mặt hàng hợp lệ (mã hàng + SL > 0)', 'warning')
    return
  }
  saving.value = true
  try {
    const res = await callMethod('vn_accounting.api.contract.create_sales_contract', {
      payload: {
        company: company.value,
        customer: form.value.customer,
        from_date: toISO(form.value.from_date),
        to_date: toISO(form.value.to_date),
        items: rows
      }
    })
    toast(`Đã lập & ghi sổ hợp đồng bán ${res.name}`, 'success')
    showForm.value = false
    loadContracts()
  } catch (e) {
    toast('Lỗi lập hợp đồng bán: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    saving.value = false
  }
}

async function makeOrder(bo) {
  if (busy.value) return
  if (bo.docstatus !== 1) {
    toast('Chỉ lập đơn hàng từ hợp đồng đã ghi sổ', 'warning')
    return
  }
  busy.value = bo.name
  try {
    const res = await callMethod('vn_accounting.api.contract.make_so_from_contract', {
      bo_name: bo.name
    })
    toast(`Đã tạo đơn đặt hàng nháp ${res.name} từ hợp đồng ${bo.name}`, 'success')
    emit('open-so', res.name)
  } catch (e) {
    toast('Lỗi lập đơn hàng: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    busy.value = ''
  }
}

function statusPill(bo) {
  if (bo.docstatus === 2) return { txt: 'ĐÃ HỦY', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (bo.docstatus === 1) return { txt: 'ĐÃ GHI SỔ', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { txt: 'NHÁP', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <span style="color:var(--muted)">Bán hàng</span><span>/</span>
        <span style="color:var(--text);font-weight:600">Hợp đồng bán hàng</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Hợp đồng khung với khách hàng — ràng buộc giá/số lượng/kỳ hạn, lập đơn hàng theo hợp đồng</span>
      <button @click="loadContracts" class="bh-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Tải lại</button>
      <button @click="openForm" class="bh-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Lập hợp đồng bán</button>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:1280px;margin:0 auto;padding:16px 24px 32px">
        <div v-if="state === 'loading'" style="display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);padding:24px">
          <span class="th-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
          Đang tải hợp đồng bán…
        </div>
        <div v-else-if="state === 'error'" style="padding:24px">
          <div style="font-size:12.5px;color:var(--danger)">{{ error }}</div>
          <button @click="loadContracts" class="bh-outline" style="margin-top:10px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
        </div>

        <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead><tr>
              <th style="width:180px;padding:6px 10px 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số hợp đồng</th>
              <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Khách hàng</th>
              <th style="width:120px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Hiệu lực từ</th>
              <th style="width:120px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Đến ngày</th>
              <th style="width:120px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
              <th style="width:130px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Thao tác</th>
            </tr></thead>
            <tbody>
              <tr v-if="!contracts.length"><td colspan="6" style="padding:28px;text-align:center;color:var(--faint);font-size:12.5px">Chưa có hợp đồng bán nào. Bấm "Lập hợp đồng bán" để tạo mới.</td></tr>
              <tr v-for="bo in contracts" :key="bo.name">
                <td style="padding:7px 10px 7px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px">{{ bo.name }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:280px">{{ bo.customer_name || bo.customer }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(bo.from_date) }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(bo.to_date) }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border)">
                  <span :style="{ background: statusPill(bo).bg, color: statusPill(bo).cl }" style="display:inline-block;padding:2px 8px;border-radius:20px;font-size:10.5px;font-weight:700;letter-spacing:.02em">{{ statusPill(bo).txt }}</span>
                </td>
                <td style="padding:5px 14px 5px 10px;border-bottom:1px solid var(--border);text-align:right">
                  <button
                    v-if="bo.docstatus === 1"
                    @click="makeOrder(bo)"
                    :disabled="busy === bo.name"
                    class="bh-outline"
                    style="height:28px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--primary);font-size:12px;font-weight:600;cursor:pointer"
                  >{{ busy === bo.name ? 'Đang lập…' : 'Lập đơn hàng' }}</button>
                  <span v-else style="font-size:11.5px;color:var(--faint)">—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Form lập hợp đồng bán -->
    <div v-if="showForm" style="position:fixed;inset:0;background:rgba(16,24,40,.45);display:grid;place-items:center;z-index:100" @click.self="showForm = false">
      <div style="width:820px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);animation:popIn .12s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <b style="font-size:14px;font-weight:600;color:var(--text)">Lập hợp đồng bán</b>
          <span style="font-size:11px;color:var(--faint)">Hợp đồng khung — ràng buộc giá/SL/kỳ hạn, không ghi sổ</span>
          <div style="flex:1"></div>
          <button @click="showForm = false" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:7px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>
        <div style="padding:16px 18px">
          <div style="display:flex;gap:14px;flex-wrap:wrap;margin-bottom:12px">
            <label style="flex:1;min-width:260px;font-size:12px;color:var(--muted)">Khách hàng
              <select v-model="form.customer" style="margin-top:4px;width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px">
                <option value="">— Chọn khách hàng —</option>
                <option v-for="c in customers" :key="c.name" :value="c.name">{{ c.customer_name || c.name }}</option>
              </select>
            </label>
            <label style="width:150px;font-size:12px;color:var(--muted)">Hiệu lực từ
              <input v-model="form.from_date" placeholder="dd/mm/yyyy" style="margin-top:4px;width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;box-sizing:border-box" />
            </label>
            <label style="width:150px;font-size:12px;color:var(--muted)">Đến ngày
              <input v-model="form.to_date" placeholder="dd/mm/yyyy" style="margin-top:4px;width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;box-sizing:border-box" />
            </label>
          </div>

          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead><tr>
              <th style="width:170px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Mã hàng</th>
              <th style="padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Tên hàng</th>
              <th style="width:80px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">SL</th>
              <th style="width:120px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Đơn giá</th>
              <th style="width:120px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Thành tiền</th>
              <th style="width:36px;background:var(--surface2);border-bottom:1px solid var(--border)"></th>
            </tr></thead>
            <tbody>
              <tr v-for="(r, i) in form.rows" :key="i">
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input v-model="r.item_code" @blur="pickItem(r)" placeholder="Mã hàng" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;box-sizing:border-box" /></td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input v-model="r.item_name" placeholder="Tên hàng" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;box-sizing:border-box" /></td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input v-model.number="r.qty" type="number" min="0" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;box-sizing:border-box" /></td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input v-model.number="r.rate" type="number" min="0" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;box-sizing:border-box" /></td>
                <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt((Number(r.qty) || 0) * (Number(r.rate) || 0)) }}</td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border);text-align:center"><button @click="removeRow(i)" :disabled="form.rows.length <= 1" style="border:none;background:transparent;color:var(--danger);cursor:pointer;font-size:15px;line-height:1">×</button></td>
              </tr>
            </tbody>
          </table>
          <button @click="addRow" class="bh-outline" style="margin-top:8px;height:28px;padding:0 10px;border:1px dashed var(--border);border-radius:7px;background:transparent;color:var(--muted);font-size:12px;font-weight:600;cursor:pointer">+ Thêm dòng</button>

          <div style="display:flex;align-items:center;gap:14px;margin-top:16px;padding-top:12px;border-top:1px solid var(--border)">
            <div style="flex:1"></div>
            <span style="font-size:12px;color:var(--muted)">Giá trị hợp đồng <b style="font-size:16px;font-weight:600;color:var(--text);font-variant-numeric:tabular-nums;margin-left:6px">{{ fmt(formTotal()) }}</b></span>
            <button @click="showForm = false" class="bh-outline" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer">Hủy</button>
            <button @click="save" :disabled="saving" class="bh-primary" style="height:34px;padding:0 16px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang ghi sổ…' : 'Lập & ghi sổ hợp đồng' }}</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bh-outline:hover { border-color: var(--border2); }
.bh-primary:hover { filter: brightness(0.96); }
.bh-primary:disabled, .bh-outline:disabled { opacity: 0.6; cursor: default; }
.th-spin { animation: thSpin 0.8s linear infinite; }
@keyframes thSpin { to { transform: rotate(360deg); } }
</style>
