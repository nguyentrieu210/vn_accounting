<script setup>
// SalesInvoicePage — module Bán hàng (route /ban-hang)
// Danh sách SI: WIRE THẬT — lọc kỳ server-side + phân trang + badge docstatus/vn_einvoice_status
// Form 04 "Chứng từ bán hàng gộp": port pixel-faithful từ design dòng 816-1053,
// nút Cất WIRE THẬT insertDoc('Sales Invoice') (+ Payment Entry khi Thu tiền ngay)
import { onMounted, ref } from 'vue'
import { listDocs, countDocs, periodFilters } from './sales/salesUtils.js'
import SalesInvoiceList from './sales/SalesInvoiceList.vue'
import SalesInvoiceForm from './sales/SalesInvoiceForm.vue'

const mode = ref('list') // 'list' | 'form'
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
          'grand_total', 'status', 'docstatus', 'vn_einvoice_status'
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

function onSaved() {
  page.value = 1
  loadInvoices()
}
onMounted(loadInvoices)
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <SalesInvoiceList
      v-if="mode === 'list'"
      :invoices="invoices"
      :loading="loading"
      :load-error="loadError"
      :period="period"
      :page="page"
      :page-size="pageSize"
      :total="total"
      @refresh="loadInvoices"
      @create="mode = 'form'"
      @set-period="setPeriod"
      @set-page="setPage"
    />
    <SalesInvoiceForm v-else @saved="onSaved" @close="mode = 'list'" />
  </div>
</template>
