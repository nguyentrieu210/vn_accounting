<script setup>
// MasterHub.vue — hub 29 danh mục nhóm theo chủ đề (grid card) + bảng quy tắc đánh số chứng từ
// Port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1425-1473)
// Quy tắc đánh số: Property Setter naming_series thật của JE/PE — page cha tải, truyền props kèm state
defineProps({
  groups: { type: Array, required: true },
  numRules: { type: Array, required: true },
  numState: { type: String, default: 'loading' }, // 'loading' | 'ready' | 'empty' | 'error'
  numError: { type: String, default: '' }
})
const emit = defineEmits(['open', 'retry-num'])
</script>

<template>
  <div style="flex:1;overflow:auto">
    <div style="max-width:1280px;margin:0 auto;padding:20px 24px 40px">
      <div style="display:flex;align-items:center;gap:14px;margin-bottom:16px">
        <div style="flex:1"><h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Danh mục</h1><div style="font-size:12.5px;color:var(--faint);margin-top:2px">29 danh mục nhóm theo chủ đề — mỗi danh mục là danh sách + form side-panel</div></div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
        <div v-for="g in groups" :key="g.name" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px 15px;box-shadow:var(--shadow)">
          <div style="font-size:11px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.06em;margin-bottom:8px">{{ g.name }}</div>
          <button v-for="i in g.items" :key="i.name" class="hub-item" @click="emit('open', i.name)" style="display:flex;align-items:center;gap:9px;width:100%;padding:7px 8px;border:none;border-radius:7px;background:transparent;cursor:pointer;text-align:left">
            <span style="flex:1;font-size:12.5px;color:var(--text);font-weight:500">{{ i.name }}</span>
            <span style="font-size:11.5px;color:var(--faint);font-variant-numeric:tabular-nums">{{ i.count }}</span>
            <svg viewBox="0 0 20 20" width="12" height="12" style="color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 6l4 4-4 4"></path></svg>
          </button>
        </div>
      </div>
      <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <div style="display:flex;align-items:center;justify-content:space-between;padding:13px 16px;border-bottom:1px solid var(--border)">
          <span style="font-size:13px;font-weight:600">Quy tắc đánh số chứng từ — quản lý tập trung</span>
          <span style="font-size:11.5px;color:var(--faint)">Tiền tố + số tăng dần + hậu tố · sửa được, hệ thống cảnh báo trùng</span>
        </div>
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
          <thead><tr>
            <th style="padding:6px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Loại chứng từ</th>
            <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Tiền tố</th>
            <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số tiếp theo</th>
            <th style="padding:6px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Hậu tố</th>
            <th style="padding:6px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Xem trước</th>
          </tr></thead>
          <tbody>
            <!-- loading: skeleton nhẹ -->
            <template v-if="numState === 'loading'">
              <tr v-for="i in 3" :key="'sk' + i">
                <td v-for="ci in 5" :key="ci" :style="{ padding: ci === 1 || ci === 5 ? '10px 16px' : '10px 12px', borderBottom: '1px solid var(--border)' }"><div class="sk" :style="{ width: ci === 1 ? '65%' : '40%' }"></div></td>
              </tr>
            </template>
            <!-- error: thông báo + thử lại -->
            <tr v-else-if="numState === 'error'">
              <td colspan="5" style="padding:28px 16px;text-align:center">
                <div style="font-size:12.5px;font-weight:600;color:var(--danger);margin-bottom:4px">Không tải được quy tắc đánh số</div>
                <div style="font-size:11.5px;color:var(--faint);margin-bottom:10px">{{ numError }}</div>
                <button class="retry-btn" @click="emit('retry-num')" style="height:28px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
              </td>
            </tr>
            <!-- empty: chưa cấu hình naming series -->
            <tr v-else-if="numState === 'empty'">
              <td colspan="5" style="padding:28px 16px;text-align:center">
                <div style="font-size:12.5px;font-weight:600;margin-bottom:4px">Chưa cấu hình quy tắc đánh số riêng</div>
                <div style="font-size:11.5px;color:var(--faint)">Chưa có Property Setter naming_series cho Phiếu thu/chi (Payment Entry) và Chứng từ nghiệp vụ khác (Journal Entry) — hệ thống đang dùng quy tắc mặc định.</div>
              </td>
            </tr>
            <template v-else>
            <tr v-for="r in numRules" :key="r.loai + r.preview" class="row-hover">
              <td style="padding:8px 16px;border-bottom:1px solid var(--border);font-weight:500">{{ r.loai }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;font-weight:600;color:var(--primary)">{{ r.prefix }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ r.next }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--faint)">{{ r.suffix }}</td>
              <td style="padding:8px 16px;border-bottom:1px solid var(--border)"><span style="font-size:11px;font-weight:600;color:var(--muted);background:var(--surface2);border:1px solid var(--border);border-radius:5px;padding:2px 8px;font-variant-numeric:tabular-nums">{{ r.preview }}</span></td>
            </tr>
            </template>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.hub-item:hover { background: var(--surface2); }
.row-hover:hover { background: var(--surface2); }
.retry-btn:hover { border-color: var(--border2); }
.sk { height: 10px; border-radius: 5px; background: var(--surface2); animation: skPulse 1.2s ease-in-out infinite; }
@keyframes skPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
</style>
