// router.js — routes CỐ ĐỊNH của SPA Toka Kế Toán (builder module tạo/ghi đè file page)
import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', name: 'dashboard', component: () => import('./pages/DashboardPage.vue') },
  { path: '/tien-mat', name: 'cash', component: () => import('./pages/CashPage.vue') },
  { path: '/tien-mat/phieu/:name?', name: 'cash-voucher-form', component: () => import('./pages/CashVoucherFormPage.vue') },
  { path: '/ban-hang', name: 'sales', component: () => import('./pages/SalesInvoicePage.vue') },
  { path: '/mua-hang', name: 'purchase', component: () => import('./pages/PurchaseInvoicePage.vue') },
  { path: '/tong-hop', name: 'general', component: () => import('./pages/GeneralLedgerPage.vue') },
  { path: '/bao-cao', name: 'reports', component: () => import('./pages/ReportCenterPage.vue') },
  { path: '/danh-muc', name: 'categories', component: () => import('./pages/MasterDataPage.vue') },
  { path: '/so-du-ban-dau', name: 'opening', component: () => import('./pages/OpeningBalancePage.vue') },
  { path: '/thue', name: 'tax', component: () => import('./pages/TaxPage.vue') },
  { path: '/phan-quyen', name: 'perms', component: () => import('./pages/PermissionPage.vue') },
  { path: '/nhap-excel', name: 'import', component: () => import('./pages/ImportWizardPage.vue') },
  { path: '/tien-gui', name: 'bank', component: () => import('./pages/BankPage.vue') },
  { path: '/hoa-don', name: 'invoices', component: () => import('./pages/EInvoicePage.vue') },
  { path: '/hoa-don/mau-so', name: 'invoice-templates', component: () => import('./pages/einvoice/EInvoiceTemplatePage.vue') },
  { path: '/hoa-don/sai-sot', name: 'invoice-errors', component: () => import('./pages/einvoice/EInvoiceErrorPage.vue') },
  { path: '/thiet-lap', name: 'settings', component: () => import('./pages/SettingsPage.vue') },
  { path: '/quy-trinh/:module', name: 'process-flow', component: () => import('./pages/ProcessFlowPage.vue') },
  { path: '/module/phan-tich-tai-chinh', name: 'analysis', component: () => import('./pages/AnalysisPage.vue') },
  { path: '/module/:name', name: 'module-placeholder', component: () => import('./pages/ModulePlaceholderPage.vue') },
  { path: '/quan-tri', name: 'admin', component: () => import('./pages/AdminPage.vue') },
  { path: '/bieu-do', name: 'module-charts', component: () => import('./pages/ModuleChartsPage.vue') },
  { path: '/cong-cu-cong-no', name: 'debt-tools', component: () => import('./pages/DebtToolsPage.vue') },
  { path: '/chinh-sach-gia', name: 'pricing', component: () => import('./pages/pricing/PricingPage.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/' }
]

export const router = createRouter({
  history: createWebHistory('/kt'),
  routes
})

export default router
