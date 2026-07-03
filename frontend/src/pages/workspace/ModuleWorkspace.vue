<script setup>
// ModuleWorkspace — KHUNG workspace phân hệ nhân bản 1:1 MISA AMIS.
// Mỗi phân hệ (Bán hàng, Mua hàng, ...) là 1 workspace có THANH TAB NGANG:
//   Quy trình | Biểu đồ | <các loại chứng từ> | Khác ▼
// "Khác ▼" mở MENU 2 CỘT: Nghiệp vụ | Tiện ích (đúng ảnh MISA).
//
// Component này CHỈ trình bày thanh tab + menu; nội dung từng tab do trang phân hệ
// render qua <slot> dựa trên activeTab (v-model). Item trong menu Khác cũng set activeTab.
import { computed, onMounted, onUnmounted, ref } from 'vue'

const props = defineProps({
  // Tab chính hiển thị trên thanh ngang: [{ key, label, badge? }]
  tabs: { type: Array, default: () => [] },
  // Key tab đang mở (v-model)
  modelValue: { type: String, default: '' },
  // Menu "Khác": { nghiepvu: [{key,label,disabled?}], tienich: [{key,label,disabled?}] } | null
  menu: { type: Object, default: null },
  // Ghi chú nhỏ bên phải thanh tab (đơn vị tiền, chuỗi nghiệp vụ...)
  note: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue', 'navigate'])

const menuOpen = ref(false)
const rootEl = ref(null)

// Gộp mọi key nằm trong menu Khác để tô sáng nút "Khác" khi tab đang mở thuộc menu
const menuKeys = computed(() => {
  if (!props.menu) return []
  return [...(props.menu.nghiepvu || []), ...(props.menu.tienich || [])].map((i) => i.key)
})
const khacActive = computed(() => menuKeys.value.includes(props.modelValue))

// Nhãn tab đang mở nếu nó nằm trong menu Khác → hiện kèm ở nút "Khác" (Khác · <nhãn>)
const activeMenuLabel = computed(() => {
  if (!props.menu) return ''
  const all = [...(props.menu.nghiepvu || []), ...(props.menu.tienich || [])]
  const hit = all.find((i) => i.key === props.modelValue)
  return hit ? hit.label : ''
})

function pick(key) {
  menuOpen.value = false
  if (key && key !== props.modelValue) emit('update:modelValue', key)
}
function pickMenu(item) {
  if (item.disabled) return
  menuOpen.value = false
  // Item shortcut danh mục (Khách hàng / Hàng hóa / Nhà cung cấp) → điều hướng route thật
  if (item.to) {
    emit('navigate', item.to)
    return
  }
  pick(item.key)
}
function toggleMenu() {
  menuOpen.value = !menuOpen.value
}

// Đóng menu khi click ra ngoài
function onDocClick(e) {
  if (menuOpen.value && rootEl.value && !rootEl.value.contains(e.target)) menuOpen.value = false
}
onMounted(() => document.addEventListener('mousedown', onDocClick))
onUnmounted(() => document.removeEventListener('mousedown', onDocClick))
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <!-- Thanh tab ngang phân hệ -->
    <div
      ref="rootEl"
      style="position:relative;display:flex;align-items:center;gap:1px;padding:0 16px;border-bottom:1px solid var(--border);background:var(--surface);flex:none;overflow:visible"
    >
      <div style="display:flex;align-items:center;gap:1px;flex:1;min-width:0;overflow-x:auto" class="mw-tabscroll">
        <button
          v-for="t in tabs"
          :key="t.key"
          class="mw-tab"
          :style="{
            borderBottomColor: modelValue === t.key ? 'var(--primary)' : 'transparent',
            color: modelValue === t.key ? 'var(--primary)' : 'var(--muted)',
            fontWeight: modelValue === t.key ? 600 : 500
          }"
          @click="pick(t.key)"
        >
          {{ t.label }}
          <span
            v-if="t.badge"
            style="margin-left:5px;font-size:9.5px;font-weight:700;padding:1px 5px;border-radius:6px;background:var(--danger,#e5484d);color:#fff;vertical-align:middle;letter-spacing:.02em"
          >{{ t.badge }}</span>
        </button>

        <!-- Nút Khác ▼ -->
        <button
          v-if="menu"
          class="mw-tab mw-khac"
          :style="{
            borderBottomColor: khacActive ? 'var(--primary)' : 'transparent',
            color: khacActive || menuOpen ? 'var(--primary)' : 'var(--muted)',
            fontWeight: khacActive ? 600 : 500
          }"
          @click="toggleMenu"
        >
          {{ khacActive && activeMenuLabel ? activeMenuLabel : 'Khác' }}
          <svg viewBox="0 0 16 16" width="11" height="11" style="margin-left:4px;vertical-align:middle" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6l4 4 4-4"></path></svg>
        </button>
      </div>

      <span v-if="note" style="flex:none;padding-left:12px;font-size:11.5px;color:var(--faint);white-space:nowrap">{{ note }}</span>

      <!-- MENU 2 CỘT: Nghiệp vụ | Tiện ích -->
      <div
        v-if="menu && menuOpen"
        class="mw-menu"
        style="position:absolute;top:100%;right:12px;z-index:40;display:flex;gap:0;min-width:520px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:0 12px 32px rgba(0,0,0,.18);overflow:hidden;margin-top:2px"
      >
        <div style="flex:1;padding:10px 6px;border-right:1px solid var(--border)">
          <div style="font-size:11px;font-weight:700;color:var(--primary);padding:4px 12px 8px;letter-spacing:.02em">Nghiệp vụ</div>
          <button
            v-for="it in (menu.nghiepvu || [])"
            :key="'nv-' + it.key"
            class="mw-mitem"
            :disabled="it.disabled"
            :style="{ color: it.disabled ? 'var(--faint)' : 'var(--text)', cursor: it.disabled ? 'not-allowed' : 'pointer' }"
            @click="pickMenu(it)"
          >{{ it.label }}</button>
        </div>
        <div style="flex:1;padding:10px 6px">
          <div style="font-size:11px;font-weight:700;color:var(--primary);padding:4px 12px 8px;letter-spacing:.02em">Tiện ích</div>
          <button
            v-for="it in (menu.tienich || [])"
            :key="'ti-' + it.key"
            class="mw-mitem"
            :disabled="it.disabled"
            :style="{ color: it.disabled ? 'var(--faint)' : 'var(--text)', cursor: it.disabled ? 'not-allowed' : 'pointer' }"
            @click="pickMenu(it)"
          >{{ it.label }}</button>
        </div>
      </div>
    </div>

    <!-- Nội dung tab đang mở -->
    <div style="flex:1;min-height:0;overflow:auto">
      <slot :active="modelValue" />
    </div>
  </div>
</template>

<style scoped>
.mw-tab {
  height: 42px;
  padding: 0 13px;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
  font-family: inherit;
  display: inline-flex;
  align-items: center;
}
.mw-tab:hover { color: var(--text) !important; }
.mw-khac { padding-right: 11px; }
.mw-tabscroll::-webkit-scrollbar { height: 0; }
.mw-mitem {
  display: block;
  width: 100%;
  text-align: left;
  height: 32px;
  padding: 0 12px;
  border: none;
  border-radius: 7px;
  background: transparent;
  font-size: 12.5px;
  font-family: inherit;
  white-space: nowrap;
}
.mw-mitem:hover:not(:disabled) { background: var(--primary-soft); color: var(--primary) !important; }
</style>
