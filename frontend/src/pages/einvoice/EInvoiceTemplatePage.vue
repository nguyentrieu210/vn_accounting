<script setup>
// EInvoiceTemplatePage — Khởi tạo mẫu số / ký hiệu hóa đơn (Vietnam E-Invoice Template)
// CRUD danh mục dải hóa đơn của công ty: mẫu số (1-6) + ký hiệu (C26TTK…) + dải số.
// Dữ liệu THẬT qua /api/resource (role permission của DocType); không demo data.
// Số hiện tại tự tăng khi phát hành (api/einvoice.set_einvoice_status → cấp số).
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { deleteDoc, getList, insertDoc, toast, updateDoc } from '../../api.js'
import { resolveCompany } from '../gl/glUtil.js'

const router = useRouter()

// Loại hóa đơn → ký hiệu mẫu số (TT 78/2021/TT-BTC) — khớp Select của DocType
const INVOICE_TYPES = [
  { t: 'Hóa đơn GTGT', no: '1' },
  { t: 'Hóa đơn bán hàng', no: '2' },
  { t: 'Hóa đơn bán tài sản công', no: '3' },
  { t: 'Hóa đơn bán hàng dự trữ quốc gia', no: '4' },
  { t: 'Tem, vé, thẻ điện tử', no: '5' },
  { t: 'Phiếu xuất kho kiêm vận chuyển nội bộ', no: '6' }
]
const STATUSES = ['Đang sử dụng', 'Ngừng sử dụng']

function fmt(n) {
  return Math.round(Math.abs(Number(n) || 0)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

const company = ref('')
const loading = ref(true)
const error = ref('')
const rows = ref([])

async function load() {
  loading.value = true
  error.value = ''
  try {
    rows.value = await getList(
      'Vietnam E-Invoice Template',
      { company: company.value },
      ['name', 'form_no', 'serial', 'invoice_type', 'from_number', 'current_number', 'status', 'remarks'],
      200,
      'form_no asc, serial asc'
    ) || []
  } catch (e) {
    rows.value = []
    error.value = e.message || 'Lỗi không xác định'
  }
  loading.value = false
}

onMounted(async () => {
  company.value = await resolveCompany()
  if (!company.value) {
    loading.value = false
    error.value = 'Chưa xác định được công ty làm việc'
    return
  }
  load()
})

// ---------- modal thêm / sửa ----------
const showModal = ref(false)
const saving = ref(false)
const editName = ref('') // '' = tạo mới
const form = reactive({ invoice_type: 'Hóa đơn GTGT', form_no: '1', serial: '', from_number: 1, status: 'Đang sử dụng', remarks: '' })

function openCreate() {
  editName.value = ''
  form.invoice_type = 'Hóa đơn GTGT'
  form.form_no = '1'
  form.serial = ''
  form.from_number = 1
  form.status = 'Đang sử dụng'
  form.remarks = ''
  showModal.value = true
}
function openEdit(r) {
  editName.value = r.name
  form.invoice_type = r.invoice_type
  form.form_no = r.form_no
  form.serial = r.serial
  form.from_number = r.from_number
  form.status = r.status
  form.remarks = r.remarks || ''
  showModal.value = true
}
function onTypeChange() {
  const it = INVOICE_TYPES.find((x) => x.t === form.invoice_type)
  if (it) form.form_no = it.no
}

async function save() {
  const serial = (form.serial || '').trim().toUpperCase()
  if (!serial) {
    toast('Chưa nhập Ký hiệu hóa đơn (ví dụ C26TTK)', 'warning')
    return
  }
  if (Number(form.from_number) < 1) {
    toast('Số bắt đầu phải ≥ 1', 'warning')
    return
  }
  saving.value = true
  try {
    const data = {
      company: company.value,
      invoice_type: form.invoice_type,
      form_no: form.form_no,
      serial,
      from_number: Number(form.from_number),
      status: form.status,
      remarks: form.remarks
    }
    if (editName.value) {
      await updateDoc('Vietnam E-Invoice Template', editName.value, data)
      toast('Đã cập nhật mẫu ' + form.form_no + ' — ' + serial, 'success')
    } else {
      await insertDoc({ doctype: 'Vietnam E-Invoice Template', ...data })
      toast('Đã khai báo mẫu số ' + form.form_no + ' — ký hiệu ' + serial, 'success')
    }
    showModal.value = false
    await load()
  } catch (e) {
    toast('Không lưu được mẫu hóa đơn: ' + (e.message || ''), 'danger')
  } finally {
    saving.value = false
  }
}

const deleting = ref('')
async function remove(r) {
  if (deleting.value) return
  if (!window.confirm('Xóa mẫu ' + r.form_no + ' — ' + r.serial + '? Chỉ xóa được khi chưa hóa đơn nào tham chiếu.')) return
  deleting.value = r.name
  try {
    await deleteDoc('Vietnam E-Invoice Template', r.name)
    toast('Đã xóa mẫu ' + r.form_no + ' — ' + r.serial, 'success')
    await load()
  } catch (e) {
    toast('Không xóa được: ' + (e.message || 'mẫu có thể đang được dùng — chuyển "Ngừng sử dụng" thay vì xóa'), 'danger')
  } finally {
    deleting.value = ''
  }
}

const active = computed(() => rows.value.filter((r) => r.status === 'Đang sử dụng'))
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <a class="ei-bc" style="color:var(--muted);cursor:pointer;text-decoration:none" @click="router.push('/hoa-don')">Quản lý hóa đơn</a><span>/</span>
        <span style="color:var(--text);font-weight:600">Mẫu số / Ký hiệu hóa đơn</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Ký hiệu mẫu số &amp; ký hiệu hóa đơn theo TT 78/2021/TT-BTC · NĐ 123/2020/NĐ-CP</span>
    </div>
    <div style="flex:1;overflow:auto">
      <div style="padding:18px 24px 60px;max-width:1180px;margin:0 auto">
        <!-- Error -->
        <div v-if="error" style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:44px 26px;box-shadow:var(--shadow);display:flex;flex-direction:column;align-items:center;gap:9px;text-align:center">
          <div style="font-size:14px;font-weight:600">Không tải được danh mục mẫu hóa đơn</div>
          <div style="font-size:12.5px;color:var(--muted);max-width:520px;line-height:1.6">{{ error }}</div>
          <button style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;margin-top:4px" @click="load">Thử lại</button>
        </div>

        <template v-else>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <div>
              <div style="font-size:15px;font-weight:600">Khởi tạo mẫu số / ký hiệu hóa đơn</div>
              <div style="font-size:12px;color:var(--muted);margin-top:2px">Khai báo dải hóa đơn được sử dụng — form lập hóa đơn chỉ chọn từ danh mục này; số hóa đơn tự tăng khi phát hành.</div>
            </div>
            <div style="flex:1"></div>
            <button style="display:flex;align-items:center;gap:7px;height:32px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="openCreate"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4v12M4 10h12"></path></svg>Khai báo mẫu số</button>
          </div>

          <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow);overflow:hidden">
            <div v-if="loading" style="padding:36px;text-align:center;font-size:12.5px;color:var(--muted)">Đang tải danh mục mẫu hóa đơn…</div>
            <div v-else-if="!rows.length" style="padding:44px 26px;text-align:center">
              <div style="font-size:13.5px;font-weight:600">Chưa khai báo mẫu số / ký hiệu nào</div>
              <div style="font-size:12.5px;color:var(--muted);margin-top:4px;line-height:1.6">Khai báo dải hóa đơn được cấp (ví dụ mẫu số 1 — ký hiệu C26TTK) để form lập hóa đơn chọn từ danh mục thay vì nhập tay.</div>
              <button style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;margin-top:12px" @click="openCreate">Khai báo mẫu số đầu tiên</button>
            </div>
            <table v-else style="width:100%;border-collapse:collapse;font-size:12.5px">
              <thead>
                <tr style="background:var(--surface2)">
                  <th class="ei-th">Mẫu số</th>
                  <th class="ei-th">Ký hiệu</th>
                  <th class="ei-th" style="text-align:left">Loại hóa đơn</th>
                  <th class="ei-th" style="text-align:right">Số bắt đầu</th>
                  <th class="ei-th" style="text-align:right">Số đã cấp gần nhất</th>
                  <th class="ei-th">Trạng thái</th>
                  <th class="ei-th"></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in rows" :key="r.name" style="border-top:1px solid var(--border)">
                  <td class="ei-td" style="text-align:center;font-weight:600;font-variant-numeric:tabular-nums">{{ r.form_no }}</td>
                  <td class="ei-td" style="text-align:center;font-weight:600">{{ r.serial }}</td>
                  <td class="ei-td">{{ r.invoice_type }}</td>
                  <td class="ei-td" style="text-align:right;font-variant-numeric:tabular-nums">{{ fmt(r.from_number) }}</td>
                  <td class="ei-td" style="text-align:right;font-variant-numeric:tabular-nums">{{ Number(r.current_number) >= Number(r.from_number) ? fmt(r.current_number) : 'Chưa cấp số' }}</td>
                  <td class="ei-td" style="text-align:center">
                    <span :style="{ color: r.status === 'Đang sử dụng' ? 'var(--success)' : 'var(--muted)', background: r.status === 'Đang sử dụng' ? 'var(--success-soft)' : 'var(--gray-soft)' }" style="display:inline-block;padding:2px 9px;border-radius:99px;font-size:11px;font-weight:600">{{ r.status }}</span>
                  </td>
                  <td class="ei-td" style="text-align:right;white-space:nowrap">
                    <button class="ei-act" style="border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--muted);font-size:11.5px;font-weight:600;height:26px;padding:0 10px;cursor:pointer" @click="openEdit(r)">Sửa</button>
                    <button class="ei-act" :disabled="deleting === r.name" style="border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--danger);font-size:11.5px;font-weight:600;height:26px;padding:0 10px;cursor:pointer;margin-left:6px" @click="remove(r)">Xóa</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="rows.length" style="font-size:11.5px;color:var(--faint);margin-top:8px">{{ active.length }}/{{ rows.length }} mẫu đang sử dụng · Khi phát hành hóa đơn, hệ thống tự cấp số kế tiếp của dải khớp mẫu số + ký hiệu.</div>
        </template>
      </div>
    </div>

    <!-- Modal thêm / sửa -->
    <div v-if="showModal" style="position:fixed;inset:0;background:rgba(16,24,40,.45);z-index:120;display:grid;place-items:center;padding:20px" @click.self="showModal = false">
      <div style="width:520px;max-width:100%;max-height:90vh;display:flex;flex-direction:column;background:var(--surface);border-radius:14px;box-shadow:var(--shadow-lg)">
        <div style="padding:16px 20px;border-bottom:1px solid var(--border);font-size:14px;font-weight:600">{{ editName ? 'Sửa mẫu số / ký hiệu' : 'Khai báo mẫu số / ký hiệu hóa đơn' }}</div>
        <div style="flex:1;overflow:auto;min-height:0;padding:16px 20px;display:flex;flex-direction:column;gap:12px">
          <div>
            <label class="ei-lb">Loại hóa đơn</label>
            <select v-model="form.invoice_type" class="ei-in" @change="onTypeChange">
              <option v-for="it in INVOICE_TYPES" :key="it.t" :value="it.t">{{ it.no }}. {{ it.t }}</option>
            </select>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <div>
              <label class="ei-lb">Ký hiệu mẫu số</label>
              <select v-model="form.form_no" class="ei-in"><option v-for="n in ['1','2','3','4','5','6']" :key="n" :value="n">{{ n }}</option></select>
            </div>
            <div>
              <label class="ei-lb">Ký hiệu hóa đơn</label>
              <input v-model="form.serial" placeholder="Ví dụ C26TTK" class="ei-in" style="text-transform:uppercase">
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <div>
              <label class="ei-lb">Số bắt đầu</label>
              <input v-model.number="form.from_number" type="number" min="1" class="ei-in" style="font-variant-numeric:tabular-nums">
            </div>
            <div>
              <label class="ei-lb">Trạng thái</label>
              <select v-model="form.status" class="ei-in"><option v-for="s in STATUSES" :key="s" :value="s">{{ s }}</option></select>
            </div>
          </div>
          <div>
            <label class="ei-lb">Ghi chú</label>
            <input v-model="form.remarks" class="ei-in" placeholder="Tùy chọn">
          </div>
          <div style="font-size:11px;color:var(--faint);line-height:1.5">Ký hiệu 6 ký tự theo TT 78/2021/TT-BTC: C = có mã CQT / K = không mã · 2 số năm · T/D/L/M… loại hình · 2 ký tự tự đặt. Ví dụ C26TTK.</div>
        </div>
        <div style="padding:12px 20px;border-top:1px solid var(--border);display:flex;justify-content:flex-end;gap:8px;background:var(--surface);border-radius:0 0 14px 14px">
          <button style="height:34px;padding:0 15px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer" @click="showModal = false">Hủy</button>
          <button :disabled="saving" style="height:34px;padding:0 17px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="save">{{ saving ? 'Đang lưu…' : (editName ? 'Cập nhật' : 'Khai báo') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ei-bc:hover { color: var(--primary) !important; }
.ei-th { padding: 9px 12px; text-align: center; font-size: 11.5px; font-weight: 600; color: var(--muted); white-space: nowrap; }
.ei-td { padding: 9px 12px; }
.ei-act:hover { border-color: var(--border2) !important; }
.ei-lb { display: block; font-size: 11.5px; font-weight: 600; color: var(--muted); margin-bottom: 5px; }
.ei-in { width: 100%; height: 32px; border: 1px solid var(--border); border-radius: 7px; padding: 0 9px; font-size: 13px; font-family: inherit; background: var(--surface); color: var(--text); outline: none; }
.ei-in:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
