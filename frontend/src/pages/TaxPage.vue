<template>
  <!-- 09 Thuế — port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1579-1607) -->
  <div style="height:100%;overflow:auto">
    <div style="max-width:900px;margin:0 auto;padding:20px 24px 40px">
      <template v-if="view === 'list'">
        <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Thuế</h1>
        <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Khai thuế GTGT, TNCN, TNDN — nộp qua cổng Thuế điện tử</div>
        <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
            <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--warning)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h12v13H4zM7 2.5v3M13 2.5v3M4 8.5h12"></path></svg>
            <span style="font-size:13.5px;font-weight:600">Tờ khai cần lập trong tháng {{ nowMonth }}/{{ nowYear }}</span>
            <span style="font-size:11.5px;color:var(--faint)">— to-do pháp lý tự sinh theo lịch nghĩa vụ thuế</span>
          </div>

          <!-- Loading tờ khai đã có (cần để tính to-do) -->
          <div v-if="loading" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tính lịch nghĩa vụ thuế…</div>

          <template v-else>
            <div v-for="t in taxTodos" :key="t.code + t.periodKey" style="display:flex;align-items:center;gap:12px;padding:12px 16px;border-bottom:1px solid var(--border)">
              <span style="font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 8px;flex:none;font-variant-numeric:tabular-nums">{{ t.code }}</span>
              <div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:500">{{ t.name }}</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ t.sub }}</div></div>
              <span :style="{ background: t.dlBg, color: t.dlCl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11px;font-weight:600;flex:none"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ t.deadline }}</span>
              <button v-if="t.supported" class="btn-primary" :disabled="creating !== ''" @click="createDeclaration(t)" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;flex:none">{{ creating === t.periodKey ? 'Đang lập…' : 'Lập tờ khai' }}</button>
              <button v-else class="btn-disabled" disabled :title="t.unsupportedReason" style="height:30px;padding:0 13px;border:1px solid var(--border);border-radius:7px;background:var(--surface2);color:var(--faint);font-size:12px;font-weight:600;flex:none;cursor:not-allowed">Chưa hỗ trợ trên app</button>
            </div>
          </template>

          <!-- Danh sách Vietnam Tax Declaration thật (getList) -->
          <template v-if="!loading && declarations.length">
            <button v-for="d in declarations" :key="d.name" class="decl-row" @click="openDetail(d.name)" style="display:flex;align-items:center;gap:12px;width:100%;padding:12px 16px;border:none;border-bottom:1px solid var(--border);background:transparent;cursor:pointer;text-align:left;font-family:inherit">
              <span style="font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 8px;flex:none;font-variant-numeric:tabular-nums">{{ d.declaration_type || '01/GTGT' }}</span>
              <div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:500;color:var(--text)">{{ titleOf(d) }}</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ d.name }} · tạo {{ fmtDate(d.creation) }}</div></div>
              <span :style="{ background: statusOf(d).bg, color: statusOf(d).cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11px;font-weight:600;flex:none"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ statusOf(d).label }}</span>
            </button>
          </template>
          <div v-else-if="!loading && error" style="padding:24px 16px;text-align:center">
            <div style="width:44px;height:44px;border-radius:12px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 6v5M10 13.5v.1M10 2.5a7.5 7.5 0 100 15 7.5 7.5 0 000-15z"></path></svg></div>
            <div style="font-size:12.5px;font-weight:600">Không tải được danh sách tờ khai</div>
            <div style="font-size:12px;color:var(--faint);margin-top:3px">{{ error }}</div>
            <button class="btn-ghost" @click="reload" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;font-family:inherit">Thử lại</button>
          </div>
          <div v-else-if="!loading" style="padding:24px 16px;text-align:center">
            <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);color:var(--faint);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h10V17l-2.5-1.4L10 17l-2.5-1.4L5 17zM8 6.8h4.5M8 10h4.5"></path></svg></div>
            <div style="font-size:12.5px;font-weight:600">Chưa có tờ khai nào được lập trong quý này</div>
            <div style="font-size:12px;color:var(--faint);margin-top:3px">Tờ khai sau khi lập sẽ nằm tại đây với trạng thái Nháp → Đã nộp → Đã được chấp nhận</div>
          </div>
        </div>
        <div style="text-align:center;font-size:11.5px;color:var(--faint);margin-top:14px">Căn cứ: Luật Quản lý thuế 38/2019/QH14 · Thông tư 80/2021/TT-BTC · hạn nộp tờ khai tháng: ngày 20 tháng kế tiếp</div>
      </template>

      <TaxDeclarationDetail v-else :name="currentName" @back="backToList" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getList, insertDoc, toast } from '../api.js'
import TaxDeclarationDetail from './tax/TaxDeclarationDetail.vue'

const view = ref('list')
const loading = ref(true)
const error = ref('')
const declarations = ref([])
const currentName = ref('')
const creating = ref('')

const now = new Date()
const nowYear = now.getFullYear()
const nowMonth = now.getMonth() + 1 // 1-12

// ---------------- To-do "Tờ khai cần lập" — RULE thật ----------------
// Chỉ 01/GTGT được backend hỗ trợ lập (doctype Vietnam Tax Declaration, declaration_type "01/GTGT").
// 05/KK-TNCN và 03/TNDN: chưa có doctype riêng → hiển thị trạng thái thật "chưa hỗ trợ lập trên app".

function two(n) { return String(n).padStart(2, '0') }

// Kỳ GTGT tháng gần nhất ĐÃ KẾT THÚC = tháng trước tháng hiện tại.
function prevMonthPeriod() {
  let y = nowYear
  let m = nowMonth - 1
  if (m < 1) { m = 12; y -= 1 }
  return { period_type: 'Tháng', fiscal_year_number: y, period_number: m }
}

// Hạn nộp tờ khai GTGT tháng = ngày 20 tháng kế tiếp kỳ tính thuế.
function monthDeadline(p) {
  // kỳ tháng m/y → hạn 20 của tháng m+1
  let y = p.fiscal_year_number
  let m = p.period_number + 1
  if (m > 12) { m = 1; y += 1 }
  return new Date(y, m - 1, 20)
}

function daysUntil(d) {
  return Math.ceil((d.getTime() - now.getTime()) / 86400000)
}

function deadlineChip(dueDate) {
  const dd = daysUntil(dueDate)
  const label = `Hạn ${two(dueDate.getDate())}/${two(dueDate.getMonth() + 1)}`
  if (dd < 0) return { deadline: `${label} — quá hạn ${-dd} ngày`, dlBg: 'var(--danger-soft)', dlCl: 'var(--danger)' }
  if (dd <= 10) return { deadline: `${label} — còn ${dd} ngày`, dlBg: 'var(--warning-soft)', dlCl: 'var(--warning)' }
  return { deadline: `${label} — còn ${dd} ngày`, dlBg: 'var(--gray-soft)', dlCl: 'var(--muted)' }
}

// So khớp tờ khai đã lập theo (period_type, năm, kỳ) — coi là ĐÃ CÓ (không đưa vào to-do).
function hasDeclaration(p) {
  return declarations.value.some(
    (d) =>
      d.docstatus !== 2 &&
      (d.period_type || '') === p.period_type &&
      Number(d.fiscal_year_number) === p.fiscal_year_number &&
      Number(d.period_number) === p.period_number
  )
}

const taxTodos = computed(() => {
  const list = []

  // 01/GTGT — kỳ tháng trước, chỉ hiện nếu CHƯA lập
  const gtgt = prevMonthPeriod()
  if (!hasDeclaration(gtgt)) {
    const chip = deadlineChip(monthDeadline(gtgt))
    list.push({
      code: '01/GTGT',
      periodKey: `gtgt-${gtgt.fiscal_year_number}-${gtgt.period_number}`,
      name: `Tờ khai thuế GTGT tháng ${gtgt.period_number}/${gtgt.fiscal_year_number}`,
      sub: 'Kèm bảng kê hóa đơn mua vào — bán ra',
      supported: true,
      ...gtgt,
      ...chip
    })
  }

  // 05/KK-TNCN — cùng kỳ tháng, backend chưa hỗ trợ lập trên app
  {
    const chip = deadlineChip(monthDeadline(gtgt))
    list.push({
      code: '05/KK-TNCN',
      periodKey: `tncn-${gtgt.fiscal_year_number}-${gtgt.period_number}`,
      name: `Tờ khai thuế TNCN khấu trừ tháng ${gtgt.period_number}/${gtgt.fiscal_year_number}`,
      sub: 'Chưa hỗ trợ lập trên app — nộp trực tiếp trên cổng Thuế điện tử',
      supported: false,
      unsupportedReason: 'Chưa có hạ tầng lập tờ khai 05/KK-TNCN trong ứng dụng — hiện chỉ hỗ trợ 01/GTGT',
      ...chip
    })
  }

  // 03/TNDN — tạm tính quý gần nhất đã kết thúc, backend chưa hỗ trợ lập trên app
  {
    // Quý hiện tại (1-based) = floor((tháng-1)/3)+1 → quý trước = quý hiện tại - 1
    const curQ = Math.floor((nowMonth - 1) / 3) + 1
    let prevQ = curQ - 1
    let prevY = nowYear
    if (prevQ < 1) { prevQ = 4; prevY -= 1 }
    // Hạn nộp TNDN tạm tính: ngày 30 tháng đầu quý kế tiếp kỳ tính thuế.
    let dm = prevQ * 3 + 1 // tháng đầu quý sau
    let dy = prevY
    if (dm > 12) { dm -= 12; dy += 1 }
    const chip = deadlineChip(new Date(dy, dm - 1, 30))
    list.push({
      code: '03/TNDN',
      periodKey: `tndn-${prevY}-${prevQ}`,
      name: `Thuế TNDN tạm tính quý ${prevQ}/${prevY}`,
      sub: 'Chưa hỗ trợ lập trên app — tạm tính theo lợi nhuận kế toán quý',
      supported: false,
      unsupportedReason: 'Chưa có hạ tầng lập tờ khai 03/TNDN trong ứng dụng — hiện chỉ hỗ trợ 01/GTGT',
      ...chip
    })
  }

  return list
})

function statusOf(d) {
  if (d.docstatus === 2) return { label: 'Đã hủy', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (d.docstatus === 1 || d.status === 'Đã nộp') return { label: 'Đã nộp', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { label: 'Nháp', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}

function titleOf(d) {
  const ky = d.period_type === 'Quý' ? 'quý' : 'tháng'
  if (!d.period_number || !d.fiscal_year_number) return 'Tờ khai thuế GTGT'
  return `Tờ khai thuế GTGT ${ky} ${d.period_number}/${d.fiscal_year_number}`
}

function fmtDate(s) {
  if (!s) return '—'
  const [d, t] = String(s).split(' ')
  const [y, m, dd] = (d || '').split('-')
  if (!y) return s
  return `${dd}/${m}/${y}${t ? ' ' + t.slice(0, 5) : ''}`
}

async function loadDeclarations() {
  loading.value = true
  error.value = ''
  try {
    declarations.value = await getList(
      'Vietnam Tax Declaration',
      {},
      ['name', 'declaration_type', 'status', 'period_type', 'fiscal_year_number', 'period_number', 'creation', 'docstatus'],
      50,
      'creation desc'
    )
  } catch (e) {
    declarations.value = []
    error.value = e.message || 'Lỗi không xác định'
  } finally {
    loading.value = false
  }
}

function reload() {
  loadDeclarations()
}

async function createDeclaration(t) {
  if (!t.supported) return
  creating.value = t.periodKey
  try {
    const companies = await getList('Company', {}, ['name'], 1)
    if (!companies || !companies.length) {
      toast('Chưa có Công ty nào trên hệ thống — hãy tạo Company trước khi lập tờ khai', 'warning')
      return
    }
    const doc = await insertDoc({
      doctype: 'Vietnam Tax Declaration',
      company: companies[0].name,
      declaration_type: '01/GTGT',
      period_type: t.period_type,
      fiscal_year_number: t.fiscal_year_number,
      period_number: t.period_number
    })
    toast('Đã lập tờ khai nháp ' + (doc.name || ''), 'success')
    currentName.value = doc.name
    view.value = 'detail'
  } catch (e) {
    toast('Không lập được tờ khai: ' + e.message, 'danger')
  } finally {
    creating.value = ''
  }
}

function openDetail(name) {
  currentName.value = name
  view.value = 'detail'
}

function backToList() {
  view.value = 'list'
  loadDeclarations()
}

onMounted(loadDeclarations)
</script>

<style scoped>
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.decl-row:hover { background: var(--surface2) !important; }
</style>
