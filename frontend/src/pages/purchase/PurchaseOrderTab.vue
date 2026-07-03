<script setup>
// Tab "Đơn mua hàng" (Purchase Order) — WIRE THẬT qua api.purchase_extra:
//   list_purchase_orders (bảng) + form "Lập đơn mua hàng" (chọn NCC + dòng hàng
//   qty/rate) -> create_purchase_order (submit); mỗi dòng PO nút "Lập hóa đơn"
//   -> make_invoice_from_po (PI nháp) rồi điều hướng sang màn Mua hàng hóa, dịch vụ.
// Đơn mua hàng KHÔNG sinh bút toán — chỉ theo dõi tiến độ hàng về + xuất hóa đơn.
import { onMounted, ref } from 'vue'
import { getList, callMethod, toast } from '../../api.js'
import { fmt, fromISO, toISO, todayDMY, addDaysDMY, resolveCompany } from './purchaseUtils.js'

const emit = defineEmits(['open-invoice'])

const state = ref('loading') // loading | ready | error
const error = ref('')
const company = ref('')
const orders = ref([])
const busy = ref('') // tên PO đang lập hóa đơn

const showForm = ref(false)
const suppliers = ref([])
const saving = ref(false)
const form = ref({ supplier: '', schedule: addDaysDMY(todayDMY(), 7), rows: [blankRow()] })

function blankRow() {
  return { item_code: '', item_name: '', qty: 1, rate: 0 }
}

async function loadOrders() {
  state.value = 'loading'
  error.value = ''
  try {
    company.value = await resolveCompany()
    orders.value = await callMethod('vn_accounting.api.purchase_extra.list_purchase_orders', {
      company: company.value
    })
    state.value = 'ready'
  } catch (e) {
    state.value = 'error'
    error.value = 'Không tải được đơn mua hàng: ' + (e.message || 'lỗi không xác định')
  }
}
onMounted(loadOrders)

async function openForm() {
  form.value = { supplier: '', schedule: addDaysDMY(todayDMY(), 7), rows: [blankRow()] }
  showForm.value = true
  if (!suppliers.value.length) {
    try {
      suppliers.value = await getList('Supplier', {}, ['name', 'supplier_name'], 500, 'supplier_name asc')
    } catch (e) {
      toast('Không tải được danh sách nhà cung cấp: ' + (e.message || 'lỗi'), 'danger')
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
    const list = await getList('Item', { name: code }, ['name', 'item_name', 'last_purchase_rate'], 1)
    if (list && list.length) {
      row.item_name = list[0].item_name || ''
      if (!Number(row.rate) && Number(list[0].last_purchase_rate)) row.rate = Number(list[0].last_purchase_rate)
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
  if (!form.value.supplier) {
    toast('Chưa chọn nhà cung cấp', 'warning')
    return
  }
  const rows = form.value.rows
    .filter((r) => (r.item_code || '').trim() && Number(r.qty) > 0)
    .map((r) => ({ item_code: r.item_code.trim(), qty: Number(r.qty), rate: Number(r.rate) || 0 }))
  if (!rows.length) {
    toast('Chưa có dòng hàng hợp lệ (mã hàng + SL > 0)', 'warning')
    return
  }
  saving.value = true
  try {
    const res = await callMethod('vn_accounting.api.purchase_extra.create_purchase_order', {
      payload: {
        company: company.value,
        supplier: form.value.supplier,
        transaction_date: toISO(todayDMY()),
        schedule_date: toISO(form.value.schedule),
        items: rows
      }
    })
    toast(`Đã lập & ghi sổ đơn mua hàng ${res.name} (${fmt(res.grand_total)})`, 'success')
    showForm.value = false
    loadOrders()
  } catch (e) {
    toast('Lỗi lập đơn mua hàng: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    saving.value = false
  }
}

async function makeInvoice(po) {
  if (busy.value) return
  if (po.docstatus !== 1) {
    toast('Chỉ lập hóa đơn từ đơn mua hàng đã ghi sổ', 'warning')
    return
  }
  busy.value = po.name
  try {
    const res = await callMethod('vn_accounting.api.purchase_extra.make_invoice_from_po', {
      po_name: po.name
    })
    toast(`Đã tạo hóa đơn nháp ${res.name} từ đơn ${po.name}`, 'success')
    emit('open-invoice', res.name)
  } catch (e) {
    toast('Lỗi lập hóa đơn: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    busy.value = ''
  }
}

function statusPill(po) {
  if (po.docstatus === 2) return { txt: 'ĐÃ HỦY', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (po.docstatus === 1) return { txt: 'ĐÃ GHI SỔ', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { txt: 'NHÁP', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <span style="color:var(--muted)">Mua hàng</span><span>/</span>
        <span style="color:var(--text);font-weight:600">Đơn mua hàng</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Đơn đặt mua gửi NCC — không ghi sổ, chỉ theo dõi tiến độ & lập hóa đơn</span>
      <button @click="loadOrders" class="bh-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Tải lại</button>
      <button @click="openForm" class="bh-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Lập đơn mua hàng</button>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:1280px;margin:0 auto;padding:16px 24px 32px">
        <div v-if="state === 'loading'" style="display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);padding:24px">
          <span class="th-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
          Đang tải đơn mua hàng…
        </div>
        <div v-else-if="state === 'error'" style="padding:24px">
          <div style="font-size:12.5px;color:var(--danger)">{{ error }}</div>
          <button @click="loadOrders" class="bh-outline" style="margin-top:10px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
        </div>

        <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead><tr>
              <th style="width:150px;padding:6px 10px 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số đơn</th>
              <th style="width:110px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày đơn</th>
              <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Nhà cung cấp</th>
              <th style="width:140px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Tổng tiền</th>
              <th style="width:90px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">% HĐ</th>
              <th style="width:120px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
              <th style="width:130px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Thao tác</th>
            </tr></thead>
            <tbody>
              <tr v-if="!orders.length"><td colspan="7" style="padding:28px;text-align:center;color:var(--faint);font-size:12.5px">Chưa có đơn mua hàng nào. Bấm "Lập đơn mua hàng" để tạo mới.</td></tr>
              <tr v-for="po in orders" :key="po.name">
                <td style="padding:7px 10px 7px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px">{{ po.name }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(po.transaction_date) }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:260px">{{ po.supplier_name || po.supplier }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums">{{ fmt(po.grand_total) }}</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ Math.round(Number(po.per_billed) || 0) }}%</td>
                <td style="padding:7px 10px;border-bottom:1px solid var(--border)">
                  <span :style="{ background: statusPill(po).bg, color: statusPill(po).cl }" style="display:inline-block;padding:2px 8px;border-radius:20px;font-size:10.5px;font-weight:700;letter-spacing:.02em">{{ statusPill(po).txt }}</span>
                </td>
                <td style="padding:5px 14px 5px 10px;border-bottom:1px solid var(--border);text-align:right">
                  <button
                    v-if="po.docstatus === 1"
                    @click="makeInvoice(po)"
                    :disabled="busy === po.name"
                    class="bh-outline"
                    style="height:28px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--primary);font-size:12px;font-weight:600;cursor:pointer"
                  >{{ busy === po.name ? 'Đang lập…' : 'Lập hóa đơn' }}</button>
                  <span v-else style="font-size:11.5px;color:var(--faint)">—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Form lập đơn mua hàng -->
    <div v-if="showForm" style="position:fixed;inset:0;background:rgba(16,24,40,.45);display:grid;place-items:center;z-index:100" @click.self="showForm = false">
      <div style="width:780px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);animation:popIn .12s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <b style="font-size:14px;font-weight:600;color:var(--text)">Lập đơn mua hàng</b>
          <span style="font-size:11px;color:var(--faint)">Purchase Order — không ghi sổ, chỉ theo dõi tiến độ</span>
          <div style="flex:1"></div>
          <button @click="showForm = false" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:7px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>
        <div style="padding:16px 18px">
          <div style="display:flex;gap:14px;flex-wrap:wrap;margin-bottom:12px">
            <label style="flex:1;min-width:260px;font-size:12px;color:var(--muted)">Nhà cung cấp
              <select v-model="form.supplier" style="margin-top:4px;width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px">
                <option value="">— Chọn nhà cung cấp —</option>
                <option v-for="s in suppliers" :key="s.name" :value="s.name">{{ s.supplier_name || s.name }}</option>
              </select>
            </label>
            <label style="width:160px;font-size:12px;color:var(--muted)">Ngày nhận dự kiến
              <input v-model="form.schedule" placeholder="dd/mm/yyyy" style="margin-top:4px;width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;box-sizing:border-box" />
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
            <span style="font-size:12px;color:var(--muted)">Tổng tiền <b style="font-size:16px;font-weight:600;color:var(--text);font-variant-numeric:tabular-nums;margin-left:6px">{{ fmt(formTotal()) }}</b></span>
            <button @click="showForm = false" class="bh-outline" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer">Hủy</button>
            <button @click="save" :disabled="saving" class="bh-primary" style="height:34px;padding:0 16px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang ghi sổ…' : 'Lập & ghi sổ đơn' }}</button>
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
