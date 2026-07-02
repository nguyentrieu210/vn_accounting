<script setup>
// BankAccountCards — thẻ số dư tài khoản ngân hàng (design dòng 2228-2236)
// Số dư THẬT từ api/dashboard.get_bank_balances — 3 state: loading / error / empty
defineProps({
  accts: { type: Array, required: true }, // { key, bank, num, val }
  asOf: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' }
})
defineEmits(['refresh', 'setup'])
</script>

<template>
  <!-- loading: skeleton 3 thẻ đúng khung design -->
  <div v-if="loading" style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
    <div v-for="i in 3" :key="i" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:13px 16px;box-shadow:var(--shadow)">
      <div class="skel" style="height:12px;width:60%;border-radius:5px"></div>
      <div class="skel" style="height:22px;width:45%;border-radius:5px;margin-top:10px"></div>
      <div class="skel" style="height:10px;width:70%;border-radius:5px;margin-top:8px"></div>
    </div>
  </div>

  <!-- error: thông báo + thử lại -->
  <div v-else-if="error" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:18px 20px;box-shadow:var(--shadow);display:flex;align-items:center;gap:12px">
    <div style="width:34px;height:34px;border-radius:9px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg></div>
    <div style="flex:1;min-width:0"><div style="font-size:13px;font-weight:600">Không tải được số dư ngân hàng</div><div style="font-size:11.5px;color:var(--muted);margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ error }}</div></div>
    <button class="btn-retry" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap" @click="$emit('refresh')">Thử lại</button>
  </div>

  <!-- empty: chưa khai báo tài khoản ngân hàng -->
  <div v-else-if="!accts.length" style="background:var(--surface);border:1px dashed var(--border2);border-radius:10px;padding:22px 20px;display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center">
    <div style="width:38px;height:38px;border-radius:10px;background:var(--primary-soft);color:var(--primary);display:grid;place-items:center"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 8L10 3l7.5 5v1.5h-15zM4 10.5v5M8 10.5v5M12 10.5v5M16 10.5v5M2.5 17h15"></path></svg></div>
    <div style="font-size:13.5px;font-weight:600">Chưa có tài khoản ngân hàng</div>
    <div style="font-size:12px;color:var(--muted)">Khai báo tài khoản chi tiết TK 112 để theo dõi số dư từng ngân hàng</div>
    <button class="btn-cta" style="margin-top:2px;height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="$emit('setup')">Mở danh mục tài khoản</button>
  </div>

  <!-- data: thẻ số dư thật -->
  <div v-else style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
    <div
      v-for="a in accts"
      :key="a.key"
      style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:13px 16px;box-shadow:var(--shadow)"
    >
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><span style="font-size:12.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{{ a.bank }}</span><span style="font-size:11px;color:var(--faint);font-variant-numeric:tabular-nums;white-space:nowrap">{{ a.num }}</span></div>
      <div style="display:flex;align-items:baseline;gap:8px;margin-top:6px"><span style="font-size:20px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.01em;color:var(--primary)">{{ a.val }}</span></div>
      <div style="font-size:11px;color:var(--faint);margin-top:3px">Số dư đến {{ asOf }} <button class="refresh-btn" style="border:none;background:transparent;color:var(--primary);cursor:pointer;padding:0;font-size:11px" title="Làm mới số dư" @click="$emit('refresh')">↻</button> · sổ kế toán TK 112</div>
    </div>
  </div>
</template>

<style scoped>
.skel { background: var(--surface2); animation: skelPulse 1.2s ease-in-out infinite; }
@keyframes skelPulse { 0%, 100% { opacity: 1; } 50% { opacity: .45; } }
.btn-retry:hover { border-color: var(--border2) !important; }
.btn-cta:hover { background: var(--primary-h) !important; }
.refresh-btn:hover { text-decoration: underline; }
</style>
