<template>
  <!-- 10 Phân quyền người dùng — port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1609-1678),
       wire api/permissions.get_matrix + set_perm + get_users_by_role THẬT -->
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none;flex-wrap:wrap">
      <h1 style="margin:0;font-size:15.5px;font-weight:600;letter-spacing:-.01em">Phân quyền người dùng</h1>
      <span style="font-size:11.5px;color:var(--faint)">{{ roleNames.length }} vai trò theo chức danh kế toán VN · ma trận 7 quyền</span>
      <div style="flex:1"></div>
      <div style="display:flex;align-items:center;gap:7px;height:30px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--bg);width:210px">
        <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
        <input v-model="pqQ" placeholder="Tìm quyền, chứng từ…" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
      </div>
      <button @click="toggleCompare" :style="{ borderColor: pqCompare ? 'var(--locked)' : 'var(--border)', background: pqCompare ? 'var(--locked-soft)' : 'var(--surface)', color: pqCompare ? 'var(--locked)' : 'var(--muted)' }" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;font-size:12px;font-weight:600;cursor:pointer">So sánh 2 vai trò</button>
      <button class="btn-ghost" @click="viewAs" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:500;cursor:pointer">Xem với tư cách…</button>
      <button disabled title="Chưa kết nối nhật ký thay đổi quyền — sẽ bật khi có audit log server" style="height:30px;padding:0 11px;border:none;border-radius:7px;background:transparent;color:var(--faint);font-size:12px;font-weight:600;cursor:not-allowed;opacity:.6">Log thay đổi quyền</button>
    </div>

    <!-- Loading -->
    <div v-if="loading" style="flex:1;display:grid;place-items:center;color:var(--faint);font-size:12.5px">Đang tải ma trận phân quyền…</div>

    <!-- Error -->
    <div v-else-if="error" style="flex:1;display:grid;place-items:center;padding:24px">
      <div style="text-align:center;max-width:460px">
        <div style="width:44px;height:44px;border-radius:12px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 6v5M10 13.5v.1M10 2.5a7.5 7.5 0 100 15 7.5 7.5 0 000-15z"></path></svg></div>
        <div style="font-size:13px;font-weight:600">Không tải được ma trận phân quyền</div>
        <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ error }}</div>
        <div v-if="permissionDenied" style="font-size:11.5px;color:var(--faint);margin-top:6px">Cần vai trò Quản trị hệ thống hoặc Kế toán trưởng để xem màn này.</div>
        <button class="btn-ghost" @click="load" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
      </div>
    </div>

    <div v-else style="flex:1;display:flex;min-height:0">
      <RoleList :roles="roleItems" :pick-hint="pqPickHint" @pick="pickRole" />
      <div style="flex:1;overflow:auto;min-width:0;padding:16px 20px 32px">
        <div v-if="pqCompare" style="display:flex;align-items:center;gap:10px;margin-bottom:12px;font-size:12px">
          <span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-weight:600"><span style="width:8px;height:8px;border-radius:3px;background:currentColor"></span>A · {{ pqRole }}</span>
          <span style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:99px;background:var(--locked-soft);color:var(--locked);font-weight:600"><span style="width:8px;height:8px;border-radius:3px;background:currentColor"></span>B · {{ pqRole2 }}</span>
          <span style="color:var(--faint)">Chọn vai trò B ở danh sách trái · các ô khác biệt được tô nền vàng</span>
        </div>

        <!-- Danh sách user của vai trò A (get_users_by_role) -->
        <div v-if="!pqCompare && usersA.length" style="display:flex;align-items:center;gap:8px;margin-bottom:12px;font-size:12px;flex-wrap:wrap">
          <span style="color:var(--faint)">{{ usersA.length }} người dùng mang vai trò {{ pqRole }}:</span>
          <span v-for="u in usersA" :key="u.user" style="display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:99px;background:var(--surface2);color:var(--text);font-weight:500"><span style="width:6px;height:6px;border-radius:99px;background:var(--primary)"></span>{{ u.full_name || u.user }}</span>
        </div>
        <div v-else-if="!pqCompare && !usersLoading" style="margin-bottom:12px;font-size:12px;color:var(--faint)">Chưa có người dùng nào được gán vai trò {{ pqRole }}.</div>

        <PermissionMatrix :cols="pqColLabels" :rows="pqRows" @toggle="toggleCell" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { callMethod, toast } from '../api.js'
import RoleList from './permission/RoleList.vue'
import PermissionMatrix from './permission/PermissionMatrix.vue'

const BASE = 'vn_accounting.api.permissions.'

const pqQ = ref('')
const pqCompare = ref(false)
const pqRole = ref('')
const pqRole2 = ref('')

const loading = ref(true)
const error = ref('')
const permissionDenied = ref(false)

// Dữ liệu ma trận THẬT từ get_matrix
const matrix = reactive({
  roles: [],
  columns: [], // [{key,label,ptypes|null,note?}]
  groups: [], // [{group, items:[{doctype,label_vi,is_submittable}]}]
  perms: {}, // {role:{doctype:{read,write,...,merge:null}}}
  sources: {}
})

const usersA = ref([])
const usersLoading = ref(false)

const roleNames = computed(() => matrix.roles)
const pqColLabels = computed(() => matrix.columns.map((c) => c.label))

const pqPickHint = computed(() => (pqCompare.value ? '— click chọn vai trò B' : ''))

const roleItems = computed(() =>
  roleNames.value.map((name) => {
    const isA = name === pqRole.value
    const isB = pqCompare.value && name === pqRole2.value
    return {
      name,
      fw: isA || isB ? 600 : 400,
      bg: isA ? 'var(--primary-soft)' : isB ? 'var(--locked-soft)' : 'transparent',
      hbg: isA ? 'var(--primary-soft)' : isB ? 'var(--locked-soft)' : 'var(--surface2)',
      dot: isA ? 'var(--primary)' : isB ? 'var(--locked)' : 'var(--border2)',
      tag: isA ? 'A' : isB ? 'B' : '',
      tagCl: isA ? 'var(--primary)' : 'var(--locked)'
    }
  })
)

function norm(s) {
  return String(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd')
}

// Trạng thái 1 ô (cột × doctype) cho 1 role:
//   { on: bool, disabled: bool, title }
// - cột "Gộp" (ptypes=null) → luôn disabled.
// - cột có ptype submit/cancel mà cell.submit/cancel=null (doctype không submittable) → disabled.
// - "on" = tất cả ptype của cột đều bật.
function cellState(role, doctype, col) {
  const cell = (matrix.perms[role] || {})[doctype] || {}
  if (col.ptypes === null) {
    return { on: false, disabled: true, title: (col.note || 'Không hỗ trợ') }
  }
  let anyNull = false
  let allOn = true
  for (const p of col.ptypes) {
    const v = cell[p]
    if (v === null || v === undefined) { anyNull = true; continue }
    if (!v) allOn = false
  }
  if (anyNull) {
    return { on: false, disabled: true, title: 'Chứng từ không ghi sổ được — quyền ' + col.ptypes.join('/') + ' không áp dụng' }
  }
  return { on: allOn, disabled: false, title: '' }
}

const filteredGroups = computed(() => {
  const q = norm(pqQ.value.trim())
  if (!q) return matrix.groups
  return matrix.groups
    .map((g) => ({ group: g.group, items: g.items.filter((it) => norm(it.label_vi).indexOf(q) >= 0 || norm(it.doctype).indexOf(q) >= 0) }))
    .filter((g) => g.items.length)
})

const pqRows = computed(() => {
  const cols = matrix.columns
  const rows = []
  for (const g of filteredGroups.value) {
    rows.push({
      label: g.group, span: cols.length + 1, cells: [],
      rowBg: 'var(--surface2)', pad: '7px 16px', fs: '10.5px', fw: 700, cl: 'var(--faint)', tt: 'uppercase', ls: '.06em'
    })
    for (const it of g.items) {
      rows.push({
        label: it.label_vi, span: 1, rowBg: 'transparent', pad: '6px 16px', fs: '12.5px', fw: 500, cl: 'var(--text)', tt: 'none', ls: '0',
        cells: cols.map((col) => {
          const a = cellState(pqRole.value, it.doctype, col)
          if (pqCompare.value) {
            const b = cellState(pqRole2.value, it.doctype, col)
            return {
              single: false, dual: true, bg: a.on !== b.on ? 'var(--warning-soft)' : 'transparent',
              aBg: a.on ? 'var(--primary)' : 'transparent', aBd: a.on ? 'var(--primary)' : 'var(--border2)',
              bBg: b.on ? 'var(--locked)' : 'transparent', bBd: b.on ? 'var(--locked)' : 'var(--border2)'
            }
          }
          return {
            single: true, dual: false, on: a.on, disabled: a.disabled, bg: 'transparent',
            bd: a.disabled ? 'var(--border)' : a.on ? 'var(--primary)' : 'var(--border2)',
            fill: a.on ? 'var(--primary)' : 'transparent',
            title: a.disabled ? a.title : col.label + ' — ' + it.label_vi + (a.on ? ' · đang bật' : ' · đang tắt'),
            doctype: it.doctype, colKey: col.key
          }
        })
      })
    }
  }
  return rows
})

function toggleCompare() {
  pqCompare.value = !pqCompare.value
  if (pqCompare.value && !pqRole2.value) {
    pqRole2.value = roleNames.value.find((n) => n !== pqRole.value) || ''
  }
}

function pickRole(name) {
  if (pqCompare.value && name !== pqRole.value) pqRole2.value = name
  else pqRole.value = name
}

async function toggleCell(cell) {
  if (cell.disabled) return
  const role = pqRole.value
  const col = matrix.columns.find((c) => c.key === cell.colKey)
  if (!col || !col.ptypes) return
  const st = cellState(role, cell.doctype, col)
  const newValue = st.on ? 0 : 1
  // Cột gộp (Toàn quyền/Sử dụng/Xóa) → nhiều set_perm tuần tự theo col.ptypes
  try {
    let last = null
    for (const ptype of col.ptypes) {
      last = await callMethod(BASE + 'set_perm', { role, doctype: cell.doctype, ptype, value: newValue })
    }
    // Cập nhật lại ô perm của role từ kết quả server (đã gồm merge:null)
    if (last && last.perms) {
      if (!matrix.perms[role]) matrix.perms[role] = {}
      matrix.perms[role][cell.doctype] = last.perms
    }
    const it = matrix.groups.flatMap((g) => g.items).find((x) => x.doctype === cell.doctype)
    toast(`${newValue ? 'Đã bật' : 'Đã tắt'} quyền “${col.label}” — ${it ? it.label_vi : cell.doctype} cho ${role}`, 'success')
  } catch (e) {
    toast('Không cập nhật được quyền: ' + e.message, 'danger')
    // Đồng bộ lại từ server để tránh lệch UI
    await load(true)
  }
}

function viewAs() {
  if (!pqRole.value) return
  if (usersA.value.length) {
    toast(`Vai trò ${pqRole.value} đang gán cho ${usersA.value.length} người dùng: ${usersA.value.map((u) => u.full_name || u.user).join(', ')}`, 'info')
  } else {
    toast(`Chưa có người dùng nào mang vai trò ${pqRole.value}`, 'warning')
  }
}

async function loadUsers() {
  if (!pqRole.value) { usersA.value = []; return }
  usersLoading.value = true
  try {
    usersA.value = await callMethod(BASE + 'get_users_by_role', { role: pqRole.value })
  } catch (e) {
    usersA.value = []
  } finally {
    usersLoading.value = false
  }
}

async function load(silent = false) {
  if (!silent) loading.value = true
  error.value = ''
  permissionDenied.value = false
  try {
    const m = await callMethod(BASE + 'get_matrix')
    matrix.roles = m.roles || []
    matrix.columns = m.columns || []
    matrix.groups = m.groups || []
    matrix.perms = m.perms || {}
    matrix.sources = m.sources || {}
    if (!pqRole.value || !matrix.roles.includes(pqRole.value)) pqRole.value = matrix.roles[0] || ''
    if (!pqRole2.value || !matrix.roles.includes(pqRole2.value)) pqRole2.value = matrix.roles[1] || matrix.roles[0] || ''
    await loadUsers()
  } catch (e) {
    error.value = e.message || 'Lỗi không xác định'
    if (e.status === 403) permissionDenied.value = true
  } finally {
    loading.value = false
  }
}

watch(pqRole, loadUsers)

onMounted(() => load())
</script>

<style scoped>
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
</style>
