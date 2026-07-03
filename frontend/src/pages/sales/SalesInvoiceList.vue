<script setup>
// Danh sách Chứng từ bán hàng — WIRE THẬT (nạp ở SalesInvoicePage):
// lọc kỳ server-side (posting_date), phân trang, badge docstatus + vn_einvoice_status.
// LƯU Ý: màn danh sách SI không nằm trong vùng design được giao (816-1058) —
// layout tái dùng đúng idiom header/table/pill của design (tham chiếu màn 02b).
import { computed, ref } from 'vue'
import { fmt, fromISO, PERIODS } from './salesUtils.js'

const props = defineProps({
  invoices: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  loadError: { type: String, default: '' },
  period: { type: String, default: 'thang' },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 20 },
  total: { type: Number, default: 0 },
  duplicating: { type: String, default: '' },
  posting: { type: String, default: '' } // name đang ghi sổ (khóa nút Ghi sổ)
})
const emit = defineEmits(['create', 'refresh', 'set-period', 'set-page', 'print', 'duplicate', 'post', 'return'])

const menuKy = ref(false)
const periodLabel = computed(() => {
  const p = PERIODS.find((x) => x.k === props.period)
  return p ? p.label : 'Tháng này'
})
const maxPage = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))

function pickPeriod(k) {
  menuKy.value = false
  emit('set-period', k)
}

function statusPill(inv) {
  if (inv.docstatus === 2) return { txt: 'ĐÃ HỦY', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  // Phiếu trả hàng (credit note is_return=1, api/sales_chain.py) — phân biệt với hóa đơn thường
  if (inv.docstatus === 1 && Number(inv.is_return) === 1) return { txt: 'TRẢ HÀNG', bg: 'var(--warning-soft)', cl: 'var(--warning)' }
  if (inv.docstatus === 1) return { txt: 'ĐÃ GHI SỔ', bg: 'var(--success-soft)', cl: 'var(--success)' }
  return { txt: 'NHÁP', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}

// Badge HĐĐT thật từ custom field vn_einvoice_status (fields_buy_sell.py)
function einvPill(inv) {
  const st = inv.vn_einvoice_status
  if (!st) return null
  if (st === 'Đã phát hành') return { txt: 'ĐÃ PHÁT HÀNH', bg: 'var(--success-soft)', cl: 'var(--success)' }
  if (st === 'Đã hủy') return { txt: 'ĐÃ HỦY HĐ', bg: 'var(--danger-soft)', cl: 'var(--danger)' }
  if (st === 'Đã điều chỉnh') return { txt: 'ĐÃ ĐIỀU CHỈNH', bg: 'var(--warning-soft)', cl: 'var(--warning)' }
  if (st === 'Đã thay thế') return { txt: 'ĐÃ THAY THẾ', bg: 'var(--warning-soft)', cl: 'var(--warning)' }
  return { txt: 'CHƯA PHÁT HÀNH', bg: 'var(--gray-soft)', cl: 'var(--muted)' }
}
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:10px;padding:10px 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)">
        <span style="color:var(--muted)">Bán hàng</span><span>/</span>
        <span style="color:var(--text);font-weight:600">Chứng từ bán hàng</span>
      </nav>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Nhập 1 lần — sinh đủ công nợ, phiếu xuất kho và hóa đơn</span>
      <div style="position:relative">
        <button @click="menuKy = !menuKy" class="bh-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">{{ periodLabel }}<svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
        <div v-if="menuKy" style="position:absolute;top:36px;right:0;width:150px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease">
          <button v-for="p in PERIODS" :key="p.k" @click="pickPeriod(p.k)" class="bh-menuitem" :style="{ background: period === p.k ? 'var(--primary-soft)' : 'transparent', fontWeight: period === p.k ? 600 : 400 }" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left">{{ p.label }}</button>
        </div>
      </div>
      <button @click="$emit('refresh')" class="bh-outline" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 10a6.5 6.5 0 11-1.9-4.6M16.5 2.5v3h-3"></path></svg>Tải lại</button>
      <button @click="$emit('create')" class="bh-primary" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm chứng từ bán hàng</button>
    </div>

    <div style="flex:1;overflow:auto;min-height:0">
      <div style="max-width:1280px;margin:0 auto;padding:16px 24px 32px">
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead><tr>
              <th style="width:140px;padding:6px 10px 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Số chứng từ</th>
              <th style="width:120px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Ngày hạch toán</th>
              <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Khách hàng</th>
              <th style="width:150px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Tổng thanh toán</th>
              <th style="width:145px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">HĐĐT</th>
              <th style="width:130px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Trạng thái</th>
              <th style="width:120px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Thao tác</th>
            </tr></thead>
            <tbody>
              <!-- loading: skeleton -->
              <template v-if="loading">
                <tr v-for="i in 6" :key="'sk' + i">
                  <td style="padding:11px 10px 11px 14px;border-bottom:1px solid var(--border)"><div class="bh-sk" style="width:86px"></div></td>
                  <td style="padding:11px 10px;border-bottom:1px solid var(--border)"><div class="bh-sk" style="width:72px"></div></td>
                  <td style="padding:11px 10px;border-bottom:1px solid var(--border)"><div class="bh-sk" style="width:65%"></div></td>
                  <td style="padding:11px 10px;border-bottom:1px solid var(--border)"><div class="bh-sk" style="width:90px;margin-left:auto"></div></td>
                  <td style="padding:11px 10px;border-bottom:1px solid var(--border)"><div class="bh-sk" style="width:96px"></div></td>
                  <td style="padding:11px 10px;border-bottom:1px solid var(--border)"><div class="bh-sk" style="width:76px"></div></td>
                  <td style="padding:11px 14px 11px 10px;border-bottom:1px solid var(--border)"><div class="bh-sk" style="width:88px;margin-left:auto"></div></td>
                </tr>
              </template>
              <!-- error: thông báo + thử lại -->
              <tr v-else-if="loadError">
                <td colspan="7" style="padding:34px 14px;border-bottom:1px solid var(--border);text-align:center">
                  <div style="font-size:12.5px;color:var(--danger)">{{ loadError }}</div>
                  <button @click="$emit('refresh')" class="bh-outline" style="margin-top:12px;height:32px;padding:0 14px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">Thử lại</button>
                </td>
              </tr>
              <!-- empty: empty-state + CTA -->
              <tr v-else-if="!invoices.length">
                <td colspan="7" style="padding:40px 14px;border-bottom:1px solid var(--border);text-align:center">
                  <svg viewBox="0 0 20 20" width="30" height="30" fill="none" stroke="var(--faint)" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" style="margin:0 auto"><path d="M5 2.5h7l3.5 3.5V17a.9.9 0 01-.9.9H5a.9.9 0 01-.9-.9V3.4a.9.9 0 01.9-.9zM12 2.5V6h3.5M7 10h6M7 13h4"></path></svg>
                  <div style="font-size:13px;font-weight:600;color:var(--text);margin-top:10px">Chưa có chứng từ bán hàng nào trong kỳ</div>
                  <div style="font-size:12px;color:var(--muted);margin-top:4px">Đổi kỳ lọc hoặc lập chứng từ mới — nhập 1 lần sinh đủ công nợ, phiếu xuất và hóa đơn</div>
                  <button @click="$emit('create')" class="bh-primary" style="margin-top:14px;display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 13px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm chứng từ bán hàng</button>
                </td>
              </tr>
              <template v-else>
              <tr v-for="inv in invoices" :key="inv.name" class="bh-row">
                <td style="padding:8px 10px 8px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums">{{ inv.name }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ fromISO(inv.posting_date) }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:320px">{{ inv.customer_name || inv.customer }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums">{{ fmt(inv.grand_total) }}</td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border)">
                  <span v-if="einvPill(inv)" :style="{ background: einvPill(inv).bg, color: einvPill(inv).cl }" style="display:inline-flex;align-items:center;height:20px;padding:0 8px;border-radius:99px;font-size:10px;font-weight:700;letter-spacing:.04em;white-space:nowrap">{{ einvPill(inv).txt }}</span>
                  <span v-else style="color:var(--faint);font-size:12px">—</span>
                </td>
                <td style="padding:8px 10px;border-bottom:1px solid var(--border)"><span :style="{ background: statusPill(inv).bg, color: statusPill(inv).cl }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:10.5px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ statusPill(inv).txt }}</span></td>
                <td style="padding:8px 14px 8px 10px;border-bottom:1px solid var(--border);text-align:right;white-space:nowrap">
                  <!-- Ghi sổ hóa đơn NHÁP (VD: hóa đơn lập từ Đơn đặt hàng) -->
                  <button v-if="inv.docstatus === 0" @click="$emit('post', inv.name)" :disabled="posting === inv.name" title="Ghi sổ chứng từ" class="bh-act" style="display:inline-flex;align-items:center;gap:5px;height:28px;padding:0 9px;margin-right:6px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--primary);cursor:pointer;font-size:11.5px;font-weight:600;vertical-align:middle">
                    <span v-if="posting === inv.name" class="bh-spin" style="width:11px;height:11px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
                    <svg v-else viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
                    Ghi sổ
                  </button>
                  <!-- Trả lại hàng bán (chỉ hóa đơn ĐÃ GHI SỔ, không phải phiếu trả) -->
                  <button v-if="inv.docstatus === 1 && Number(inv.is_return) !== 1" @click="$emit('return', inv.name)" title="Trả lại hàng bán" class="bh-act" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;margin-right:6px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer;vertical-align:middle">
                    <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4L3.5 8.5 8 13M3.5 8.5H13a3.5 3.5 0 013.5 3.5v0A3.5 3.5 0 0113 15.5H9"></path></svg>
                  </button>
                  <button @click="$emit('print', inv.name)" title="In chứng từ" class="bh-act" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer;vertical-align:middle"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7V3.5h8V7M6 14.5H4.5a1 1 0 01-1-1V9a1 1 0 011-1h11a1 1 0 011 1v4.5a1 1 0 01-1 1H14M6 12h8v4.5H6z"></path></svg></button>
                  <button @click="$emit('duplicate', inv.name)" :disabled="duplicating === inv.name" title="Nhân bản chứng từ" class="bh-act" style="display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;margin-left:6px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer;vertical-align:middle">
                    <span v-if="duplicating === inv.name" class="bh-spin" style="width:12px;height:12px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;display:inline-block"></span>
                    <svg v-else viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7 7V4.5a1 1 0 011-1h7a1 1 0 011 1v7a1 1 0 01-1 1h-2.5M4.5 7.5h7a1 1 0 011 1v7a1 1 0 01-1 1h-7a1 1 0 01-1-1v-7a1 1 0 011-1z"></path></svg>
                  </button>
                </td>
              </tr>
              </template>
            </tbody>
          </table>
          <!-- phân trang server-side -->
          <div v-if="!loading && !loadError && total > 0" style="display:flex;align-items:center;gap:10px;padding:9px 14px;border-top:1px solid var(--border)">
            <span style="font-size:12px;color:var(--muted)">{{ fmt(total) }} chứng từ · Trang {{ page }}/{{ maxPage }}</span>
            <div style="flex:1"></div>
            <button @click="$emit('set-page', page - 1)" :disabled="page <= 1" class="bh-outline bh-pg" style="display:flex;align-items:center;gap:5px;height:28px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer"><svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l-6 6 6 6"></path></svg>Trước</button>
            <button @click="$emit('set-page', page + 1)" :disabled="page >= maxPage" class="bh-outline bh-pg" style="display:flex;align-items:center;gap:5px;height:28px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer">Sau<svg viewBox="0 0 20 20" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4l6 6-6 6"></path></svg></button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bh-outline:hover { border-color: var(--border2); }
.bh-primary:hover { background: var(--primary-h); }
.bh-row:hover { background: var(--surface2); }
.bh-menuitem:hover { background: var(--surface2); }
.bh-pg:disabled { opacity: 0.45; cursor: default; }
.bh-act:hover { border-color: var(--border2); color: var(--primary); background: var(--surface2); }
.bh-act:disabled { cursor: default; opacity: 0.6; }
.bh-spin { animation: bhSpin 0.8s linear infinite; }
@keyframes bhSpin { to { transform: rotate(360deg); } }
.bh-sk {
  height: 12px;
  border-radius: 6px;
  background: var(--surface2);
  animation: bhPulse 1.2s ease-in-out infinite;
}
@keyframes bhPulse {
  0%, 100% { opacity: 0.55; }
  50% { opacity: 1; }
}
</style>
