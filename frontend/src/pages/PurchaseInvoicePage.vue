<script setup>
// PurchaseInvoicePage — module Mua hàng (route /mua-hang)
// Danh sách PI: WIRE THẬT — lọc kỳ server-side + phân trang + badge docstatus/HĐ đầu vào.
// Form 14 "Chứng từ mua hàng gộp": port pixel-faithful từ design dòng 1993-2213,
// nút Cất WIRE THẬT insertDoc('Purchase Invoice') (+ Payment Entry Pay khi Thanh toán ngay).
import { onMounted, ref } from 'vue'
import { getDoc, toast } from '../api.js'
import { listDocs, countDocs, periodFilters } from './purchase/purchaseUtils.js'
import PurchaseInvoiceList from './purchase/PurchaseInvoiceList.vue'
import PurchaseInvoiceForm from './purchase/PurchaseInvoiceForm.vue'

const mode = ref('list') // 'list' | 'form'
const prefill = ref(null) // doc gốc khi "Nhân bản"
const duplicating = ref('') // name đang nạp để nhân bản (khóa nút)
const invoices = ref([])
const loading = ref(false)
const loadError = ref('')
const period = ref('thang')
const page = ref(1)
const pageSize = 20
const total = ref(0)

async function loadInvoices() {
  loading.value = true
  loadError.value = ''
  try {
    const filters = periodFilters(period.value)
    const [rows, count] = await Promise.all([
      listDocs('Purchase Invoice', {
        filters,
        fields: [
          'name', 'supplier', 'supplier_name', 'posting_date', 'due_date',
          'grand_total', 'status', 'docstatus', 'vn_einvoice_number'
        ],
        orderBy: 'posting_date desc, creation desc',
        start: (page.value - 1) * pageSize,
        limit: pageSize
      }),
      countDocs('Purchase Invoice', filters)
    ])
    invoices.value = Array.isArray(rows) ? rows : []
    total.value = Number(count) || 0
  } catch (e) {
    invoices.value = []
    total.value = 0
    loadError.value = 'Không tải được danh sách chứng từ mua hàng: ' + (e.message || 'lỗi không xác định')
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

// In chứng từ: mở printview Frappe (đọc-only, tab mới). Purchase Invoice chưa có
// Print Format riêng của app -> dùng bản in mặc định của ERPNext (không truyền format).
function onPrint(name) {
  if (!name) return
  const url =
    '/printview?doctype=Purchase%20Invoice&name=' +
    encodeURIComponent(name) +
    '&trigger_print=1'
  window.open(url, '_blank')
}

// Nhân bản: đọc doc gốc rồi mở form NHÁP mới prefill từ nó
async function onDuplicate(name) {
  if (!name || duplicating.value) return
  duplicating.value = name
  try {
    const doc = await getDoc('Purchase Invoice', name)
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
onMounted(loadInvoices)
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <PurchaseInvoiceList
      v-if="mode === 'list'"
      :invoices="invoices"
      :loading="loading"
      :load-error="loadError"
      :period="period"
      :page="page"
      :page-size="pageSize"
      :total="total"
      :duplicating="duplicating"
      @refresh="loadInvoices"
      @create="openNew"
      @print="onPrint"
      @duplicate="onDuplicate"
      @set-period="setPeriod"
      @set-page="setPage"
    />
    <PurchaseInvoiceForm v-else :prefill="prefill" @saved="onSaved" @close="closeForm" />
  </div>
</template>
