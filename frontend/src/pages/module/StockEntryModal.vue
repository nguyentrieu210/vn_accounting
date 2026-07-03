<script setup>
// StockEntryModal — WIRE THẬT Stock Entry (nhập/xuất/chuyển kho).
// Chọn chiều phiếu → set stock_entry_type + vn_stock_voucher_type; chọn kho theo chiều;
// lưới hàng (item_code tự điền tên/ĐVT/đơn giá); Cất (insert) / Cất và ghi sổ (submit);
// In mẫu 01-VT / 02-VT. Trạng thái loading/empty/error THẬT, toast kết quả THẬT.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  st,
  STOCK_MODES,
  modeMeta,
  total,
  needFrom,
  needTo,
  closeStock,
  setMode,
  addRow,
  delRow,
  fillItem,
  save,
  saveAndPrint
} from './stockStore.js'

const modes = [STOCK_MODES.receipt, STOCK_MODES.issue, STOCK_MODES.transfer]
const rowTotal = (r) => (Number(r.qty) || 0) * (Number(r.basic_rate) || 0)
const canSave = computed(() => !st.saving && !st.defLoading && !st.defError)
</script>

<template>
  <div
    v-if="st.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeStock"
  >
    <div style="width:880px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">{{ modeMeta.title }} — phiếu kho (Stock Entry)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Cất nháp rồi ghi sổ · mẫu in 01-VT / 02-VT</div>
        </div>
        <button class="h-grayt" @click="closeStock" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Chọn chiều phiếu -->
      <div style="display:flex;gap:8px;padding:12px 18px;border-bottom:1px solid var(--border);background:var(--surface2)">
        <button
          v-for="m in modes"
          :key="m.key"
          class="h-seg"
          :class="{ on: st.mode === m.key }"
          @click="setMode(m.key)"
        >{{ m.title }}</button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="st.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục kho / hàng hóa</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ st.defError }}</div>
        </div>

        <template v-else>
          <!-- Hàng đầu: ngày, loại phiếu, kho -->
          <div style="display:grid;grid-template-columns:150px 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày lập phiếu</span>
              <input v-model="st.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Loại phiếu (kế toán VN)</span>
              <select v-model="st.voucherType" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="opt in modeMeta.voucherOptions" :key="opt" :value="opt">{{ opt }}</option>
              </select>
            </label>
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:16px">
            <label v-if="needFrom" style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Kho xuất (nguồn)</span>
              <select v-model="st.fromWarehouse" :disabled="st.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="st.defLoading" value="">Đang tải…</option>
                <option v-else-if="!st.warehouses.length" value="">Không có kho</option>
                <option v-for="w in st.warehouses" :key="w.name" :value="w.name">{{ w.name }}</option>
              </select>
            </label>
            <label v-if="needTo" style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Kho nhập (đích)</span>
              <select v-model="st.toWarehouse" :disabled="st.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="st.defLoading" value="">Đang tải…</option>
                <option v-else-if="!st.warehouses.length" value="">Không có kho</option>
                <option v-for="w in st.warehouses" :key="w.name" :value="w.name">{{ w.name }}</option>
              </select>
            </label>
          </div>

          <!-- Lưới hàng -->
          <div style="border:1px solid var(--border);border-radius:9px;overflow:hidden">
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
              <thead>
                <tr>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Mã hàng</th>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Tên hàng</th>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted);width:64px">ĐVT</th>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:90px">Số lượng</th>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:120px">Đơn giá</th>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:130px">Thành tiền</th>
                  <th style="background:var(--surface2);padding:8px 6px;border-bottom:1px solid var(--border);width:34px"></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(r, i) in st.rows" :key="i">
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border)">
                    <select
                      :value="r.item_code"
                      :disabled="st.defLoading"
                      @change="fillItem(i, $event.target.value)"
                      style="width:130px;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none"
                    >
                      <option value="">— chọn —</option>
                      <option v-for="it in st.items" :key="it.item_code" :value="it.item_code">{{ it.item_code }}</option>
                    </select>
                  </td>
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border);color:var(--muted);max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ r.item_name || '—' }}</td>
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border);color:var(--muted)">{{ r.uom || '—' }}</td>
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right">
                    <input v-model.number="r.qty" type="number" min="0" step="any" style="width:80px;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                  </td>
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right">
                    <input v-model.number="r.basic_rate" type="number" min="0" step="any" style="width:110px;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                  </td>
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(rowTotal(r)) }}</td>
                  <td style="padding:5px 6px;border-bottom:1px solid var(--border);text-align:center">
                    <button class="h-del" @click="delRow(i)" title="Xóa dòng" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
                  </td>
                </tr>
              </tbody>
              <tfoot>
                <tr>
                  <td colspan="5" style="padding:8px 10px;text-align:right;font-size:12px;font-weight:600;color:var(--muted)">Tổng giá trị</td>
                  <td style="padding:8px 10px;text-align:right;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums">{{ fmt(total) }}</td>
                  <td></td>
                </tr>
              </tfoot>
            </table>
          </div>

          <button class="h-bd" @click="addRow" style="display:flex;align-items:center;gap:6px;margin-top:10px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer">
            <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm dòng
          </button>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <button class="h-bd" @click="saveAndPrint" :disabled="!canSave" title="Cất nháp rồi mở bản in" style="display:flex;align-items:center;gap:6px;height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">
          <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7V3h8v4M6 14H3.5V7h13V14H14M6 11.5h8V17H6z"></path></svg>In phiếu
        </button>
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeStock" :disabled="st.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-bd" @click="save(false)" :disabled="!canSave" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">{{ st.saving ? 'Đang cất…' : 'Cất nháp' }}</button>
        <button class="h-prim" @click="save(true)" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ st.saving ? 'Đang xử lý…' : 'Cất và ghi sổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.h-del:hover{background:var(--danger-soft)!important;color:var(--danger)!important}
.h-seg{height:32px;padding:0 16px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.h-seg:hover{border-color:var(--border2)}
.h-seg.on{background:var(--primary);border-color:var(--primary);color:#fff}
.h-prim:disabled,.h-bd:disabled{opacity:.55;cursor:not-allowed}
</style>
