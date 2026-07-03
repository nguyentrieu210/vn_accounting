<script setup>
// MasterSidePanel.vue — side panel form thêm/sửa nhanh danh mục (không modal chặn)
// Port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1513-1539)
defineProps({
  code: { type: String, required: true },
  typeLabel: { type: String, required: true },
  labels: { type: Object, required: true }, // { name, f1, f2, addr, g1, g2 }
  foot: { type: Object, required: true }, // { label, link }
  model: { type: Object, required: true } // { name, mst, phone, addr, tk, han, congno }
})
const emit = defineEmits(['close', 'save'])
</script>

<template>
  <div style="position:fixed;top:52px;right:0;bottom:0;width:380px;background:var(--surface);border-left:1px solid var(--border);box-shadow:var(--shadow-lg);z-index:50;display:flex;flex-direction:column;animation:popIn .16s ease">
    <div style="display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--border)">
      <span style="font-size:14px;font-weight:600">{{ code }}</span>
      <span style="font-size:11.5px;color:var(--faint)">{{ typeLabel }}</span>
      <div style="flex:1"></div>
      <button class="close-btn" title="Đóng (Esc)" @click="emit('close')" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
    </div>
    <div style="flex:1;overflow:auto;padding:16px;display:flex;flex-direction:column;gap:12px">
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ labels.name }}</label><input v-model="model.name" class="fi" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ labels.f1 }}</label><input v-model="model.mst" class="fi" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ labels.f2 }}</label><input v-model="model.phone" class="fi" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      </div>
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ labels.addr }}</label><input v-model="model.addr" class="fi" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ labels.g1 }}</label><input v-model="model.tk" class="fi" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ labels.g2 }}</label><input v-model="model.han" class="fi" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
      </div>
      <!-- TK ngầm định bổ sung (Hàng hóa: DT/giá vốn/CP/CK/trả lại/giảm giá) — lưu thật qua api.masters -->
      <div v-if="labels.accounts && labels.accounts.length" style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
        <div v-for="a in labels.accounts" :key="a.key"><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ a.label }}</label><input v-model="model.acc[a.key]" class="fi" :placeholder="a.placeholder || ''" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      </div>
      <!-- Tính chất mặt hàng (Item) — chỉ hiện khi danh mục có cấu hình natureLabel -->
      <div v-if="labels.natureLabel"><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ labels.natureLabel }}</label>
        <select v-model="model.nature" class="fi" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
          <option value="">— chọn —</option>
          <option v-for="n in labels.natureOptions" :key="n" :value="n">{{ n }}</option>
        </select>
      </div>
      <!-- Cờ đối tượng nội bộ (KH/NCC) — chỉ hiện khi danh mục có cấu hình internal -->
      <label v-if="labels.internal" style="display:flex;align-items:center;gap:8px;cursor:pointer;font-size:12.5px;color:var(--text)">
        <input type="checkbox" v-model="model.internal" style="width:15px;height:15px;accent-color:var(--primary);cursor:pointer">
        {{ labels.internal }}
      </label>
      <div style="font-size:11.5px;color:var(--faint)">{{ foot.label }}: <b style="color:var(--text);font-weight:600;font-variant-numeric:tabular-nums">{{ model.congno }}</b> · <span style="color:var(--primary);cursor:pointer">{{ foot.link }}</span></div>
    </div>
    <div style="display:flex;gap:8px;padding:12px 16px;border-top:1px solid var(--border)">
      <button class="cancel-btn" @click="emit('close')" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Hủy</button>
      <button class="save-btn" @click="emit('save')" style="flex:1;height:34px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">Cất</button>
    </div>
  </div>
</template>

<style scoped>
.close-btn:hover { background: var(--gray-soft); color: var(--text); }
.cancel-btn:hover { border-color: var(--border2); }
.save-btn:hover { background: var(--primary-h); }
.fi:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
