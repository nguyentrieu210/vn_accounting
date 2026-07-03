<script setup>
// EInvoiceTable — bảng hóa đơn bán ra + badge trạng thái (design dòng 2333-2368)
defineProps({
  rows: { type: Array, required: true },
  loading: { type: Boolean, default: false },
  // Phát hành thật cần nối nhà cung cấp HĐĐT (chưa có hạ tầng) → nút disabled
  disabledTitle: { type: String, default: 'Chưa kết nối nhà cung cấp HĐĐT' },
  // Tên HĐ đang chuyển trạng thái nội bộ (chặn double-click nút phát hành/hủy)
  statusBusy: { type: String, default: '' }
})
// adjust: mở AdjustInvoiceModal. mark-issued / cancel-invoice: chuyển TRẠNG THÁI NỘI BỘ
// (set_einvoice_status) — KHÔNG ký số / cấp mã CQT hợp pháp.
const emit = defineEmits(['adjust', 'mark-issued', 'cancel-invoice'])
</script>

<template>
  <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
    <div style="overflow:auto;max-height:calc(100vh - 396px);min-height:280px">
      <table style="width:100%;min-width:1100px;border-collapse:separate;border-spacing:0;font-size:13px">
        <thead><tr>
          <th style="position:sticky;top:0;z-index:3;padding:7px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số hóa đơn</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ký hiệu</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Khách hàng</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Chứng từ gốc</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Tổng thanh toán</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Mã CQT</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
          <th style="position:sticky;top:0;z-index:3;padding:7px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)"></th>
        </tr></thead>
        <tbody>
          <tr v-if="loading">
            <td colspan="9" style="padding:18px 14px;color:var(--faint);font-size:12.5px">Đang tải dữ liệu…</td>
          </tr>
          <tr v-else-if="!rows.length">
            <td colspan="9" style="padding:18px 14px;color:var(--faint);font-size:12.5px">Chưa có hóa đơn bán ra</td>
          </tr>
          <tr v-for="r in rows" :key="r.id" class="inv-row">
            <td :style="{ color: r.soCl, textDecoration: r.deco }" style="padding:8px 14px;border-bottom:1px solid var(--border);font-weight:600;font-variant-numeric:tabular-nums">{{ r.so }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;font-size:12.5px">{{ r.kh }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;font-size:12.5px">{{ r.ngay }}</td>
            <td :style="{ textDecoration: r.deco }" style="padding:8px 12px;border-bottom:1px solid var(--border);max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500">{{ r.kh2 }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums">{{ r.goc }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ r.tien }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--faint);font-size:11.5px;font-variant-numeric:tabular-nums;max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ r.macqt }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border)"><span :style="{ background: r.stBg, color: r.stCl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}</span></td>
            <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;white-space:nowrap">
              <div style="display:inline-flex;align-items:center;gap:6px;justify-content:flex-end">
                <button v-if="r.canIssue" disabled :title="disabledTitle" style="height:26px;padding:0 11px;border:1px solid var(--border);border-radius:6px;background:var(--surface2);color:var(--faint);font-size:11.5px;font-weight:600;white-space:nowrap;opacity:.7;cursor:not-allowed">Ký số (HĐĐT)</button>
                <button
                  v-if="r.canMarkIssued"
                  class="btn-mark"
                  :disabled="statusBusy === r.goc"
                  :title="'Đánh dấu TRẠNG THÁI NỘI BỘ đã phát hành cho ' + r.goc + ' — không ký số pháp lý'"
                  @click="emit('mark-issued', r.goc)"
                  style="height:26px;padding:0 11px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--success);font-size:11.5px;font-weight:600;white-space:nowrap;cursor:pointer"
                >{{ statusBusy === r.goc ? 'Đang lưu…' : 'Đánh dấu đã phát hành' }}</button>
                <button
                  v-if="r.canCancel"
                  class="btn-cancel"
                  :disabled="statusBusy === r.goc"
                  :title="'Đánh dấu TRẠNG THÁI NỘI BỘ đã hủy cho ' + r.goc + ' — không thay cho hủy HĐĐT pháp lý'"
                  @click="emit('cancel-invoice', r.goc)"
                  style="height:26px;padding:0 11px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--danger);font-size:11.5px;font-weight:600;white-space:nowrap;cursor:pointer"
                >{{ statusBusy === r.goc ? 'Đang lưu…' : 'Hủy HĐ' }}</button>
                <button v-if="r.canAdjust" class="btn-adjust" :title="'Lập hóa đơn điều chỉnh / thay thế cho ' + r.goc" @click="emit('adjust', r.goc)" style="height:26px;padding:0 11px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--warning);font-size:11.5px;font-weight:600;white-space:nowrap;cursor:pointer">Lập ĐC/TT</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:11.5px;color:var(--faint)">
      <span>"Đánh dấu đã phát hành" / "Hủy HĐ" chỉ đổi TRẠNG THÁI NỘI BỘ để theo dõi — không ký số, không cấp mã CQT pháp lý</span>
      <span>Truyền nhận với CQT qua đơn vị trung gian đã kết nối</span>
    </div>
  </div>
</template>

<style scoped>
.inv-row:hover { background: var(--surface2); }
.btn-issue:hover { background: var(--primary-ring) !important; }
.btn-adjust:hover { background: var(--warning-soft) !important; border-color: var(--warning) !important; }
.btn-mark:hover:not(:disabled) { background: var(--success-soft) !important; border-color: var(--success) !important; }
.btn-cancel:hover:not(:disabled) { background: var(--danger-soft) !important; border-color: var(--danger) !important; }
.btn-mark:disabled, .btn-cancel:disabled { opacity: .6; cursor: progress; }
</style>
