<template>
  <!-- 05a Khóa sổ kỳ kế toán — port pixel-faithful từ design (dòng 1069-1167), wire thật Vietnam Books Closing Setting/Log -->
  <div style="flex:1;overflow:auto">
    <div style="max-width:1280px;margin:0 auto;padding:20px 24px 40px">
      <div style="display:grid;grid-template-columns:1fr 320px;gap:14px;align-items:start">
        <div style="display:flex;flex-direction:column;gap:14px">
          <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:20px;box-shadow:var(--shadow)">
            <div style="font-size:14px;font-weight:600">Khóa sổ kỳ kế toán</div>
            <div style="font-size:12px;color:var(--muted);margin-top:3px">Chứng từ có ngày hạch toán ≤ ngày khóa sẽ không thể thêm, sửa, xóa.</div>
            <div style="display:flex;align-items:center;gap:0;margin-top:26px;padding:0 8px">
              <div style="text-align:center;flex:none">
                <div style="width:14px;height:14px;border-radius:99px;background:var(--locked);margin:0 auto;box-shadow:0 0 0 4px var(--locked-soft)"></div>
                <div style="font-size:11px;color:var(--muted);margin-top:9px">Đang khóa đến</div>
                <div style="font-size:13px;font-weight:600;font-variant-numeric:tabular-nums">{{ lockCur }}</div>
              </div>
              <div style="flex:1;position:relative;height:14px;margin:0 6px 38px">
                <div style="position:absolute;top:6px;left:0;right:0;height:3px;border-radius:99px;background:var(--locked-soft)"></div>
                <div style="position:absolute;top:6px;left:0;width:100%;height:3px;border-radius:99px;background:repeating-linear-gradient(90deg,var(--locked) 0 7px,transparent 7px 13px);opacity:.75"></div>
                <div style="position:absolute;top:-13px;left:50%;transform:translateX(-50%);font-size:11px;font-weight:600;color:var(--locked);background:var(--locked-soft);border-radius:99px;padding:2px 9px;white-space:nowrap">{{ lockCount }} chứng từ sẽ bị khóa</div>
              </div>
              <div style="text-align:center;flex:none">
                <div style="width:14px;height:14px;border-radius:99px;background:var(--surface);border:2.5px solid var(--locked);margin:0 auto"></div>
                <div style="font-size:11px;color:var(--muted);margin-top:8px">Ngày khóa mới</div>
                <input v-model="lockNew" class="lock-date" style="width:104px;height:28px;border:1px solid var(--locked);border-radius:7px;padding:0 8px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:center;font-variant-numeric:tabular-nums;margin-top:3px">
              </div>
            </div>
            <div style="display:flex;align-items:flex-start;gap:9px;margin-top:20px;padding:10px 13px;background:var(--warning-soft);border-radius:9px">
              <svg viewBox="0 0 20 20" width="14" height="14" style="flex:none;margin-top:1px" fill="none" stroke="var(--warning)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg>
              <span style="font-size:12px;color:var(--muted);line-height:1.55">Người có quyền "Bỏ khóa sổ" (Kế toán trưởng) mới mở lại được kỳ đã khóa. Mọi lần khóa / bỏ khóa đều được ghi vào lịch sử bên dưới.</span>
            </div>
            <div style="display:flex;align-items:center;gap:10px;margin-top:16px;flex-wrap:wrap">
              <template v-if="lockStep === 0 && unlockStep === 0">
                <button class="btn-locked" :disabled="busy" style="display:flex;align-items:center;gap:8px;height:36px;padding:0 16px;border:none;border-radius:8px;background:var(--locked);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="goLock1"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 017 0V9M5 9h10v7.5H5z"></path></svg>Khóa sổ đến {{ lockNew }}</button>
                <button v-if="setting && setting.closing_date" class="btn-ghost" :disabled="busy" style="height:36px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--muted);font-size:13px;cursor:pointer" @click="unlockStep = 1">Bỏ khóa sổ…</button>
                <button class="btn-ghost" :disabled="busy" style="display:flex;align-items:center;gap:7px;height:36px;padding:0 14px;border:1px solid var(--primary);border-radius:8px;background:var(--primary-soft);color:var(--primary);font-size:13px;font-weight:600;cursor:pointer" @click="openVatClosing"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9l-2.5-2.5M16 13H7l2.5 2.5"></path></svg>Kết chuyển thuế GTGT</button>
              </template>
              <div v-if="lockStep === 1" style="display:flex;align-items:center;gap:10px;padding:8px 12px;border:1.5px solid var(--locked);border-radius:10px;background:var(--locked-soft);animation:popIn .14s ease">
                <span style="font-size:12.5px;font-weight:600;color:var(--locked)">Xác nhận khóa {{ lockCount }} chứng từ đến {{ lockNew }}? Bước 2/2</span>
                <button class="btn-locked" :disabled="busy" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--locked);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="doLock">{{ busy ? 'Đang khóa…' : 'Xác nhận khóa' }}</button>
                <button class="btn-ghost" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;cursor:pointer" @click="lockStep = 0">Hủy</button>
              </div>
              <!-- Bỏ khóa sổ (wire unlock — backend bắt buộc nhập lý do phục vụ audit) -->
              <div v-if="unlockStep === 1" style="display:flex;align-items:center;gap:10px;padding:8px 12px;border:1.5px solid var(--border2);border-radius:10px;background:var(--gray-soft);animation:popIn .14s ease;flex-wrap:wrap">
                <span style="font-size:12.5px;font-weight:600;color:var(--muted)">Bỏ khóa sổ (đang khóa đến {{ lockCur }})? Bước 2/2</span>
                <input v-model="unlockReason" placeholder="Lý do bỏ khóa (bắt buộc)" class="auto-input" style="width:240px;height:30px;border:1px solid var(--border);border-radius:7px;padding:0 8px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
                <button class="btn-locked" :disabled="busy" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--locked);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="doUnlock">{{ busy ? 'Đang bỏ khóa…' : 'Xác nhận bỏ khóa' }}</button>
                <button class="btn-ghost" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;cursor:pointer" @click="unlockStep = 0">Hủy</button>
              </div>
            </div>
          </div>

          <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
            <div style="padding:13px 16px;border-bottom:1px solid var(--border);font-size:13px;font-weight:600">Lịch sử khóa / bỏ khóa sổ</div>
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
              <thead><tr>
                <th style="padding:6px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Thời điểm</th>
                <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Người thực hiện</th>
                <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Hành động</th>
                <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Khóa đến</th>
                <th style="padding:6px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Lý do</th>
              </tr></thead>
              <tbody>
                <tr v-for="h in histRows" :key="h.key">
                  <td style="padding:8px 16px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;color:var(--muted);white-space:nowrap">{{ h.time }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:500">{{ h.user }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)"><span :style="{ background: h.bg, color: h.cl }" style="display:inline-flex;align-items:center;gap:6px;height:21px;padding:0 9px;border-radius:99px;font-size:11px;font-weight:600"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ h.act }}</span></td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;font-weight:500">{{ h.to }}</td>
                  <td style="padding:8px 16px;border-bottom:1px solid var(--border);color:var(--muted)">{{ h.reason }}</td>
                </tr>
                <tr v-if="!histRows.length">
                  <td colspan="5" style="padding:16px;border-bottom:1px solid var(--border);color:var(--faint);text-align:center">{{ histLoading ? 'Đang tải lịch sử…' : 'Chưa có lần khóa / bỏ khóa sổ nào' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:14px">
          <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
            <div style="display:flex;align-items:center;justify-content:space-between">
              <span style="font-size:13px;font-weight:600">Khóa sổ tự động</span>
              <button style="border:none;background:transparent;cursor:pointer;padding:0" @click="toggleAuto"><span :style="{ background: autoOn ? 'var(--locked)' : 'var(--border2)' }" style="display:block;width:34px;height:19px;border-radius:99px;position:relative;transition:background .15s"><span :style="{ left: (autoOn ? 17 : 2) + 'px' }" style="position:absolute;top:2px;width:15px;height:15px;border-radius:99px;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.25);transition:left .15s"></span></span></button>
            </div>
            <div style="font-size:11.5px;color:var(--faint);margin-top:4px;line-height:1.5">Tự động khóa chứng từ đến hết ngày hôm trước theo lịch.</div>
            <div :style="{ opacity: autoOn ? 1 : 0.45 }" style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px">
              <!-- Backend thật: scheduler daily + auto_close_offset_days (Vietnam Books Closing Setting) -->
              <div><label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Chu kỳ</label><input value="Hàng ngày" disabled title="Scheduler hệ thống chạy hàng ngày — chu kỳ cố định" class="auto-input" style="width:100%;height:30px;border:1px solid var(--border);border-radius:7px;padding:0 8px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--muted);outline:none;cursor:not-allowed"></div>
              <div><label style="display:block;font-size:11px;font-weight:600;color:var(--muted);margin-bottom:4px">Trễ (ngày)</label><input v-model="autoOffset" :disabled="!autoOn" type="number" min="0" class="auto-input" style="width:100%;height:30px;border:1px solid var(--border);border-radius:7px;padding:0 8px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums" @change="saveOffset"></div>
            </div>
            <div :style="{ color: autoOn ? 'var(--success)' : 'var(--faint)' }" style="display:flex;align-items:center;gap:7px;margin-top:12px;font-size:11.5px">
              <span style="width:7px;height:7px;border-radius:99px;background:currentColor"></span>{{ autoNote }}
            </div>
          </div>
          <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
            <div style="font-size:13px;font-weight:600;margin-bottom:9px">{{ lockCount }} chứng từ trong kỳ sẽ khóa</div>
            <div style="display:flex;flex-direction:column;gap:7px">
              <div v-for="b in breakdown" :key="b.label" style="display:flex;align-items:center;gap:9px;font-size:12px">
                <span style="color:var(--muted);width:88px;flex:none">{{ b.label }}</span>
                <span style="flex:1;height:6px;border-radius:99px;background:var(--surface2);overflow:hidden"><span :style="{ width: b.w + '%' }" style="display:block;height:100%;border-radius:99px;background:var(--locked);opacity:.7"></span></span>
                <span style="font-variant-numeric:tabular-nums;font-weight:600;width:26px;text-align:right">{{ b.n }}</span>
              </div>
            </div>
            <div style="font-size:11px;color:var(--faint);margin-top:11px">Kỳ khóa: {{ lockFrom }} — {{ lockNew }}</div>
          </div>
        </div>
      </div>
    </div>
    <VatClosingModal />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { getList, insertDoc, callMethod, request, toast } from '../../api.js'
import { toDMY, fromDMY, toDMYHM, addDaysISO, resolveCompany } from './glUtil.js'
import VatClosingModal from './VatClosingModal.vue'
import { openVatClosing } from './vatClosingStore.js'

// Nhóm chứng từ đếm preview "sẽ bị khóa" — map nhãn design → DocType thật
// (danh sách DocType bị closing guard chặn: hooks.py VN_CLOSED_BOOK_DOCTYPES)
const BREAKDOWN = [
  { label: 'Bán hàng', doctype: 'Sales Invoice' },
  { label: 'Mua hàng', doctype: 'Purchase Invoice' },
  { label: 'Tiền gửi', doctype: 'Payment Entry' },
  { label: 'Tiền mặt', doctype: 'Journal Entry' },
  { label: 'Kho', doctype: 'Stock Entry' }
]

const company = ref('')
const setting = ref(null) // doc Vietnam Books Closing Setting của company (null = chưa có bản ghi)
const lockNew = ref(endOfPrevQuarter())
const lockStep = ref(0)
const unlockStep = ref(0)
const unlockReason = ref('')
const busy = ref(false)
const history = ref([])
const histLoading = ref(true)
const breakdown = ref(BREAKDOWN.map((b) => ({ label: b.label, n: 0, w: 0 })))
const lockCount = ref(0)

// Khóa tự động: scheduler daily của backend, ngày mục tiêu = hôm nay − auto_close_offset_days
// (vietnam_books_closing_setting.process_auto_closing — chỉ dời tiến, không lùi)
const autoOffset = ref(0)
const autoNote = computed(() => {
  if (!autoOn.value) return 'Đang tắt — khóa thủ công khi cần'
  const n = Math.max(parseInt(autoOffset.value, 10) || 0, 0)
  return n === 0
    ? 'Đang bật — mỗi ngày tự khóa đến hết hôm nay'
    : 'Đang bật — mỗi ngày tự khóa đến hết ' + n + ' ngày trước'
})

const lockCur = computed(() =>
  setting.value && setting.value.closing_date ? toDMY(setting.value.closing_date) : 'Chưa khóa'
)
const lockFrom = computed(() =>
  setting.value && setting.value.closing_date
    ? toDMY(addDaysISO(String(setting.value.closing_date).slice(0, 10), 1))
    : 'đầu kỳ'
)
const autoOn = computed(() => !!(setting.value && setting.value.auto_close_enabled))

// executed_by (email User) → full_name thật, join 1 call getList User trong loadHistory
const userNames = ref({})

const histRows = computed(() =>
  history.value.map((h) => ({
    key: h.name,
    time: toDMYHM(h.executed_at),
    user:
      h.action === 'Khóa sổ tự động'
        ? 'Hệ thống (tự động)'
        : userNames.value[h.executed_by] || h.executed_by || '—',
    act: h.action,
    to: h.closing_date ? toDMY(h.closing_date) : '—',
    reason: h.reason || '—',
    bg: h.action === 'Bỏ khóa sổ' ? 'var(--gray-soft)' : 'var(--locked-soft)',
    cl: h.action === 'Bỏ khóa sổ' ? 'var(--muted)' : 'var(--locked)'
  }))
)

function pad(x) {
  return String(x).padStart(2, '0')
}

// Mặc định ngày khóa mới = ngày cuối quý trước (thói quen chốt số liệu theo quý)
function endOfPrevQuarter() {
  const d = new Date()
  const q = Math.floor(d.getMonth() / 3) // quý hiện tại 0..3
  const y = q === 0 ? d.getFullYear() - 1 : d.getFullYear()
  const endMonth = q === 0 ? 12 : q * 3
  const last = new Date(y, endMonth, 0).getDate()
  return pad(last) + '/' + pad(endMonth) + '/' + y
}

// ---------------- WIRE THẬT: Vietnam Books Closing Setting ----------------
async function loadSetting() {
  const rows = await getList(
    'Vietnam Books Closing Setting',
    { company: company.value },
    ['name', 'company', 'closing_date', 'auto_close_enabled', 'auto_close_offset_days'],
    1
  )
  setting.value = (rows && rows[0]) || null
  autoOffset.value = (setting.value && setting.value.auto_close_offset_days) || 0
}

// Mỗi company đúng 1 bản ghi (autoname field:company) — tạo lười khi cần thao tác
async function ensureSetting() {
  if (setting.value) return
  setting.value = await insertDoc({
    doctype: 'Vietnam Books Closing Setting',
    company: company.value,
    auto_close_enabled: 0
  })
}

// ---------------- WIRE THẬT: lịch sử = Vietnam Books Closing Log ----------------
async function loadHistory() {
  histLoading.value = true
  try {
    history.value = await request('GET', '/api/resource/Vietnam%20Books%20Closing%20Log', {
      filters: { company: company.value },
      fields: ['name', 'executed_at', 'executed_by', 'action', 'closing_date', 'reason'],
      order_by: 'executed_at desc',
      limit_page_length: 20
    })
    // Join 1 call: đổi executed_by (email) → full_name thật của User
    const emails = [...new Set(history.value.map((h) => h.executed_by).filter(Boolean))].filter(
      (u) => !(u in userNames.value)
    )
    if (emails.length) {
      const users = await getList('User', { name: ['in', emails] }, ['name', 'full_name'], 0)
      const map = { ...userNames.value }
      for (const u of users || []) map[u.name] = u.full_name || u.name
      userNames.value = map
    }
  } catch (e) {
    history.value = []
    toast('Không tải được lịch sử khóa sổ: ' + e.message, 'danger')
  } finally {
    histLoading.value = false
  }
}

// ---------------- WIRE THẬT: preview "N chứng từ sẽ bị khóa" (frappe.client.get_count) ----------------
async function refreshCounts() {
  const iso = fromDMY(lockNew.value)
  if (!iso || !company.value) return
  const cur =
    setting.value && setting.value.closing_date
      ? String(setting.value.closing_date).slice(0, 10)
      : null
  const ns = await Promise.all(
    BREAKDOWN.map(async (b) => {
      const filters = [
        [b.doctype, 'company', '=', company.value],
        [b.doctype, 'docstatus', '<', 2],
        [b.doctype, 'posting_date', '<=', iso]
      ]
      if (cur) filters.push([b.doctype, 'posting_date', '>', cur])
      try {
        const n = await request('GET', '/api/method/frappe.client.get_count', {
          doctype: b.doctype,
          filters
        })
        return Number(n) || 0
      } catch (e) {
        return 0
      }
    })
  )
  const max = Math.max(1, ...ns)
  breakdown.value = BREAKDOWN.map((b, i) => ({
    label: b.label,
    n: ns[i],
    w: Math.round((ns[i] / max) * 100)
  }))
  lockCount.value = ns.reduce((a, x) => a + x, 0)
}

// ---------------- WIRE THẬT: Khóa sổ = run_doc_method set_closing ----------------
function goLock1() {
  if (!fromDMY(lockNew.value)) {
    toast('Ngày khóa mới không hợp lệ — nhập theo dạng dd/mm/yyyy', 'warning')
    return
  }
  lockStep.value = 1
}

async function doLock() {
  const iso = fromDMY(lockNew.value)
  if (!iso || busy.value) return
  busy.value = true
  try {
    await ensureSetting()
    await callMethod('run_doc_method', {
      dt: 'Vietnam Books Closing Setting',
      dn: setting.value.name,
      method: 'set_closing',
      args: JSON.stringify({ closing_date: iso, reason: 'Khóa sổ từ màn hình Tổng hợp' })
    })
    toast(
      'Đã khóa sổ đến ' + lockNew.value + ' — ' + lockCount.value + ' chứng từ chuyển trạng thái Đã khóa sổ',
      'locked'
    )
    lockStep.value = 0
    await loadSetting()
    loadHistory()
    refreshCounts()
  } catch (e) {
    toast('Không khóa sổ được: ' + e.message, 'danger')
  } finally {
    busy.value = false
  }
}

// ---------------- WIRE THẬT: Bỏ khóa sổ = run_doc_method unlock (bắt buộc lý do) ----------------
async function doUnlock() {
  if (busy.value) return
  if (!(unlockReason.value || '').trim()) {
    toast('Vui lòng nhập lý do bỏ khóa sổ (bắt buộc để phục vụ audit)', 'warning')
    return
  }
  busy.value = true
  try {
    await callMethod('run_doc_method', {
      dt: 'Vietnam Books Closing Setting',
      dn: setting.value.name,
      method: 'unlock',
      args: JSON.stringify({ reason: unlockReason.value.trim() })
    })
    toast('Đã bỏ khóa sổ (trước đó khóa đến ' + lockCur.value + ')', 'info')
    unlockStep.value = 0
    unlockReason.value = ''
    await loadSetting()
    loadHistory()
    refreshCounts()
  } catch (e) {
    toast('Không bỏ khóa sổ được: ' + e.message, 'danger')
  } finally {
    busy.value = false
  }
}

// ---------------- WIRE THẬT: toggle khóa tự động = auto_close_enabled ----------------
async function toggleAuto() {
  if (busy.value) return
  busy.value = true
  try {
    await ensureSetting()
    const next = autoOn.value ? 0 : 1
    const updated = await request(
      'PUT',
      '/api/resource/Vietnam%20Books%20Closing%20Setting/' + encodeURIComponent(setting.value.name),
      { auto_close_enabled: next }
    )
    setting.value = Object.assign({}, setting.value, updated)
    toast(next ? 'Đã bật khóa sổ tự động' : 'Đã tắt khóa sổ tự động', 'info')
  } catch (e) {
    toast('Không đổi được khóa sổ tự động: ' + e.message, 'danger')
  } finally {
    busy.value = false
  }
}

// Lưu số ngày trễ (auto_close_offset_days) — field Int thật của Closing Setting
async function saveOffset() {
  const n = Math.max(parseInt(autoOffset.value, 10) || 0, 0)
  autoOffset.value = n
  try {
    await ensureSetting()
    const updated = await request(
      'PUT',
      '/api/resource/Vietnam%20Books%20Closing%20Setting/' + encodeURIComponent(setting.value.name),
      { auto_close_offset_days: n }
    )
    setting.value = Object.assign({}, setting.value, updated)
    toast('Đã lưu khóa tự động: trễ ' + n + ' ngày', 'info')
  } catch (e) {
    toast('Không lưu được số ngày trễ: ' + e.message, 'danger')
  }
}

watch(lockNew, () => {
  lockStep.value = 0
  refreshCounts()
})

onMounted(async () => {
  company.value = await resolveCompany()
  try {
    await loadSetting()
  } catch (e) {
    toast('Không đọc được thiết lập khóa sổ: ' + e.message, 'danger')
  }
  refreshCounts()
  loadHistory()
})
</script>

<style scoped>
/* style-hover / style-focus của design → CSS tương đương */
.btn-locked:hover { opacity: .92; }
.btn-locked:disabled { opacity: .6; cursor: default; }
.btn-ghost:hover { border-color: var(--border2) !important; }
.lock-date:focus { box-shadow: 0 0 0 3px var(--locked-soft); }
.auto-input:focus { border-color: var(--locked) !important; }
</style>
