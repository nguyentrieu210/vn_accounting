<script setup>
// 14 Chứng từ mua hàng gộp — port pixel-faithful từ design dòng 1993-2213
// WIRE THẬT: Cất -> insertDoc('Purchase Invoice') + taxes từ Purchase Taxes and Charges Template thật;
// "Thanh toán ngay" -> ghi sổ PI rồi tạo + ghi sổ Payment Entry (Pay) đối trừ (2 chứng từ);
// Kho thật getList('Warehouse'); tổng tiền hiển thị từ server sau khi Cất.
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { insertDoc, submitDoc, toast } from '../../api.js'
import PurchaseDebitTab from './PurchaseDebitTab.vue'
import PurchaseStockTab from './PurchaseStockTab.vue'
import PurchaseEInvoiceTab from './PurchaseEInvoiceTab.vue'
import {
  fmt, parseDigits, toISO, todayDMY, addDaysDMY, resolveCompany,
  loadWarehouses, loadTaxTemplates, loadItemTaxTemplates, templateForRate, taxesFromTemplate,
  createInstantPayment, fetchImportDutyAccounts, createImportVatJe
} from './purchaseUtils.js'

const props = defineProps({
  // Prefill khi "Nhân bản": doc Purchase Invoice gốc (getDoc). Chỉ chép dữ liệu nhập,
  // KHÔNG chép số chứng từ/số HĐ NCC/mã tra cứu — tạo bản NHÁP mới (tránh trùng bill_no).
  prefill: { type: Object, default: null }
})
const emit = defineEmits(['close', 'saved'])
const router = useRouter()

// Dropdown loại mua hàng (design dòng 2011-2016; nhãn tĩnh hợp lệ)
const LOAI_OPTS = ['1. Mua hàng hóa trong nước', '2. Mua hàng nhập khẩu', '3. Mua dịch vụ', '4. Mua hàng có hóa đơn sau']
// Cờ loại theo nhãn — dùng thay so sánh chuỗi rải rác (khớp tiền tố số cho bền)
const isNhapKhau = (l) => String(l || '').startsWith('2.')
const isDichVu = (l) => String(l || '').startsWith('3.')
const isHoaDonSau = (l) => String(l || '').startsWith('4.')

const form = reactive({
  loai: '1. Mua hàng hóa trong nước',
  loaiTruoc: '1. Mua hàng hóa trong nước', // loại trước đó — khôi phục kiêm nhập khi rời "Dịch vụ"
  pay: 'chua', // 'chua' | 'ngay'
  payMethod: 'tm', // 'tm' | 'ck' (UNC)
  kiemNhap: true,
  kemHD: true,
  tab: 'ct',
  company: '',
  ncc: '',
  nccTen: '',
  nccMst: '',
  soCT: '',
  dienGiai: '',
  ngayHT: todayDMY(),
  hanTT: addDaysDMY(todayDMY(), 30),
  soPhieuNhap: '',
  khoNhap: '',
  ngayNhap: todayDMY(),
  hdMauSo: '1',
  hdKyHieu: '',
  hdSo: '',
  hdNgay: todayDMY(),
  hdMaTC: '',
  thueNK: 0, // Thuế nhập khẩu (số tiền) — chỉ dùng khi loại "2. Mua hàng nhập khẩu"
  vatNKSuat: 8, // %VAT hàng NK để tự tính GTGT hàng NK trên (giá + thuế NK)
  thueGTGTNK: 0, // GTGT hàng nhập khẩu (số tiền) — nộp ở hải quan, ghi JE Nợ 1331/Có 33312
  vatNKTuTinh: true, // true = tự tính GTGT hàng NK = %VAT × (tiền hàng + thuế NK)
  chietKhau: 0, // Chiết khấu thương mại mức HÓA ĐƠN (số tiền) — giảm giá tính thuế
  defaultWarehouse: '',
  rows: [{ ma: '', ten: '', kho: '', sl: 1, gia: 0, vat: 8 }]
})

const menuOpen = ref(null) // 'loai' | 'save' | null
const saving = ref(false)

const boot = reactive({ state: 'loading', error: '' })
const warehouses = ref([])
const taxTemplates = ref([])
const itemTaxTemplates = ref([]) // đa thuế suất: Item Tax Template theo từng dòng
const serverResult = ref(null)
// TK thuế cho mua NK — nạp lười khi chọn loại "2. Nhập khẩu"
// account = TK 3333 (thuế NK); vatPayable = TK 33312, inputVat = TK 1331 (cho JE GTGT hàng NK)
const importDuty = reactive({ account: '', vatPayable: '', inputVat: '', fallback: false, loaded: false, loading: false, error: '' })

// Cờ loại giao dịch (reactive) — dùng cho UI ẩn/hiện + nhánh doSave
const laDichVu = computed(() => isDichVu(form.loai))
const laNhapKhau = computed(() => isNhapKhau(form.loai))
const laHoaDonSau = computed(() => isHoaDonSau(form.loai))

async function init() {
  boot.state = 'loading'
  boot.error = ''
  try {
    form.company = await resolveCompany()
    if (!form.company) throw new Error('Chưa có Công ty nào trên hệ thống')
    const [whs, tpls, itpls] = await Promise.all([
      loadWarehouses(form.company),
      loadTaxTemplates('Purchase Taxes and Charges Template', form.company),
      loadItemTaxTemplates(form.company)
    ])
    warehouses.value = whs || []
    taxTemplates.value = tpls || []
    itemTaxTemplates.value = itpls || []
    form.defaultWarehouse = warehouses.value.length ? warehouses.value[0].name : ''
    form.khoNhap = form.defaultWarehouse
    if (props.prefill) hydrateFromDoc(props.prefill)
    form.rows.forEach((r) => { if (!r.kho) r.kho = form.defaultWarehouse })
    boot.state = 'ready'
  } catch (e) {
    boot.state = 'error'
    boot.error = 'Không tải được Kho / mẫu thuế của công ty: ' + (e.message || 'lỗi không xác định')
  }
}
// Nhân bản: chép dữ liệu nhập từ doc gốc sang form NHÁP mới.
// KHÔNG chép: name/soCT, và số hóa đơn NCC/bill_no/mã tra cứu (unique — tránh trùng).
function hydrateFromDoc(doc) {
  form.company = doc.company || form.company
  form.ncc = doc.supplier || ''
  form.nccTen = doc.supplier_name || ''
  form.dienGiai = doc.remarks || ''
  form.kiemNhap = Number(doc.update_stock) === 1
  // Chiết khấu mức hóa đơn (chép nếu doc gốc áp trên Net Total)
  if (doc.apply_discount_on === 'Net Total' && Number(doc.discount_amount) > 0) {
    form.chietKhau = Number(doc.discount_amount)
  }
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
  // Meta HĐĐT đầu vào: chép mẫu số/ký hiệu, KHÔNG chép số HĐ/mã tra cứu (unique bill_no)
  form.kemHD = !!(doc.vn_einvoice_form_no || doc.vn_einvoice_serial)
  if (doc.vn_einvoice_form_no) form.hdMauSo = doc.vn_einvoice_form_no
  if (doc.vn_einvoice_serial) form.hdKyHieu = doc.vn_einvoice_serial
}

onMounted(init)

const tabs = computed(() => {
  const t = [{ k: 'ct', label: 'Chứng từ mua hàng', badge: false, badgeTxt: '' }]
  if (form.kiemNhap) t.push({ k: 'nhap', label: 'Phiếu nhập', badge: false, badgeTxt: '' })
  if (form.kemHD) t.push({ k: 'hoadon', label: 'Hóa đơn đầu vào', badge: true, badgeTxt: 'NHẬP TAY' })
  return t
})
const activeTab = computed(() => (tabs.value.some((t) => t.k === form.tab) ? form.tab : 'ct'))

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

// GTGT hàng nhập khẩu: tính trên (giá + thuế NK) — cơ sở tính thuế GTGT ở khâu hải quan.
// Tự tính = %VAT × (tiền hàng − chiết khấu + thuế NK); hoặc dùng số nhập tay khi tắt tự tính.
// LƯU Ý: đây KHÔNG phải GTGT nội địa (đã có ở dòng thuế 1331 của PI) — mà là khoản nộp
// riêng ở hải quan, sẽ ghi Journal Entry Nợ 1331 / Có 33312 sau khi ghi sổ PI.
const gtgtNKCoSo = computed(() => Math.max(0, tongHang.value - (Number(form.chietKhau) || 0)) + (Number(form.thueNK) || 0))
const gtgtNKAmount = computed(() => {
  if (!laNhapKhau.value) return 0
  if (form.vatNKTuTinh) return Math.round((gtgtNKCoSo.value * (Number(form.vatNKSuat) || 0)) / 100)
  return Math.max(0, Number(form.thueGTGTNK) || 0)
})

// Nạp TK thuế nhập khẩu (3333) của company khi cần — lười, chỉ 1 lần.
async function ensureImportDutyAccount() {
  if (importDuty.loaded || importDuty.loading) return
  importDuty.loading = true
  importDuty.error = ''
  try {
    const res = await fetchImportDutyAccounts(form.company)
    importDuty.account = (res && res.import_duty_account) || ''
    importDuty.vatPayable = (res && res.import_vat_payable_account) || '' // 33312
    importDuty.inputVat = (res && res.input_vat_account) || '' // 1331
    importDuty.fallback = !!(res && res.import_duty_fallback)
    importDuty.loaded = true
    if (!importDuty.account) {
      importDuty.error = 'Công ty chưa có tài khoản thuế (Tax) — không lắp được thuế nhập khẩu'
    } else if (importDuty.fallback) {
      toast('Không thấy TK 3333 "Thuế xuất, nhập khẩu" — tạm dùng ' + importDuty.account + ', hãy kiểm tra lại', 'warning')
    }
    // GTGT hàng NK cần 33312 (Có) + 1331 (Nợ) để ghi Journal Entry riêng ở hải quan.
    if (!importDuty.vatPayable || !importDuty.inputVat) {
      toast('Thiếu TK 33312 (GTGT hàng NK phải nộp) hoặc 1331 (khấu trừ) — không ghi được GTGT hàng nhập khẩu', 'warning')
    }
  } catch (e) {
    importDuty.error = e.message || 'lỗi tra tài khoản thuế nhập khẩu'
    toast('Không tra được tài khoản thuế nhập khẩu: ' + importDuty.error, 'danger')
  } finally {
    importDuty.loading = false
  }
}

function chonLoai(l) {
  form.loai = l
  menuOpen.value = null
  // '3. Mua dịch vụ' — KHÔNG kiêm nhập kho (dịch vụ không có tồn kho): tự tắt.
  if (isDichVu(l)) {
    if (form.kiemNhap) {
      form.kiemNhap = false
      if (form.tab === 'nhap') form.tab = 'ct'
    }
  } else if (form.loaiTruoc && isDichVu(form.loaiTruoc) && !form.kiemNhap) {
    // Rời khỏi dịch vụ → bật lại kiêm nhập mặc định cho hàng hóa
    form.kiemNhap = true
  }
  // '2. Nhập khẩu' — nạp TK thuế NK (3333) + 33312/1331 để lắp thuế NK và ghi GTGT hàng NK khi Cất
  if (isNhapKhau(l)) ensureImportDutyAccount()
  else { form.thueNK = 0; form.thueGTGTNK = 0 }
  form.loaiTruoc = l
}
function setPayChua() {
  form.pay = 'chua'
}
function setPayNgay() {
  form.pay = 'ngay'
  toast('Thanh toán ngay — ghi sổ chứng từ và tạo Phiếu chi thật khi Cất', 'info')
}
function toggleNhap() {
  form.kiemNhap = !form.kiemNhap
  if (!form.kiemNhap && form.tab === 'nhap') form.tab = 'ct'
  toast(form.kiemNhap ? 'Đã bật tab Phiếu nhập — kiêm phiếu nhập kho' : 'Đã tắt kiêm phiếu nhập', 'info')
}
function toggleHD() {
  form.kemHD = !form.kemHD
  if (!form.kemHD && form.tab === 'hoadon') form.tab = 'ct'
  toast(form.kemHD ? 'Đã bật tab Hóa đơn đầu vào' : 'Đã tắt nhận kèm hóa đơn', 'info')
}
function goQuyTrinh() {
  router.push('/quy-trinh/mua-hang')
}
function huy() {
  emit('close')
}

async function doSave() {
  if (boot.state === 'error') {
    toast('Chưa tải được Kho / mẫu thuế — bấm "Thử lại" ở đầu form trước khi Cất', 'warning')
    return null
  }
  if (boot.state === 'loading') {
    toast('Đang tải danh mục Kho / mẫu thuế — chờ trong giây lát', 'info')
    return null
  }
  if (!form.ncc.trim()) {
    toast('Chưa nhập mã nhà cung cấp', 'warning')
    return null
  }
  // Giữ dòng hàng và %VAT của nó song hành (cùng chỉ số) để gắn thuế theo dòng
  const taxableRows = form.rows.filter((r) => r.ma && r.ma.trim())
  const items = taxableRows.map((r) => {
    const it = { item_code: r.ma.trim(), qty: r.sl, rate: r.gia }
    if (form.kiemNhap) it.warehouse = r.kho || form.defaultWarehouse
    return it
  })
  if (!items.length) {
    toast('Chứng từ chưa có dòng hàng hóa nào', 'warning')
    return null
  }
  if (form.kiemNhap && items.some((it) => !it.warehouse)) {
    toast('Công ty chưa có Kho — tạo Kho trong Danh mục trước khi kiêm phiếu nhập', 'warning')
    return null
  }
  // %VAT -> gắn thuế:
  //  - 1 thuế suất  : Purchase Taxes and Charges Template thật (giữ nguyên).
  //  - đa thuế suất : item_tax_template theo TỪNG DÒNG + 1 dòng thuế 1331 đầu vào
  //    (ERPNext tính khấu trừ theo mặt hàng — như MISA, không tách chứng từ).
  const rates = [...new Set(taxableRows.map((r) => Number(r.vat) || 0))]
  const mixedTax = rates.length > 1
  let singleTpl = null
  let mixedTaxRow = null
  if (!mixedTax) {
    const vatRate = rates[0] || 0
    singleTpl = templateForRate(taxTemplates.value, vatRate)
    if (vatRate > 0 && !singleTpl) {
      toast(`Không có mẫu "Thuế GTGT đầu vào ${vatRate}%" cho công ty — kiểm tra thiết lập thuế`, 'danger')
      return null
    }
  } else {
    const missing = rates.find((rt) => !templateForRate(itemTaxTemplates.value, rt))
    if (missing != null) {
      toast(`Thiếu Item Tax Template cho thuế suất ${missing}% — kiểm tra thiết lập thuế`, 'danger')
      return null
    }
    // Lấy nguyên dòng thuế đầu vào (TK 1331, category/add_deduct đúng) từ 1 mẫu bất kỳ
    // có thuế suất > 0, rồi override rate; item_tax_template ở mỗi dòng sẽ ghi đè theo mặt hàng.
    const posRates = rates.filter((r) => r > 0)
    const ptpl = (posRates.length && templateForRate(taxTemplates.value, Math.max(...posRates)))
      || (taxTemplates.value || []).find((t) => t.rate)
    if (!ptpl) {
      toast('Không có mẫu thuế GTGT đầu vào để lấy tài khoản 133 — kiểm tra thiết lập thuế', 'danger')
      return null
    }
    const ptplTaxes = await taxesFromTemplate('Purchase Taxes and Charges Template', ptpl.name)
    if (!ptplTaxes.length || !ptplTaxes[0].account_head) {
      toast('Mẫu thuế GTGT đầu vào thiếu tài khoản 133 — kiểm tra thiết lập thuế', 'danger')
      return null
    }
    mixedTaxRow = { ...ptplTaxes[0], rate: Math.max(...posRates), description: 'Thuế GTGT đầu vào (đa thuế suất theo mặt hàng)' }
    items.forEach((it, i) => {
      const itt = templateForRate(itemTaxTemplates.value, Number(taxableRows[i].vat) || 0)
      if (itt) it.item_tax_template = itt.name
    })
  }

  // '2. Nhập khẩu': cần TK thuế NK để lắp dòng thuế — bảo đảm đã nạp trước khi Cất
  if (laNhapKhau.value) {
    await ensureImportDutyAccount()
    if (Number(form.thueNK) > 0 && !importDuty.account) {
      toast('Chưa có tài khoản thuế nhập khẩu (3333) cho công ty — không ghi được thuế NK', 'danger')
      return null
    }
  }

  // '4. Mua hàng có hóa đơn sau': đánh dấu chờ hóa đơn vào diễn giải (bill_no để
  // trống hợp lệ — không bắt buộc số HĐ NCC; ERPNext không reqd bill_no).
  let remarks = form.dienGiai
  if (laHoaDonSau.value) {
    const ghiChu = '[Chờ hóa đơn NCC]'
    remarks = remarks ? `${remarks} — ${ghiChu}` : ghiChu
  }

  const doc = {
    doctype: 'Purchase Invoice',
    company: form.company,
    supplier: form.ncc.trim(),
    set_posting_time: 1,
    posting_date: toISO(form.ngayHT),
    due_date: toISO(form.hanTT),
    update_stock: form.kiemNhap ? 1 : 0,
    remarks,
    items
  }
  // Chiết khấu thương mại mức HÓA ĐƠN: giảm trên Net Total ⇒ thuế GTGT đầu vào (1331)
  // tính trên giá ĐÃ TRỪ chiết khấu; giá trị hàng nhập kho / công nợ 331 giảm tương ứng.
  const chietKhau = Number(form.chietKhau) || 0
  if (chietKhau > 0) {
    doc.apply_discount_on = 'Net Total'
    doc.discount_amount = chietKhau
  }
  // '4. Hóa đơn sau': KHÔNG gắn bill_no/bill_date (để trống hợp lệ — chờ HĐ NCC).
  // Ngay cả khi bật "Nhận kèm hóa đơn", nếu chưa có số HĐ thì phần dưới cũng bỏ qua.
  if (form.kemHD) {
    // Custom fields Purchase Invoice từ vn_accounting/setup/fields_buy_sell.py
    doc.vn_einvoice_form_no = form.hdMauSo
    doc.vn_einvoice_serial = form.hdKyHieu
    if (form.hdSo) {
      doc.vn_einvoice_number = form.hdSo
      // ERPNext yêu cầu bill_no/bill_date khi có hóa đơn NCC (chống trùng)
      doc.bill_no = form.hdSo
    }
    if (form.hdNgay) {
      doc.vn_einvoice_date = toISO(form.hdNgay)
      doc.bill_date = toISO(form.hdNgay)
    }
    if (form.hdMaTC) doc.vn_einvoice_lookup_code = form.hdMaTC
  }
  saving.value = true
  try {
    if (mixedTax) {
      doc.taxes = [mixedTaxRow]
    } else if (singleTpl) {
      doc.taxes_and_charges = singleTpl.name
      doc.taxes = await taxesFromTemplate('Purchase Taxes and Charges Template', singleTpl.name)
    }
    // '2. Nhập khẩu': thuế nhập khẩu = dòng thuế "Valuation" (cộng vào giá trị hàng
    // nhập kho: Nợ 152/156 / Có 3333), KHÔNG cộng vào công nợ NCC 331.
    if (laNhapKhau.value && Number(form.thueNK) > 0 && importDuty.account) {
      if (!Array.isArray(doc.taxes)) doc.taxes = []
      doc.taxes.push({
        category: 'Valuation',
        add_deduct_tax: 'Add',
        charge_type: 'Actual',
        account_head: importDuty.account,
        rate: 0,
        tax_amount: Number(form.thueNK),
        description: 'Thuế nhập khẩu (TK 3333)'
      })
    }
    let saved = await insertDoc(doc)
    const name = saved.name
    form.soCT = name
    serverResult.value = {
      name,
      net_total: Number(saved.net_total) || 0,
      total_taxes: Number(saved.total_taxes_and_charges) || 0,
      grand_total: Number(saved.grand_total) || 0,
      posted: false,
      payment: null,
      paymentError: '',
      importVatJe: null, // JE GTGT hàng NK (Nợ 1331/Có 33312)
      importVat: 0,
      importVatError: ''
    }
    // Ghi sổ ngay như MISA (Cất = ghi sổ): submit Purchase Invoice → phát sinh
    // GL Entry (công nợ 331 / thuế 1331 / chi phí-tồn kho) + Stock Ledger nếu kiêm nhập.
    // Nếu submit lỗi (thiếu kho, khóa sổ...) giữ bản NHÁP đã cất và báo rõ để ghi sổ lại.
    try {
      saved = await submitDoc(saved)
      serverResult.value.posted = true
      serverResult.value.net_total = Number(saved.net_total) || serverResult.value.net_total
      serverResult.value.total_taxes = Number(saved.total_taxes_and_charges) || serverResult.value.total_taxes
      serverResult.value.grand_total = Number(saved.grand_total) || serverResult.value.grand_total
    } catch (e) {
      toast(`Đã cất nháp ${name} nhưng GHI SỔ lỗi: ${e.message || 'không xác định'} — kiểm tra rồi ghi sổ lại`, 'danger')
      emit('saved', name)
      return name
    }
    // '2. Nhập khẩu' + có GTGT hàng NK: sau khi PI đã ghi sổ, tạo Journal Entry riêng
    // Nợ 1331 / Có 33312 cho khoản GTGT nộp ở HẢI QUAN (không qua công nợ NCC 331).
    // PI đã submit thành công dù bước này lỗi — chỉ cảnh báo để hạch toán bù, không rollback PI.
    if (laNhapKhau.value && gtgtNKAmount.value > 0) {
      if (!importDuty.vatPayable || !importDuty.inputVat) {
        serverResult.value.importVatError = 'Thiếu TK 33312/1331 — chưa ghi được GTGT hàng NK'
        toast(`Đã ghi sổ ${name} nhưng chưa ghi GTGT hàng NK: thiếu TK 33312/1331`, 'danger')
      } else {
        try {
          const je = await createImportVatJe(form.company, name, gtgtNKAmount.value, toISO(form.ngayHT))
          serverResult.value.importVatJe = je.name
          serverResult.value.importVat = Number(je.vat_amount) || gtgtNKAmount.value
          toast(`Đã ghi GTGT hàng NK ${fmt(gtgtNKAmount.value)} — Nợ 1331/Có 33312 (${je.name})`, 'success')
        } catch (e) {
          serverResult.value.importVatError = e.message || 'lỗi không xác định'
          toast(`Đã ghi sổ ${name} nhưng chưa ghi GTGT hàng NK: ${serverResult.value.importVatError}`, 'danger')
        }
      }
    }
    if (form.pay === 'ngay') {
      try {
        const pe = await createInstantPayment({
          company: form.company,
          direction: 'pay',
          party: form.ncc.trim(),
          amount: Number(saved.grand_total) || 0,
          method: form.payMethod,
          refDoctype: 'Purchase Invoice',
          refName: name,
          outstanding: saved.outstanding_amount != null ? Number(saved.outstanding_amount) : null,
          postingDate: toISO(form.ngayHT)
        })
        serverResult.value.payment = pe.name
        toast(`Đã ghi sổ ${name} và chi tiền ${fmt(saved.grand_total)} — Phiếu chi ${pe.name}`, 'success')
      } catch (e) {
        serverResult.value.paymentError = e.message || 'lỗi không xác định'
        toast(`Đã cất ${name} nhưng chưa tạo được Phiếu chi: ${serverResult.value.paymentError}`, 'danger')
      }
    } else {
      toast(
        `Đã ghi sổ chứng từ mua hàng ${name}` +
          (form.kiemNhap ? ' — kiêm phiếu nhập kho' : '') +
          (form.kemHD ? ' và hóa đơn đầu vào' : ''),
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
  if (name) window.open('/printview?doctype=Purchase%20Invoice&name=' + encodeURIComponent(name), '_blank')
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
        <a @click="goQuyTrinh" class="bh-bc" style="color:var(--muted);cursor:pointer;text-decoration:none">Mua hàng</a><span>/</span>
        <span style="color:var(--muted)">Chứng từ mua hàng</span><span>/</span>
        <span style="color:var(--text);font-weight:600">{{ form.soCT || 'Chứng từ mới' }}</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Nhập 1 lần — sinh đủ công nợ NCC, phiếu nhập kho và hóa đơn đầu vào</span>
      <span v-if="serverResult && serverResult.posted" style="display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 10px;border-radius:99px;background:var(--success-soft);color:var(--success);font-size:11px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>ĐÃ GHI SỔ</span>
      <span v-else style="display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 10px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>NHÁP</span>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:1280px;margin:0 auto;padding:16px 24px 0">
        <div v-if="boot.state === 'error'" style="display:flex;align-items:center;gap:10px;background:var(--danger-soft);border:1px solid var(--danger);border-radius:10px;padding:10px 14px;margin-bottom:14px">
          <span style="flex:1;font-size:12.5px;color:var(--danger)">{{ boot.error }}</span>
          <button @click="init" style="height:28px;padding:0 12px;border:1px solid var(--danger);border-radius:7px;background:var(--surface);color:var(--danger);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
        </div>
        <div v-else-if="boot.state === 'loading'" style="display:flex;align-items:center;gap:8px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px 14px;margin-bottom:14px;font-size:12.5px;color:var(--muted)">
          <span class="bh-spin" style="width:13px;height:13px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
          Đang tải Kho và mẫu thuế GTGT đầu vào của công ty…
        </div>

        <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px 16px;box-shadow:var(--shadow)">
          <div style="position:relative">
            <button @click="menuOpen = menuOpen === 'loai' ? null : 'loai'" class="bh-outline" style="display:flex;align-items:center;gap:8px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;font-weight:600;cursor:pointer;white-space:nowrap">{{ form.loai }}<svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
            <div v-if="menuOpen === 'loai'" style="position:absolute;top:36px;left:0;width:300px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease">
              <button v-for="l in LOAI_OPTS" :key="l" @click="chonLoai(l)" class="bh-menuitem" :style="{ background: form.loai === l ? 'var(--primary-soft)' : 'transparent', fontWeight: form.loai === l ? 600 : 400 }" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left">{{ l }}</button>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:14px">
            <button @click="setPayChua" style="display:flex;align-items:center;gap:7px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text);white-space:nowrap">
              <span :style="{ borderColor: form.pay === 'chua' ? 'var(--primary)' : 'var(--border2)' }" style="width:16px;height:16px;border-radius:99px;border:1.5px solid var(--border2);display:grid;place-items:center"><span :style="{ background: form.pay === 'chua' ? 'var(--primary)' : 'transparent' }" style="width:8px;height:8px;border-radius:99px"></span></span>Chưa thanh toán
            </button>
            <button @click="setPayNgay" style="display:flex;align-items:center;gap:7px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text);white-space:nowrap">
              <span :style="{ borderColor: form.pay === 'ngay' ? 'var(--primary)' : 'var(--border2)' }" style="width:16px;height:16px;border-radius:99px;border:1.5px solid var(--border2);display:grid;place-items:center"><span :style="{ background: form.pay === 'ngay' ? 'var(--primary)' : 'transparent' }" style="width:8px;height:8px;border-radius:99px"></span></span>Thanh toán ngay
            </button>
            <div v-if="form.pay === 'ngay'" style="display:flex;background:var(--surface2);border:1px solid var(--border);border-radius:7px;padding:2px;gap:2px">
              <button @click="form.payMethod = 'tm'" :style="{ background: form.payMethod === 'tm' ? 'var(--surface)' : 'transparent', color: form.payMethod === 'tm' ? 'var(--primary)' : 'var(--muted)' }" style="height:24px;padding:0 10px;border:none;border-radius:5px;font-size:12px;font-weight:600;cursor:pointer">Tiền mặt</button>
              <button @click="form.payMethod = 'ck'" :style="{ background: form.payMethod === 'ck' ? 'var(--surface)' : 'transparent', color: form.payMethod === 'ck' ? 'var(--primary)' : 'var(--muted)' }" style="height:24px;padding:0 10px;border:none;border-radius:5px;font-size:12px;font-weight:600;cursor:pointer">UNC</button>
            </div>
          </div>
          <div style="width:1px;height:22px;background:var(--border)"></div>
          <button @click="toggleNhap" style="display:flex;align-items:center;gap:8px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text);white-space:nowrap">
            <span :style="{ borderColor: form.kiemNhap ? 'var(--primary)' : 'var(--border2)', background: form.kiemNhap ? 'var(--primary)' : 'transparent' }" style="width:16px;height:16px;border-radius:4.5px;border:1.5px solid var(--border2);display:grid;place-items:center;color:#fff"><svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></span>
            Kiêm phiếu nhập kho
          </button>
          <button @click="toggleHD" style="display:flex;align-items:center;gap:8px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit;font-size:13px;color:var(--text);white-space:nowrap">
            <span :style="{ borderColor: form.kemHD ? 'var(--primary)' : 'var(--border2)', background: form.kemHD ? 'var(--primary)' : 'transparent' }" style="width:16px;height:16px;border-radius:4.5px;border:1.5px solid var(--border2);display:grid;place-items:center;color:#fff"><svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></span>
            Nhận kèm hóa đơn
          </button>
          <!-- '2. Nhập khẩu': nhập thuế nhập khẩu (cộng vào giá trị hàng nhập kho, Có 3333) -->
          <label v-if="laNhapKhau" style="display:flex;align-items:center;gap:7px;font-size:13px;color:var(--text);white-space:nowrap">
            <span style="color:var(--muted)">Thuế nhập khẩu</span>
            <input v-model.number="form.thueNK" type="number" min="0" step="any" placeholder="0" style="width:130px;height:30px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;font-family:inherit;outline:none">
          </label>
          <!-- '2. Nhập khẩu': GTGT hàng NK (nộp ở HẢI QUAN) — ghi JE riêng Nợ 1331/Có 33312, KHÔNG qua công nợ NCC 331 -->
          <div v-if="laNhapKhau" style="display:flex;align-items:center;gap:7px;font-size:13px;color:var(--text);white-space:nowrap">
            <span style="color:var(--muted)">Thuế GTGT hàng NK</span>
            <label style="display:flex;align-items:center;gap:5px;cursor:pointer" title="Tự tính = %VAT × (tiền hàng − chiết khấu + thuế NK)">
              <span :style="{ borderColor: form.vatNKTuTinh ? 'var(--primary)' : 'var(--border2)', background: form.vatNKTuTinh ? 'var(--primary)' : 'transparent' }" style="width:15px;height:15px;border-radius:4px;border:1.5px solid var(--border2);display:grid;place-items:center;color:#fff" @click="form.vatNKTuTinh = !form.vatNKTuTinh"><svg v-if="form.vatNKTuTinh" viewBox="0 0 20 20" width="10" height="10" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></span>
              <span style="color:var(--faint);font-size:12px" @click="form.vatNKTuTinh = !form.vatNKTuTinh">tự tính</span>
            </label>
            <template v-if="form.vatNKTuTinh">
              <input v-model.number="form.vatNKSuat" type="number" min="0" step="any" style="width:56px;height:30px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;font-family:inherit;outline:none">
              <span style="color:var(--faint);font-size:12px">%</span>
              <b style="font-variant-numeric:tabular-nums;min-width:90px;text-align:right">{{ fmt(gtgtNKAmount) }}</b>
            </template>
            <input v-else v-model.number="form.thueGTGTNK" type="number" min="0" step="any" placeholder="0" style="width:130px;height:30px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;font-family:inherit;outline:none">
          </div>
        </div>

        <div style="display:flex;align-items:center;gap:2px;margin-top:14px;border-bottom:1px solid var(--border)">
          <button v-for="t in tabs" :key="t.k" @click="form.tab = t.k" class="bh-tab" :style="{ borderBottom: '2px solid ' + (activeTab === t.k ? 'var(--primary)' : 'transparent'), color: activeTab === t.k ? 'var(--primary)' : 'var(--muted)', fontWeight: activeTab === t.k ? 600 : 500 }" style="height:38px;padding:0 14px;border:none;background:transparent;font-size:13px;cursor:pointer;display:flex;align-items:center;gap:7px;white-space:nowrap">{{ t.label }}<span v-if="t.badge" style="font-size:10px;font-weight:700;color:var(--primary);background:var(--primary-soft);border-radius:99px;padding:2px 7px;letter-spacing:.04em">{{ t.badgeTxt }}</span></button>
          <div style="flex:1"></div>
          <span style="font-size:11px;color:var(--faint)">Backend: Purchase Invoice + update_stock (ERPNext)</span>
        </div>

        <PurchaseDebitTab v-if="activeTab === 'ct'" :form="form" />
        <PurchaseStockTab v-if="activeTab === 'nhap'" :form="form" :warehouses="warehouses" />
        <PurchaseEInvoiceTab v-if="activeTab === 'hoadon'" :form="form" />

        <div v-if="serverResult" style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-top:14px;background:var(--success-soft);border:1px solid var(--success);border-radius:10px;padding:10px 14px;font-size:12.5px;color:var(--text)">
          <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--success)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
          <span><b style="font-weight:600">{{ serverResult.name }}</b> đã cất — server tính: tiền hàng <b style="font-variant-numeric:tabular-nums">{{ fmt(serverResult.net_total) }}</b> · thuế được khấu trừ <b style="font-variant-numeric:tabular-nums">{{ fmt(serverResult.total_taxes) }}</b> · tổng thanh toán <b style="font-variant-numeric:tabular-nums;color:var(--success)">{{ fmt(serverResult.grand_total) }}</b></span>
          <span v-if="serverResult.importVatJe">· GTGT hàng NK <b style="font-variant-numeric:tabular-nums">{{ fmt(serverResult.importVat) }}</b> — Nợ 1331/Có 33312 (<b style="font-weight:600">{{ serverResult.importVatJe }}</b>)</span>
          <span v-else-if="serverResult.importVatError" style="color:var(--danger)">· GTGT hàng NK lỗi: {{ serverResult.importVatError }}</span>
          <span v-if="serverResult.payment">· Phiếu chi <b style="font-weight:600">{{ serverResult.payment }}</b> đã ghi sổ</span>
          <span v-else-if="serverResult.paymentError" style="color:var(--danger)">· Phiếu chi lỗi: {{ serverResult.paymentError }}</span>
        </div>
      </div>

      <div style="position:sticky;bottom:0;margin-top:16px;background:var(--surface);border-top:1px solid var(--border);box-shadow:0 -4px 16px -8px rgba(16,24,40,.1);z-index:20">
        <div style="max-width:1280px;margin:0 auto;padding:12px 24px;display:flex;align-items:center;gap:24px;flex-wrap:wrap;justify-content:flex-end">
          <div style="display:flex;gap:26px;align-items:baseline">
            <span style="font-size:12px;color:var(--muted)">Tổng tiền hàng <b style="display:block;font-size:15px;font-weight:600;color:var(--text);font-variant-numeric:tabular-nums;text-align:right">{{ fmt(tongHang) }}</b></span>
            <span v-if="Number(form.chietKhau) > 0" style="font-size:12px;color:var(--muted)">Chiết khấu <b style="display:block;font-size:15px;font-weight:600;color:var(--danger);font-variant-numeric:tabular-nums;text-align:right">−{{ fmt(Number(form.chietKhau)) }}</b></span>
            <span style="font-size:12px;color:var(--muted)">Thuế GTGT được khấu trừ <b style="display:block;font-size:15px;font-weight:600;color:var(--text);font-variant-numeric:tabular-nums;text-align:right">{{ fmt(tongThue) }}</b></span>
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
