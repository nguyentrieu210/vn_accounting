<script setup>
// App.vue — layout shell: sidebar + topbar + router-view + palette + toasts + AI panel
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppSidebar from './components/AppSidebar.vue'
import AppTopbar from './components/AppTopbar.vue'
import CommandPalette from './components/CommandPalette.vue'
import ToastHost from './components/ToastHost.vue'
import AiPanel from './components/AiPanel.vue'

const collapsed = ref(localStorage.getItem('toka-sb-collapsed') === '1')
const theme = ref(localStorage.getItem('toka-theme') || 'light')
const paletteOpen = ref(false)
const aiOpen = ref(false)

watch(collapsed, (v) => localStorage.setItem('toka-sb-collapsed', v ? '1' : '0'))
watch(theme, (v) => localStorage.setItem('toka-theme', v))

function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
}

function onKey(e) {
  const k = (e.key || '').toLowerCase()
  if ((e.ctrlKey || e.metaKey) && k === 'k') {
    e.preventDefault()
    paletteOpen.value = !paletteOpen.value
    return
  }
  if (e.key === 'Escape') {
    if (paletteOpen.value) paletteOpen.value = false
    else if (aiOpen.value) aiOpen.value = false
  }
  if (e.key === 'F3') {
    e.preventDefault()
    paletteOpen.value = true
  }
}

// Event bus toàn app: page nào cũng có thể mở AI panel / đồng bộ theme
function onOpenAi() {
  aiOpen.value = true
}
function onSetTheme(e) {
  const v = e && e.detail
  if (v === 'light' || v === 'dark') theme.value = v
}

onMounted(() => {
  window.addEventListener('keydown', onKey)
  window.addEventListener('toka:open-ai', onOpenAi)
  window.addEventListener('toka:set-theme', onSetTheme)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  window.removeEventListener('toka:open-ai', onOpenAi)
  window.removeEventListener('toka:set-theme', onSetTheme)
})
</script>

<template>
  <div class="app-shell" :data-theme="theme" style="display:flex;width:100%;height:100vh;background:var(--bg);color:var(--text);font-size:13.5px;line-height:1.45;overflow:hidden">
    <AppSidebar :collapsed="collapsed" @toggle="collapsed = !collapsed" />
    <div class="app-main-col" style="flex:1;display:flex;flex-direction:column;min-width:0">
      <AppTopbar
        :is-dark="theme === 'dark'"
        @toggle-theme="toggleTheme"
        @open-palette="paletteOpen = true"
        @toggle-ai="aiOpen = !aiOpen"
      />
      <main style="flex:1;overflow:auto;position:relative;min-height:0">
        <router-view />
        <AiPanel :open="aiOpen" @close="aiOpen = false" />
      </main>
    </div>
    <CommandPalette :open="paletteOpen" @close="paletteOpen = false" @open-ai="aiOpen = true" />
    <ToastHost />
  </div>
</template>

<style>
/* In ấn: chỉ in nội dung <main> — ẩn sidebar / topbar / palette / toast / AI panel.
   Chọn theo cấu trúc shell (không cần sửa component con): mọi thứ ngoài cột chính
   (sidebar, palette, toast) + header topbar + phần tử .app-noprint (AI panel). */
@media print {
  .app-shell > *:not(.app-main-col),
  .app-main-col > header,
  .app-noprint {
    display: none !important;
  }
  .app-shell {
    display: block !important;
    height: auto !important;
    overflow: visible !important;
  }
  .app-main-col {
    display: block !important;
  }
  .app-shell main {
    overflow: visible !important;
    height: auto !important;
  }
}
</style>
