<script setup>
// SalesInvoicePage — module Bán hàng (route /ban-hang)
// 3 tab chuỗi bán hàng (nhân bản MISA): Báo giá → Đơn đặt hàng → Chứng từ bán hàng
// Danh sách SI: WIRE THẬT — lọc kỳ server-side + phân trang + badge docstatus/vn_einvoice_status
// Form 04 "Chứng từ bán hàng gộp": port pixel-faithful từ design dòng 816-1053,
// nút Cất WIRE THẬT insertDoc('Sales Invoice') (+ Payment Entry khi Thu tiền ngay)
// Trả lại hàng bán: action trên list mở SalesReturnModal (api.sales_chain, credit note)
import { onMounted, ref } from 'vue'
import { getDoc, submitDoc, toast } from '../api.js'
import { listDocs, countDocs, periodFilters } from './sales/salesUtils.js'
import SalesInvoiceList from './sales/SalesInvoiceList.vue'
import SalesInvoiceForm from './sales/SalesInvoiceForm.vue'
import QuotationTab from './sales/QuotationTab.vue'
import SalesOrderTab from './sales/SalesOrderTab.vue'
import SalesReturnModal from './sales/SalesReturnModal.vue'

// Tab chuỗi bán hàng: 'ct' Chứng từ bán hàng | 'baogia' Báo giá | 'dondat' Đơn đặt hàng
const SECTIONS = [
  { k: 'baogia', label: 'Báo giá' },
  { k: 'dondat', label: 'Đơn đặt hàng' },
  { k: 'ct', label: 'Chứng từ bán hàng' }
]
const section = ref('ct')

const mode = ref('list') // 'list' | 'form'
const prefill = ref(null) // doc gốc khi "Nhân bản"
const duplicating = ref('') // name đang nạp để nhân bản (khóa nút)
const invoices = ref([])
const loading = ref(false)
const loadError = ref('')
const period = ref('thang') // 'thang' | 'quy' | 'nam' | 'all'
const page = ref(1)
const pageSize = 20
const total = ref(0)

async function loadInvoices() {
  loading.value = true
  loadError.value = ''
  try {
    const filters = periodFilters(period.value)
    const [rows, count] = await Promise.all([
      listDocs('Sales Invoice', {
        filters,
        fields: [
          'name', 'customer', 'customer_name', 'posting_date', 'due_date',
          'grand_total', 'status', 'docstatus', 'vn_einvoice_status', 'is_return'
        ],
        orderBy: 'posting_date desc, creation desc',
        start: (page.value - 1) * pageSize,
        limit: pageSize
      }),
      countDocs('Sales Invoice', filters)
    ])
    invoices.value = Array.isArray(rows) ? rows : []
    total.value = Number(count) || 0
  } catch (e) {
    invoices.value = []
    total.value = 0
    loadError.value = 'Không tải được danh sách chứng từ bán hàng: ' + (e.message || 'lỗi không xác định')
  } finally {
    loading.value = false
  }
}

function setPeriod(k) {
  if (period.value === k) return
  period.value = k
  page.value = 1
  loadInvoices()
}

function setPage(p) {
  const max = Math.max(1, Math.ceil(total.value / pageSize))
  const np = Math.min(Math.max(1, p), max)
  if (np === page.value) return
  page.value = np
  loadInvoices()
}

// In chứng từ: mở printview Frappe với Print Format thật của app (đọc-only, tab mới)
const SI_PRINT_FORMAT = 'Hoa Don Ban Hang Noi Bo'
function onPrint(name) {
  if (!name) return
  const url =
    '/printview?doctype=Sales%20Invoice&name=' +
    encodeURIComponent(name) +
    '&format=' +
    encodeURIComponent(SI_PRINT_FORMAT) +
    '&trigger_print=1'
  window.open(url, '_blank')
}

// Nhân bản: đọc doc gốc rồi mở form NHÁP mới prefill từ nó
async function onDuplicate(name) {
  if (!name || duplicating.value) return
  duplicating.value = name
  try {
    const doc = await getDoc('Sales Invoice', name)
    prefill.value = doc
    mode.value = 'form'
  } catch (e) {
    toast('Không nhân bản được ' + name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
  } finally {
    duplicating.value = ''
  }
}

function openNew() {
  prefill.value = null
  mode.value = 'form'
}

function closeForm() {
  prefill.value = null
  mode.value = 'list'
}

function onSaved() {
  prefill.value = null
  mode.value = 'list'
  page.value = 1
  loadInvoices()
}

// Ghi sổ hóa đơn NHÁP ngay trên list (hóa đơn lập từ Đơn đặt hàng là NHÁP)
const posting = ref('') // name đang ghi sổ (khóa nút)
async function onPost(name) {
  if (!name || posting.value) return
  posting.value = name
  try {
    const doc = await getDoc('Sales Invoice', name)
    await submitDoc(doc)
    toast(`Đã ghi sổ chứng từ bán hàng ${name}`, 'success')
    loadInvoices()
  } catch (e) {
    toast('Không ghi sổ được ' + name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
  } finally {
    posting.value = ''
  }
}

// Trả lại hàng bán: mở modal chọn dòng + SL trả (api.sales_chain.create_sales_return)
const returnInvoice = ref('') // name hóa đơn gốc đang trả hàng; '' = đóng modal
function onReturn(name) {
  if (!name) return
  returnInvoice.value = name
}
function onReturnDone() {
  returnInvoice.value = ''
  loadInvoices()
}

// Chuỗi bán hàng: Báo giá lập xong Đơn hàng -> nhảy sang tab Đơn đặt hàng;
// Đơn hàng lập xong Hóa đơn NHÁP -> nhảy về tab Chứng từ bán hàng để hoàn thiện + ghi sổ
function onOrdered() {
  section.value = 'dondat'
}
function onInvoiced() {
  section.value = 'ct'
  mode.value = 'list'
  page.value = 1
  loadInvoices()
}

onMounted(loadInvoices)
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <!-- Tab chuỗi bán hàng (ẩn khi đang mở form gộp toàn màn) -->
    <div v-if="!(section === 'ct' && mode === 'form')" style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button v-for="s in SECTIONS" :key="s.k" @click="section = s.k" class="bh-tab" :style="{ borderBottom: '2px solid ' + (section === s.k ? 'var(--primary)' : 'transparent'), color: section === s.k ? 'var(--primary)' : 'var(--muted)', fontWeight: section === s.k ? 600 : 500 }" style="height:38px;padding:0 14px;border:none;background:transparent;font-size:13px;cursor:pointer">{{ s.label }}</button>
      <div style="flex:1"></div>
      <span style="font-size:11px;color:var(--faint)">Chuỗi bán hàng: Báo giá → Đơn đặt hàng → Hóa đơn (Quotation / Sales Order / Sales Invoice)</span>
    </div>

    <!-- Tab Báo giá -->
    <QuotationTab v-if="section === 'baogia'" @ordered="onOrdered" />
    <!-- Tab Đơn đặt hàng -->
    <SalesOrderTab v-else-if="section === 'dondat'" @invoiced="onInvoiced" />
    <!-- Tab Chứng từ bán hàng (list + form gộp) -->
    <template v-else>
      <SalesInvoiceList
        v-if="mode === 'list'"
        :invoices="invoices"
        :loading="loading"
        :load-error="loadError"
        :period="period"
        :page="page"
        :page-size="pageSize"
        :total="total"
        :duplicating="duplicating"
        :posting="posting"
        @refresh="loadInvoices"
        @create="openNew"
        @print="onPrint"
        @duplicate="onDuplicate"
        @post="onPost"
        @return="onReturn"
        @set-period="setPeriod"
        @set-page="setPage"
      />
      <SalesInvoiceForm v-else :prefill="prefill" @saved="onSaved" @close="closeForm" />
    </template>

    <!-- Modal Trả lại hàng bán -->
    <SalesReturnModal
      v-if="returnInvoice"
      :invoice="returnInvoice"
      @close="returnInvoice = ''"
      @done="onReturnDone"
    />
  </div>
</template>

<style scoped>
.bh-tab:hover { color: var(--text); }
</style>
