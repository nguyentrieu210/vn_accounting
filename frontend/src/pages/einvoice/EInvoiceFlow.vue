<script setup>
// EInvoiceFlow — sơ đồ quy trình HĐĐT (node + arrow copy pattern từ design màn 13, dòng 1945-1954)
// Icon path copy nguyên từ design (dDoc, dInv, shield HĐĐT, email)
const props = defineProps({
  chuaCount: { type: Number, default: 0 }
})

const nodes = [
  {
    d: 'M5 2.5h10V17l-2.5-1.4L10 17l-2.5-1.4L5 17zM8 6.8h4.5M8 10h4.5',
    icBg: 'var(--warning-soft)', icCl: 'var(--warning)',
    title: 'Chứng từ bán hàng', sub: 'Đã Cất — chờ lập HĐĐT', subCl: 'var(--muted)', arrow: true
  },
  {
    d: 'M17 3L9 11M17 3l-5 14-3-6-6-3z',
    icBg: 'var(--locked-soft)', icCl: 'var(--locked)',
    title: 'Ký số & phát hành', sub: '', subCl: 'var(--warning)', arrow: true, useCount: true
  },
  {
    d: 'M10 2.5l6 2.5v4.5c0 3.8-2.6 6.6-6 8-3.4-1.4-6-4.2-6-8V5zM7 10l2 2 4-4.5',
    icBg: 'var(--success-soft)', icCl: 'var(--success)',
    title: 'CQT cấp mã', sub: 'Truyền nhận qua trung gian', subCl: 'var(--muted)', arrow: true
  },
  {
    d: 'M2.5 5h15v10h-15zM2.5 5.5L10 11l7.5-5.5',
    icBg: 'var(--primary-soft)', icCl: 'var(--primary)',
    title: 'Gửi người mua', sub: 'Email bản thể hiện + XML', subCl: 'var(--muted)', arrow: false
  }
]

function subOf(n) {
  if (n.useCount) return props.chuaCount + ' chưa phát hành'
  return n.sub
}
</script>

<template>
  <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px 26px;box-shadow:var(--shadow)">
    <div style="display:flex;align-items:center;justify-content:center;gap:12px;flex-wrap:wrap">
      <template v-for="n in nodes" :key="n.title">
        <div style="display:flex;align-items:center;gap:11px;padding:13px 16px;border:1px solid var(--border);border-radius:12px;background:var(--surface);text-align:left;box-shadow:var(--shadow)">
          <div :style="{ background: n.icBg, color: n.icCl }" style="width:34px;height:34px;border-radius:9px;display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path :d="n.d"></path></svg></div>
          <div><div style="font-size:13.5px;font-weight:600;white-space:nowrap">{{ n.title }}</div><div :style="{ color: n.useCount && chuaCount ? 'var(--warning)' : n.subCl }" style="font-size:11.5px;margin-top:2px;font-weight:500;white-space:nowrap">{{ subOf(n) }}</div></div>
        </div>
        <svg v-if="n.arrow" width="34" height="12" viewBox="0 0 34 12" style="flex:none"><path d="M1 6h27M24 2l5 4-5 4" stroke="var(--border2)" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"></path></svg>
      </template>
    </div>
  </div>
</template>
