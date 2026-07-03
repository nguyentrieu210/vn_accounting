<template>
  <!-- Detail tờ khai MỞ TOÀN MÀN (ẩn thanh tab như MISA khi xem/soạn tờ khai) -->
  <ExtraDeclarationDetail v-if="view === 'extra'" :code="extraCode" :name="extraName" @back="backToList" />
  <TaxDeclarationDetail v-else-if="view === 'detail'" :name="currentName" @back="backToList" />

  <!-- 09 Thuế — thanh tab ngang đúng cấu trúc MISA (audit mục 10):
       Khai thuế | Giấy nộp tiền | Đối chiếu dữ liệu tờ khai với TCT (Mới) | Danh sách NCC có rủi ro | Báo cáo.
       KHÔNG có Quy trình, KHÔNG có menu "Khác". "Khai thuế" là 1 MÀN GỘP: todo tờ khai
       cần lập (mọi loại) + tờ khai thuế khác + danh sách đã lập trong 1 màn cuộn. -->
  <ModuleWorkspace
    v-else
    v-model="activeTab"
    :tabs="TABS"
    :menu="null"
    note=""
  >
    <!-- ============ Tab "Khai thuế" — màn gộp mọi loại tờ khai ============ -->
    <template v-if="activeTab === 'khaithue'">
      <div style="max-width:900px;margin:0 auto;padding:20px 24px 40px">
        <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Khai thuế</h1>
        <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Tờ khai cần lập trong kỳ + danh sách tờ khai đã lập — 01/GTGT · 05/QTT-TNCN · 03/TNDN · TTĐB · Tài nguyên · 02/GTGT · 03/GTGT</div>

        <!-- ===== Khối 1: To-do "Tờ khai cần lập" (mọi loại) + danh sách Vietnam Tax Declaration đã lập ===== -->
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
              <button class="btn-primary" :disabled="creating !== ''" @click="createDeclaration(t)" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;flex:none">{{ creating === t.periodKey ? 'Đang lập…' : 'Lập tờ khai' }}</button>
            </div>
          </template>

          <!-- Danh sách Vietnam Tax Declaration thật (getList) — MỌI declaration_type -->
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
            <div style="font-size:12.5px;font-weight:600">Chưa có tờ khai nào được lập</div>
            <div style="font-size:12px;color:var(--faint);margin-top:3px">Tờ khai sau khi lập sẽ nằm tại đây với trạng thái Nháp → Đã nộp → Đã được chấp nhận</div>
          </div>
        </div>

        <!-- ===== Khối 2: Tờ khai thuế khác — TTĐB · Tài nguyên · 02/GTGT · 03/GTGT ===== -->
        <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
            <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 3h12v14H4zM7 7h6M7 10.5h6M7 14h3.5"></path></svg>
            <span style="font-size:13.5px;font-weight:600">Tờ khai thuế khác</span>
            <span style="font-size:11.5px;color:var(--faint)">— TTĐB · Tài nguyên · GTGT dự án đầu tư · GTGT trực tiếp trên doanh thu</span>
          </div>

          <!-- Nút lập tờ khai theo từng mẫu (kỳ mặc định = kỳ gần nhất đã kết thúc) -->
          <div v-for="t in EXTRA_TYPES" :key="t.code" style="display:flex;align-items:center;gap:12px;padding:12px 16px;border-bottom:1px solid var(--border)">
            <span style="font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 8px;flex:none;font-variant-numeric:tabular-nums">{{ t.code }}</span>
            <div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:500">{{ t.label }}</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ t.sub }}</div></div>
            <button class="btn-primary" :disabled="creatingExtra !== ''" @click="createExtra(t)" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;flex:none">{{ creatingExtra === t.code ? 'Đang lập…' : 'Lập tờ khai' }}</button>
          </div>

          <!-- Danh sách tờ khai mở rộng đã lập (api/tax_extra.list_extra_declarations) -->
          <div v-if="extraLoading" style="padding:18px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tải tờ khai thuế khác…</div>
          <template v-else-if="extraList.length">
            <button v-for="d in extraList" :key="d.doctype + d.name" class="decl-row" @click="openExtra(d)" style="display:flex;align-items:center;gap:12px;width:100%;padding:12px 16px;border:none;border-bottom:1px solid var(--border);background:transparent;cursor:pointer;text-align:left;font-family:inherit">
              <span style="font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 8px;flex:none;font-variant-numeric:tabular-nums">{{ d.code }}</span>
              <div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:500;color:var(--text)">{{ extraTitleOf(d) }}</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ d.name }} · tạo {{ fmtDate(d.creation) }}</div></div>
              <span :style="{ background: statusOf(d).bg, color: statusOf(d).cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11px;font-weight:600;flex:none"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ statusOf(d).label }}</span>
            </button>
          </template>
          <div v-else-if="extraError" style="padding:16px;text-align:center;font-size:12px;color:var(--faint)">Không tải được danh sách: {{ extraError }} <button class="btn-ghost" @click="loadExtra" style="margin-left:8px;height:26px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:11.5px;font-weight:600;cursor:pointer;font-family:inherit">Thử lại</button></div>
          <div v-else style="padding:16px;text-align:center;font-size:12px;color:var(--faint)">Chưa có tờ khai TTĐB / tài nguyên / 02/GTGT / 03/GTGT nào — bấm "Lập tờ khai" ở trên khi phát sinh nghĩa vụ.</div>
        </div>

        <div style="text-align:center;font-size:11.5px;color:var(--faint);margin-top:14px">Căn cứ: Luật Quản lý thuế 38/2019/QH14 · Thông tư 80/2021/TT-BTC · hạn nộp tờ khai tháng: ngày 20 tháng kế tiếp</div>
      </div>
    </template>

    <!-- ============ Tab "Giấy nộp tiền" — nộp thuế từ số dư TK 333x ============ -->
    <TaxPaymentTab v-else-if="activeTab === 'giaynoptien'" />

    <!-- ============ Tab "Đối chiếu dữ liệu tờ khai với TCT" — external, placeholder trung thực ============ -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'doichieu'"
      title="Đối chiếu dữ liệu tờ khai với Tổng cục Thuế"
      desc="Đối chiếu số liệu tờ khai đã nộp trên hệ thống với dữ liệu ghi nhận tại Tổng cục Thuế (eTax). Tính năng này bắt buộc phải kết nối tài khoản thuế điện tử của doanh nghiệp với cổng Tổng cục Thuế (eTax / mTax) — không thể mô phỏng bằng dữ liệu nội bộ."
      wip="Cần kết nối cổng Tổng cục Thuế (eTax/mTax) — dịch vụ ngoài, chưa tích hợp nên chưa thể đối chiếu"
    />

    <!-- ============ Tab "Danh sách NCC có rủi ro" — external, placeholder trung thực ============ -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'nccrr'"
      title="Danh sách nhà cung cấp có rủi ro"
      desc="Cảnh báo hóa đơn mua vào từ các nhà cung cấp thuộc danh sách rủi ro cao về thuế/hóa đơn do cơ quan thuế công bố (doanh nghiệp bỏ trốn, ngừng hoạt động, mua bán hóa đơn...). Nguồn dữ liệu là danh sách do cơ quan thuế phát hành — không thể tự sinh từ dữ liệu nội bộ."
      wip="Cần nguồn dữ liệu danh sách NCC rủi ro từ cơ quan thuế — dịch vụ ngoài, chưa tích hợp"
    />

    <!-- ============ Tab "Báo cáo" — shortcut báo cáo thuế THẬT trong reportCatalog ============ -->
    <template v-else-if="activeTab === 'baocao'">
      <div style="max-width:900px;margin:0 auto;padding:20px 24px 40px">
        <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Báo cáo thuế</h1>
        <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Báo cáo, bảng kê phục vụ kê khai thuế — mở tại Trung tâm báo cáo với tham số kỳ</div>
        <div style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <button v-for="r in taxReports" :key="r.code" class="decl-row" @click="openReport(r)" style="display:flex;align-items:center;gap:12px;width:100%;padding:13px 16px;border:none;border-bottom:1px solid var(--border);background:transparent;cursor:pointer;text-align:left;font-family:inherit">
            <span style="font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 8px;flex:none;font-variant-numeric:tabular-nums">{{ r.code }}</span>
            <span style="flex:1;min-width:0;font-size:13px;font-weight:500;color:var(--text)">{{ r.name }}</span>
            <svg viewBox="0 0 20 20" width="14" height="14" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7.5 5l5 5-5 5"></path></svg>
          </button>
          <div style="padding:12px 16px">
            <button class="btn-ghost" @click="router.push('/bao-cao')" style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit">Tất cả báo cáo →</button>
          </div>
        </div>
      </div>
    </template>

    <!-- fallback -->
    <div v-else style="padding:40px;text-align:center;color:var(--faint);font-size:13px">Chọn một tab.</div>
  </ModuleWorkspace>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getList, insertDoc, callMethod, toast } from '../api.js'
import ModuleWorkspace from './workspace/ModuleWorkspace.vue'
import WorkspacePlaceholder from './workspace/WorkspacePlaceholder.vue'
import TaxDeclarationDetail from './tax/TaxDeclarationDetail.vue'
import ExtraDeclarationDetail from './tax/ExtraDeclarationDetail.vue'
import TaxPaymentTab from './tax/TaxPaymentTab.vue'
import { findReport } from './reports/reportCatalog.js'

const router = useRouter()

// ---------------- Thanh tab MISA (audit mục 10 — KHÔNG có Quy trình, KHÔNG menu Khác) ----------------
// Khai thuế | Giấy nộp tiền | Đối chiếu dữ liệu tờ khai với TCT (Mới) | Danh sách NCC có rủi ro | Báo cáo
const TABS = [
  { key: 'khaithue', label: 'Khai thuế' },
  { key: 'giaynoptien', label: 'Giấy nộp tiền' },
  { key: 'doichieu', label: 'Đối chiếu dữ liệu tờ khai với TCT', badge: 'Mới' },
  { key: 'nccrr', label: 'Danh sách NCC có rủi ro' },
  { key: 'baocao', label: 'Báo cáo' }
]
const activeTab = ref('khaithue')

// ---------------- Tab Báo cáo: shortcut báo cáo thuế CÓ THẬT trong reportCatalog ----------------
const TAX_REPORT_CODES = ['01/GTGT', 'BKHD-BR', 'BKHD-MV']
const taxReports = TAX_REPORT_CODES.map((c) => findReport(c)).filter(Boolean)

function openReport(r) {
  router.push({ path: '/bao-cao', query: { bcSel: r.code } })
}

const view = ref('list')
const loading = ref(true)
const error = ref('')
const declarations = ref([])
const currentName = ref('')
const creating = ref('')

// ---- Tờ khai thuế MỞ RỘNG (đợt D): 4 DocType riêng, đọc qua api/tax_extra ----
const extraList = ref([])
const extraLoading = ref(true)
const extraError = ref('')
const extraCode = ref('01/TTĐB')
const extraName = ref('')
const creatingExtra = ref('')

const now = new Date()
const nowYear = now.getFullYear()
const nowMonth = now.getMonth() + 1 // 1-12

// ---------------- To-do "Tờ khai cần lập" — RULE thật ----------------
// Backend Vietnam Tax Declaration nay hỗ trợ đủ 3 loại tờ khai qua fetch_data:
//   01/GTGT (kỳ Tháng), 03/TNDN (kỳ Quý), 05/QTT-TNCN (kỳ Tháng khấu trừ).
// Mỗi to-do bấm "Lập tờ khai" -> insertDoc đúng declaration_type/period_type rồi mở view.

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

// So khớp tờ khai đã lập theo (declaration_type, period_type, năm, kỳ) — coi là ĐÃ CÓ.
// Mỗi loại tờ khai xét độc lập: cùng kỳ vẫn có thể phải lập 01/GTGT lẫn 05/QTT-TNCN.
function hasDeclaration(p) {
  return declarations.value.some(
    (d) =>
      d.docstatus !== 2 &&
      (d.declaration_type || '01/GTGT') === p.declaration_type &&
      (d.period_type || '') === p.period_type &&
      Number(d.fiscal_year_number) === p.fiscal_year_number &&
      Number(d.period_number) === p.period_number
  )
}

const taxTodos = computed(() => {
  const list = []

  // 01/GTGT — kỳ tháng trước
  const gtgt = { ...prevMonthPeriod(), declaration_type: '01/GTGT' }
  if (!hasDeclaration(gtgt)) {
    const chip = deadlineChip(monthDeadline(gtgt))
    list.push({
      code: '01/GTGT',
      periodKey: `gtgt-${gtgt.fiscal_year_number}-${gtgt.period_number}`,
      name: `Tờ khai thuế GTGT tháng ${gtgt.period_number}/${gtgt.fiscal_year_number}`,
      sub: 'Kèm bảng kê hóa đơn mua vào — bán ra, tự tổng hợp từ hóa đơn đã ghi sổ',
      ...gtgt,
      ...chip
    })
  }

  // 05/QTT-TNCN — thuế TNCN khấu trừ cùng kỳ tháng, kéo từ TK 334/3335
  {
    const tncn = { ...prevMonthPeriod(), declaration_type: '05/QTT-TNCN' }
    if (!hasDeclaration(tncn)) {
      const chip = deadlineChip(monthDeadline(tncn))
      list.push({
        code: '05/QTT-TNCN',
        periodKey: `tncn-${tncn.fiscal_year_number}-${tncn.period_number}`,
        name: `Tờ khai thuế TNCN khấu trừ tháng ${tncn.period_number}/${tncn.fiscal_year_number}`,
        sub: 'Thu nhập chịu thuế (TK 334) và thuế đã khấu trừ (TK 3335) trong kỳ',
        ...tncn,
        ...chip
      })
    }
  }

  // 03/TNDN — tạm tính quý gần nhất đã kết thúc, kéo doanh thu/chi phí từ Sổ Cái
  {
    // Quý hiện tại (1-based) = floor((tháng-1)/3)+1 → quý trước = quý hiện tại - 1
    const curQ = Math.floor((nowMonth - 1) / 3) + 1
    let prevQ = curQ - 1
    let prevY = nowYear
    if (prevQ < 1) { prevQ = 4; prevY -= 1 }
    const tndn = {
      declaration_type: '03/TNDN',
      period_type: 'Quý',
      fiscal_year_number: prevY,
      period_number: prevQ
    }
    if (!hasDeclaration(tndn)) {
      // Hạn nộp TNDN tạm tính: ngày 30 tháng đầu quý kế tiếp kỳ tính thuế.
      let dm = prevQ * 3 + 1 // tháng đầu quý sau
      let dy = prevY
      if (dm > 12) { dm -= 12; dy += 1 }
      const chip = deadlineChip(new Date(dy, dm - 1, 30))
      list.push({
        code: '03/TNDN',
        periodKey: `tndn-${prevY}-${prevQ}`,
        name: `Thuế TNDN tạm tính quý ${prevQ}/${prevY}`,
        sub: 'Tạm tính theo lợi nhuận kế toán quý — doanh thu 511/515/711 vs chi phí 632/635/641/642/811',
        ...tndn,
        ...chip
      })
    }
  }

  return list
})

function statusOf(d) {
  if (d.docstatus === 2) return { label: 'Đã hủy', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (d.docstatus === 1 || d.status === 'Đã nộp') return { label: 'Đã nộp', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { label: 'Nháp', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}

const DECL_TITLE = {
  '01/GTGT': 'Tờ khai thuế GTGT',
  '03/TNDN': 'Thuế TNDN tạm tính',
  '05/QTT-TNCN': 'Tờ khai thuế TNCN'
}

function titleOf(d) {
  const base = DECL_TITLE[d.declaration_type] || 'Tờ khai thuế GTGT'
  const ky = d.period_type === 'Quý' ? 'quý' : 'tháng'
  if (!d.period_number || !d.fiscal_year_number) return base
  return `${base} ${ky} ${d.period_number}/${d.fiscal_year_number}`
}

function fmtDate(s) {
  if (!s) return '—'
  const [d, t] = String(s).split(' ')
  const [y, m, dd] = (d || '').split('-')
  if (!y) return s
  return `${dd}/${m}/${y}${t ? ' ' + t.slice(0, 5) : ''}`
}

// ---------------- Tờ khai thuế MỞ RỘNG: TTĐB / TAIN / 02·03 GTGT ----------------
// Mỗi mẫu là 1 DocType riêng (KHÔNG đụng Vietnam Tax Declaration 01/GTGT).
// Kỳ mặc định khi lập: kỳ gần nhất ĐÃ KẾT THÚC (tháng trước / quý trước).
const EXTRA_TYPES = [
  {
    code: '01/TTĐB',
    doctype: 'Vietnam Excise Tax Declaration',
    label: 'Tờ khai thuế tiêu thụ đặc biệt',
    sub: 'Hàng hóa, dịch vụ chịu TTĐB — giá tính thuế = giá bán chưa VAT/(1+thuế suất TTĐB)',
    period_type: 'Tháng'
  },
  {
    code: '01/TAIN',
    doctype: 'Vietnam Resource Tax Declaration',
    label: 'Tờ khai thuế tài nguyên',
    sub: 'Thuế phát sinh = sản lượng tính thuế × giá tính thuế đơn vị × thuế suất',
    period_type: 'Tháng'
  },
  {
    code: '02/GTGT',
    doctype: 'Vietnam VAT Investment Declaration',
    label: 'Tờ khai thuế GTGT dự án đầu tư',
    sub: 'VAT đầu vào của dự án đầu tư đề nghị hoàn — chỉ tiêu [21]-[32] rút gọn',
    period_type: 'Tháng'
  },
  {
    code: '03/GTGT',
    doctype: 'Vietnam VAT Direct Declaration',
    label: 'Tờ khai thuế GTGT trực tiếp trên doanh thu',
    sub: 'Thuế = doanh thu × tỷ lệ % nhóm ngành (1% phân phối · 5% dịch vụ · 3% sản xuất · 2% khác)',
    period_type: 'Quý'
  }
]

// Kỳ quý gần nhất đã kết thúc (dùng cho 03/GTGT kê theo quý).
function prevQuarterPeriod() {
  const curQ = Math.floor((nowMonth - 1) / 3) + 1
  let q = curQ - 1
  let y = nowYear
  if (q < 1) { q = 4; y -= 1 }
  return { period_type: 'Quý', fiscal_year_number: y, period_number: q }
}

const EXTRA_TITLE_KY = { 'Tháng': 'tháng', 'Quý': 'quý' }

function extraTitleOf(d) {
  const t = EXTRA_TYPES.find((x) => x.code === d.code)
  const base = (t && t.label) || d.type_label || 'Tờ khai thuế'
  if (!d.period_number || !d.fiscal_year_number) return base
  return `${base} ${EXTRA_TITLE_KY[d.period_type] || 'kỳ'} ${d.period_number}/${d.fiscal_year_number}`
}

async function loadExtra() {
  extraLoading.value = true
  extraError.value = ''
  try {
    extraList.value = await callMethod('vn_accounting.api.tax_extra.list_extra_declarations', {}) || []
  } catch (e) {
    extraList.value = []
    extraError.value = e.message || 'Lỗi không xác định'
  } finally {
    extraLoading.value = false
  }
}

async function createExtra(t) {
  creatingExtra.value = t.code
  try {
    const companies = await getList('Company', {}, ['name'], 1)
    if (!companies || !companies.length) {
      toast('Chưa có Công ty nào trên hệ thống — hãy tạo Company trước khi lập tờ khai', 'warning')
      return
    }
    const p = t.period_type === 'Quý' ? prevQuarterPeriod() : prevMonthPeriod()
    const doc = await insertDoc({
      doctype: t.doctype,
      company: companies[0].name,
      period_type: p.period_type,
      fiscal_year_number: p.fiscal_year_number,
      period_number: p.period_number
    })
    extraCode.value = t.code
    extraName.value = doc.name
    view.value = 'extra'
  } catch (e) {
    // Trùng kỳ (server chống trùng) hoặc lỗi khác — hiện nguyên văn thông điệp server.
    toast('Không lập được tờ khai ' + t.code + ': ' + e.message, 'danger')
  } finally {
    creatingExtra.value = ''
  }
}

function openExtra(d) {
  extraCode.value = d.code
  extraName.value = d.name
  view.value = 'extra'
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
  loadExtra()
}

async function createDeclaration(t) {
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
      declaration_type: t.declaration_type,
      period_type: t.period_type,
      fiscal_year_number: t.fiscal_year_number,
      period_number: t.period_number
    })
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
  loadExtra()
}

onMounted(() => {
  loadDeclarations()
  loadExtra()
})
</script>

<style scoped>
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.decl-row:hover { background: var(--surface2) !important; }
</style>
