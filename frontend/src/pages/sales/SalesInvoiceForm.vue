<script setup>
// 04 Chứng từ bán hàng gộp — port pixel-faithful từ design dòng 816-1053
// WIRE THẬT: Cất -> insertDoc('Sales Invoice') + taxes từ Sales Taxes and Charges Template thật;
// "Thu tiền ngay" -> ghi sổ SI rồi tạo + ghi sổ Payment Entry thật (2 chứng từ đúng nghiệp vụ);
// Kho thật getList('Warehouse'); tổng tiền hiển thị từ server sau khi Cất.
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { insertDoc, submitDoc, toast } from '../../api.js'
import SalesDebitTab from './SalesDebitTab.vue'
import SalesStockTab from './SalesStockTab.vue'
import SalesEInvoiceTab from './SalesEInvoiceTab.vue'
import {
  fmt, toISO, todayDMY, addDaysDMY, resolveCompany,
  loadWarehouses, loadTaxTemplates, loadItemTaxTemplates, templateForRate, taxesFromTemplate,
  createInstantPayment, fetchSuggestedRate
} from './salesUtils.js'

const props = defineProps({
  // Prefill khi "Nhân bản": doc Sales Invoice gốc (getDoc). Chỉ chép dữ liệu nhập,
  // KHÔNG chép số chứng từ/HĐĐT/trạng thái ghi sổ — tạo bản NHÁP mới.
  prefill: { type: Object, default: null }
})
const emit = defineEmits(['close', 'saved'])
const router = useRouter()

// Dropdown loại 1-4 đúng như design (dòng 3429)
const LOAI_OPTS = ['1. Bán hàng hóa trong nước', '2. Bán hàng hóa xuất khẩu', '3. Bán dịch vụ', '4. Bán hàng đại lý đúng giá']

// Trạng thái form — KHÔNG dữ liệu mẫu: khởi tạo rỗng, ngày thật hôm nay / +30 ngày
const form = reactive({
  loai: '1. Bán hàng hóa trong nước',
  pay: 'chua', // 'chua' | 'ngay'
  payMethod: 'tm', // 'tm' | 'ck'
  kiemXuat: true,
  kemHD: true,
  tab: 'ghino',
  company: '',
  kh: '',
  khTen: '',
  khMst: '',
  soCT: '',
  dienGiai: '',
  ngayHT: todayDMY(),
  hanTT: addDaysDMY(todayDMY(), 30),
  soPhieuXuat: '',
  khoXuat: '',
  ngayXuat: todayDMY(),
  // Mẫu số / ký hiệu: chọn từ danh mục Vietnam E-Invoice Template (SalesEInvoiceTab
  // tự chọn mẫu Đang sử dụng đầu tiên khi tải) — không còn hardcode '1'.
  mauSo: '',
  kyHieu: '',
  hdSo: '', // số HĐ do provider cấp — nhập tay để đối chiếu sau khi phát hành ngoài
  hdNgay: '', // ngày phát hành HĐ (dd/mm/yyyy)
  hdMaTC: '', // mã tra cứu HĐĐT
  hdTraCuu: '', // đường dẫn tra cứu HĐĐT
  nguoiMua: '', // người mua hàng (có thể khác tên KH công nợ)
  muaCCCD: '', // CMND/CCCD/hộ chiếu người mua
  muaSDT: '', // điện thoại người mua
  san: '',
  shop: '',
  soDon: '',
  ngayGiao: '',
  chietKhau: 0, // Chiết khấu thương mại mức HÓA ĐƠN (số tiền) — giảm giá tính thuế
  defaultWarehouse: '',
  rows: [{ ma: '', ten: '', kho: '', sl: 1, gia: 0, vat: 8 }]
})

const menuOpen = ref(null) // 'loai' | 'save' | null
const saving = ref(false)

// ---------- Boot: Warehouse + Sales Taxes Template thật của công ty ----------
const boot = reactive({ state: 'loading', error: '' }) // loading | ready | error
const warehouses = ref([])
const taxTemplates = ref([])
const itemTaxTemplates = ref([]) // đa thuế suất: Item Tax Template theo từng dòng
// Kết quả server sau khi Cất (grand_total thật có thuế + Phiếu thu nếu có)
const serverResult = ref(null)
// Đang lấy giá theo chính sách (khóa nút để tránh bấm chồng)
const applyingPrice = ref(false)

async function init() {
  boot.state = 'loading'
  boot.error = ''
  try {
    form.company = await resolveCompany()
    if (!form.company) throw new Error('Chưa có Công ty nào trên hệ thống')
    const [whs, tpls, itpls] = await Promise.all([
      loadWarehouses(form.company),
      loadTaxTemplates('Sales Taxes and Charges Template', form.company),
      loadItemTaxTemplates(form.company)
    ])
    warehouses.value = whs || []
    taxTemplates.value = tpls || []
    itemTaxTemplates.value = itpls || []
    form.defaultWarehouse = warehouses.value.length ? warehouses.value[0].name : ''
    form.khoXuat = form.defaultWarehouse
    if (props.prefill) hydrateFromDoc(props.prefill)
    form.rows.forEach((r) => { if (!r.kho) r.kho = form.defaultWarehouse })
    boot.state = 'ready'
  } catch (e) {
    boot.state = 'error'
    boot.error = 'Không tải được Kho / mẫu thuế của công ty: ' + (e.message || 'lỗi không xác định')
  }
}
// Nhân bản: chép dữ liệu nhập từ doc gốc sang form NHÁP mới.
// KHÔNG chép: name/soCT (số chứng từ mới do server cấp), trạng thái/số HĐĐT đã phát hành.
function hydrateFromDoc(doc) {
  form.company = doc.company || form.company
  form.kh = doc.customer || ''
  form.khTen = doc.customer_name || ''
  form.dienGiai = doc.remarks || ''
  form.kiemXuat = Number(doc.update_stock) === 1
  // Chiết khấu mức hóa đơn (chép nếu doc gốc áp trên Net Total)
  if (doc.apply_discount_on === 'Net Total' && Number(doc.discount_amount) > 0) {
    form.chietKhau = Number(doc.discount_amount)
  }
  // VAT suy từ mẫu thuế gắn trên chứng từ gốc (rate của dòng taxes đầu tiên)
  const taxRate = doc.taxes && doc.taxes.length ? Number(doc.taxes[0].rate) || 0 : 0
  const items = Array.isArray(doc.items) ? doc.items : []
  if (items.length) {
    form.rows = items.map((it) => ({
      ma: it.item_code || '',
      ten: it.item_name || '',
      kho: it.warehouse || form.defaultWarehouse,
      sl: Number(it.qty) || 1,
      gia: Number(it.rate) || 0,
      vat: taxRate
    }))
  }
  // Meta HĐĐT: chép mẫu số/ký hiệu + khối TMĐT, KHÔNG chép số HĐ/mã CQT đã cấp
  form.kemHD = !!(doc.vn_einvoice_form_no || doc.vn_einvoice_serial)
  if (doc.vn_einvoice_form_no) form.mauSo = doc.vn_einvoice_form_no
  if (doc.vn_einvoice_serial) form.kyHieu = doc.vn_einvoice_serial
  if (doc.vn_marketplace) form.san = doc.vn_marketplace
  if (doc.vn_shop_name) form.shop = doc.vn_shop_name
}

onMounted(init)

// 2 checkbox điều khiển 3 tab (design dòng 3419-3421)
const tabs = computed(() => {
  const t = [{ k: 'ghino', label: 'Chứng từ ghi nợ', badge: false, badgeTxt: '' }]
  if (form.kiemXuat) t.push({ k: 'xuat', label: 'Phiếu xuất', badge: false, badgeTxt: '' })
  if (form.kemHD) t.push({ k: 'hoadon', label: 'Hóa đơn', badge: true, badgeTxt: 'CHƯA PHÁT HÀNH' })
  return t
})
const activeTab = computed(() => (tabs.value.some((t) => t.k === form.tab) ? form.tab : 'ghino'))

const tongHang = computed(() => form.rows.reduce((a, r) => a + r.sl * r.gia, 0))
// Thuế GTGT hiển thị gần đúng: nếu có chiết khấu mức hóa đơn (trên Net Total), thuế
// tính trên giá đã trừ chiết khấu ⇒ nhân tỉ lệ (netSau/tongHang). Server tính chuẩn khi Cất.
const tongThue = computed(() => {
  const base = form.rows.reduce((a, r) => a + Math.round((r.sl * r.gia * r.vat) / 100), 0)
  const ck = Number(form.chietKhau) || 0
  if (ck > 0 && tongHang.value > 0) {
    return Math.round(base * Math.max(0, tongHang.value - ck) / tongHang.value)
  }
  return base
})
// Tổng thanh toán ~ tiền hàng − chiết khấu + thuế (server tính chuẩn ở serverResult)
const tongThanhToan = computed(() => Math.max(0, tongHang.value - (Number(form.chietKhau) || 0)) + tongThue.value)

function chonLoai(l) {
  form.loai = l
  menuOpen.value = null
}
function setPayChua() {
  form.pay = 'chua'
}
function setPayNgay() {
  form.pay = 'ngay'
  toast('Thu tiền ngay — ghi sổ chứng từ và tạo Phiếu thu thật khi Cất', 'info')
}
function toggleXuat() {
  form.kiemXuat = !form.kiemXuat
  if (!form.kiemXuat && form.tab === 'xuat') form.tab = 'ghino'
  toast(form.kiemXuat ? 'Đã bật tab Phiếu xuất — kiêm phiếu xuất kho' : 'Đã tắt kiêm phiếu xuất', 'info')
}
function toggleHD() {
  form.kemHD = !form.kemHD
  if (!form.kemHD && form.tab === 'hoadon') form.tab = 'ghino'
  toast(form.kemHD ? 'Đã bật tab Hóa đơn' : 'Đã tắt lập kèm hóa đơn', 'info')
}
function goQuyTrinh() {
  router.push('/quy-trinh/ban-hang')
}
function huy() {
  emit('close')
}

// ---------- Lấy đơn giá theo Chính sách giá (Item Price + Pricing Rule) ----------
// Với mỗi dòng có mã hàng: tra get_item_selling_rate theo KH + số lượng dòng,
// điền đơn giá gợi ý (đã áp quy tắc chiết khấu/đặt giá). Không có bảng giá/không
// có giá → giữ nguyên đơn giá đang nhập.
async function applyPolicyPrices() {
  if (boot.state !== 'ready') {
    toast('Đang tải danh mục — chờ trong giây lát rồi thử lại', 'info')
    return
  }
  const rows = form.rows.filter((r) => r.ma && r.ma.trim())
  if (!rows.length) {
    toast('Chưa có dòng hàng nào để lấy giá', 'warning')
    return
  }
  applyingPrice.value = true
  let applied = 0
  let ruleHit = 0
  try {
    for (const r of rows) {
      try {
        const s = await fetchSuggestedRate(form.company, r.ma.trim(), form.kh.trim(), r.sl || 1)
        if (s && Number(s.rate) > 0) {
          r.gia = Math.round(Number(s.rate))
          applied += 1
          if (s.pricing_rule) ruleHit += 1
        }
      } catch (e) {
        // Bỏ qua dòng lỗi, tiếp tục các dòng còn lại
      }
    }
    if (applied) {
      toast(
        `Đã lấy giá theo chính sách cho ${applied} dòng` +
          (ruleHit ? ` — ${ruleHit} dòng áp quy tắc giá/chiết khấu` : ''),
        'success'
      )
    } else {
      toast('Chưa có bảng giá/quy tắc giá phù hợp — kiểm tra Chính sách giá', 'warning')
    }
  } finally {
    applyingPrice.value = false
  }
}

// ---------- Cất: insertDoc Sales Invoice + taxes thật (+ Payment Entry khi thu ngay) ----------
async function doSave() {
  if (boot.state === 'error') {
    toast('Chưa tải được Kho / mẫu thuế — bấm "Thử lại" ở đầu form trước khi Cất', 'warning')
    return null
  }
  if (boot.state === 'loading') {
    toast('Đang tải danh mục Kho / mẫu thuế — chờ trong giây lát', 'info')
    return null
  }
  if (!form.kh.trim()) {
    toast('Chưa nhập mã khách hàng', 'warning')
    return null
  }
  // Giữ dòng hàng và %VAT của nó song hành (cùng chỉ số) để gắn thuế theo dòng
  const taxableRows = form.rows.filter((r) => r.ma && r.ma.trim())
  const items = taxableRows.map((r) => {
    const it = { item_code: r.ma.trim(), qty: r.sl, rate: r.gia }
    if (form.kiemXuat) it.warehouse = r.kho || form.defaultWarehouse
    return it
  })
  if (!items.length) {
    toast('Chứng từ chưa có dòng hàng hóa nào', 'warning')
    return null
  }
  if (form.kiemXuat && items.some((it) => !it.warehouse)) {
    toast('Công ty chưa có Kho — tạo Kho trong Danh mục trước khi kiêm phiếu xuất', 'warning')
    return null
  }
  // %VAT -> quyết định cách gắn thuế:
  //  - 1 thuế suất  : gắn Sales Taxes and Charges Template thật (giữ nguyên nghiệp vụ cũ)
  //  - đa thuế suất : gắn item_tax_template theo TỪNG DÒNG + 1 dòng thuế 3331
  //    (ERPNext tính thuế theo mặt hàng — như MISA, không cần tách chứng từ)
  const rates = [...new Set(taxableRows.map((r) => Number(r.vat) || 0))]
  const mixedTax = rates.length > 1
  let singleTpl = null
  let mixedTaxRow = null
  if (!mixedTax) {
    const vatRate = rates[0] || 0
    singleTpl = templateForRate(taxTemplates.value, vatRate)
    if (vatRate > 0 && !singleTpl) {
      toast(`Không có mẫu "Thuế GTGT đầu ra ${vatRate}%" cho công ty — kiểm tra thiết lập thuế`, 'danger')
      return null
    }
  } else {
    // Mỗi thuế suất phải có Item Tax Template (kể cả 0% để ép về 0 trên dòng đó)
    const missing = rates.find((rt) => !templateForRate(itemTaxTemplates.value, rt))
    if (missing != null) {
      toast(`Thiếu Item Tax Template cho thuế suất ${missing}% — kiểm tra thiết lập thuế`, 'danger')
      return null
    }
    // Tài khoản 3331 (đầu ra) lấy từ 1 mẫu Sales Taxes bất kỳ có thuế suất > 0
    const posRates = rates.filter((r) => r > 0)
    const stpl = (posRates.length && templateForRate(taxTemplates.value, Math.max(...posRates)))
      || (taxTemplates.value || []).find((t) => t.rate)
    if (!stpl) {
      toast('Không có mẫu thuế GTGT đầu ra để lấy tài khoản 3331 — kiểm tra thiết lập thuế', 'danger')
      return null
    }
    const stplTaxes = await taxesFromTemplate('Sales Taxes and Charges Template', stpl.name)
    const vatAcc = stplTaxes.length ? stplTaxes[0].account_head : null
    if (!vatAcc) {
      toast('Mẫu thuế GTGT đầu ra thiếu tài khoản 3331 — kiểm tra thiết lập thuế', 'danger')
      return null
    }
    // Gắn item_tax_template cho mỗi dòng theo %VAT của dòng đó
    items.forEach((it, i) => {
      const itt = templateForRate(itemTaxTemplates.value, Number(taxableRows[i].vat) || 0)
      if (itt) it.item_tax_template = itt.name
    })
    mixedTaxRow = {
      charge_type: 'On Net Total',
      account_head: vatAcc,
      rate: Math.max(...posRates),
      description: 'Thuế GTGT đầu ra (đa thuế suất theo mặt hàng)'
    }
  }

  const doc = {
    doctype: 'Sales Invoice',
    company: form.company,
    customer: form.kh.trim(),
    set_posting_time: 1,
    posting_date: toISO(form.ngayHT),
    due_date: toISO(form.hanTT),
    update_stock: form.kiemXuat ? 1 : 0,
    remarks: form.dienGiai,
    items
  }
  // Chiết khấu thương mại mức HÓA ĐƠN: giảm trên Net Total ⇒ thuế GTGT tính trên
  // giá ĐÃ TRỪ chiết khấu (Nợ 511 giảm theo doanh thu thuần, 3331 tính trên phần còn lại).
  const chietKhau = Number(form.chietKhau) || 0
  if (chietKhau > 0) {
    doc.apply_discount_on = 'Net Total'
    doc.discount_amount = chietKhau
  }
  if (form.kemHD) {
    // Custom fields từ vn_accounting/setup/fields_buy_sell.py — mẫu số/ký hiệu
    // lấy từ danh mục Vietnam E-Invoice Template (select ở SalesEInvoiceTab)
    if (form.mauSo) doc.vn_einvoice_form_no = form.mauSo
    if (form.kyHieu) doc.vn_einvoice_serial = form.kyHieu
    // Đối chiếu HĐĐT: nhập số HĐ/ngày/mã tra cứu sau khi phát hành qua provider ngoài.
    // Có số HĐ ⇒ coi như đã phát hành (để đối chiếu); chưa có ⇒ vẫn nháp.
    if (form.hdSo && form.hdSo.trim()) doc.vn_einvoice_number = form.hdSo.trim()
    if (form.hdNgay) doc.vn_einvoice_date = toISO(form.hdNgay)
    if (form.hdMaTC && form.hdMaTC.trim()) doc.vn_einvoice_lookup_code = form.hdMaTC.trim()
    if (form.hdTraCuu && form.hdTraCuu.trim()) doc.vn_einvoice_lookup_url = form.hdTraCuu.trim()
    doc.vn_einvoice_status = form.hdSo && form.hdSo.trim() ? 'Đã phát hành' : 'Chưa phát hành'
    // Người mua hàng (in trên hóa đơn — có thể khác tên đối tượng công nợ)
    if (form.nguoiMua && form.nguoiMua.trim()) doc.vn_buyer_name = form.nguoiMua.trim()
    if (form.muaCCCD && form.muaCCCD.trim()) doc.vn_buyer_id_card = form.muaCCCD.trim()
    if (form.muaSDT && form.muaSDT.trim()) doc.vn_buyer_phone = form.muaSDT.trim()
    if (form.san) doc.vn_marketplace = form.san
    if (form.shop) doc.vn_shop_name = form.shop
    if (form.soDon) doc.vn_external_order_no = form.soDon
    if (form.ngayGiao) doc.vn_delivery_success_date = toISO(form.ngayGiao)
  }
  saving.value = true
  try {
    if (mixedTax) {
      // Đa thuế suất: chỉ 1 dòng thuế 3331, ERPNext override theo item_tax_template mỗi dòng
      doc.taxes = [mixedTaxRow]
    } else if (singleTpl) {
      doc.taxes_and_charges = singleTpl.name
      doc.taxes = await taxesFromTemplate('Sales Taxes and Charges Template', singleTpl.name)
    }
    let saved = await insertDoc(doc)
    const name = saved.name
    form.soCT = name
    serverResult.value = {
      name,
      net_total: Number(saved.net_total) || 0,
      total_taxes: Number(saved.total_taxes_and_charges) || 0,
      grand_total: Number(saved.grand_total) || 0,
      payment: null,
      paymentError: ''
    }
    if (form.pay === 'ngay') {
      // Luồng 2 chứng từ: ghi sổ SI rồi tạo + ghi sổ Payment Entry đối trừ
      try {
        saved = await submitDoc(saved)
        const pe = await createInstantPayment({
          company: form.company,
          direction: 'receive',
          party: form.kh.trim(),
          amount: Number(saved.grand_total) || 0,
          method: form.payMethod,
          refDoctype: 'Sales Invoice',
          refName: name,
          outstanding: saved.outstanding_amount != null ? Number(saved.outstanding_amount) : null,
          postingDate: toISO(form.ngayHT)
        })
        serverResult.value.payment = pe.name
        toast(`Đã ghi sổ ${name} và thu tiền ${fmt(saved.grand_total)} — Phiếu thu ${pe.name}`, 'success')
      } catch (e) {
        serverResult.value.paymentError = e.message || 'lỗi không xác định'
        toast(`Đã cất ${name} nhưng chưa tạo được Phiếu thu: ${serverResult.value.paymentError}`, 'danger')
      }
    } else {
      toast(
        `Đã cất chứng từ bán hàng ${name}` +
          (form.kiemXuat ? ' — kiêm phiếu xuất kho' : '') +
          (form.kemHD ? ' và hóa đơn nháp' : ''),
        'success'
      )
    }
    emit('saved', name)
    return name
  } catch (e) {
    toast('Lỗi cất chứng từ: ' + (e.message || 'không xác định'), 'danger')
    return null
  } finally {
    saving.value = false
  }
}
async function saveMain() {
  await doSave()
}
async function saveThem() {
  menuOpen.value = null
  await doSave()
}
async function saveIn() {
  menuOpen.value = null
  const name = await doSave()
  if (name) window.open('/printview?doctype=Sales%20Invoice&name=' + encodeURIComponent(name) + '&format=' + encodeURIComponent('Hoa Don Ban Hang Noi Bo') + '&trigger_print=1', '_blank')
}
async function saveDong() {
  menuOpen.value = null
  const name = await doSave()
  if (name) emit('close')
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <a @click="goQuyTrinh" class="bh-bc" style="color:var(--muted);cursor:pointer;text-decoration:none">Bán hàng</a><span>/</span>
        <span style="color:var(--muted)">Chứng từ bán hàng</span><span>/</span>
        <span style="color:var(--text);font-weight:600">{{ form.soCT || 'Chứng từ mới' }}</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Nhập 1 lần — sinh đủ công nợ, phiếu xuất kho và hóa đơn</span>
      <span style="display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 10px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>NHÁP</span>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:1280px;margin:0 auto;padding:16px 24px 0">
        <!-- boot error: không giữ số design — báo lỗi + thử lại -->
        <div v-if="boot.state === 'error'" style="display:flex;align-items:center;gap:10px;background:var(--danger-soft);border:1px solid var(--danger);border-radius:10px;padding:10px 14px;margin-bottom:14px">
          <span style="flex:1;font-size:12.5px;color:var(--danger)">{{ boot.error }}</span>
          <button @click="init" style="height:28px;padding:0 12px;border:1px solid var(--danger);border-radius:7px;background:var(--surface);color:var(--danger);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
        </div>
        <div v-else-if="boot.state === 'loading'" style="display:flex;align-items:center;gap:8px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px 14px;margin-bottom:14px;font-size:12.5px;color:var(--muted)">
          <span class="bh-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
          Đang tải Kho và mẫu thuế GTGT của công ty…
        </div>

        <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px 16px;box-shadow:var(--shadow)">
          <div style="position:relative">
            <button @click="menuOpen = menuOpen === 'loai' ? null : 'loai'" class="bh-outline" style="display:flex;align-items:center;gap:8px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;font-weight:600;cursor:pointer">{{ form.loai }}<svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
            <div v-if="menuOpen === 'loai'" style="position:absolute;top:36px;left:0;width:270px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease">
              <button v-for="l in LOAI_OPTS" :key="l" @click="chonLoai(l)" class="bh-menuitem" :style="{ background: form.loai === l ? 'var(--primary-soft)' : 'transparent', fontWeight: form.loai === l ? 600 : 400 }" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left">{{ l }}</button>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:14px">
            <button @click="setPayChua" style="display:flex;align-items:center;gap:7px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text)">
              <span :style="{ borderColor: form.pay === 'chua' ? 'var(--primary)' : 'var(--border2)' }" style="width:16px;height:16px;border-radius:99px;border:1.5px solid var(--border2);display:grid;place-items:center"><span :style="{ background: form.pay === 'chua' ? 'var(--primary)' : 'transparent' }" style="width:8px;height:8px;border-radius:99px"></span></span>Chưa thu tiền
            </button>
            <button @click="setPayNgay" style="display:flex;align-items:center;gap:7px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text)">
              <span :style="{ borderColor: form.pay === 'ngay' ? 'var(--primary)' : 'var(--border2)' }" style="width:16px;height:16px;border-radius:99px;border:1.5px solid var(--border2);display:grid;place-items:center"><span :style="{ background: form.pay === 'ngay' ? 'var(--primary)' : 'transparent' }" style="width:8px;height:8px;border-radius:99px"></span></span>Thu tiền ngay
            </button>
            <div v-if="form.pay === 'ngay'" style="display:flex;background:var(--surface2);border:1px solid var(--border);border-radius:7px;padding:2px;gap:2px">
              <button @click="form.payMethod = 'tm'" :style="{ background: form.payMethod === 'tm' ? 'var(--surface)' : 'transparent', color: form.payMethod === 'tm' ? 'var(--primary)' : 'var(--muted)' }" style="height:24px;padding:0 10px;border:none;border-radius:5px;font-size:12px;font-weight:600;cursor:pointer">Tiền mặt</button>
              <button @click="form.payMethod = 'ck'" :style="{ background: form.payMethod === 'ck' ? 'var(--surface)' : 'transparent', color: form.payMethod === 'ck' ? 'var(--primary)' : 'var(--muted)' }" style="height:24px;padding:0 10px;border:none;border-radius:5px;font-size:12px;font-weight:600;cursor:pointer">Chuyển khoản</button>
            </div>
          </div>
          <div style="width:1px;height:22px;background:var(--border)"></div>
          <button @click="toggleXuat" style="display:flex;align-items:center;gap:8px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text)">
            <span :style="{ borderColor: form.kiemXuat ? 'var(--primary)' : 'var(--border2)', background: form.kiemXuat ? 'var(--primary)' : 'transparent' }" style="width:16px;height:16px;border-radius:4.5px;border:1.5px solid var(--border2);display:grid;place-items:center;color:#fff"><svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></span>
            Kiêm phiếu xuất kho
          </button>
          <button @click="toggleHD" style="display:flex;align-items:center;gap:8px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text)">
            <span :style="{ borderColor: form.kemHD ? 'var(--primary)' : 'var(--border2)', background: form.kemHD ? 'var(--primary)' : 'transparent' }" style="width:16px;height:16px;border-radius:4.5px;border:1.5px solid var(--border2);display:grid;place-items:center;color:#fff"><svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></span>
            Lập kèm hóa đơn
          </button>
          <div style="flex:1"></div>
          <button @click="applyPolicyPrices" :disabled="applyingPrice" class="bh-outline" title="Tra Item Price theo bảng giá của khách + áp Pricing Rule" style="display:flex;align-items:center;gap:7px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--primary);font-size:12.5px;font-weight:600;font-family:inherit;cursor:pointer">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5v15M6 5.5h6a2 2 0 010 4H8a2 2 0 000 4h6"></path></svg>
            {{ applyingPrice ? 'Đang lấy giá…' : 'Lấy giá theo chính sách' }}
          </button>
        </div>

        <div style="display:flex;align-items:center;gap:2px;margin-top:14px;border-bottom:1px solid var(--border)">
          <button v-for="t in tabs" :key="t.k" @click="form.tab = t.k" class="bh-tab" :style="{ borderBottom: '2px solid ' + (activeTab === t.k ? 'var(--primary)' : 'transparent'), color: activeTab === t.k ? 'var(--primary)' : 'var(--muted)', fontWeight: activeTab === t.k ? 600 : 500 }" style="height:38px;padding:0 14px;border:none;background:transparent;font-size:13px;cursor:pointer;display:flex;align-items:center;gap:7px">{{ t.label }}<span v-if="t.badge" style="font-size:10px;font-weight:700;color:var(--muted);background:var(--gray-soft);border-radius:99px;padding:2px 7px;letter-spacing:.04em">{{ t.badgeTxt }}</span></button>
          <div style="flex:1"></div>
          <span style="font-size:11px;color:var(--faint)">Backend: Sales Invoice + update_stock (ERPNext)</span>
        </div>

        <!-- Tab Chứng từ ghi nợ -->
        <SalesDebitTab v-if="activeTab === 'ghino'" :form="form" />
        <!-- Tab Phiếu xuất -->
        <SalesStockTab v-if="activeTab === 'xuat'" :form="form" :warehouses="warehouses" />
        <!-- Tab Hóa đơn -->
        <SalesEInvoiceTab v-if="activeTab === 'hoadon'" :form="form" />

        <!-- Kết quả server sau khi Cất: tổng có thuế THẬT từ ERPNext -->
        <div v-if="serverResult" style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-top:14px;background:var(--success-soft);border:1px solid var(--success);border-radius:10px;padding:10px 14px;font-size:12.5px;color:var(--text)">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--success)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
          <span><b style="font-weight:600">{{ serverResult.name }}</b> đã cất — server tính: tiền hàng <b style="font-variant-numeric:tabular-nums">{{ fmt(serverResult.net_total) }}</b> · thuế <b style="font-variant-numeric:tabular-nums">{{ fmt(serverResult.total_taxes) }}</b> · tổng thanh toán <b style="font-variant-numeric:tabular-nums;color:var(--success)">{{ fmt(serverResult.grand_total) }}</b></span>
          <span v-if="serverResult.payment">· Phiếu thu <b style="font-weight:600">{{ serverResult.payment }}</b> đã ghi sổ</span>
          <span v-else-if="serverResult.paymentError" style="color:var(--danger)">· Phiếu thu lỗi: {{ serverResult.paymentError }}</span>
        </div>
      </div>

      <div style="position:sticky;bottom:0;margin-top:16px;background:var(--surface);border-top:1px solid var(--border);box-shadow:0 -4px 16px -8px rgba(16,24,40,.1);z-index:20">
        <div style="max-width:1280px;margin:0 auto;padding:12px 24px;display:flex;align-items:center;gap:24px;flex-wrap:wrap;justify-content:flex-end">
          <div style="display:flex;gap:26px;align-items:baseline">
            <span style="font-size:12px;color:var(--muted)">Tổng tiền hàng <b style="display:block;font-size:15px;font-weight:600;color:var(--text);font-variant-numeric:tabular-nums;text-align:right">{{ fmt(tongHang) }}</b></span>
            <span v-if="Number(form.chietKhau) > 0" style="font-size:12px;color:var(--muted)">Chiết khấu <b style="display:block;font-size:15px;font-weight:600;color:var(--danger);font-variant-numeric:tabular-nums;text-align:right">−{{ fmt(Number(form.chietKhau)) }}</b></span>
            <span style="font-size:12px;color:var(--muted)">Thuế GTGT <b style="display:block;font-size:15px;font-weight:600;color:var(--text);font-variant-numeric:tabular-nums;text-align:right">{{ fmt(tongThue) }}</b></span>
            <span style="font-size:12px;color:var(--muted)">Tổng thanh toán <b style="display:block;font-size:24px;font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;letter-spacing:-.02em;text-align:right">{{ fmt(tongThanhToan) }}</b></span>
          </div>
          <div style="display:flex;align-items:center;gap:8px">
            <button @click="huy" class="bh-outline" style="height:36px;padding:0 16px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:500;cursor:pointer">Hủy</button>
            <div style="position:relative;display:flex">
              <button @click="saveMain" :disabled="saving" title="Ctrl+S" class="bh-primary" style="height:36px;padding:0 18px;border:none;border-radius:8px 0 0 8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer">{{ saving ? 'Đang cất…' : 'Cất' }}</button>
              <button @click="menuOpen = menuOpen === 'save' ? null : 'save'" class="bh-primary" style="display:grid;place-items:center;width:28px;height:36px;border:none;border-left:1px solid rgba(255,255,255,.28);border-radius:0 8px 8px 0;background:var(--primary);color:#fff;cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
              <div v-if="menuOpen === 'save'" style="position:absolute;bottom:42px;right:0;width:190px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease">
                <button @click="saveThem" class="bh-menuitem" style="display:block;width:100%;padding:8px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500">Cất và Thêm</button>
                <button @click="saveIn" class="bh-menuitem" style="display:block;width:100%;padding:8px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500">Cất và In</button>
                <button @click="saveDong" class="bh-menuitem" style="display:block;width:100%;padding:8px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left;font-weight:500">Cất và Đóng</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bh-bc:hover { color: var(--primary); }
.bh-outline:hover { border-color: var(--border2); }
.bh-menuitem:hover { background: var(--surface2); }
.bh-tab:hover { color: var(--text); }
.bh-primary:hover { background: var(--primary-h); }
.bh-primary:disabled { opacity: 0.7; cursor: default; }
.bh-spin { animation: bhSpin 0.8s linear infinite; }
@keyframes bhSpin { to { transform: rotate(360deg); } }
</style>
