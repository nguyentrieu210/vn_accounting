<script setup>
// CommandPalette — port pixel-faithful từ design (dòng 2654-2686)
// Tìm màn hình + hành động, điều hướng bằng router. Ctrl+K mở/đóng do App.vue quản.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { NAV } from '../nav'

const props = defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['close', 'open-ai'])

const router = useRouter()
const q = ref('')
const idx = ref(0)
const inputEl = ref(null)

function norm(s) {
  return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd')
}
function nav(path) {
  emit('close')
  router.push(path)
}

const plus = 'M10 4.5v11M4.5 10h11'
const allCmds = computed(() => {
  const c = []
  NAV.forEach((n) => c.push({ g: 'Màn hình', label: n.label, hint: 'Mở màn hình', d: n.d, act: () => nav(n.path) }))
  c.push({ g: 'Màn hình', label: 'Phân quyền người dùng', hint: 'Thiết lập', d: 'M6 9V6.5a4 4 0 018 0V9M5 9h10v7.5H5z', act: () => nav('/phan-quyen') })
  c.push({ g: 'Màn hình', label: 'Thiết lập hệ thống', hint: '1 trang, có tìm kiếm', d: 'M4 6h12M4 10h12M4 14h12M7 4.5v3M13 8.5v3M9 12.5v3', act: () => nav('/thiet-lap') })
  c.push({ g: 'Tạo chứng từ', label: 'Lập phiếu thu', hint: 'Tiền mặt · PT', d: plus, act: () => nav('/tien-mat/phieu') })
  c.push({ g: 'Tạo chứng từ', label: 'Lập phiếu chi', hint: 'Tiền mặt · PC', d: plus, act: () => nav('/tien-mat/phieu') })
  c.push({ g: 'Tạo chứng từ', label: 'Lập chứng từ bán hàng', hint: 'Bán hàng · BH', d: plus, act: () => nav('/ban-hang') })
  c.push({ g: 'Tạo chứng từ', label: 'Nhập từ Excel', hint: 'Wizard 4 bước', d: 'M4 3h9l3 3v11H4zM7 9l6 6M13 9l-6 6', act: () => nav('/nhap-excel') })
  c.push({ g: 'Hành động', label: 'Khóa sổ kỳ kế toán', hint: 'Tổng hợp', d: 'M6.5 9V6.5a3.5 3.5 0 017 0V9M5 9h10v7.5H5z', act: () => nav('/tong-hop') })
  c.push({ g: 'Hành động', label: 'Kết chuyển lãi lỗ', hint: 'Tổng hợp', d: 'M4 10h4l2-5 2 8 2-3h2', act: () => nav('/tong-hop') })
  c.push({ g: 'Hành động', label: 'Lập tờ khai 01/GTGT', hint: 'Thuế · hạn 20/07', d: 'M4.5 15.5l11-11M6.8 8.2a1.6 1.6 0 100-3.2 1.6 1.6 0 000 3.2zM13.2 15a1.6 1.6 0 100-3.2 1.6 1.6 0 000 3.2z', act: () => nav('/thue') })
  c.push({ g: 'Hành động', label: 'Trợ lý AI — tạo chứng từ bằng câu lệnh', hint: 'Panel phải, không popup', d: 'M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8z', act: () => { emit('close'); emit('open-ai') } })
  c.push({ g: 'Hành động', label: 'Lập chứng từ mua hàng', hint: 'Mua hàng · MH', d: plus, act: () => nav('/mua-hang') })
  c.push({ g: 'Hành động', label: 'Ký số & phát hành hóa đơn', hint: 'Quản lý hóa đơn', d: 'M17 3L9 11M17 3l-5 14-3-6-6-3z', act: () => nav('/hoa-don') })
  return c
})

const filtered = computed(() => {
  const query = norm(q.value.trim())
  if (!query) return allCmds.value.slice(0, 14)
  return allCmds.value.filter((c) => norm(c.label).includes(query) || norm(c.hint).includes(query)).slice(0, 12)
})

const groups = computed(() => {
  const gs = []
  filtered.value.forEach((c, i) => {
    let g = gs.find((x) => x.name === c.g)
    if (!g) { g = { name: c.g, items: [] }; gs.push(g) }
    g.items.push({ ...c, idx: i })
  })
  return gs
})

watch(() => props.open, async (v) => {
  if (v) {
    q.value = ''
    idx.value = 0
    await nextTick()
    inputEl.value && inputEl.value.focus()
  }
})
watch(q, () => { idx.value = 0 })

function onKey(e) {
  if (!props.open) return
  const items = filtered.value
  if (e.key === 'ArrowDown') { e.preventDefault(); idx.value = Math.min(items.length - 1, idx.value + 1) }
  else if (e.key === 'ArrowUp') { e.preventDefault(); idx.value = Math.max(0, idx.value - 1) }
  else if (e.key === 'Enter') { e.preventDefault(); const it = items[idx.value]; if (it) it.act() }
  else if (e.key === 'Escape') { emit('close') }
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div v-if="open" style="position:fixed;inset:0;z-index:100;background:rgba(16,24,40,.44);backdrop-filter:blur(2px);animation:fadeIn .12s ease" @click="emit('close')">
    <div style="width:620px;max-width:calc(100vw - 40px);margin:110px auto 0;background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);overflow:hidden;animation:popIn .15s ease" @click.stop>
      <div style="display:flex;align-items:center;gap:10px;padding:0 16px;border-bottom:1px solid var(--border)">
        <svg viewBox="0 0 20 20" width="16" height="16" style="flex:none" fill="none" stroke="var(--faint)" stroke-width="1.6" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
        <input ref="inputEl" v-model="q" placeholder="Nhảy tới màn hình, tạo chứng từ, tìm báo cáo theo mã (S03b), số chứng từ (PC00012)…" style="flex:1;height:48px;border:none;outline:none;background:transparent;color:var(--text);font-size:14px;font-family:inherit">
        <kbd style="font-family:inherit;font-size:10.5px;font-weight:600;padding:2px 6px;border:1px solid var(--border);border-radius:4px;color:var(--faint);flex:none">Esc</kbd>
      </div>
      <div style="max-height:380px;overflow-y:auto;padding:6px">
        <template v-for="g in groups" :key="g.name">
          <div style="font-size:10.5px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.06em;padding:9px 11px 4px">{{ g.name }}</div>
          <button
            v-for="i in g.items"
            :key="i.idx"
            :style="{ display: 'flex', alignItems: 'center', gap: '10px', width: '100%', padding: '8px 11px', border: 'none', borderRadius: '8px', background: i.idx === idx ? 'var(--primary-soft)' : 'transparent', cursor: 'pointer', textAlign: 'left', fontFamily: 'inherit' }"
            @click="i.act()"
            @mouseenter="idx = i.idx"
          >
            <svg viewBox="0 0 20 20" width="15" height="15" style="flex:none" fill="none" :stroke="i.idx === idx ? 'var(--primary)' : 'var(--faint)'" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path :d="i.d"></path></svg>
            <span style="flex:1;font-size:13px;color:var(--text)">{{ i.label }}</span>
            <span style="font-size:11.5px;color:var(--faint)">{{ i.hint }}</span>
          </button>
        </template>
        <div v-if="filtered.length === 0" style="padding:26px 16px;text-align:center;color:var(--faint);font-size:12.5px">Không tìm thấy kết quả cho "{{ q }}".<br>Thử mã báo cáo (S03b), số chứng từ (PC00012) hoặc tên màn hình.</div>
      </div>
      <div style="display:flex;gap:14px;padding:9px 16px;border-top:1px solid var(--border);font-size:11px;color:var(--faint);background:var(--surface2)">
        <span><b style="font-weight:600">↑↓</b> di chuyển</span><span><b style="font-weight:600">Enter</b> mở</span><span><b style="font-weight:600">Esc</b> đóng</span>
        <span style="flex:1;text-align:right">Mọi chức năng đều tìm được — không còn dropdown "Khác" giấu tính năng</span>
      </div>
    </div>
  </div>
</template>
