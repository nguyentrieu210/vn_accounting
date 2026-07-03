<script setup>
// SettingsPage — màn "17 Thiết lập" (design dòng 2374-2527)
// Giá trị wire THẬT: Company (tên, MST, chế độ kế toán, 5 chữ ký) đọc+updateDoc;
// khóa sổ tự động đọc/ghi Vietnam Books Closing Setting; theme phát event toka:set-theme
// (shell App.vue sở hữu ref theme + localStorage). Mục chưa có backend (email server,
// chữ ký số) → hiển thị "Chưa cấu hình" + disabled, KHÔNG giá trị giả.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getList, getDoc, insertDoc, updateDoc, toast } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'
import SettingsNav from './settings/SettingsNav.vue'
import SettingsToggle from './settings/SettingsToggle.vue'

const router = useRouter()

function norm(s) {
  return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd')
}

// ---------- Company: đọc + ghi THẬT ----------
const company = ref('')
const companyName = ref('')
const taxId = ref('')
// Thông tin công ty đầy đủ (MISA "Thông tin công ty") — field chuẩn ERPNext trên Company
const phoneNo = ref('')
const companyEmail = ref('')
const website = ref('')
const companyDescription = ref('') // Lĩnh vực / ngành nghề kinh doanh
const acctStandard = ref('') // vn_accounting_standard: TT99/2025 | TT200/2014 | TT133/2016
const valuationMethod = ref('') // default_valuation_method (ERPNext) — hiển thị read-only
// 5 chữ ký chức danh (vn_signatory_*)
const sig = ref({ director: '', chief_accountant: '', cashier: '', storekeeper: '', preparer: '' })

const companyLoading = ref(true)
const companyError = ref('')
const companySaving = ref(false)

// nhãn chế độ kế toán VN từ mã lưu trong vn_accounting_standard (config tĩnh hợp lệ)
const ACCT_STANDARD_LABEL = {
  'TT99/2025': 'Thông tư 99/2025/TT-BTC',
  'TT200/2014': 'Thông tư 200/2014/TT-BTC',
  'TT133/2016': 'Thông tư 133/2016/TT-BTC'
}
const ACCT_STANDARD_OPTS = [
  { k: 'TT99/2025', label: 'Thông tư 99/2025/TT-BTC' },
  { k: 'TT200/2014', label: 'Thông tư 200/2014/TT-BTC' },
  { k: 'TT133/2016', label: 'Thông tư 133/2016/TT-BTC' }
]
const acctStandardLabel = computed(() => ACCT_STANDARD_LABEL[acctStandard.value] || acctStandard.value || 'Chưa thiết lập')
const menuStd = ref(false)

// nhãn phương pháp tính giá xuất kho (từ default_valuation_method của ERPNext)
const VALUATION_LABEL = {
  'Moving Average': 'Bình quân tức thời',
  FIFO: 'Nhập trước xuất trước (FIFO)',
  LIFO: 'Nhập sau xuất trước (LIFO)'
}
const valuationLabel = computed(() => VALUATION_LABEL[valuationMethod.value] || valuationMethod.value || '—')

const SIG_FIELDS = [
  { k: 'director', field: 'vn_signatory_director', label: 'Giám đốc' },
  { k: 'chief_accountant', field: 'vn_signatory_chief_accountant', label: 'Kế toán trưởng' },
  { k: 'cashier', field: 'vn_signatory_cashier', label: 'Thủ quỹ' },
  { k: 'storekeeper', field: 'vn_signatory_storekeeper', label: 'Thủ kho' },
  { k: 'preparer', field: 'vn_signatory_preparer', label: 'Người lập phiếu' }
]

async function loadCompany() {
  companyLoading.value = true
  companyError.value = ''
  try {
    company.value = await resolveCompany()
    if (!company.value) {
      companyError.value = 'Chưa xác định được công ty làm việc'
      companyLoading.value = false
      return
    }
    const doc = await getDoc('Company', company.value)
    companyName.value = doc.company_name || doc.name || ''
    taxId.value = doc.tax_id || ''
    phoneNo.value = doc.phone_no || ''
    companyEmail.value = doc.email || ''
    website.value = doc.website || ''
    companyDescription.value = doc.company_description || ''
    acctStandard.value = doc.vn_accounting_standard || ''
    valuationMethod.value = doc.default_valuation_method || ''
    sig.value = {
      director: doc.vn_signatory_director || '',
      chief_accountant: doc.vn_signatory_chief_accountant || '',
      cashier: doc.vn_signatory_cashier || '',
      storekeeper: doc.vn_signatory_storekeeper || '',
      preparer: doc.vn_signatory_preparer || ''
    }
  } catch (e) {
    companyError.value = e.message || 'Lỗi không xác định'
  }
  companyLoading.value = false
}

async function saveCompany() {
  if (!company.value) return
  companySaving.value = true
  try {
    await updateDoc('Company', company.value, {
      company_name: companyName.value,
      tax_id: taxId.value,
      phone_no: phoneNo.value,
      email: companyEmail.value,
      website: website.value,
      company_description: companyDescription.value,
      vn_accounting_standard: acctStandard.value,
      vn_signatory_director: sig.value.director,
      vn_signatory_chief_accountant: sig.value.chief_accountant,
      vn_signatory_cashier: sig.value.cashier,
      vn_signatory_storekeeper: sig.value.storekeeper,
      vn_signatory_preparer: sig.value.preparer
    })
    toast('Đã lưu thông tin công ty', 'success')
  } catch (e) {
    toast('Lưu thất bại: ' + (e.message || 'Lỗi không xác định'), 'danger')
  }
  companySaving.value = false
}
function pickStd(k) {
  acctStandard.value = k
  menuStd.value = false
}

// ---------- Khóa sổ tự động: Vietnam Books Closing Setting (đọc/ghi THẬT) ----------
const closingLoading = ref(true)
const closingError = ref('')
const closingSaving = ref(false)
const closingDate = ref('') // read-only — chỉ đổi qua nút Khóa sổ / Bỏ khóa sổ
const autoCloseOn = ref(false)
const autoCloseOffset = ref(1)
const closingSettingName = ref('') // docname (autoname = company); '' nếu chưa tạo

async function loadClosing() {
  closingLoading.value = true
  closingError.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) {
      closingError.value = 'Chưa xác định được công ty làm việc'
      closingLoading.value = false
      return
    }
    const rows = await getList(
      'Vietnam Books Closing Setting',
      { company: company.value },
      ['name', 'closing_date', 'auto_close_enabled', 'auto_close_offset_days'],
      1
    )
    if (rows && rows.length) {
      closingSettingName.value = rows[0].name
      closingDate.value = rows[0].closing_date || ''
      autoCloseOn.value = !!rows[0].auto_close_enabled
      autoCloseOffset.value = Number(rows[0].auto_close_offset_days) || 1
    } else {
      closingSettingName.value = '' // chưa có bản ghi cho company này
    }
  } catch (e) {
    closingError.value = e.message || 'Lỗi không xác định'
  }
  closingLoading.value = false
}

async function saveClosing(nextOn, nextOffset) {
  if (!company.value) return
  closingSaving.value = true
  const data = {
    auto_close_enabled: nextOn ? 1 : 0,
    auto_close_offset_days: Number(nextOffset) || 1
  }
  try {
    if (closingSettingName.value) {
      await updateDoc('Vietnam Books Closing Setting', closingSettingName.value, data)
    } else {
      const created = await insertDoc(
        Object.assign({ doctype: 'Vietnam Books Closing Setting', company: company.value }, data)
      )
      closingSettingName.value = created.name || company.value
    }
    autoCloseOn.value = nextOn
    autoCloseOffset.value = Number(nextOffset) || 1
    toast(nextOn ? 'Đã bật khóa sổ tự động hàng ngày' : 'Đã tắt khóa sổ tự động', 'info')
  } catch (e) {
    toast('Lưu khóa sổ tự động thất bại: ' + (e.message || 'Lỗi'), 'danger')
  }
  closingSaving.value = false
}
function toggleAutoClose() {
  saveClosing(!autoCloseOn.value, autoCloseOffset.value)
}
function commitOffset(e) {
  const v = Math.max(0, parseInt(e.target.value, 10) || 0)
  if (autoCloseOn.value) saveClosing(true, v)
  else autoCloseOffset.value = v
}

// ---------- Template thuế GTGT (VAT) — ĐỌC THẬT (Sales/Purchase Taxes and Charges Template) ----------
const vatLoading = ref(true)
const vatError = ref('')
const vatSales = ref([]) // { name, title, is_default, disabled }
const vatPurchase = ref([])

async function loadVatTemplates() {
  vatLoading.value = true
  vatError.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) {
      vatError.value = 'Chưa xác định được công ty làm việc'
      vatLoading.value = false
      return
    }
    const [sales, purchase] = await Promise.all([
      getList(
        'Sales Taxes and Charges Template',
        { company: company.value },
        ['name', 'title', 'is_default', 'disabled'],
        50,
        'title asc'
      ),
      getList(
        'Purchase Taxes and Charges Template',
        { company: company.value },
        ['name', 'title', 'is_default', 'disabled'],
        50,
        'title asc'
      )
    ])
    vatSales.value = sales || []
    vatPurchase.value = purchase || []
  } catch (e) {
    vatError.value = e.message || 'Lỗi không xác định'
  }
  vatLoading.value = false
}

const vatSalesRows = computed(() =>
  vatSales.value.map((t) => ({ name: t.name, title: t.title || t.name, isDefault: !!t.is_default, disabled: !!t.disabled }))
)
const vatPurchaseRows = computed(() =>
  vatPurchase.value.map((t) => ({ name: t.name, title: t.title || t.name, isDefault: !!t.is_default, disabled: !!t.disabled }))
)

onMounted(async () => {
  await loadCompany()
  await loadClosing()
  await loadVatTemplates()
})

// ---------- sections (config tĩnh hợp lệ — copy từ design) ----------
const SECS = [
  { k: 'chung', label: 'Thông tin chung', d: 'M4 6h12M4 10h12M4 14h12M7 4.5v3M13 8.5v3M9 12.5v3', kw: 'cong ty mst che do ke toan gia xuat kho nam tai chinh chu ky' },
  { k: 'ngay', label: 'Ngày hạch toán & kỳ', d: 'M4 4h12v13H4zM7 2.5v3M13 2.5v3M4 8.5h12', kw: 'ngay hach toan ky ke toan khoa so' },
  { k: 'so', label: 'Chứng từ & đánh số', d: 'M7 3L5.5 17M14.5 3L13 17M3.5 7.5h14M2.5 12.5h14', kw: 'danh so chung tu tien to' },
  { k: 'canhbao', label: 'Cảnh báo nghiệp vụ', d: 'M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z', kw: 'canh bao chan ton kho trung so han muc' },
  { k: 'hddt', label: 'HĐĐT & chữ ký số', d: 'M10 2.5l6 2.5v4.5c0 3.8-2.6 6.6-6 8-3.4-1.4-6-4.2-6-8V5z', kw: 'hoa don dien tu ky so chung thu' },
  { k: 'email', label: 'Email & lịch gửi', d: 'M2.5 5h15v10h-15zM2.5 5.5L10 11l7.5-5.5', kw: 'email smtp lich gui bao cao' },
  { k: 'giaodien', label: 'Giao diện & màu sắc', d: 'M10 13.5a3.5 3.5 0 100-7 3.5 3.5 0 000 7zM10 2v1.6M10 16.4V18M2 10h1.6M16.4 10H18M4.3 4.3l1.2 1.2M14.5 14.5l1.2 1.2M15.7 4.3l-1.2 1.2M5.5 14.5l-1.2 1.2', kw: 'giao dien dark mode mau sac mat do checklist' }
]

const cfgQ = ref('')
const cfgSec = ref('chung')
const visSecs = computed(() => {
  const q = norm(cfgQ.value.trim())
  return q ? SECS.filter((x) => norm(x.label + ' ' + x.kw).indexOf(q) >= 0) : SECS
})

// ---------- Ngày hạch toán: lựa chọn mặc định (config UI hợp lệ, chưa có DocType lưu) ----------
const cfgNgayMode = ref('hientai')
const cfgTgNgayOn = ref(true)
const cfgTgSuaSoOn = ref(true)

const NGAY_OPTS = [
  { k: 'hientai', title: 'Lấy theo ngày hiện tại', sub: 'Ngày hạch toán mặc định = ngày đang nhập liệu' },
  { k: 'chungtu', title: 'Lấy theo ngày chứng từ gần nhất', sub: 'Tiện khi nhập bù chứng từ của nhiều ngày trước đó' }
]

// ---------- theme: shell App.vue sở hữu ref theme + localStorage; page chỉ phát event ----------
const theme = ref(localStorage.getItem('toka-theme') || 'light')
function setTheme(v) {
  theme.value = v
  window.dispatchEvent(new CustomEvent('toka:set-theme', { detail: v }))
}

// ---------- Checklist: hiện lại (xóa localStorage key mà DashChecklist dùng) ----------
const CHECKLIST_KEY = 'toka-checklist-hidden'
const checklistHidden = ref(localStorage.getItem(CHECKLIST_KEY) === '1')
function showChecklistAgain() {
  localStorage.removeItem(CHECKLIST_KEY)
  checklistHidden.value = false
  toast('Đã bật lại checklist thiết lập ban đầu — quay về Tổng quan để xem', 'success')
}

// ---------- điều hướng khác (theo design) ----------
function goNumRules() {
  router.push({ path: '/danh-muc', query: { dmView: 'hub' } })
  toast('Bảng quy tắc đánh số nằm cuối trang Danh mục', 'info')
}
function fmtDMY(iso) {
  if (!iso) return ''
  const p = String(iso).slice(0, 10).split('-')
  return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : String(iso)
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:12px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none;flex-wrap:wrap">
      <h1 style="margin:0;font-size:15.5px;font-weight:600;letter-spacing:-.01em">Thiết lập</h1>
      <span style="font-size:11.5px;color:var(--faint)">Một trang duy nhất, có tìm kiếm — không còn tùy chọn phân mảnh nhiều tầng popup</span>
      <div style="flex:1"></div>
      <div style="display:flex;align-items:center;gap:7px;height:30px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--bg);width:240px">
        <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
        <input v-model="cfgQ" placeholder="Tìm thiết lập… (VD: cảnh báo, ký số)" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
      </div>
    </div>
    <div style="flex:1;display:flex;min-height:0">
      <SettingsNav :secs="visSecs" :active="cfgSec" @select="cfgSec = $event" />
      <div style="flex:1;overflow:auto;min-width:0">
        <div style="max-width:760px;padding:20px 24px 48px">

          <template v-if="cfgSec === 'chung'">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px">
              <div style="font-size:14.5px;font-weight:600">Thông tin chung</div>
              <button
                :disabled="companyLoading || companySaving || !!companyError"
                class="btn-primary"
                :style="{ opacity: companyLoading || companySaving || companyError ? .5 : 1, cursor: companyLoading || companySaving || companyError ? 'not-allowed' : 'pointer' }"
                style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600"
                @click="saveCompany"
              >{{ companySaving ? 'Đang lưu…' : 'Lưu thay đổi' }}</button>
            </div>

            <div v-if="companyLoading" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:24px 16px;box-shadow:var(--shadow);color:var(--faint);font-size:12.5px">Đang tải thông tin công ty…</div>
            <div v-else-if="companyError" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:20px 16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:8px;align-items:flex-start">
              <div style="font-size:13px;font-weight:600;color:var(--danger)">Không đọc được Company</div>
              <div style="font-size:12px;color:var(--muted)">{{ companyError }}</div>
              <button class="btn-primary" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="loadCompany">Thử lại</button>
            </div>
            <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:12px">
              <div style="display:grid;grid-template-columns:1fr 190px;gap:12px">
                <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Tên công ty</label><input v-model="companyName" class="inp" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
                <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mã số thuế</label><input v-model="taxId" class="inp" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
                <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Điện thoại</label><input v-model="phoneNo" class="inp" placeholder="SĐT liên hệ" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
                <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Email</label><input v-model="companyEmail" class="inp" placeholder="email@congty.vn" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
                <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Website</label><input v-model="website" class="inp" placeholder="https://…" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
                <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Lĩnh vực / ngành nghề</label><input v-model="companyDescription" class="inp" placeholder="VD: Thương mại, sản xuất nội thất" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Chế độ kế toán</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Hệ thống tài khoản, mẫu biểu, báo cáo theo chế độ đã chọn</div></div>
                <div style="position:relative">
                  <button class="btn-outline" style="display:flex;align-items:center;gap:7px;height:28px;padding:0 11px;border:1px solid var(--border);border-radius:99px;background:var(--primary-soft);color:var(--primary);font-size:11.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="menuStd = !menuStd">{{ acctStandardLabel }}<svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
                  <div v-if="menuStd" style="position:absolute;top:32px;right:0;width:240px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80">
                    <button v-for="o in ACCT_STANDARD_OPTS" :key="o.k" class="menu-item" :style="{ fontWeight: acctStandard === o.k ? 600 : 400 }" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left" @click="pickStd(o.k)">{{ o.label }}</button>
                  </div>
                </div>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Phương pháp tính giá xuất kho</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Theo cấu hình kho ERPNext, đổi giữa kỳ cần tính lại giá vốn</div></div>
                <span style="font-size:12.5px;font-weight:600;white-space:nowrap">{{ valuationLabel }}</span>
              </div>
              <div style="border-top:1px solid var(--border);margin:2px 0;padding-top:10px;font-size:11.5px;font-weight:600;color:var(--muted)">Chữ ký chứng từ — họ tên in dưới chức danh trên mẫu in 01-TT/02-TT/UNC/01-VT/02-VT</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
                <div v-for="f in SIG_FIELDS" :key="f.k"><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ f.label }}</label><input v-model="sig[f.k]" class="inp" :placeholder="'Họ tên ' + f.label.toLowerCase()" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Năm tài chính</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Quản lý trong Fiscal Year — bắt đầu 01/01, kết thúc 31/12</div></div>
                <span style="font-size:12.5px;font-weight:600;font-variant-numeric:tabular-nums">01/01 → 31/12</span>
              </div>
            </div>
          </template>

          <template v-if="cfgSec === 'ngay'">
            <div style="font-size:14.5px;font-weight:600;margin-bottom:12px">Ngày hạch toán &amp; kỳ kế toán</div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:10px">
              <button
                v-for="o in NGAY_OPTS"
                :key="o.k"
                :style="{ border: '1.5px solid ' + (cfgNgayMode === o.k ? 'var(--primary)' : 'var(--border)'), background: cfgNgayMode === o.k ? 'var(--primary-soft)' : 'var(--surface)' }"
                style="display:flex;gap:10px;padding:11px 13px;border-radius:10px;cursor:pointer;text-align:left"
                @click="cfgNgayMode = o.k"
              >
                <span :style="{ borderColor: cfgNgayMode === o.k ? 'var(--primary)' : 'var(--border)' }" style="width:16px;height:16px;border-radius:99px;border:1.5px solid;display:grid;place-items:center;flex:none;margin-top:1px"><span :style="{ background: cfgNgayMode === o.k ? 'var(--primary)' : 'transparent' }" style="width:8px;height:8px;border-radius:99px"></span></span>
                <span><span style="display:block;font-size:13px;font-weight:600;color:var(--text)">{{ o.title }}</span><span style="display:block;font-size:11.5px;color:var(--muted);margin-top:2px;line-height:1.5">{{ o.sub }}</span></span>
              </button>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Cảnh báo khi ngày hạch toán khác ngày chứng từ</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Nhắc kiểm tra khi hai ngày lệch nhau</div></div>
                <SettingsToggle :on="cfgTgNgayOn" @toggle="cfgTgNgayOn = !cfgTgNgayOn" />
              </div>
            </div>

            <div style="font-size:13.5px;font-weight:600;margin:18px 0 10px">Khóa sổ kế toán</div>
            <div v-if="closingLoading" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:20px 16px;box-shadow:var(--shadow);color:var(--faint);font-size:12.5px">Đang tải cấu hình khóa sổ…</div>
            <div v-else-if="closingError" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:18px 16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:8px;align-items:flex-start">
              <div style="font-size:13px;font-weight:600;color:var(--danger)">Không đọc được cấu hình khóa sổ</div>
              <div style="font-size:12px;color:var(--muted)">{{ closingError }}</div>
              <button class="btn-primary" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="loadClosing">Thử lại</button>
            </div>
            <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:10px">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Ngày khóa sổ hiện hành</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Sổ đã khóa đến hết ngày này — chỉ đổi qua nút Khóa sổ / Bỏ khóa sổ</div></div>
                <span style="font-size:12.5px;font-weight:600;font-variant-numeric:tabular-nums">{{ closingDate ? fmtDMY(closingDate) : 'Chưa khóa sổ' }}</span>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Khóa sổ tự động hàng ngày</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Mỗi ngày tự dời ngày khóa sổ tiến lên theo lịch (scheduler)</div></div>
                <SettingsToggle :on="autoCloseOn" @toggle="toggleAutoClose" />
              </div>
              <div v-if="autoCloseOn" style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Số ngày trễ (N)</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Khóa đến ngày = hôm nay trừ N ngày (N=1: luôn khóa đến hết hôm qua)</div></div>
                <input type="number" min="0" :value="autoCloseOffset" :disabled="closingSaving" class="inp" style="width:80px;height:30px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums" @change="commitOffset">
              </div>
            </div>
          </template>

          <template v-if="cfgSec === 'so'">
            <div style="font-size:14.5px;font-weight:600;margin-bottom:12px">Chứng từ &amp; đánh số</div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:10px">
              <button class="row-link" style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 13px;border:1px solid var(--border);border-radius:9px;background:transparent;cursor:pointer;text-align:left" @click="goNumRules">
                <div><div style="font-size:13px;font-weight:500;color:var(--text)">Quy tắc đánh số chứng từ</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Tiền tố + số + hậu tố, quản lý tập trung 1 bảng · PT00052, PC00014…</div></div>
                <svg viewBox="0 0 20 20" width="14" height="14" style="color:var(--faint);flex:none" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 6l4 4-4 4"></path></svg>
              </button>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Cho phép sửa tay số chứng từ</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Số tự sinh vẫn sửa được ngay trên form</div></div>
                <SettingsToggle :on="cfgTgSuaSoOn" @toggle="cfgTgSuaSoOn = !cfgTgSuaSoOn" />
              </div>
            </div>
          </template>

          <template v-if="cfgSec === 'canhbao'">
            <div style="font-size:14.5px;font-weight:600;margin-bottom:4px">Cảnh báo nghiệp vụ</div>
            <div style="font-size:12px;color:var(--muted);margin-bottom:12px">Kiểm tra nghiệp vụ hiện được cấu hình theo quy tắc hệ thống (validate hook) — bảng thiết lập theo từng cảnh báo thuộc giai đoạn sau.</div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:20px 16px;box-shadow:var(--shadow);display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center">
              <div style="width:38px;height:38px;border-radius:10px;background:var(--gray-soft);color:var(--muted);display:grid;place-items:center"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg></div>
              <div style="font-size:13px;font-weight:600">Chưa cấu hình được từ giao diện</div>
              <div style="font-size:12px;color:var(--muted);max-width:460px;line-height:1.6">Mức độ Cảnh báo / Chặn cho từng nghiệp vụ (xuất kho vượt tồn, ghi sổ kỳ đã khóa, trùng số chứng từ, vượt hạn mức công nợ, lệch Nợ/Có) sẽ mở khi có DocType lưu cấu hình.</div>
            </div>
          </template>

          <template v-if="cfgSec === 'hddt'">
            <div style="font-size:14.5px;font-weight:600;margin-bottom:12px">Hóa đơn điện tử &amp; chữ ký số</div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:10px">
              <div style="display:flex;align-items:center;gap:12px;padding:11px 13px;border:1px solid var(--border);border-radius:9px">
                <div style="width:34px;height:34px;border-radius:9px;background:var(--gray-soft);color:var(--muted);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l6 2.5v4.5c0 3.8-2.6 6.6-6 8-3.4-1.4-6-4.2-6-8V5z"></path></svg></div>
                <div style="flex:1"><div style="font-size:13px;font-weight:500">Chứng thư số (ký số HĐĐT)</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Cần nối nhà cung cấp HĐĐT / chứng thư số — giai đoạn sau</div></div>
                <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:600;white-space:nowrap"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>Chưa cấu hình</span>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Kết nối nhà cung cấp HĐĐT</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Truyền nhận với CQT qua đơn vị trung gian được cấp phép</div></div>
                <button disabled title="Chưa có hạ tầng kết nối nhà cung cấp HĐĐT — giai đoạn sau" style="height:30px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;opacity:.5;cursor:not-allowed">Kết nối</button>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px;opacity:.6">
                <div><div style="font-size:13px;font-weight:500">Tự động ký &amp; gửi CQT khi Cất hóa đơn</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Khả dụng sau khi kết nối nhà cung cấp HĐĐT</div></div>
                <SettingsToggle :on="false" :disabled="true" />
              </div>
            </div>

            <!-- Template thuế GTGT — ĐỌC THẬT từ Sales/Purchase Taxes and Charges Template -->
            <div style="font-size:13.5px;font-weight:600;margin:18px 0 10px">Mẫu thuế suất GTGT (VAT)</div>
            <div v-if="vatLoading" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:20px 16px;box-shadow:var(--shadow);color:var(--faint);font-size:12.5px">Đang tải mẫu thuế GTGT…</div>
            <div v-else-if="vatError" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:18px 16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:8px;align-items:flex-start">
              <div style="font-size:13px;font-weight:600;color:var(--danger)">Không đọc được mẫu thuế GTGT</div>
              <div style="font-size:12px;color:var(--muted)">{{ vatError }}</div>
              <button class="btn-primary" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="loadVatTemplates">Thử lại</button>
            </div>
            <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:14px">
              <div>
                <div style="font-size:12px;font-weight:600;color:var(--muted);margin-bottom:8px">Thuế GTGT đầu ra (bán hàng) · {{ vatSalesRows.length }} mẫu</div>
                <div v-if="!vatSalesRows.length" style="font-size:12px;color:var(--faint);padding:8px 0">Chưa có mẫu thuế đầu ra cho công ty này — chạy seed template thuế (setup) để tạo 0/5/8/10%.</div>
                <div v-else style="display:flex;flex-direction:column;gap:6px">
                  <div v-for="t in vatSalesRows" :key="t.name" :style="{ opacity: t.disabled ? .55 : 1 }" style="display:flex;align-items:center;gap:10px;padding:8px 11px;border:1px solid var(--border);border-radius:8px">
                    <span style="flex:1;font-size:12.5px;font-weight:500;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ t.title }}</span>
                    <span v-if="t.isDefault" style="height:20px;padding:0 8px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-size:11px;font-weight:600;display:inline-flex;align-items:center">Mặc định</span>
                    <span v-if="t.disabled" style="height:20px;padding:0 8px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:600;display:inline-flex;align-items:center">Đã tắt</span>
                  </div>
                </div>
              </div>
              <div>
                <div style="font-size:12px;font-weight:600;color:var(--muted);margin-bottom:8px">Thuế GTGT đầu vào (mua hàng) · {{ vatPurchaseRows.length }} mẫu</div>
                <div v-if="!vatPurchaseRows.length" style="font-size:12px;color:var(--faint);padding:8px 0">Chưa có mẫu thuế đầu vào cho công ty này.</div>
                <div v-else style="display:flex;flex-direction:column;gap:6px">
                  <div v-for="t in vatPurchaseRows" :key="t.name" :style="{ opacity: t.disabled ? .55 : 1 }" style="display:flex;align-items:center;gap:10px;padding:8px 11px;border:1px solid var(--border);border-radius:8px">
                    <span style="flex:1;font-size:12.5px;font-weight:500;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ t.title }}</span>
                    <span v-if="t.isDefault" style="height:20px;padding:0 8px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-size:11px;font-weight:600;display:inline-flex;align-items:center">Mặc định</span>
                    <span v-if="t.disabled" style="height:20px;padding:0 8px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:600;display:inline-flex;align-items:center">Đã tắt</span>
                  </div>
                </div>
              </div>
              <div style="font-size:11px;color:var(--faint);line-height:1.5;border-top:1px solid var(--border);padding-top:10px">Mẫu thuế đọc trực tiếp từ Sales/Purchase Taxes and Charges Template — chỉnh chi tiết (tài khoản 33311/1331, thuế suất) trong quản trị Frappe. Đây là chế độ chỉ xem.</div>
            </div>
          </template>

          <template v-if="cfgSec === 'email'">
            <div style="font-size:14.5px;font-weight:600;margin-bottom:12px">Email &amp; lịch gửi</div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:10px">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Tài khoản gửi email (SMTP)</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Cấu hình Email Account trong quản trị hệ thống Frappe</div></div>
                <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:600">Chưa cấu hình</span>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 13px;border:1px solid var(--border);border-radius:9px;opacity:.6">
                <div><div style="font-size:13px;font-weight:500;color:var(--text)">Lịch gửi báo cáo định kỳ</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Khả dụng sau khi cấu hình tài khoản gửi email</div></div>
                <button disabled title="Chưa cấu hình tài khoản gửi email" style="height:26px;padding:0 11px;border:1px solid var(--border);border-radius:6px;background:var(--surface2);color:var(--faint);font-size:11.5px;font-weight:600;cursor:not-allowed">Mở lịch gửi</button>
              </div>
            </div>
          </template>

          <template v-if="cfgSec === 'giaodien'">
            <div style="font-size:14.5px;font-weight:600;margin-bottom:12px">Giao diện &amp; màu sắc</div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:10px">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Chế độ hiển thị</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Dark mode là first-class — mọi màn hình đều hỗ trợ</div></div>
                <div style="display:flex;background:var(--surface2);border:1px solid var(--border);border-radius:7px;padding:2px;gap:2px">
                  <button :style="{ background: theme !== 'dark' ? 'var(--surface)' : 'transparent', color: theme !== 'dark' ? 'var(--primary)' : 'var(--muted)' }" style="height:24px;padding:0 12px;border:none;border-radius:5px;font-size:11.5px;font-weight:600;cursor:pointer" @click="setTheme('light')">Sáng</button>
                  <button :style="{ background: theme === 'dark' ? 'var(--surface)' : 'transparent', color: theme === 'dark' ? 'var(--primary)' : 'var(--muted)' }" style="height:24px;padding:0 12px;border:none;border-radius:5px;font-size:11.5px;font-weight:600;cursor:pointer" @click="setTheme('dark')">Tối</button>
                </div>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Màu hệ thống</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Primary #1B4DFF · Khóa sổ tím #7A5AF8 cố định để nhận diện</div></div>
                <span style="display:flex;gap:6px"><span style="width:20px;height:20px;border-radius:99px;background:#1B4DFF;box-shadow:0 0 0 2px var(--surface),0 0 0 3.5px #1B4DFF"></span><span style="width:20px;height:20px;border-radius:99px;background:#7A5AF8"></span><span style="width:20px;height:20px;border-radius:99px;background:#12B76A"></span><span style="width:20px;height:20px;border-radius:99px;background:#F04438"></span></span>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border:1px solid var(--border);border-radius:9px">
                <div><div style="font-size:13px;font-weight:500">Checklist thiết lập ban đầu</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ checklistHidden ? 'Đang ẩn — bật lại để xem tiến độ ở Tổng quan' : 'Đang hiển thị ở màn Tổng quan' }}</div></div>
                <button
                  :disabled="!checklistHidden"
                  class="btn-outline"
                  :style="{ opacity: checklistHidden ? 1 : .5, cursor: checklistHidden ? 'pointer' : 'not-allowed' }"
                  style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;white-space:nowrap"
                  @click="showChecklistAgain"
                >Hiện lại checklist</button>
              </div>
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.inp:focus { border-color: var(--primary) !important; box-shadow: 0 0 0 3px var(--primary-ring); }
.btn-outline:hover { border-color: var(--border2) !important; }
.btn-primary:hover { background: var(--primary-h) !important; }
.row-link:hover { border-color: var(--primary) !important; }
.menu-item:hover { background: var(--surface2); }
</style>
