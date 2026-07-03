<script setup>
// Tab Đơn đặt hàng (Sales Order ERPNext) — chuỗi bán hàng trước hóa đơn (nhân bản MISA)
// WIRE THẬT: list qua api.sales_chain.list_sales_orders (server-side, qua guard);
// modal tạo đơn -> create_sales_order (BẪY v16: delivery_date bắt buộc từng dòng —
// server tự điền); "Ghi sổ" đơn nháp -> frappe.client.submit; "Lập hóa đơn" ->
// mapper chuẩn make_invoice_from_sales_order (SI NHÁP -> FE điều hướng sang tab
// Chứng từ bán hàng để hoàn thiện + ghi sổ).
import { onMounted, reactive, ref } from 'vue'
import { callMethod, getDoc, submitDoc, toast } from '../../api.js'
import { fmt, fromISO, toISO, todayDMY, addDaysDMY, parseDigits, resolveCompany, fetchItem } from './salesUtils.js'

const emit = defineEmits(['invoiced'])

const company = ref('')
const rows = ref([])
const loading = ref(false)
const loadError = ref('')
const busy = ref('') // name đơn đang thao tác (ghi sổ / lập hóa đơn)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) throw new Error('Chưa có Công ty nào trên hệ thống')
    const data = await callMethod('vn_accounting.api.sales_chain.list_sales_orders', {
      company: company.value,
      limit: 50
    })
    rows.value = Array.isArray(data) ? data : []
  } catch (e) {
    rows.value = []
    loadError.value = 'Không tải được danh sách đơn đặt hàng: ' + (e.message || 'lỗi không xác định')
  } finally {
    loading.value = false
  }
}
onMounted(load)
defineExpose({ load })

function statusPill(so) {
  if (so.docstatus === 2) return { txt: 'ĐÃ HỦY', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (so.docstatus === 0) return { txt: 'NHÁP', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
  if (Number(so.per_billed) >= 100) return { txt: 'ĐÃ XUẤT HĐ', bg: 'var(--success-soft)', cl: 'var(--success)' }
  if (so.status === 'Closed') return { txt: 'ĐÃ ĐÓNG', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
  return { txt: 'ĐÃ GHI SỔ', bg: 'var(--primary-soft)', cl: 'var(--primary)' }
}

// ---------------- Modal tạo đơn đặt hàng ----------------
const modal = ref(false)
const saving = ref(false)
const form = reactive({ kh: '', ngay: todayDMY(), ngayGiao: addDaysDMY(todayDMY(), 7), vat: 8, ghiSo: true, rows: [] })

function openModal() {
  form.kh = ''
  form.ngay = todayDMY()
  form.ngayGiao = addDaysDMY(todayDMY(), 7)
  form.vat = 8
  form.ghiSo = true
  form.rows = [{ ma: '', ten: '', sl: 1, gia: 0 }]
  modal.value = true
}
function addRow() {
  form.rows.push({ ma: '', ten: '', sl: 1, gia: 0 })
}
function delRow(i) {
  form.rows.splice(i, 1)
  if (!form.rows.length) addRow()
}
async function onItemBlur(r) {
  const code = (r.ma || '').trim()
  if (!code) return
  try {
    const it = await fetchItem(code, company.value)
    if (it.item_name) r.ten = it.item_name
    if (!r.gia && it.standard_rate) r.gia = it.standard_rate
  } catch (e) {
    /* mã chưa có trong danh mục — server sẽ báo khi Cất */
  }
}
function rowTotal(r) {
  return (Number(r.sl) || 0) * (Number(r.gia) || 0)
}
function grandTotal() {
  const net = form.rows.reduce((a, r) => a + rowTotal(r), 0)
  return net + Math.round((net * (Number(form.vat) || 0)) / 100)
}

async function saveOrder() {
  if (saving.value) return
  if (!form.kh.trim()) {
    toast('Chưa nhập mã khách hàng', 'warning')
    return
  }
  const items = form.rows
    .filter((r) => r.ma && r.ma.trim() && Number(r.sl) > 0)
    .map((r) => ({ item_code: r.ma.trim(), qty: Number(r.sl), rate: Number(r.gia) || 0 }))
  if (!items.length) {
    toast('Đơn hàng chưa có dòng hàng hóa nào', 'warning')
    return
  }
  saving.value = true
  try {
    const res = await callMethod('vn_accounting.api.sales_chain.create_sales_order', {
      payload: {
        company: company.value,
        customer: form.kh.trim(),
        transaction_date: toISO(form.ngay),
        delivery_date: toISO(form.ngayGiao),
        vat_rate: Number(form.vat) || 0,
        submit: form.ghiSo ? 1 : 0,
        items
      }
    })
    toast(
      `Đã ${form.ghiSo ? 'ghi sổ' : 'cất nháp'} đơn đặt hàng ${res.name} — tổng ${fmt(res.grand_total)}`,
      'success'
    )
    modal.value = false
    load()
  } catch (e) {
    toast('Lỗi tạo đơn đặt hàng: ' + (e.message || 'không xác định'), 'danger')
  } finally {
    saving.value = false
  }
}

// Ghi sổ đơn nháp (đơn tạo từ báo giá là NHÁP) — cần trước khi lập hóa đơn
async function postOrder(so) {
  if (busy.value) return
  busy.value = so.name
  try {
    const doc = await getDoc('Sales Order', so.name)
    await submitDoc(doc)
    toast(`Đã ghi sổ đơn đặt hàng ${so.name}`, 'success')
    load()
  } catch (e) {
    toast('Không ghi sổ được ' + so.name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
  } finally {
    busy.value = ''
  }
}

// Lập hóa đơn NHÁP từ đơn đã ghi sổ -> chuyển sang tab Chứng từ bán hàng
async function makeInvoice(so) {
  if (busy.value) return
  busy.value = so.name
  try {
    const res = await callMethod('vn_accounting.api.sales_chain.make_invoice_from_sales_order', {
      sales_order: so.name
    })
    toast(`Đã lập hóa đơn nháp ${res.sales_invoice} từ ${so.name} — hoàn thiện và ghi sổ ở tab Chứng từ bán hàng`, 'success')
    emit('invoiced', res.sales_invoice)
    load()
  } catch (e) {
    toast('Không lập được hóa đơn từ ' + so.name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <div style="flex:1;overflow:auto;min-height:0">
    <div style="max-width:1280px;margin:0 auto;padding:16px 24px 32px">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px">
        <span style="font-size:12.5px;color:var(--muted)">Đơn đặt hàng của khách — ghi sổ xong bấm "Lập hóa đơn" để chuyển thành Chứng từ bán hàng</span>
        <div style="flex:1"></div>
        <button @click="load" class="dh-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 10a6.5 6.5 0 11-1.9-4.6M16.5 2.5v3h-3"></path></svg>Tải lại</button>
        <button @click="openModal" class="dh-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm đơn đặt hàng</button>
      </div>

      <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead><tr>
            <th style="width:150px;padding:6px 10px 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số đơn hàng</th>
            <th style="width:100px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày đặt</th>
            <th style="width:100px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày giao</th>
            <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Khách hàng</th>
            <th style="width:140px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Tổng tiền</th>
            <th style="width:135px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
            <th style="width:145px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Thao tác</th>
          </tr></thead>
          <tbody>
            <template v-if="loading">
              <tr v-for="i in 4" :key="'sk' + i">
                <td v-for="c in 7" :key="c" style="padding:11px 10px;border-bottom:1px solid var(--border)"><div class="dh-sk" style="width:70%"></div></td>
              </tr>
            </template>
            <tr v-else-if="loadError">
              <td colspan="7" style="padding:30px 14px;text-align:center">
                <div style="font-size:12.5px;color:var(--danger)">{{ loadError }}</div>
                <button @click="load" class="dh-outline" style="margin-top:12px;height:32px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
              </td>
            </tr>
            <tr v-else-if="!rows.length">
              <td colspan="7" style="padding:36px 14px;text-align:center">
                <div style="font-size:13px;font-weight:600;color:var(--text)">Chưa có đơn đặt hàng nào</div>
                <div style="font-size:12px;color:var(--muted);margin-top:4px">Tạo đơn trực tiếp hoặc lập từ báo giá đã chốt ở tab Báo giá</div>
                <button @click="openModal" class="dh-primary" style="margin-top:14px;display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Thêm đơn đặt hàng</button>
              </td>
            </tr>
            <template v-else>
              <tr v-for="so in rows" :key="so.name" class="dh-row">
                <td style="padding:8px 10px 8px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums">{{ so.name }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(so.transaction_date) }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(so.delivery_date) }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:260px">{{ so.customer_name || so.customer }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums">{{ fmt(so.grand_total) }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border)">
                  <span :style="{ background: statusPill(so).bg, color: statusPill(so).cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:10.5px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ statusPill(so).txt }}</span>
                  <div v-if="so.docstatus === 1" style="font-size:10.5px;color:var(--faint);margin-top:3px;font-variant-numeric:tabular-nums">Giao {{ Math.round(Number(so.per_delivered) || 0) }}% · HĐ {{ Math.round(Number(so.per_billed) || 0) }}%</div>
                </td>
                <td style="padding:8px 14px 8px 10px;border-bottom:1px solid var(--border);text-align:right;white-space:nowrap">
                  <button v-if="so.docstatus === 0" @click="postOrder(so)" :disabled="busy === so.name" class="dh-outline dh-act" style="display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:600;cursor:pointer">
                    <span v-if="busy === so.name" class="dh-spin" style="width:11px;height:11px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
                    Ghi sổ
                  </button>
                  <button v-else-if="so.docstatus === 1 && Number(so.per_billed) < 100 && so.status !== 'Closed'" @click="makeInvoice(so)" :disabled="busy === so.name" class="dh-outline dh-act" style="display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--primary);font-size:12px;font-weight:600;cursor:pointer">
                    <span v-if="busy === so.name" class="dh-spin" style="width:11px;height:11px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
                    <svg v-else viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3.5 3.5V17a.9.9 0 01-.9.9H5a.9.9 0 01-.9-.9V3.4a.9.9 0 01.9-.9zM7 10h6M7 13h4"></path></svg>
                    Lập hóa đơn
                  </button>
                  <span v-else style="color:var(--faint);font-size:12px">—</span>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Modal tạo đơn đặt hàng -->
    <div v-if="modal" style="position:fixed;inset:0;background:rgba(16,24,40,.45);display:grid;place-items:center;z-index:100" @click.self="modal = false">
      <div style="width:760px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);animation:popIn .12s ease">
        <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
          <b style="font-size:14px;font-weight:600;color:var(--text)">Đơn đặt hàng mới</b>
          <span style="font-size:11px;color:var(--faint)">Backend: Sales Order (ERPNext) — ngày giao bắt buộc từng dòng</span>
          <div style="flex:1"></div>
          <button @click="modal = false" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:7px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
        </div>
        <div style="padding:16px 18px">
          <div style="display:grid;grid-template-columns:1fr 140px 140px 100px;gap:12px">
            <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Mã khách hàng
              <input v-model="form.kh" placeholder="VD: KH-DEMO-001" style="margin-top:5px;display:block;width:100%;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;box-sizing:border-box" />
            </label>
            <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày đặt hàng
              <input v-model="form.ngay" placeholder="dd/mm/yyyy" style="margin-top:5px;display:block;width:100%;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;font-variant-numeric:tabular-nums;box-sizing:border-box" />
            </label>
            <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày giao hàng
              <input v-model="form.ngayGiao" placeholder="dd/mm/yyyy" style="margin-top:5px;display:block;width:100%;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;font-variant-numeric:tabular-nums;box-sizing:border-box" />
            </label>
            <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted)">%VAT
              <select v-model.number="form.vat" style="margin-top:5px;display:block;width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;box-sizing:border-box">
                <option :value="0">0%</option><option :value="5">5%</option><option :value="8">8%</option><option :value="10">10%</option>
              </select>
            </label>
          </div>

          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px;margin-top:14px">
            <thead><tr>
              <th style="width:150px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Mã hàng</th>
              <th style="padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Tên hàng</th>
              <th style="width:70px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">SL</th>
              <th style="width:110px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Đơn giá</th>
              <th style="width:110px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Thành tiền</th>
              <th style="width:36px;padding:5px 8px;background:var(--surface2);border-bottom:1px solid var(--border)"></th>
            </tr></thead>
            <tbody>
              <tr v-for="(r, i) in form.rows" :key="i">
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input v-model="r.ma" @blur="onItemBlur(r)" placeholder="Mã hàng" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;box-sizing:border-box" /></td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input v-model="r.ten" placeholder="Tên hàng hóa/dịch vụ" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;box-sizing:border-box" /></td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input :value="r.sl" @input="r.sl = parseDigits($event.target.value)" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;font-variant-numeric:tabular-nums;box-sizing:border-box" /></td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border)"><input :value="fmt(r.gia)" @input="r.gia = parseDigits($event.target.value)" style="width:100%;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;font-variant-numeric:tabular-nums;box-sizing:border-box" /></td>
                <td style="padding:4px 8px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums">{{ fmt(rowTotal(r)) }}</td>
                <td style="padding:4px 4px;border-bottom:1px solid var(--border);text-align:center"><button @click="delRow(i)" title="Xóa dòng" style="display:grid;place-items:center;width:24px;height:24px;border:none;border-radius:6px;background:transparent;color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button></td>
              </tr>
            </tbody>
          </table>
          <button @click="addRow" style="margin-top:8px;display:inline-flex;align-items:center;gap:5px;height:26px;padding:0 9px;border:1px dashed var(--border2);border-radius:7px;background:transparent;color:var(--muted);font-size:12px;font-weight:500;cursor:pointer"><svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm dòng</button>

          <div style="display:flex;align-items:center;gap:14px;margin-top:14px;padding-top:12px;border-top:1px solid var(--border)">
            <button @click="form.ghiSo = !form.ghiSo" style="display:flex;align-items:center;gap:8px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:12.5px;color:var(--text)">
              <span :style="{ borderColor: form.ghiSo ? 'var(--primary)' : 'var(--border2)', background: form.ghiSo ? 'var(--primary)' : 'transparent' }" style="width:15px;height:15px;border-radius:4px;border:1.5px solid var(--border2);display:grid;place-items:center;color:#fff"><svg viewBox="0 0 20 20" width="10" height="10" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></span>
              Ghi sổ đơn hàng ngay
            </button>
            <div style="flex:1"></div>
            <span style="font-size:12px;color:var(--muted)">Tổng (có VAT ước tính) <b style="font-size:16px;font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;margin-left:6px">{{ fmt(grandTotal()) }}</b></span>
            <button @click="modal = false" class="dh-outline" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer">Hủy</button>
            <button @click="saveOrder" :disabled="saving" class="dh-primary" style="height:34px;padding:0 16px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang cất…' : 'Cất đơn hàng' }}</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dh-outline:hover { border-color: var(--border2); }
.dh-primary:hover { background: var(--primary-h); }
.dh-primary:disabled { opacity: 0.7; cursor: default; }
.dh-row:hover { background: var(--surface2); }
.dh-act:disabled { cursor: default; opacity: 0.6; }
.dh-spin { animation: dhSpin 0.8s linear infinite; }
@keyframes dhSpin { to { transform: rotate(360deg); } }
.dh-sk {
  height: 12px;
  border-radius: 6px;
  background: var(--surface2);
  animation: dhPulse 1.2s ease-in-out infinite;
}
@keyframes dhPulse {
  0%, 100% { opacity: 0.55; }
  50% { opacity: 1; }
}
</style>
