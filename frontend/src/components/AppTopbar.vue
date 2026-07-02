<script setup>
// AppTopbar — port pixel-faithful từ design (dòng 60-146) + backdrop menu (dòng 2652)
// Công ty / Năm dữ liệu (Fiscal Year) / Thông báo (Notification Log): API THẬT,
// 3 state loading / empty / error — KHÔNG còn dữ liệu mẫu.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, getList, request, useToast } from '../api'

const props = defineProps({ isDark: { type: Boolean, default: false } })
const emit = defineEmits(['toggle-theme', 'open-palette', 'toggle-ai'])

const router = useRouter()
const { toast } = useToast()

const menuOpen = ref(null) // 'company' | 'year' | 'bell' | 'avatar' | null
function toggleMenu(m) {
  menuOpen.value = menuOpen.value === m ? null : m
  if (menuOpen.value === 'bell' && !ntLoading.value) loadNotifs()
}
function closeMenus() {
  menuOpen.value = null
}

// ---- Công ty: danh sách Company thật (loading / empty / error, không fallback mẫu) ----
const companies = ref([])
const coLoading = ref(true)
const coError = ref('')
const currentCompany = ref(localStorage.getItem('toka-company') || '')
const currentCompanyLabel = computed(() => {
  if (currentCompany.value) {
    const c = companies.value.find((x) => x.name === currentCompany.value)
    return c ? c.company_name || c.name : currentCompany.value
  }
  if (coLoading.value) return 'Đang tải…'
  return 'Chọn công ty'
})
async function loadCompanies() {
  coLoading.value = true
  coError.value = ''
  try {
    const rows = await getList('Company', {}, ['name', 'company_name', 'abbr', 'tax_id'], 50, 'name asc')
    companies.value = rows || []
    if (!currentCompany.value && companies.value.length) {
      currentCompany.value = companies.value[0].name
      localStorage.setItem('toka-company', currentCompany.value)
      window.dispatchEvent(new CustomEvent('toka:company', { detail: currentCompany.value }))
    }
  } catch (e) {
    companies.value = []
    coError.value = e.message || 'Không tải được danh sách công ty'
  } finally {
    coLoading.value = false
  }
}
function companySub(c) {
  return c.tax_id ? 'MST ' + c.tax_id : c.abbr ? 'Viết tắt ' + c.abbr : c.name
}
function pickCompany(c) {
  const changed = c.name !== currentCompany.value
  currentCompany.value = c.name
  localStorage.setItem('toka-company', c.name)
  closeMenus()
  if (changed) {
    window.dispatchEvent(new CustomEvent('toka:company', { detail: c.name }))
    toast('Đã chuyển sang ' + (c.company_name || c.name), 'info')
  }
}

// ---- Năm dữ liệu: Fiscal Year thật (lưu localStorage + phát event 'toka:fiscal-year') ----
const fys = ref([])
const fyLoading = ref(true)
const fyError = ref('')
const currentFy = ref(null) // {name, year_start_date, year_end_date}
try {
  const stored = JSON.parse(localStorage.getItem('toka-fiscal-year') || 'null')
  if (stored && stored.name) currentFy.value = stored
} catch (e) {
  /* localStorage hỏng — bỏ qua */
}
const currentFyLabel = computed(() => {
  if (currentFy.value) return currentFy.value.name
  return fyLoading.value ? '…' : '—'
})
function saveFy(f, announce) {
  currentFy.value = { name: f.name, year_start_date: f.year_start_date, year_end_date: f.year_end_date }
  localStorage.setItem('toka-fiscal-year', JSON.stringify(currentFy.value))
  window.dispatchEvent(new CustomEvent('toka:fiscal-year', { detail: currentFy.value }))
  if (announce) toast('Đã mở dữ liệu năm ' + f.name, 'info')
}
async function loadFiscalYears() {
  fyLoading.value = true
  fyError.value = ''
  try {
    const rows = await getList(
      'Fiscal Year',
      { disabled: 0 },
      ['name', 'year_start_date', 'year_end_date'],
      20,
      'year_start_date desc'
    )
    fys.value = rows || []
    const known = currentFy.value && fys.value.find((f) => f.name === currentFy.value.name)
    if (!known && fys.value.length) {
      const today = new Date().toISOString().slice(0, 10)
      const active = fys.value.find((f) => f.year_start_date <= today && today <= f.year_end_date)
      saveFy(active || fys.value[0], false)
    }
  } catch (e) {
    fys.value = []
    fyError.value = e.message || 'Không tải được năm tài chính'
  } finally {
    fyLoading.value = false
  }
}
function pickFy(f) {
  const changed = !currentFy.value || f.name !== currentFy.value.name
  saveFy(f, changed)
  closeMenus()
}

// ---- Thông báo: Notification Log thật + đánh dấu đã đọc qua set_value ----
const notifs = ref([])
const ntLoading = ref(false)
const ntError = ref('')
const ntLoaded = ref(false)
const hasUnread = computed(() => notifs.value.some((n) => !n.read))
const NT_COLORS = {
  Alert: 'var(--warning)',
  Success: 'var(--success)',
  Assignment: 'var(--locked)',
  Share: 'var(--locked)',
  'Energy Point': 'var(--success)'
}
function stripHtml(s) {
  return String(s || '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/\s+/g, ' ')
    .trim()
}
function timeAgo(s) {
  const d = new Date(String(s || '').replace(' ', 'T'))
  if (isNaN(d.getTime())) return ''
  const mins = (Date.now() - d.getTime()) / 60000
  if (mins < 1) return 'Vừa xong'
  if (mins < 60) return Math.floor(mins) + ' phút trước'
  if (mins < 1440) return Math.floor(mins / 60) + ' giờ trước'
  const hhmm = String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0')
  const yst = new Date()
  yst.setDate(yst.getDate() - 1)
  if (d.toDateString() === yst.toDateString()) return 'Hôm qua, ' + hhmm
  return (
    String(d.getDate()).padStart(2, '0') + '/' + String(d.getMonth() + 1).padStart(2, '0') + '/' + d.getFullYear() + ' ' + hhmm
  )
}
async function loadNotifs() {
  ntLoading.value = true
  ntError.value = ''
  try {
    const filters = {}
    if (bootUser) filters.for_user = bootUser
    const rows = await getList(
      'Notification Log',
      filters,
      ['name', 'subject', 'type', 'read', 'creation'],
      15,
      'creation desc'
    )
    notifs.value = (rows || []).map((r) => ({
      name: r.name,
      t: stripHtml(r.subject) || '(không có nội dung)',
      time: timeAgo(r.creation),
      read: !!r.read,
      cl: NT_COLORS[r.type] || 'var(--primary)'
    }))
    ntLoaded.value = true
  } catch (e) {
    ntError.value = e.message || 'Không tải được thông báo'
  } finally {
    ntLoading.value = false
  }
}
async function markRead(n) {
  if (n.read) return
  n.read = true // optimistic — hiển thị ngay
  try {
    await callMethod('frappe.client.set_value', {
      doctype: 'Notification Log',
      name: n.name,
      fieldname: 'read',
      value: 1
    })
  } catch (e) {
    n.read = false
    toast('Không đánh dấu đã đọc được — thử lại', 'warning')
  }
}
async function markAllRead() {
  const unread = notifs.value.filter((n) => !n.read)
  for (const n of unread) await markRead(n)
}

// ---- User từ boot (jinja) ----
const bootUser = (window.boot && window.boot.user) || ''
const userInitials = computed(() => {
  const u = bootUser || 'TK'
  const base = u.split('@')[0].replace(/[^a-zA-Z0-9]/g, ' ').trim()
  const parts = base.split(/\s+/).filter(Boolean)
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase()
  return base.slice(0, 2).toUpperCase() || 'TK'
})

const avatarMenu = [
  { label: 'Thiết lập cá nhân', cl: 'var(--text)', act: () => { closeMenus(); router.push('/thiet-lap') } },
  { label: 'Phân quyền người dùng', cl: 'var(--text)', act: () => { closeMenus(); router.push('/phan-quyen') } },
  { label: 'Nhật ký truy cập', cl: 'var(--text)', act: () => { closeMenus(); toast('Nhật ký truy cập — giai đoạn sau', 'info') } },
  { label: 'Đăng xuất', cl: 'var(--danger)', act: logout }
]
async function logout() {
  closeMenus()
  try {
    await request('POST', '/api/method/logout')
    window.location.href = '/login?redirect-to=/kt'
  } catch (e) {
    toast('Không đăng xuất được — thử lại', 'warning')
  }
}

function goMobile() {
  toast('Bản mobile (prototype) — giai đoạn sau', 'info')
}

onMounted(() => {
  loadCompanies()
  loadFiscalYears()
  loadNotifs()
})
</script>

<template>
  <header style="display:flex;align-items:center;gap:8px;height:52px;padding:0 16px;background:var(--surface);border-bottom:1px solid var(--border);flex:none;position:relative;z-index:60">
    <!-- Chọn công ty -->
    <div style="position:relative">
      <button class="hv-surface2" style="display:flex;align-items:center;gap:7px;height:32px;padding:0 10px;border:none;border-radius:6px;background:transparent;color:var(--text);font-size:13px;font-weight:600;cursor:pointer;letter-spacing:-.01em;font-family:inherit" @click="toggleMenu('company')">
        <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--muted)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8l7-4.5L17 8M4.5 8v8M15.5 8v8M8 16v-4.5h4V16M2.5 16h15"></path></svg>
        <span style="max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ currentCompanyLabel }}</span>
        <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="var(--faint)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg>
      </button>
      <div v-if="menuOpen === 'company'" style="position:absolute;top:38px;left:0;width:300px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:6px;z-index:70;animation:popIn .14s ease">
        <div style="font-size:11px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.05em;padding:8px 10px 5px">Chọn công ty / chi nhánh</div>
        <div v-if="coLoading" class="dd-state">Đang tải danh sách công ty…</div>
        <div v-else-if="coError" class="dd-state">
          <div style="color:var(--danger)">Không tải được danh sách công ty</div>
          <button class="dd-retry" @click.stop="loadCompanies">Thử lại</button>
        </div>
        <div v-else-if="!companies.length" class="dd-state">
          <div>Chưa có công ty nào trong hệ thống</div>
          <button class="dd-retry" @click.stop="closeMenus(); router.push('/thiet-lap')">Mở thiết lập</button>
        </div>
        <template v-else>
          <button v-for="c in companies" :key="c.name" class="hv-surface2" style="display:flex;align-items:center;gap:10px;width:100%;padding:8px 10px;border:none;border-radius:7px;background:transparent;cursor:pointer;text-align:left;font-family:inherit" @click="pickCompany(c)">
            <div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:500;color:var(--text)">{{ c.company_name || c.name }}</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ companySub(c) }}</div></div>
            <svg v-if="c.name === currentCompany" viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
          </button>
        </template>
        <div style="border-top:1px solid var(--border);margin:5px 4px 2px;padding:7px 6px 3px;font-size:11.5px;color:var(--faint)">Lựa chọn được ghi nhớ — không hỏi lại khi vào app</div>
      </div>
    </div>
    <div style="width:1px;height:18px;background:var(--border);flex:none"></div>
    <!-- Năm dữ liệu (Fiscal Year thật) -->
    <div style="position:relative">
      <button class="hv-surface2-text" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 10px;border:none;border-radius:6px;background:transparent;color:var(--muted);font-size:13px;font-weight:500;cursor:pointer;white-space:nowrap;flex:none;font-family:inherit" @click="toggleMenu('year')">
        <span>Dữ liệu năm {{ currentFyLabel }}</span>
        <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="var(--faint)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg>
      </button>
      <div v-if="menuOpen === 'year'" style="position:absolute;top:38px;left:0;width:220px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:6px;z-index:70;animation:popIn .14s ease">
        <div v-if="fyLoading" class="dd-state">Đang tải năm tài chính…</div>
        <div v-else-if="fyError" class="dd-state">
          <div style="color:var(--danger)">Không tải được năm tài chính</div>
          <button class="dd-retry" @click.stop="loadFiscalYears">Thử lại</button>
        </div>
        <div v-else-if="!fys.length" class="dd-state">
          <div>Chưa có năm tài chính</div>
          <button class="dd-retry" @click.stop="closeMenus(); router.push('/thiet-lap')">Mở thiết lập</button>
        </div>
        <template v-else>
          <button v-for="f in fys" :key="f.name" class="hv-surface2" style="display:flex;align-items:center;justify-content:space-between;width:100%;padding:8px 10px;border:none;border-radius:7px;background:transparent;cursor:pointer;font-size:13px;font-weight:500;color:var(--text);font-family:inherit" @click="pickFy(f)">
            <span>Dữ liệu năm {{ f.name }}</span>
            <svg v-if="currentFy && f.name === currentFy.name" viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--primary)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
          </button>
        </template>
      </div>
    </div>
    <div style="flex:1"></div>
    <!-- Ô tìm kiếm Ctrl+K -->
    <button class="search-btn" @click="emit('open-palette')">
      <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
      <span style="flex:1;text-align:left">Tìm kiếm hoặc gõ lệnh…</span>
      <span style="display:flex;gap:3px"><kbd style="font-family:inherit;font-size:10.5px;font-weight:600;padding:2px 5px;border:1px solid var(--border);border-radius:4px;background:var(--surface);color:var(--faint)">Ctrl</kbd><kbd style="font-family:inherit;font-size:10.5px;font-weight:600;padding:2px 5px;border:1px solid var(--border);border-radius:4px;background:var(--surface);color:var(--faint)">K</kbd></span>
    </button>
    <!-- Trợ lý AI -->
    <div style="border-radius:99px;padding:1px;background:var(--ai-grad);flex:none">
      <button class="hv-surface2" title="Trợ lý AI — panel bên phải, không popup" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:none;border-radius:99px;background:var(--surface);cursor:pointer;white-space:nowrap;font-family:inherit" @click="emit('toggle-ai')">
        <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="var(--locked)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8z"></path></svg>
        <span style="font-size:12px;font-weight:600;background:var(--ai-grad);-webkit-background-clip:text;background-clip:text;color:transparent">Trợ lý AI</span>
      </button>
    </div>
    <!-- Mobile -->
    <button class="icon-btn" title="Xem bản mobile (prototype)" @click="goMobile">
      <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2.5h8a1 1 0 011 1v13a1 1 0 01-1 1H6a1 1 0 01-1-1v-13a1 1 0 011-1zM8.5 15.5h3"></path></svg>
    </button>
    <!-- Theme -->
    <button class="icon-btn" title="Chuyển giao diện sáng / tối" @click="emit('toggle-theme')">
      <svg v-if="isDark" viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13.5a3.5 3.5 0 100-7 3.5 3.5 0 000 7zM10 2v1.6M10 16.4V18M2 10h1.6M16.4 10H18M4.3 4.3l1.2 1.2M14.5 14.5l1.2 1.2M15.7 4.3l-1.2 1.2M5.5 14.5l-1.2 1.2"></path></svg>
      <svg v-else viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 11.5A7 7 0 018.5 3.5a7 7 0 108 8z"></path></svg>
    </button>
    <!-- Chuông (Notification Log thật) -->
    <div style="position:relative">
      <button class="icon-btn" title="Thông báo" style="position:relative" @click="toggleMenu('bell')">
        <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M15.5 14H4.5c1-1.2 1.5-2 1.5-5a4 4 0 118 0c0 3 .5 3.8 1.5 5zM8.5 16.5a1.6 1.6 0 003 0"></path></svg>
        <span v-if="hasUnread" style="position:absolute;top:6px;right:7px;width:7px;height:7px;border-radius:99px;background:var(--danger);border:1.5px solid var(--surface)"></span>
      </button>
      <div v-if="menuOpen === 'bell'" style="position:absolute;top:38px;right:0;width:330px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:6px;z-index:70;animation:popIn .14s ease">
        <div style="display:flex;align-items:center;padding:8px 10px 5px">
          <div style="font-size:11px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.05em;flex:1">Thông báo</div>
          <button v-if="hasUnread" style="border:none;background:transparent;color:var(--primary);font-size:11px;font-weight:600;cursor:pointer;font-family:inherit;padding:0" @click.stop="markAllRead">Đọc tất cả</button>
        </div>
        <div v-if="ntLoading && !notifs.length" class="dd-state">Đang tải thông báo…</div>
        <div v-else-if="ntError && !notifs.length" class="dd-state">
          <div style="color:var(--danger)">Không tải được thông báo</div>
          <button class="dd-retry" @click.stop="loadNotifs">Thử lại</button>
        </div>
        <div v-else-if="!notifs.length" class="dd-state">
          <svg viewBox="0 0 20 20" width="22" height="22" fill="none" stroke="var(--faint)" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" style="margin:0 auto 6px;display:block"><path d="M15.5 14H4.5c1-1.2 1.5-2 1.5-5a4 4 0 118 0c0 3 .5 3.8 1.5 5zM8.5 16.5a1.6 1.6 0 003 0"></path></svg>
          <div>Không có thông báo nào</div>
        </div>
        <template v-else>
          <div v-for="n in notifs" :key="n.name" class="hv-surface2" style="display:flex;gap:9px;padding:8px 10px;border-radius:7px;cursor:pointer" @click="markRead(n)">
            <span :style="{ width: '7px', height: '7px', borderRadius: '99px', background: n.read ? 'var(--border2)' : n.cl, flex: 'none', marginTop: '5px' }"></span>
            <div style="flex:1;min-width:0"><div :style="{ fontSize: '12.5px', color: n.read ? 'var(--muted)' : 'var(--text)', lineHeight: 1.4 }">{{ n.t }}</div><div style="font-size:11px;color:var(--faint);margin-top:2px">{{ n.time }}</div></div>
          </div>
        </template>
      </div>
    </div>
    <!-- Avatar -->
    <div style="position:relative">
      <button class="avatar-btn" @click="toggleMenu('avatar')">
        <div style="width:28px;height:28px;border-radius:99px;background:var(--primary-soft);color:var(--primary);display:grid;place-items:center;font-size:11.5px;font-weight:700">{{ userInitials }}</div>
      </button>
      <div v-if="menuOpen === 'avatar'" style="position:absolute;top:38px;right:0;width:240px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:6px;z-index:70;animation:popIn .14s ease">
        <div style="padding:9px 10px;border-bottom:1px solid var(--border);margin-bottom:4px"><div style="font-size:13px;font-weight:600">{{ bootUser || 'Người dùng' }}</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Toka Kế Toán</div></div>
        <button v-for="a in avatarMenu" :key="a.label" class="hv-surface2" :style="{ display: 'block', width: '100%', padding: '8px 10px', border: 'none', borderRadius: '7px', background: 'transparent', cursor: 'pointer', fontSize: '13px', textAlign: 'left', color: a.cl, fontFamily: 'inherit' }" @click="a.act()">{{ a.label }}</button>
      </div>
    </div>
    <!-- Backdrop đóng menu (design dòng 2652) -->
    <div v-if="menuOpen" style="position:fixed;inset:0;z-index:55" @click="closeMenus"></div>
  </header>
</template>

<style scoped>
.hv-surface2:hover{background:var(--surface2) !important}
.hv-surface2-text:hover{background:var(--surface2);color:var(--text)}
.search-btn{display:flex;align-items:center;gap:8px;width:clamp(180px,26vw,300px);height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--bg);color:var(--faint);font-size:12.5px;cursor:pointer;white-space:nowrap;font-family:inherit}
.search-btn:hover{border-color:var(--border2);color:var(--muted)}
.icon-btn{display:grid;place-items:center;width:32px;height:32px;border:none;border-radius:6px;background:transparent;color:var(--muted);cursor:pointer;font-family:inherit}
.icon-btn:hover{background:var(--surface2);color:var(--text)}
.avatar-btn{display:flex;align-items:center;gap:0;border:none;background:transparent;cursor:pointer;padding:2px;border-radius:99px;font-family:inherit}
.avatar-btn:hover{box-shadow:0 0 0 3px var(--primary-ring)}
.dd-state{padding:14px 10px;font-size:12px;color:var(--faint);text-align:center;line-height:1.5}
.dd-retry{margin-top:7px;height:26px;padding:0 12px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit}
.dd-retry:hover{background:var(--surface2)}
</style>
