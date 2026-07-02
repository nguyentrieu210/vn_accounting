<script setup>
// BankTable — bảng chứng từ tiền gửi (design dòng 2264-2297)
// 3 state thật: loading / error (thử lại) / empty (CTA lập UNC)
defineProps({
  rows: { type: Array, required: true },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  count: { type: Number, default: 0 },
  totThu: { type: String, default: '0' },
  totChi: { type: String, default: '0' }
})
defineEmits(['row-click', 'retry', 'add'])
</script>

<template>
  <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
    <div style="overflow:auto;max-height:calc(100vh - 396px);min-height:280px">
      <table style="width:100%;min-width:1050px;border-collapse:separate;border-spacing:0;font-size:13px">
        <thead><tr>
          <th style="position:sticky;top:0;z-index:3;padding:7px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số chứng từ</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày HT</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">TK ngân hàng</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Đối tượng</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Diễn giải</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Thu</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Chi</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
        </tr></thead>
        <tbody>
          <tr v-if="loading">
            <td colspan="8" style="padding:18px 14px;color:var(--faint);font-size:12.5px"><span class="spin" style="display:inline-block;width:12px;height:12px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;vertical-align:-2px;margin-right:7px"></span>Đang tải dữ liệu…</td>
          </tr>
          <tr v-else-if="error">
            <td colspan="8" style="padding:24px 14px;text-align:center">
              <div style="font-size:13px;font-weight:600;color:var(--danger)">Không tải được chứng từ tiền gửi</div>
              <div style="font-size:11.5px;color:var(--muted);margin-top:3px">{{ error }}</div>
              <button class="btn-retry" style="margin-top:9px;height:29px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer" @click="$emit('retry')">Thử lại</button>
            </td>
          </tr>
          <tr v-else-if="!rows.length">
            <td colspan="8" style="padding:26px 14px;text-align:center">
              <div style="font-size:13px;font-weight:600;color:var(--text)">Chưa có chứng từ tiền gửi</div>
              <div style="font-size:11.5px;color:var(--muted);margin-top:3px">Lập Báo có / UNC đầu tiên để bắt đầu theo dõi tiền gửi ngân hàng</div>
              <button class="btn-cta" style="margin-top:9px;height:29px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="$emit('add')">Chi tiền gửi (UNC)</button>
            </td>
          </tr>
          <tr
            v-for="r in rows"
            :key="r.so"
            class="bank-row"
            style="cursor:pointer"
            @click="$emit('row-click', r)"
          >
            <td style="padding:8px 14px;border-bottom:1px solid var(--border)"><span style="display:flex;align-items:center;gap:5px"><svg v-if="r.locked" viewBox="0 0 20 20" width="12" height="12" style="flex:none;color:var(--locked)" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 017 0V9M5 9h10v7.5H5z"></path></svg><span style="font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;font-size:12.5px">{{ r.so }}</span></span></td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;font-size:12.5px">{{ r.ngay }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-size:12.5px;white-space:nowrap">{{ r.tk }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500">{{ r.dt }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);max-width:270px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted)">{{ r.dg }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500;color:var(--success)">{{ r.thu }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ r.chi }}</td>
            <td style="padding:8px 14px;border-bottom:1px solid var(--border)"><span :style="{ background: r.stBg, color: r.stCl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12.5px">
      <span style="color:var(--muted)">{{ count }} chứng từ gần nhất</span>
      <span style="display:flex;gap:18px;font-variant-numeric:tabular-nums"><span style="color:var(--muted)">Tổng thu: <b style="font-weight:600;color:var(--success)">{{ totThu }}</b></span><span style="color:var(--muted)">Tổng chi: <b style="font-weight:600;color:var(--text)">{{ totChi }}</b></span></span>
    </div>
  </div>
</template>

<style scoped>
.bank-row:hover {
  background: var(--surface2);
}
.spin { animation: spinKf .8s linear infinite; }
@keyframes spinKf { to { transform: rotate(360deg); } }
.btn-retry:hover { border-color: var(--border2) !important; }
.btn-cta:hover { background: var(--primary-h) !important; }
</style>
