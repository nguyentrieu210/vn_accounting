<template>
  <!-- Quản trị hệ thống — nhân bản MISA "Tiện ích & thiết lập" (4 tab, wire API thật) -->
  <div style="height:100%;overflow:auto">
    <div style="max-width:1080px;margin:0 auto;padding:20px 24px 40px">
      <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Quản trị hệ thống</h1>
      <div style="font-size:12.5px;color:var(--faint);margin-top:2px">Người dùng &amp; vai trò · Ghi sổ theo lô · Nhật ký truy cập · Phục hồi chứng từ đã xóa</div>

      <!-- Thanh tab — đồng bộ ?tab= trên URL để AppTopbar deep-link được -->
      <div style="display:flex;gap:4px;margin-top:16px;border-bottom:1px solid var(--border)">
        <button v-for="t in TABS" :key="t.key" @click="setTab(t.key)"
          :style="{ color: tab === t.key ? 'var(--primary)' : 'var(--muted)', borderBottom: tab === t.key ? '2px solid var(--primary)' : '2px solid transparent' }"
          style="height:36px;padding:0 13px;border:none;background:transparent;font-size:13px;font-weight:600;cursor:pointer;font-family:inherit;margin-bottom:-1px">
          {{ t.label }}
        </button>
      </div>

      <div style="margin-top:16px">
        <UserRoleTab v-if="tab === 'users'" />
        <BatchPostTab v-else-if="tab === 'batch'" />
        <ActivityLogTab v-else-if="tab === 'log'" />
        <RecycleBinTab v-else-if="tab === 'deleted'" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import UserRoleTab from './admin/UserRoleTab.vue'
import BatchPostTab from './admin/BatchPostTab.vue'
import ActivityLogTab from './admin/ActivityLogTab.vue'
import RecycleBinTab from './admin/RecycleBinTab.vue'

const TABS = [
  { key: 'users', label: 'Người dùng & vai trò' },
  { key: 'batch', label: 'Ghi sổ / Bỏ ghi theo lô' },
  { key: 'log', label: 'Nhật ký truy cập' },
  { key: 'deleted', label: 'Phục hồi chứng từ đã xóa' }
]
const VALID = TABS.map((t) => t.key)

const route = useRoute()
const router = useRouter()
const tab = ref(VALID.includes(route.query.tab) ? route.query.tab : 'users')

function setTab(key) {
  tab.value = key
  // replace để không rác history khi bấm qua lại tab
  router.replace({ path: '/quan-tri', query: key === 'users' ? {} : { tab: key } })
}

// AppTopbar router.push('/quan-tri?tab=log') khi trang đã mở → theo query
watch(
  () => route.query.tab,
  (q) => {
    if (VALID.includes(q)) tab.value = q
  }
)
</script>
