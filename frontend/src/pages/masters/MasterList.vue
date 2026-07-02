<script setup>
// MasterList.vue — bảng danh sách danh mục (Khách hàng / NCC / Hàng hóa) + breadcrumb + nút thêm
// Port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1475-1511)
defineProps({
  typeLabel: { type: String, required: true },
  addLabel: { type: String, required: true },
  cols: { type: Array, required: true },
  rows: { type: Array, required: true },
  activeCode: { type: String, default: '' },
  state: { type: String, default: 'ready' }, // 'loading' | 'ready' | 'empty' | 'error'
  errorMsg: { type: String, default: '' }
})
const emit = defineEmits(['back', 'add', 'select', 'retry'])
</script>

<template>
  <div style="flex:1;overflow:auto">
    <div style="max-width:1280px;margin:0 auto;padding:18px 24px 40px">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px">
        <button class="back-btn" @click="emit('back')" style="display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l-6 6 6 6"></path></svg></button>
        <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)"><a class="bc-link" @click="emit('back')" style="color:var(--muted);cursor:pointer">Danh mục</a><span>/</span><span style="color:var(--text);font-weight:600">{{ typeLabel }}</span></nav>
        <div style="flex:1"></div>
        <button class="add-btn" @click="emit('add')" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ addLabel }}</button>
      </div>
      <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead><tr>
            <th
              v-for="(c, ci) in cols"
              :key="c.label"
              :style="{
                padding: ci === 0 || ci === cols.length - 1 ? '7px 16px' : '7px 12px',
                background: 'var(--surface2)',
                borderBottom: '1px solid var(--border)',
                textAlign: c.align === 'right' ? 'right' : 'left',
                fontSize: '11.5px',
                fontWeight: 600,
                color: 'var(--muted)'
              }"
            >{{ c.label }}</th>
          </tr></thead>
          <tbody>
            <!-- loading: skeleton nhẹ -->
            <template v-if="state === 'loading'">
              <tr v-for="i in 6" :key="'sk' + i">
                <td v-for="(c, ci) in cols" :key="ci" :style="{ padding: ci === 0 || ci === cols.length - 1 ? '11px 16px' : '11px 12px', borderBottom: '1px solid var(--border)' }">
                  <div class="sk" :style="{ width: ci === 1 ? '70%' : '46%', marginLeft: c.align === 'right' ? 'auto' : 0 }"></div>
                </td>
              </tr>
            </template>
            <!-- error: thông báo + thử lại -->
            <tr v-else-if="state === 'error'">
              <td :colspan="cols.length" style="padding:40px 16px;text-align:center">
                <div style="font-size:13px;font-weight:600;color:var(--danger);margin-bottom:4px">Không tải được danh mục {{ typeLabel.toLowerCase() }}</div>
                <div style="font-size:11.5px;color:var(--faint);margin-bottom:12px">{{ errorMsg }}</div>
                <button class="retry-btn" @click="emit('retry')" style="height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
              </td>
            </tr>
            <!-- empty: CTA thêm mới -->
            <tr v-else-if="state === 'empty'">
              <td :colspan="cols.length" style="padding:44px 16px;text-align:center">
                <div style="font-size:13px;font-weight:600;margin-bottom:4px">Chưa có bản ghi nào</div>
                <div style="font-size:11.5px;color:var(--faint);margin-bottom:12px">Danh mục {{ typeLabel.toLowerCase() }} đang trống — thêm bản ghi đầu tiên để bắt đầu.</div>
                <button class="add-btn" @click="emit('add')" style="display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ addLabel }}</button>
              </td>
            </tr>
            <template v-else>
            <tr
              v-for="r in rows"
              :key="r.code"
              class="row-hover"
              :style="{ cursor: 'pointer', background: activeCode === r.code ? 'var(--primary-soft)' : 'transparent' }"
              @click="emit('select', r)"
            >
              <td style="padding:9px 16px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums">{{ r.code }}</td>
              <td style="padding:9px 12px;border-bottom:1px solid var(--border);font-weight:500">{{ r.name }}</td>
              <td style="padding:9px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums">{{ r.c3 }}</td>
              <td style="padding:9px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums">{{ r.c4 }}</td>
              <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ r.c5 }}</td>
              <td style="padding:9px 16px;border-bottom:1px solid var(--border)"><span :style="{ display: 'inline-flex', alignItems: 'center', gap: '6px', height: '21px', padding: '0 9px', borderRadius: '99px', background: r.stBg, color: r.stCl, fontSize: '11px', fontWeight: 600 }"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}</span></td>
            </tr>
            </template>
          </tbody>
        </table>
      </div>
      <div v-if="state === 'ready'" style="font-size:11.5px;color:var(--faint);margin-top:10px">Click 1 dòng để mở form side-panel — sửa nhanh không rời danh sách.</div>
    </div>
  </div>
</template>

<style scoped>
.back-btn:hover { color: var(--text); border-color: var(--border2); }
.bc-link:hover { color: var(--primary); }
.add-btn:hover { background: var(--primary-h); }
.row-hover:hover { background: var(--surface2) !important; }
.retry-btn:hover { border-color: var(--border2); }
.sk { height: 10px; border-radius: 5px; background: var(--surface2); animation: skPulse 1.2s ease-in-out infinite; }
@keyframes skPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
</style>
