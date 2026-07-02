<template>
  <!-- Bước 2: Ghép cột — port từ design (dòng 1722-1760), mapping thật từ preview.suggested_mapping -->
  <div>
    <div style="display:flex;align-items:center;gap:9px;padding:10px 13px;border-radius:10px;background:var(--locked-soft);border:1px solid transparent">
      <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="var(--locked)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8z"></path></svg>
      <span style="font-size:12.5px;color:var(--muted)"><b style="color:var(--locked);font-weight:600">Hệ thống đã tự ghép {{ autoN }}/{{ totalN }} cột</b> theo dòng tiêu đề — kiểm tra và sửa nếu cần. Cột "— Bỏ qua cột —" sẽ không được nhập.</span>
    </div>
    <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:visible">
      <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
        <thead>
          <tr>
            <th style="padding:7px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);border-radius:10px 0 0 0">Cột trong tệp</th>
            <th style="padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Dữ liệu mẫu (dòng 2)</th>
            <th style="padding:7px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);border-radius:0 10px 0 0">Ghép vào trường hệ thống</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(m, i) in maps" :key="m.key">
            <td style="padding:7px 16px;border-bottom:1px solid var(--border);font-weight:500">{{ m.src }}</td>
            <td style="padding:7px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums">{{ m.sample }}</td>
            <td style="padding:5px 16px;border-bottom:1px solid var(--border)">
              <div style="position:relative;display:inline-block">
                <button @click="$emit('menu', i)" :style="{ borderColor: m.bd, background: m.bg, color: m.cl }" style="display:flex;align-items:center;gap:8px;height:28px;padding:0 10px;border:1px solid var(--border);border-radius:7px;font-size:12px;font-weight:500;cursor:pointer;min-width:190px;justify-content:space-between;font-family:inherit">
                  <span style="display:flex;align-items:center;gap:6px">{{ m.dest }}<span v-if="m.ai" style="font-size:9px;font-weight:700;color:var(--locked);background:var(--locked-soft);border-radius:4px;padding:1px 5px">AI</span></span>
                  <svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg>
                </button>
                <div v-if="m.open" style="position:absolute;top:32px;left:0;width:230px;max-height:240px;overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:9px;box-shadow:var(--shadow-lg);padding:4px;z-index:80;animation:popIn .12s ease">
                  <button v-for="o in m.opts" :key="o.value || '_skip'" class="opt-btn" :style="{ fontWeight: o.fw }" @click="$emit('pick', { col: m.col, value: o.value })" style="display:block;width:100%;padding:6px 9px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12px;color:var(--text);text-align:left;font-family:inherit">{{ o.label }}</button>
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
defineProps({
  maps: { type: Array, default: () => [] },
  autoN: { type: Number, default: 0 },
  totalN: { type: Number, default: 0 }
})
defineEmits(['menu', 'pick'])
</script>

<style scoped>
.opt-btn:hover { background: var(--surface2) !important; }
</style>
