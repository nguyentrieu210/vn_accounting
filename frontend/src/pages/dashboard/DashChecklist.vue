<script setup>
// DashChecklist — checklist thiết lập ban đầu (floating, góc phải dưới), port từ design (dòng 279-303)
// Trạng thái từng bước = THẬT từ vn_accounting.api.dashboard.get_setup_checklist (prop data);
// nút "Đóng và không hiện lại" vẫn ghi localStorage như design.
import { computed, ref } from 'vue'
import { toast } from '../../api.js'

const props = defineProps({
  // {steps: [{label, done}], done_count, total} — null khi đang tải / lỗi → không render
  data: { type: Object, default: null }
})

const open = ref(false)
const hidden = ref(localStorage.getItem('toka-checklist-hidden') === '1')

const done = computed(() => (props.data ? props.data.done_count : 0))
const total = computed(() => (props.data ? props.data.total : 0))
const pct = computed(() => (total.value ? Math.round((done.value / total.value) * 100) : 0))
const items = computed(() =>
  ((props.data && props.data.steps) || []).map((c) => ({
    label: c.label,
    mark: c.done ? '✓' : '',
    bg: c.done ? 'var(--success)' : 'transparent',
    cl: '#fff',
    bd: c.done ? 'var(--success)' : 'var(--border2)',
    tcl: c.done ? 'var(--faint)' : 'var(--text)',
    deco: c.done ? 'line-through' : 'none'
  }))
)

function hide() {
  hidden.value = true
  open.value = false
  localStorage.setItem('toka-checklist-hidden', '1')
  toast('Checklist đã ẩn vĩnh viễn — mở lại trong Thiết lập', 'info')
}
</script>

<template>
  <div v-if="!hidden && data" style="position:fixed;right:22px;bottom:22px;z-index:40">
    <div v-if="open" style="width:290px;background:var(--surface);border:1px solid var(--border);border-radius:12px;box-shadow:var(--shadow-lg);padding:14px 15px;animation:popIn .16s ease">
      <div style="display:flex;align-items:center;justify-content:space-between">
        <span style="font-size:13px;font-weight:600">Thiết lập ban đầu · {{ done }}/{{ total }}</span>
        <button class="cl-toggle" @click="open = !open">▾</button>
      </div>
      <div style="height:4px;background:var(--surface2);border-radius:99px;margin:9px 0 11px;overflow:hidden">
        <div :style="{ width: pct + '%' }" style="height:100%;background:var(--success);border-radius:99px"></div>
      </div>
      <div style="display:flex;flex-direction:column;gap:7px">
        <div v-for="c in items" :key="c.label" style="display:flex;align-items:center;gap:9px;font-size:12.5px">
          <span style="width:16px;height:16px;border-radius:99px;flex:none;display:grid;place-items:center;font-size:9px;font-weight:700" :style="{ background: c.bg, color: c.cl, border: '1px solid ' + c.bd }">{{ c.mark }}</span>
          <span :style="{ color: c.tcl, textDecoration: c.deco }">{{ c.label }}</span>
        </div>
      </div>
      <button class="cl-hide" @click="hide">Đóng và không hiện lại</button>
    </div>
    <button v-else class="cl-pill" @click="open = !open">
      <svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--success)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10 17.5a7.5 7.5 0 110-15M14 5l-4.5 7L7 9.5"></path></svg>
      <span>Thiết lập ban đầu · {{ done }}/{{ total }}</span>
    </button>
  </div>
</template>

<style scoped>
.cl-toggle{border:none;background:transparent;color:var(--faint);cursor:pointer;font-size:15px;padding:2px;font-family:inherit}
.cl-toggle:hover{color:var(--text)}
.cl-hide{margin-top:12px;width:100%;height:28px;border:none;border-radius:6px;background:var(--surface2);color:var(--muted);font-size:12px;cursor:pointer;font-family:inherit}
.cl-hide:hover{color:var(--text)}
.cl-pill{display:flex;align-items:center;gap:8px;height:36px;padding:0 14px;border:1px solid var(--border);border-radius:99px;background:var(--surface);box-shadow:var(--shadow-lg);cursor:pointer;font-size:12.5px;font-weight:500;color:var(--text);font-family:inherit}
.cl-pill:hover{border-color:var(--border2)}
</style>
