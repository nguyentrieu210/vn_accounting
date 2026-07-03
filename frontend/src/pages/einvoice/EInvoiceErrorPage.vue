<script setup>
// EInvoiceErrorPage — Xử lý sai sót HĐĐT (thay placeholder toast của EInvoicePage):
// 1) Thông báo hóa đơn lập sai Mẫu 04/SS-HĐĐT (Vietnam E-Invoice Error Notification)
//    — lập, in bản thể hiện (print format Thong Bao Hoa Don Sai Sot 04 SS), theo dõi
//    trạng thái gửi CQT (nội bộ);
// 2) Danh sách hóa đơn đã hủy — lọc Sales Invoice vn_einvoice_status='Đã hủy' THẬT.
// Hủy/điều chỉnh/thay thế hóa đơn vẫn đi qua vòng đời batch 20/21 ở màn Quản lý hóa đơn.
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { deleteDoc, getList, insertDoc, toast, updateDoc } from '../../api.js'
import { resolveCompany } from '../gl/glUtil.js'

const router = useRouter()
const PRINT_FORMAT = 'Thong Bao Hoa Don Sai Sot 04 SS'
const HANDLE_OPTS = ['Hủy', 'Điều chỉnh', 'Thay thế', 'Giải trình']

function fmtDate(d) {
  if (!d) return ''
  const p = String(d).split(' ')[0].split('-')
  return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : String(d)
}
function fmt(n) {
  return Math.round(Math.abs(Number(n) || 0)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}
function todayISO() {
  const d = new Date()
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0')
}

const company = ref('')
const tab = ref('tb') // 'tb' Thông báo 04/SS | 'huy' Danh sách hủy

// ---------- Thông báo 04/SS ----------
const tbLoading = ref(true)
const tbError = ref('')
const notices = ref([])

async function loadNotices() {
  tbLoading.value = true
  tbError.value = ''
  try {
    notices.value = await getList(
      'Vietnam E-Invoice Error Notification',
      { company: company.value },
      ['name', 'notification_date', 'tax_authority', 'status', 'cqt_notice_no'],
      100,
      'notification_date desc, name desc'
    ) || []
  } catch (e) {
    notices.value = []
    tbError.value = e.message || 'Lỗi không xác định'
  }
  tbLoading.value = false
}

// ---------- Danh sách hóa đơn đã hủy ----------
const huyLoading = ref(true)
const huyError = ref('')
const cancelled = ref([])

async function loadCancelled() {
  huyLoading.value = true
  huyError.value = ''
  try {
    cancelled.value = await getList(
      'Sales Invoice',
      { company: company.value, vn_einvoice_status: 'Đã hủy' },
      ['name', 'posting_date', 'customer_name', 'customer', 'grand_total', 'vn_einvoice_form_no', 'vn_einvoice_serial', 'vn_einvoice_number'],
      100,
      'posting_date desc'
    ) || []
  } catch (e) {
    cancelled.value = []
    huyError.value = e.message || 'Lỗi không xác định'
  }
  huyLoading.value = false
}

onMounted(async () => {
  company.value = await resolveCompany()
  if (!company.value) {
    tbLoading.value = false
    huyLoading.value = false
    tbError.value = huyError.value = 'Chưa xác định được công ty làm việc'
    return
  }
  loadNotices()
  loadCancelled()
})

// ---------- Modal lập thông báo ----------
const showModal = ref(false)
const saving = ref(false)
const form = reactive({ notification_date: todayISO(), tax_authority: '', cqt_notice_no: '', remarks: '' })
const lines = ref([])
// Hóa đơn chọn được: đã ghi sổ + có trạng thái HĐĐT (đã phát hành / điều chỉnh / thay thế / hủy)
const invOptions = ref([])
const invState = ref('loading') // loading | ready | error

function newLine() {
  return { invoice: '', hinh_thuc_xu_ly: 'Điều chỉnh', ly_do: '' }
}
async function openCreate() {
  form.notification_date = todayISO()
  form.tax_authority = ''
  form.cqt_notice_no = ''
  form.remarks = ''
  lines.value = [newLine()]
  showModal.value = true
  invState.value = 'loading'
  try {
    invOptions.value = await getList(
      'Sales Invoice',
      { company: company.value, docstatus: 1, vn_einvoice_status: ['in', ['Đã phát hành', 'Đã điều chỉnh', 'Đã thay thế', 'Đã hủy']] },
      ['name', 'posting_date', 'customer_name', 'vn_einvoice_serial', 'vn_einvoice_number', 'vn_einvoice_status'],
      200,
      'posting_date desc'
    ) || []
    invState.value = 'ready'
  } catch (e) {
    invOptions.value = []
    invState.value = 'error'
  }
}
function invLabel(o) {
  return (o.vn_einvoice_number ? 'HĐ số ' + o.vn_einvoice_number + ' · ' : '') + o.name + ' — ' + (o.customer_name || '') + ' (' + fmtDate(o.posting_date) + ' · ' + (o.vn_einvoice_status || '') + ')'
}
function addLine() {
  lines.value.push(newLine())
}
function delLine(i) {
  lines.value.splice(i, 1)
}

async function saveNotice() {
  if (!form.tax_authority.trim()) {
    toast('Chưa nhập Cơ quan thuế tiếp nhận (dòng "Kính gửi")', 'warning')
    return
  }
  const rows = lines.value.filter((l) => l.invoice)
  if (!rows.length) {
    toast('Chưa chọn hóa đơn sai sót nào', 'warning')
    return
  }
  if (rows.some((l) => !l.ly_do.trim())) {
    toast('Mỗi hóa đơn sai sót phải có lý do', 'warning')
    return
  }
  saving.value = true
  try {
    const doc = await insertDoc({
      doctype: 'Vietnam E-Invoice Error Notification',
      company: company.value,
      notification_date: form.notification_date,
      tax_authority: form.tax_authority.trim(),
      cqt_notice_no: form.cqt_notice_no.trim(),
      remarks: form.remarks,
      status: 'Nháp',
      invoices: rows.map((l) => ({ invoice: l.invoice, hinh_thuc_xu_ly: l.hinh_thuc_xu_ly, ly_do: l.ly_do.trim() }))
    })
    toast('Đã lập thông báo 04/SS-HĐĐT ' + doc.name + ' (' + rows.length + ' hóa đơn)', 'success')
    showModal.value = false
    await loadNotices()
  } catch (e) {
    toast('Không lập được thông báo: ' + (e.message || ''), 'danger')
  } finally {
    saving.value = false
  }
}

function printNotice(name) {
  window.open('/printview?doctype=' + encodeURIComponent('Vietnam E-Invoice Error Notification') + '&name=' + encodeURIComponent(name) + '&format=' + encodeURIComponent(PRINT_FORMAT) + '&trigger_print=1', '_blank')
}

const statusBusy = ref('')
async function setNoticeStatus(r, status) {
  if (statusBusy.value) return
  statusBusy.value = r.name
  try {
    await updateDoc('Vietnam E-Invoice Error Notification', r.name, { status })
    toast('Thông báo ' + r.name + ' → ' + status, 'success')
    await loadNotices()
  } catch (e) {
    toast('Không cập nhật được trạng thái: ' + (e.message || ''), 'danger')
  } finally {
    statusBusy.value = ''
  }
}
async function removeNotice(r) {
  if (statusBusy.value) return
  if (!window.confirm('Xóa thông báo nháp ' + r.name + '?')) return
  statusBusy.value = r.name
  try {
    await deleteDoc('Vietnam E-Invoice Error Notification', r.name)
    toast('Đã xóa thông báo ' + r.name, 'success')
    await loadNotices()
  } catch (e) {
    toast('Không xóa được: ' + (e.message || ''), 'danger')
  } finally {
    statusBusy.value = ''
  }
}

const NOTICE_ST = {
  'Nháp': { cl: 'var(--muted)', bg: 'var(--gray-soft)' },
  'Đã gửi CQT': { cl: 'var(--warning)', bg: 'var(--warning-soft)' },
  'CQT đã tiếp nhận': { cl: 'var(--success)', bg: 'var(--success-soft)' }
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <a class="ss-bc" style="color:var(--muted);cursor:pointer;text-decoration:none" @click="router.push('/hoa-don')">Quản lý hóa đơn</a><span>/</span>
        <span style="color:var(--text);font-weight:600">Xử lý sai sót</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Mẫu 04/SS-HĐĐT · Phụ lục IA, NĐ 123/2020/NĐ-CP · NĐ 70/2025/NĐ-CP</span>
    </div>

    <div style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button class="ss-tab" :style="{ borderBottom: '2px solid ' + (tab === 'tb' ? 'var(--primary)' : 'transparent'), color: tab === 'tb' ? 'var(--primary)' : 'var(--muted)', fontWeight: tab === 'tb' ? 600 : 500 }" style="height:42px;padding:0 13px;border:none;background:transparent;font-size:13px;cursor:pointer" @click="tab = 'tb'">Thông báo sai sót (04/SS-HĐĐT)</button>
      <button class="ss-tab" :style="{ borderBottom: '2px solid ' + (tab === 'huy' ? 'var(--primary)' : 'transparent'), color: tab === 'huy' ? 'var(--primary)' : 'var(--muted)', fontWeight: tab === 'huy' ? 600 : 500 }" style="height:42px;padding:0 13px;border:none;background:transparent;font-size:13px;cursor:pointer" @click="tab = 'huy'">Danh sách hóa đơn đã hủy{{ cancelled.length ? ' (' + cancelled.length + ')' : '' }}</button>
    </div>

    <div style="flex:1;overflow:auto">
      <div style="padding:18px 24px 60px;max-width:1280px;margin:0 auto">
        <!-- ===== Tab Thông báo 04/SS ===== -->
        <template v-if="tab === 'tb'">
          <div v-if="tbError" class="ss-errbox">
            <div style="font-size:14px;font-weight:600">Không tải được thông báo sai sót</div>
            <div style="font-size:12.5px;color:var(--muted);max-width:520px;line-height:1.6">{{ tbError }}</div>
            <button style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;margin-top:4px" @click="loadNotices">Thử lại</button>
          </div>
          <template v-else>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <div>
                <div style="font-size:15px;font-weight:600">Thông báo hóa đơn điện tử có sai sót</div>
                <div style="font-size:12px;color:var(--muted);margin-top:2px">Lập Mẫu 04/SS-HĐĐT gửi cơ quan thuế khi hóa đơn đã lập bị sai sót (hủy / điều chỉnh / thay thế / giải trình). In bản thể hiện — bản gửi chính thức ký số qua nhà cung cấp HĐĐT.</div>
              </div>
              <div style="flex:1"></div>
              <button style="display:flex;align-items:center;gap:7px;height:32px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="openCreate"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4v12M4 10h12"></path></svg>Lập thông báo 04/SS</button>
            </div>

            <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);overflow:hidden">
              <div v-if="tbLoading" style="padding:36px;text-align:center;font-size:12.5px;color:var(--muted)">Đang tải thông báo sai sót…</div>
              <div v-else-if="!notices.length" style="padding:44px 26px;text-align:center">
                <div style="font-size:13.5px;font-weight:600">Chưa có thông báo sai sót nào</div>
                <div style="font-size:12.5px;color:var(--muted);margin-top:4px;line-height:1.6">Khi phát hiện hóa đơn đã lập có sai sót, lập Thông báo 04/SS-HĐĐT kê các hóa đơn liên quan và hình thức xử lý.</div>
              </div>
              <table v-else style="width:100%;border-collapse:collapse;font-size:12.5px">
                <thead>
                  <tr style="background:var(--surface2)">
                    <th class="ss-th" style="text-align:left">Số thông báo</th>
                    <th class="ss-th">Ngày</th>
                    <th class="ss-th" style="text-align:left">Cơ quan thuế</th>
                    <th class="ss-th">Trạng thái</th>
                    <th class="ss-th"></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in notices" :key="r.name" style="border-top:1px solid var(--border)">
                    <td class="ss-td" style="font-weight:600">{{ r.name }}</td>
                    <td class="ss-td" style="text-align:center;font-variant-numeric:tabular-nums">{{ fmtDate(r.notification_date) }}</td>
                    <td class="ss-td">{{ r.tax_authority }}</td>
                    <td class="ss-td" style="text-align:center">
                      <span :style="{ color: (NOTICE_ST[r.status] || NOTICE_ST['Nháp']).cl, background: (NOTICE_ST[r.status] || NOTICE_ST['Nháp']).bg }" style="display:inline-block;padding:2px 9px;border-radius:99px;font-size:11px;font-weight:600">{{ r.status }}</span>
                    </td>
                    <td class="ss-td" style="text-align:right;white-space:nowrap">
                      <button class="ss-act" @click="printNotice(r.name)">In 04/SS</button>
                      <button v-if="r.status === 'Nháp'" class="ss-act" :disabled="statusBusy === r.name" style="margin-left:6px" @click="setNoticeStatus(r, 'Đã gửi CQT')">Đã gửi CQT</button>
                      <button v-else-if="r.status === 'Đã gửi CQT'" class="ss-act" :disabled="statusBusy === r.name" style="margin-left:6px" @click="setNoticeStatus(r, 'CQT đã tiếp nhận')">CQT tiếp nhận</button>
                      <button v-if="r.status === 'Nháp'" class="ss-act" :disabled="statusBusy === r.name" style="margin-left:6px;color:var(--danger)" @click="removeNotice(r)">Xóa</button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>
        </template>

        <!-- ===== Tab Danh sách hủy ===== -->
        <template v-else>
          <div v-if="huyError" class="ss-errbox">
            <div style="font-size:14px;font-weight:600">Không tải được danh sách hóa đơn đã hủy</div>
            <div style="font-size:12.5px;color:var(--muted);max-width:520px;line-height:1.6">{{ huyError }}</div>
            <button style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;margin-top:4px" @click="loadCancelled">Thử lại</button>
          </div>
          <template v-else>
            <div style="font-size:15px;font-weight:600">Danh sách hóa đơn đã hủy</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px">Hóa đơn có trạng thái HĐĐT "Đã hủy" (hủy qua màn Quản lý hóa đơn). Hóa đơn hủy phải kèm Thông báo 04/SS-HĐĐT gửi cơ quan thuế.</div>
            <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);overflow:hidden">
              <div v-if="huyLoading" style="padding:36px;text-align:center;font-size:12.5px;color:var(--muted)">Đang tải danh sách hủy…</div>
              <div v-else-if="!cancelled.length" style="padding:44px 26px;text-align:center">
                <div style="font-size:13.5px;font-weight:600">Chưa có hóa đơn nào bị hủy</div>
                <div style="font-size:12.5px;color:var(--muted);margin-top:4px">Hủy hóa đơn đã phát hành tại màn Quản lý hóa đơn → nút Hủy trên từng dòng.</div>
              </div>
              <table v-else style="width:100%;border-collapse:collapse;font-size:12.5px">
                <thead>
                  <tr style="background:var(--surface2)">
                    <th class="ss-th" style="text-align:left">Chứng từ</th>
                    <th class="ss-th">Số HĐ</th>
                    <th class="ss-th">Mẫu số — Ký hiệu</th>
                    <th class="ss-th">Ngày</th>
                    <th class="ss-th" style="text-align:left">Khách hàng</th>
                    <th class="ss-th" style="text-align:right">Tổng thanh toán</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in cancelled" :key="r.name" style="border-top:1px solid var(--border)">
                    <td class="ss-td" style="font-weight:600">{{ r.name }}</td>
                    <td class="ss-td" style="text-align:center;text-decoration:line-through;font-variant-numeric:tabular-nums">{{ r.vn_einvoice_number || '—' }}</td>
                    <td class="ss-td" style="text-align:center">{{ r.vn_einvoice_form_no || '—' }} — {{ r.vn_einvoice_serial || '—' }}</td>
                    <td class="ss-td" style="text-align:center;font-variant-numeric:tabular-nums">{{ fmtDate(r.posting_date) }}</td>
                    <td class="ss-td">{{ r.customer_name || r.customer }}</td>
                    <td class="ss-td" style="text-align:right;font-variant-numeric:tabular-nums">{{ fmt(r.grand_total) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>
        </template>
      </div>
    </div>

    <!-- ===== Modal lập thông báo 04/SS ===== -->
    <div v-if="showModal" style="position:fixed;inset:0;background:rgba(16,24,40,.45);z-index:120;display:grid;place-items:center;padding:20px" @click.self="showModal = false">
      <div style="width:860px;max-width:100%;max-height:90vh;display:flex;flex-direction:column;background:var(--surface);border-radius:14px;box-shadow:var(--shadow-lg)">
        <div style="padding:16px 20px;border-bottom:1px solid var(--border);font-size:14px;font-weight:600">Lập thông báo hóa đơn điện tử có sai sót (Mẫu 04/SS-HĐĐT)</div>
        <div style="flex:1;overflow:auto;min-height:0;padding:16px 20px;display:flex;flex-direction:column;gap:12px">
          <div style="display:grid;grid-template-columns:160px 1fr 1fr;gap:12px">
            <div>
              <label class="ss-lb">Ngày thông báo</label>
              <input v-model="form.notification_date" type="date" class="ss-in" style="font-variant-numeric:tabular-nums">
            </div>
            <div>
              <label class="ss-lb">Kính gửi (Cơ quan thuế)</label>
              <input v-model="form.tax_authority" placeholder="Ví dụ: Cục Thuế Thành phố Hà Nội" class="ss-in">
            </div>
            <div>
              <label class="ss-lb">Số thông báo tiếp nhận của CQT (nếu có)</label>
              <input v-model="form.cqt_notice_no" class="ss-in" placeholder="Tùy chọn">
            </div>
          </div>

          <div>
            <div style="display:flex;align-items:center;margin-bottom:6px">
              <label class="ss-lb" style="margin-bottom:0">Danh sách hóa đơn sai sót</label>
              <div style="flex:1"></div>
              <button style="height:26px;padding:0 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--primary);font-size:11.5px;font-weight:600;cursor:pointer" @click="addLine">+ Thêm dòng</button>
            </div>
            <div v-if="invState === 'loading'" style="padding:14px;border:1px dashed var(--border);border-radius:8px;font-size:12px;color:var(--muted);text-align:center">Đang tải danh sách hóa đơn đã phát hành…</div>
            <div v-else-if="invState === 'error'" style="padding:14px;border:1px dashed var(--danger);border-radius:8px;font-size:12px;color:var(--danger);text-align:center">Lỗi tải danh sách hóa đơn — đóng modal và thử lại</div>
            <div v-else-if="!invOptions.length" style="padding:14px;border:1px dashed var(--border);border-radius:8px;font-size:12px;color:var(--muted);text-align:center">Chưa có hóa đơn nào ở trạng thái đã phát hành / điều chỉnh / thay thế / hủy để thông báo sai sót</div>
            <template v-else>
              <div v-for="(l, i) in lines" :key="i" style="display:grid;grid-template-columns:1fr 130px 1fr 30px;gap:8px;margin-bottom:8px;align-items:start">
                <select v-model="l.invoice" class="ss-in">
                  <option value="" disabled>— Chọn hóa đơn —</option>
                  <option v-for="o in invOptions" :key="o.name" :value="o.name">{{ invLabel(o) }}</option>
                </select>
                <select v-model="l.hinh_thuc_xu_ly" class="ss-in"><option v-for="h in HANDLE_OPTS" :key="h" :value="h">{{ h }}</option></select>
                <input v-model="l.ly_do" placeholder="Lý do sai sót (bắt buộc)" class="ss-in">
                <button style="height:32px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--danger);cursor:pointer;font-size:14px;line-height:1" title="Xóa dòng" @click="delLine(i)">×</button>
              </div>
            </template>
          </div>

          <div>
            <label class="ss-lb">Ghi chú</label>
            <input v-model="form.remarks" class="ss-in" placeholder="Tùy chọn">
          </div>
          <div style="font-size:11px;color:var(--faint);line-height:1.5">Hình thức "Hủy" ở đây là nội dung thông báo với CQT — trạng thái HĐĐT của hóa đơn đổi qua nút Hủy tại màn Quản lý hóa đơn (vòng đời có kiểm soát). Bản in là bản thể hiện nội bộ; bản gửi chính thức phải ký số.</div>
        </div>
        <div style="padding:12px 20px;border-top:1px solid var(--border);display:flex;justify-content:flex-end;gap:8px;background:var(--surface);border-radius:0 0 14px 14px">
          <button style="height:34px;padding:0 15px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer" @click="showModal = false">Hủy</button>
          <button :disabled="saving || invState !== 'ready' || !invOptions.length" style="height:34px;padding:0 17px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="saveNotice">{{ saving ? 'Đang lập…' : 'Lập thông báo' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ss-bc:hover { color: var(--primary) !important; }
.ss-tab:hover { color: var(--text) !important; }
.ss-th { padding: 9px 12px; text-align: center; font-size: 11.5px; font-weight: 600; color: var(--muted); white-space: nowrap; }
.ss-td { padding: 9px 12px; }
.ss-act { border: 1px solid var(--border); border-radius: 6px; background: var(--surface); color: var(--muted); font-size: 11.5px; font-weight: 600; height: 26px; padding: 0 10px; cursor: pointer; }
.ss-act:hover { border-color: var(--border2); color: var(--text); }
.ss-lb { display: block; font-size: 11.5px; font-weight: 600; color: var(--muted); margin-bottom: 5px; }
.ss-in { width: 100%; height: 32px; border: 1px solid var(--border); border-radius: 7px; padding: 0 9px; font-size: 12.5px; font-family: inherit; background: var(--surface); color: var(--text); outline: none; }
.ss-in:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
.ss-errbox { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 44px 26px; box-shadow: var(--shadow); display: flex; flex-direction: column; align-items: center; gap: 9px; text-align: center; }
</style>
