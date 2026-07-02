<template>
  <!-- Ma trận quyền — port từ design (dòng 1643-1674) -->
  <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
    <div style="overflow-x:auto">
      <table style="width:100%;min-width:820px;border-collapse:separate;border-spacing:0;font-size:12.5px">
        <thead>
          <tr>
            <th style="position:sticky;top:0;z-index:3;padding:8px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);min-width:210px">Chức năng</th>
            <th v-for="c in cols" :key="c" style="position:sticky;top:0;z-index:3;padding:8px 8px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:center;font-size:11px;font-weight:600;color:var(--muted);width:82px">{{ c }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, ri) in rows" :key="ri" :style="{ background: row.rowBg }">
            <td :colspan="row.span" :style="{ padding: row.pad, fontSize: row.fs, fontWeight: row.fw, color: row.cl, textTransform: row.tt, letterSpacing: row.ls }" style="border-bottom:1px solid var(--border)">{{ row.label }}</td>
            <td v-for="(cell, ci) in row.cells" :key="ci" :style="{ background: cell.bg }" style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:center">
              <button v-if="cell.single" :title="cell.title" :disabled="cell.disabled" :style="{ borderColor: cell.bd, background: cell.fill, cursor: cell.disabled ? 'not-allowed' : 'pointer', opacity: cell.disabled ? 0.45 : 1 }" style="display:inline-grid;place-items:center;width:17px;height:17px;border:1.5px solid var(--border2);border-radius:5px;color:#fff;vertical-align:middle" @click="!cell.disabled && $emit('toggle', cell)">
                <svg v-if="cell.on" viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
                <svg v-else-if="cell.disabled" viewBox="0 0 20 20" width="9" height="9" fill="none" stroke="var(--faint)" stroke-width="2.4" stroke-linecap="round"><path d="M5 10h10"></path></svg>
              </button>
              <span v-if="cell.dual" style="display:inline-flex;gap:3px;vertical-align:middle"><span title="A" :style="{ background: cell.aBg, borderColor: cell.aBd }" style="width:12px;height:12px;border-radius:4px;border:1px solid var(--border2)"></span><span title="B" :style="{ background: cell.bBg, borderColor: cell.bBd }" style="width:12px;height:12px;border-radius:4px;border:1px solid var(--border2)"></span></span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div style="display:flex;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:11.5px;color:var(--faint)">
      <span>Click ô để bật/tắt quyền — thay đổi ghi vào log</span><span style="flex:1"></span><span>Quyền "Gộp": gộp chứng từ trùng khi nhập liệu</span>
    </div>
  </div>
</template>

<script setup>
defineProps({
  cols: { type: Array, default: () => [] },
  rows: { type: Array, default: () => [] }
})
defineEmits(['toggle'])
</script>
