<script setup>
// MasterDataPage.vue — 07 Danh mục: hub grid card + list Khách hàng/NCC/Hàng hóa + side panel form
// + bảng generic cho các danh mục còn lại (MasterGenericList) — TOÀN BỘ dữ liệu thật, không mock
// Port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1424-1540)
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { callMethod, getCount, getList, insertDoc, toast, updateDoc } from '../api.js'
import MasterHub from './masters/MasterHub.vue'
import MasterList from './masters/MasterList.vue'
import MasterSidePanel from './masters/MasterSidePanel.vue'
import MasterGenericList from './masters/MasterGenericList.vue'
import { COUNT_DOCTYPES, GENERIC_TYPES, HUB_GROUPS, fmt, resolveCompany } from './masters/masterConfig.js'

// Cấu hình 3 danh mục có trang list + side-panel riêng (Khách hàng / NCC / Hàng hóa)
const TYPES = {
  khachhang: {
    key: 'khachhang',
    label: 'Khách hàng',
    addLabel: 'Thêm khách hàng',
    doctype: 'Customer',
    partyType: 'Customer',
    hasAddress: true,
    fields: ['name', 'customer_name', 'tax_id', 'mobile_no', 'vn_is_internal_party', 'disabled'],
    cols: [
      { label: 'Mã' },
      { label: 'Tên khách hàng' },
      { label: 'Mã số thuế' },
      { label: 'Điện thoại' },
      { label: 'Công nợ hiện tại', align: 'right' },
      { label: 'Trạng thái' }
    ],
    labels: { name: 'Tên khách hàng', f1: 'Mã số thuế', f2: 'Điện thoại', addr: 'Địa chỉ', g1: 'TK công nợ', g2: 'Hạn nợ mặc định', internal: 'Là đối tượng nội bộ (loại trừ khi hợp nhất BCTC)' },
    defaults: { tk: '131', han: '30 ngày' },
    foot: { label: 'Công nợ hiện tại', link: 'Xem sổ chi tiết công nợ →' },
    stOn: 'Đang giao dịch',
    stOff: 'Ngừng theo dõi',
    map: (r) => ({
      code: r.name,
      name: r.customer_name || r.name,
      mst: r.tax_id || '',
      phone: r.mobile_no || '',
      addr: '',
      internal: !!r.vn_is_internal_party,
      congno: '—', // gán từ get_party_balances thật sau khi map
      active: !r.disabled
    }),
    buildDoc: (m) => ({ doctype: 'Customer', customer_name: m.name, tax_id: m.mst || undefined, mobile_no: m.phone || undefined, customer_type: 'Company', vn_is_internal_party: m.internal ? 1 : 0 }),
    buildUpdate: (m) => ({ customer_name: m.name, tax_id: m.mst, mobile_no: m.phone, vn_is_internal_party: m.internal ? 1 : 0 })
  },
  nhacungcap: {
    key: 'nhacungcap',
    label: 'Nhà cung cấp',
    addLabel: 'Thêm nhà cung cấp',
    doctype: 'Supplier',
    partyType: 'Supplier',
    hasAddress: true,
    fields: ['name', 'supplier_name', 'tax_id', 'mobile_no', 'vn_is_internal_party', 'disabled'],
    cols: [
      { label: 'Mã' },
      { label: 'Tên nhà cung cấp' },
      { label: 'Mã số thuế' },
      { label: 'Điện thoại' },
      { label: 'Công nợ hiện tại', align: 'right' },
      { label: 'Trạng thái' }
    ],
    labels: { name: 'Tên nhà cung cấp', f1: 'Mã số thuế', f2: 'Điện thoại', addr: 'Địa chỉ', g1: 'TK công nợ', g2: 'Hạn nợ mặc định', internal: 'Là đối tượng nội bộ (loại trừ khi hợp nhất BCTC)' },
    defaults: { tk: '331', han: '30 ngày' },
    foot: { label: 'Công nợ hiện tại', link: 'Xem sổ chi tiết công nợ →' },
    stOn: 'Đang giao dịch',
    stOff: 'Ngừng theo dõi',
    map: (r) => ({
      code: r.name,
      name: r.supplier_name || r.name,
      mst: r.tax_id || '',
      phone: r.mobile_no || '',
      addr: '',
      internal: !!r.vn_is_internal_party,
      congno: '—', // gán từ get_party_balances thật sau khi map
      active: !r.disabled
    }),
    buildDoc: (m) => ({ doctype: 'Supplier', supplier_name: m.name, tax_id: m.mst || undefined, mobile_no: m.phone || undefined, vn_is_internal_party: m.internal ? 1 : 0 }),
    buildUpdate: (m) => ({ supplier_name: m.name, tax_id: m.mst, mobile_no: m.phone, vn_is_internal_party: m.internal ? 1 : 0 })
  },
  hanghoa: {
    key: 'hanghoa',
    label: 'Hàng hóa, dịch vụ',
    addLabel: 'Thêm hàng hóa',
    doctype: 'Item',
    hasAddress: false,
    fields: ['name', 'item_name', 'item_group', 'stock_uom', 'vn_item_nature', 'description', 'disabled'],
    cols: [
      { label: 'Mã' },
      { label: 'Tên hàng hóa, dịch vụ' },
      { label: 'Nhóm hàng' },
      { label: 'Đơn vị tính' },
      { label: 'Tồn kho hiện tại', align: 'right' },
      { label: 'Trạng thái' }
    ],
    labels: {
      name: 'Tên hàng hóa, dịch vụ',
      f1: 'Nhóm hàng',
      f2: 'Đơn vị tính',
      addr: 'Mô tả',
      g1: 'TK kho',
      g2: 'Thuế suất GTGT (%)',
      natureLabel: 'Tính chất',
      natureOptions: ['Hàng hóa', 'Dịch vụ', 'Nguyên vật liệu', 'Thành phẩm', 'Công cụ dụng cụ'],
      // TK ngầm định theo Item×Company — LƯU THẬT vào Item Default (api.masters)
      accounts: [
        { key: 'dt', label: 'TK doanh thu', placeholder: 'VD: 5111' },
        { key: 'gv', label: 'TK giá vốn', placeholder: 'VD: 632' },
        { key: 'cp', label: 'TK chi phí', placeholder: 'VD: 642' },
        { key: 'ck', label: 'TK chiết khấu', placeholder: 'VD: 521' },
        { key: 'tl', label: 'TK hàng bán trả lại', placeholder: 'VD: 521' },
        { key: 'gg', label: 'TK giảm giá hàng bán', placeholder: 'VD: 521' }
      ]
    },
    defaults: { tk: '156', han: '10' },
    foot: { label: 'Tồn kho hiện tại', link: 'Xem sổ chi tiết tồn kho →' },
    stOn: 'Đang sử dụng',
    stOff: 'Ngừng theo dõi',
    map: (r) => ({
      code: r.name,
      name: r.item_name || r.name,
      mst: r.item_group || '',
      phone: r.stock_uom || '',
      addr: r.description || '',
      nature: r.vn_item_nature || '',
      congno: '—', // gán từ tồn kho thật (Bin.actual_qty) sau khi map
      active: !r.disabled
    }),
    // Fallback nhóm hàng/ĐVT theo tên ĐÃ Việt hóa (setup/vietnamize_masters.py
    // rename "All Item Groups"→"Tất cả nhóm hàng", "Nos"→"Cái" khi install/migrate)
    buildDoc: (m) => ({ doctype: 'Item', item_code: m.name, item_name: m.name, item_group: m.mst || 'Tất cả nhóm hàng', stock_uom: m.phone || 'Cái', vn_item_nature: m.nature || undefined, description: m.addr || undefined }),
    buildUpdate: (m) => ({ item_name: m.name, item_group: m.mst, stock_uom: m.phone, vn_item_nature: m.nature || '', description: m.addr })
  }
}
const NAME_TO_KEY = { 'Khách hàng': 'khachhang', 'Nhà cung cấp': 'nhacungcap', 'Hàng hóa, dịch vụ': 'hanghoa' }

const view = ref('hub') // 'hub' | 'khachhang' | 'nhacungcap' | 'hanghoa' | 'generic'
const genericName = ref('')
const rows = ref([])
const listState = ref('loading') // 'loading' | 'ready' | 'empty' | 'error'
const listError = ref('')
const counts = reactive({}) // tên danh mục -> số bản ghi thật ('…' đang tải, '—' lỗi/chưa có doctype)
const company = ref('')

const curType = computed(() => TYPES[view.value] || null)
const genericCfg = computed(() => GENERIC_TYPES[genericName.value] || null)
const groups = computed(() =>
  HUB_GROUPS.map((g) => ({
    name: g.name,
    items: g.items.map((name) => ({ name, count: counts[name] !== undefined ? counts[name] : '…' }))
  }))
)

// -------- side panel --------
const panel = reactive({
  on: false,
  mode: 'edit', // 'edit' | 'new'
  code: '',
  addressName: '', // Address doc gắn với KH/NCC đang mở (rỗng = chưa có)
  // nature: Tính chất (Item) · internal: cờ đối tượng nội bộ (KH/NCC)
  // acc: TK ngầm định bổ sung của Hàng hóa (dt/gv/cp/ck/tl/gg) — lưu thật vào Item Default
  model: { name: '', mst: '', phone: '', addr: '', tk: '', han: '', congno: '—', nature: '', internal: false, acc: { dt: '', gv: '', cp: '', ck: '', tl: '', gg: '' } }
})

function resetPanelAcc() {
  for (const k of Object.keys(panel.model.acc)) panel.model.acc[k] = ''
}

// Đọc giá trị ĐÃ LƯU THẬT: TK công nợ + hạn nợ (KH/NCC — Party Account/payment_terms)
// hoặc TK ngầm định + thuế suất (Hàng hóa — Item Default/vn_vat_rate) qua api.masters
async function loadPanelDefaults(t, code) {
  if (!t.partyType && t.key !== 'hanghoa') return
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) return
    if (t.partyType) {
      const d = await callMethod('vn_accounting.api.masters.get_party_defaults', {
        party_type: t.partyType,
        party: code,
        company: company.value
      })
      if (panel.code !== code || !d) return
      if (d.account) panel.model.tk = d.account
      if (d.credit_days !== null && d.credit_days !== undefined) panel.model.han = d.credit_days + ' ngày'
    } else {
      const d = await callMethod('vn_accounting.api.masters.get_item_defaults', {
        item: code,
        company: company.value
      })
      if (panel.code !== code || !d) return
      if (d.stock_account) panel.model.tk = d.stock_account
      if (d.vat_rate !== null && d.vat_rate !== undefined) panel.model.han = String(d.vat_rate)
      panel.model.acc.dt = d.income_account || ''
      panel.model.acc.gv = d.cogs_account || ''
      panel.model.acc.cp = d.expense_account || ''
      panel.model.acc.ck = d.discount_account || ''
      panel.model.acc.tl = d.return_account || ''
      panel.model.acc.gg = d.allowance_account || ''
    }
  } catch (e) {
    toast('Không tải được TK ngầm định đã lưu — đang hiển thị giá trị gợi ý', 'warning')
  }
}

// LƯU THẬT TK ngầm định/hạn nợ sau khi cất bản ghi chính (cùng pattern saveAddress)
async function saveDefaults(t, linkName) {
  if (!t.partyType && t.key !== 'hanghoa') return
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) throw new Error('chưa xác định được công ty làm việc')
    if (t.partyType) {
      await callMethod('vn_accounting.api.masters.save_party_defaults', {
        party_type: t.partyType,
        party: linkName,
        company: company.value,
        account: (panel.model.tk || '').trim(),
        credit_days: String(parseInt(panel.model.han, 10) || 0)
      })
    } else {
      const vr = parseFloat(panel.model.han)
      await callMethod('vn_accounting.api.masters.save_item_defaults', {
        item: linkName,
        company: company.value,
        stock_account: (panel.model.tk || '').trim(),
        income_account: (panel.model.acc.dt || '').trim(),
        cogs_account: (panel.model.acc.gv || '').trim(),
        expense_account: (panel.model.acc.cp || '').trim(),
        discount_account: (panel.model.acc.ck || '').trim(),
        return_account: (panel.model.acc.tl || '').trim(),
        allowance_account: (panel.model.acc.gg || '').trim(),
        vat_rate: Number.isFinite(vr) ? String(vr) : ''
      })
    }
  } catch (e) {
    toast('Đã cất danh mục nhưng chưa lưu được TK ngầm định: ' + (e.message || 'lỗi máy chủ'), 'warning')
  }
}

function closePanel() {
  panel.on = false
  panel.code = ''
  panel.addressName = ''
}

async function selectRow(r) {
  const t = curType.value
  panel.mode = 'edit'
  panel.code = r.code
  panel.model.name = r.name
  panel.model.mst = r.mst
  panel.model.phone = r.phone
  panel.model.addr = r.addr
  panel.model.tk = t.defaults.tk
  panel.model.han = t.defaults.han
  panel.model.congno = r.congno
  panel.model.nature = r.nature || ''
  panel.model.internal = !!r.internal
  resetPanelAcc()
  panel.addressName = ''
  panel.on = true
  // TK ngầm định/hạn nợ ĐÃ LƯU thật (api.masters) — đè lên giá trị gợi ý
  loadPanelDefaults(t, r.code)
  // Địa chỉ thật: doctype Address liên kết qua Dynamic Link (KH/NCC)
  if (t.hasAddress) {
    try {
      const addrs = await getList(
        'Address',
        [['Dynamic Link', 'link_doctype', '=', t.doctype], ['Dynamic Link', 'link_name', '=', r.code]],
        ['name', 'address_line1', 'city'],
        1
      )
      if (panel.code !== r.code) return // user đã mở dòng khác trong lúc chờ
      const a = Array.isArray(addrs) && addrs[0]
      if (a) {
        panel.addressName = a.name
        panel.model.addr = [a.address_line1, a.city].filter(Boolean).join(', ')
      }
    } catch (e) {
      /* không có quyền/không tải được Address — giữ ô trống, người dùng vẫn sửa được */
    }
  }
}

function openAdd() {
  const t = curType.value
  panel.mode = 'new'
  panel.code = t.addLabel
  panel.model.name = ''
  panel.model.mst = ''
  panel.model.phone = ''
  panel.model.addr = ''
  panel.model.tk = t.defaults.tk
  panel.model.han = t.defaults.han
  panel.model.congno = '—'
  panel.model.nature = ''
  panel.model.internal = false
  resetPanelAcc()
  panel.addressName = ''
  panel.on = true
}

// Lưu địa chỉ thật vào doctype Address (tạo mới nếu KH/NCC chưa có địa chỉ)
async function saveAddress(t, linkName) {
  const addr = (panel.model.addr || '').trim()
  if (!t.hasAddress || !addr) return
  try {
    if (panel.addressName) {
      await updateDoc('Address', panel.addressName, { address_line1: addr })
    } else {
      const parts = addr.split(',').map((s) => s.trim()).filter(Boolean)
      await insertDoc({
        doctype: 'Address',
        address_title: panel.model.name || linkName,
        address_type: 'Billing',
        address_line1: addr,
        city: parts.length > 1 ? parts[parts.length - 1] : addr,
        country: 'Vietnam',
        links: [{ link_doctype: t.doctype, link_name: linkName }]
      })
    }
  } catch (e) {
    toast('Đã cất danh mục nhưng chưa lưu được địa chỉ: ' + (e.message || 'lỗi máy chủ'), 'warning')
  }
}

async function savePanel() {
  const t = curType.value
  if (!t) return
  if (panel.mode === 'new') {
    if (!panel.model.name.trim()) {
      toast('Chưa nhập ' + t.labels.name.toLowerCase(), 'warning')
      return
    }
    try {
      const doc = await insertDoc(t.buildDoc(panel.model))
      await saveAddress(t, doc && doc.name)
      await saveDefaults(t, doc && doc.name)
      toast('Đã cất thay đổi danh mục ' + t.label.toLowerCase(), 'success')
      closePanel()
      loadRows()
      loadCounts()
    } catch (e) {
      toast('Không cất được: ' + (e.message || 'lỗi máy chủ'), 'danger')
    }
  } else {
    try {
      await updateDoc(t.doctype, panel.code, t.buildUpdate(panel.model))
      await saveAddress(t, panel.code)
      await saveDefaults(t, panel.code)
      toast('Đã cất thay đổi danh mục ' + t.label.toLowerCase(), 'success')
      closePanel()
      loadRows()
    } catch (e) {
      toast('Không cất được: ' + (e.message || 'lỗi máy chủ'), 'danger')
    }
  }
}

// -------- data --------
// Công nợ hiện tại theo đối tượng — api/utils.get_party_balances (GL Entry thật)
async function fetchBalances(t) {
  if (!t.partyType) return null
  if (!company.value) company.value = await resolveCompany()
  if (!company.value) return null
  const list = await callMethod('vn_accounting.api.utils.get_party_balances', {
    company: company.value,
    party_type: t.partyType,
    limit: 500
  })
  const map = {}
  for (const b of list || []) map[b.party] = b.outstanding
  return map
}

// Tồn kho hiện tại theo mặt hàng — cộng Bin.actual_qty thật
async function fetchStockQty(codes) {
  if (!codes.length) return {}
  const bins = await getList('Bin', { item_code: ['in', codes] }, ['item_code', 'actual_qty'], 0)
  const map = {}
  for (const b of bins || []) map[b.item_code] = (map[b.item_code] || 0) + (Number(b.actual_qty) || 0)
  return map
}

async function loadRows() {
  const t = curType.value
  if (!t) return
  listState.value = 'loading'
  listError.value = ''
  try {
    const data = await getList(t.doctype, {}, t.fields, 100, 'modified desc')
    const mapped = (Array.isArray(data) ? data : []).map(t.map)

    if (t.partyType) {
      try {
        const bal = await fetchBalances(t)
        if (bal) for (const r of mapped) r.congno = bal[r.code] !== undefined ? fmt(bal[r.code]) : '—'
      } catch (e) {
        toast('Không tải được công nợ hiện tại — cột tạm hiển thị "—"', 'warning')
      }
    } else if (t.key === 'hanghoa') {
      try {
        const qty = await fetchStockQty(mapped.map((r) => r.code))
        for (const r of mapped) r.congno = qty[r.code] !== undefined ? fmt(qty[r.code]) : '—'
      } catch (e) {
        toast('Không tải được tồn kho hiện tại — cột tạm hiển thị "—"', 'warning')
      }
    }

    rows.value = mapped
    listState.value = mapped.length ? 'ready' : 'empty'
  } catch (e) {
    rows.value = []
    listState.value = 'error'
    listError.value = e.message || 'Không tải được dữ liệu'
  }
}

async function loadCounts() {
  const entries = Object.entries(COUNT_DOCTYPES)
  await Promise.allSettled(
    entries.map(async ([name, doctype]) => {
      try {
        const n = await getCount(doctype)
        counts[name] = typeof n === 'number' ? n : '—'
      } catch (e) {
        counts[name] = '—'
      }
    })
  )
  // Danh mục chưa có doctype tương ứng trên site
  for (const [name, cfg] of Object.entries(GENERIC_TYPES)) {
    if (!cfg.doctype) counts[name] = '—'
  }
}

// -------- quy tắc đánh số: Property Setter naming_series thật của JE/PE --------
const numRules = ref([])
const numState = ref('loading')
const numError = ref('')

function seriesLabel(doctype, prefix) {
  const p = String(prefix || '').toUpperCase()
  if (p.startsWith('PT')) return 'Phiếu thu'
  if (p.startsWith('PC')) return 'Phiếu chi'
  return doctype === 'Payment Entry' ? 'Phiếu thu / chi' : 'Chứng từ nghiệp vụ khác'
}

async function loadNumRules() {
  numState.value = 'loading'
  numError.value = ''
  try {
    const setters = await getList(
      'Property Setter',
      { doc_type: ['in', ['Journal Entry', 'Payment Entry']], property: 'options', field_name: 'naming_series' },
      ['name', 'doc_type', 'value'],
      10
    )
    const out = []
    for (const ps of setters || []) {
      const seriesLines = String(ps.value || '').split('\n').map((s) => s.trim()).filter(Boolean)
      for (const series of seriesLines) {
        try {
          // Xem trước số kế tiếp thật — KHÔNG tăng counter (api/utils.get_series_preview)
          const pv = await callMethod('vn_accounting.api.utils.get_series_preview', { doctype: ps.doc_type, series })
          const rest = String(pv.preview || '').slice(String(pv.prefix || '').length)
          const m = rest.match(/^\d+/)
          out.push({
            loai: seriesLabel(ps.doc_type, pv.prefix),
            prefix: pv.prefix || '—',
            next: m ? m[0] : String(pv.next_number || ''),
            suffix: m && rest.slice(m[0].length) ? rest.slice(m[0].length) : '—',
            preview: pv.preview || '—'
          })
        } catch (e) {
          out.push({ loai: seriesLabel(ps.doc_type, series), prefix: series, next: '—', suffix: '—', preview: '—' })
        }
      }
    }
    numRules.value = out
    numState.value = out.length ? 'ready' : 'empty'
  } catch (e) {
    numState.value = 'error'
    numError.value = e.message || 'Không tải được Property Setter'
  }
}

const listRows = computed(() => {
  const t = curType.value
  if (!t) return []
  return rows.value.map((r) => ({
    ...r,
    st: r.active ? t.stOn : t.stOff,
    stBg: r.active ? 'var(--success-soft)' : 'var(--gray-soft)',
    stCl: r.active ? 'var(--success)' : 'var(--muted)',
    c3: r.mst || '—',
    c4: r.phone || '—',
    c5: r.congno
  }))
})

function openList(name) {
  const key = NAME_TO_KEY[name]
  closePanel()
  if (key) {
    view.value = key
  } else if (GENERIC_TYPES[name]) {
    genericName.value = name
    view.value = 'generic'
  }
}

function backHub() {
  view.value = 'hub'
  genericName.value = ''
  closePanel()
}

function onGenericLoaded(n) {
  if (genericName.value) counts[genericName.value] = n
}

watch(view, (v) => {
  if (TYPES[v]) loadRows()
})

function onKey(e) {
  if (e.key === 'Escape' && panel.on) closePanel()
}
onMounted(() => {
  window.addEventListener('keydown', onKey)
  loadCounts()
  loadNumRules()
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <MasterHub
      v-if="view === 'hub'"
      :groups="groups"
      :num-rules="numRules"
      :num-state="numState"
      :num-error="numError"
      @open="openList"
      @retry-num="loadNumRules"
    />

    <MasterGenericList v-else-if="view === 'generic' && genericCfg" :cfg="genericCfg" @back="backHub" @loaded="onGenericLoaded" />

    <MasterList
      v-else-if="curType"
      :type-label="curType.label"
      :add-label="curType.addLabel"
      :cols="curType.cols"
      :rows="listRows"
      :active-code="panel.on && panel.mode === 'edit' ? panel.code : ''"
      :state="listState"
      :error-msg="listError"
      @back="backHub"
      @add="openAdd"
      @select="selectRow"
      @retry="loadRows"
    />

    <MasterSidePanel
      v-if="panel.on && curType"
      :code="panel.code"
      :type-label="curType.label"
      :labels="curType.labels"
      :foot="curType.foot"
      :model="panel.model"
      @close="closePanel"
      @save="savePanel"
    />
  </div>
</template>
