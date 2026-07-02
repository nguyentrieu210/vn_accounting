<script setup>
// ModulePlaceholderPage — route /module/:name
// - Nếu slug thuộc 6 module nghiệp vụ data-driven (Kho, CCDC, TSCĐ, Tiền lương, Giá thành,
//   Ngân sách) → render màn "19 Module nghiệp vụ" (design dòng 2531-2589)
// - Ngược lại → placeholder module (design dòng 308-322)
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { navByModuleSlug } from '../nav'
import GenericModuleScreen from './module/GenericModuleScreen.vue'
import { GM_KEY_BY_SLUG } from './module/gmData.js'

const route = useRoute()
const router = useRouter()

const slug = computed(() => String(route.params.name || ''))
const gmKey = computed(() => GM_KEY_BY_SLUG[slug.value] || '')

const item = computed(() => navByModuleSlug(slug.value))
const phName = computed(() => (item.value ? item.value.label : slug.value))
const phIcon = computed(() =>
  item.value ? item.value.d : 'M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7'
)
</script>

<template>
  <GenericModuleScreen v-if="gmKey" :key="gmKey" :mod-key="gmKey" />
  <div v-else style="display:grid;place-items:center;height:100%">
    <div style="text-align:center;max-width:400px;padding:40px 20px">
      <div style="width:52px;height:52px;border-radius:14px;background:var(--surface);border:1px solid var(--border);display:grid;place-items:center;margin:0 auto 16px;color:var(--faint)">
        <svg viewBox="0 0 20 20" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path :d="phIcon"></path></svg>
      </div>
      <div style="font-size:15px;font-weight:600">{{ phName }}</div>
      <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:6px">Module này thuộc giai đoạn sau của roadmap prototype. Các pattern dùng chung (grid, form, quy trình) xem tại module Tiền mặt và Bán hàng.</div>
      <div style="display:flex;gap:8px;justify-content:center;margin-top:16px">
        <button class="btn-primary" @click="router.push('/tien-mat')">Xem module Tiền mặt</button>
        <button class="btn-ghost" @click="router.push('/')">Về Tổng quan</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.btn-primary{height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.btn-primary:hover{background:var(--primary-h)}
.btn-ghost{height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.btn-ghost:hover{border-color:var(--border2)}
</style>
