<script setup>
// AppSidebar — port pixel-faithful từ design (dòng 31-54)
import { useRoute, useRouter } from 'vue-router'
import { NAV } from '../nav'

const props = defineProps({ collapsed: { type: Boolean, default: false } })
const emit = defineEmits(['toggle'])

const route = useRoute()
const router = useRouter()

function isActive(it) {
  if (it.path === '/') return route.path === '/'
  return route.path === it.path || route.path.startsWith(it.path + '/')
}
function go(it) {
  router.push(it.path)
}
</script>

<template>
  <aside
    :style="{
      display: 'flex', flexDirection: 'column', flex: 'none',
      width: (collapsed ? 60 : 234) + 'px',
      background: 'var(--surface)', borderRight: '1px solid var(--border)',
      transition: 'width .18s ease', overflow: 'hidden'
    }"
  >
    <div style="display:flex;align-items:center;gap:10px;height:52px;padding:0 12px 0 14px;flex:none">
      <div style="width:26px;height:26px;flex:none;border-radius:7px;background:var(--ai-grad);display:grid;place-items:center;color:#fff;font-size:13px;font-weight:700">T</div>
      <div v-if="!collapsed" style="flex:1;min-width:0">
        <div style="font-size:13.5px;font-weight:600;letter-spacing:-.01em;white-space:nowrap">Toka Kế Toán</div>
      </div>
    </div>
    <nav style="flex:1;overflow-y:auto;overflow-x:hidden;padding:6px 8px 12px;display:flex;flex-direction:column;gap:1px">
      <button
        v-for="it in NAV"
        :key="it.key"
        :title="it.label"
        class="nav-btn"
        :class="{ active: isActive(it) }"
        :style="{ marginTop: (it.mt || 0) + 'px' }"
        @click="go(it)"
      >
        <svg viewBox="0 0 20 20" width="17" height="17" style="flex:none" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path :d="it.d"></path></svg>
        <span v-if="!collapsed" style="flex:1;overflow:hidden;text-overflow:ellipsis">{{ it.label }}</span>
      </button>
    </nav>
    <div style="flex:none;padding:8px;border-top:1px solid var(--border)">
      <button title="Thu gọn menu" class="collapse-btn" @click="emit('toggle')">
        <svg viewBox="0 0 20 20" width="16" height="16" :style="{ flex: 'none', transform: 'rotate(' + (collapsed ? 180 : 0) + 'deg)', transition: 'transform .18s' }" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M11.5 5L7 10l4.5 5M3.5 3.5v13"></path></svg>
        <span v-if="!collapsed">Thu gọn</span>
      </button>
    </div>
  </aside>
</template>

<style scoped>
.nav-btn{display:flex;align-items:center;gap:10px;width:100%;height:31px;padding:0 9px;border:none;border-radius:6px;background:transparent;color:var(--muted);font-size:13px;font-weight:500;cursor:pointer;text-align:left;white-space:nowrap;font-family:inherit}
.nav-btn:hover{background:var(--surface2);color:var(--text)}
.nav-btn.active{background:var(--primary-soft);color:var(--primary);font-weight:600}
.nav-btn.active:hover{background:var(--primary-soft);color:var(--primary)}
.collapse-btn{display:flex;align-items:center;gap:10px;width:100%;height:30px;padding:0 9px;border:none;border-radius:6px;background:transparent;color:var(--faint);font-size:12.5px;cursor:pointer;white-space:nowrap;font-family:inherit}
.collapse-btn:hover{background:var(--surface2);color:var(--text)}
</style>
