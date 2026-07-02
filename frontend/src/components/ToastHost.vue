<script setup>
// ToastHost — port từ design (dòng 2687-2694)
import { useToast } from '../api'
const { toasts } = useToast()
</script>

<template>
  <div style="position:fixed;right:20px;bottom:20px;z-index:120;display:flex;flex-direction:column;gap:8px;align-items:flex-end">
    <div v-for="t in toasts" :key="t.id" :style="{ display: 'flex', alignItems: 'center', gap: '9px', padding: '10px 14px', background: 'var(--surface)', border: '1px solid var(--border)', borderLeft: '3px solid ' + t.cl, borderRadius: '9px', boxShadow: 'var(--shadow-lg)', fontSize: '12.5px', fontWeight: 500, color: 'var(--text)', animation: 'toastIn .18s ease', maxWidth: '360px' }">
      <svg viewBox="0 0 20 20" width="15" height="15" style="flex:none" fill="none" :stroke="t.cl" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="t.d"></path></svg>
      <span>{{ t.msg }}</span>
    </div>
  </div>
</template>
