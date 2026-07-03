<script setup>
// Modal Kiểm kê quỹ — WIRE THẬT Vietnam Cash Count (getList + insertDoc + printview biên bản)
// Danh sách phiếu kiểm kê của công ty + form nhỏ tạo phiếu Nháp + in Biên bản kiểm kê quỹ.
import { computed } from 'vue'
import {
  kk,
  fmt,
  fmtDate,
  closeCashCount,
  loadCashCounts,
  startCashCount,
  cancelCashCount,
  saveCashCount,
  submitCashCount,
  printCashCount,
  kkStatusMeta,
  kkDenomTotal
} from './cashStore'

// Tổng tiền đếm theo mệnh giá (0 nếu chưa nhập) — khi > 0 sẽ là Số thực tế kiểm kê.
const denomTotal = computed(() => kkDenomTotal())

const rows = computed(() =>
  kk.rows.map((r) => {
    const m = kkStatusMeta(r.status)
    return {
      name: r.name,
      draft: r.docstatus === 0,
      ngay: fmtDate(r.count_date),
      account: r.account,
      book: r.book_balance != null ? fmt(r.book_balance) : '—',
      counted: r.counted_amount != null ? fmt(r.counted_amount) : '—',
      diff: r.difference != null ? (r.difference > 0 ? '+' : '') + fmt(r.difference) : '—',
      diffCl: r.difference > 0 ? 'var(--success)' : r.difference < 0 ? 'var(--danger)' : 'var(--muted)',
      st: m.l,
      stCl: m.cl,
      stBg: m.bg
    }
  })
)
</script>

<template>
  <div style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease" @click.self="closeCashCount">
    <div style="width:760px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--warning-soft);color:var(--warning);display:grid;place-items:center;flex:none"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h12v13H4zM7 8h6M7 11.5h6M7 15h3.5"></path></svg></div>
        <div style="flex:1"><div style="font-size:15px;font-weight:600">Kiểm kê quỹ tiền mặt</div><div style="font-size:11.5px;color:var(--faint);margin-top:1px">Biên bản kiểm kê quỹ (TK 111) — đối chiếu sổ với thực tế đếm</div></div>
        <button class="h-grayt" @click="closeCashCount" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Form tạo mới -->
      <div v-if="kk.creating" style="padding:16px 18px;border-bottom:1px solid var(--border);background:var(--surface2)">
        <div style="font-size:12.5px;font-weight:600;margin-bottom:10px">Tạo phiếu kiểm kê mới (Nháp)</div>
        <div style="display:grid;grid-template-columns:1fr 140px 160px;gap:12px;align-items:end">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tài khoản quỹ (111)</span>
            <select v-model="kk.form.account" :disabled="kk.accLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
              <option v-if="kk.accLoading" value="">Đang tải…</option>
              <option v-else-if="!kk.accounts.length" value="">Không có TK 111</option>
              <option v-for="a in kk.accounts" :key="a.name" :value="a.name">{{ a.name }}</option>
            </select>
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày kiểm kê</span>
            <input v-model="kk.form.count_date" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số thực tế kiểm kê</span>
            <input v-if="denomTotal > 0" :value="fmt(denomTotal)" readonly title="Tự tính từ bảng mệnh giá bên dưới" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface2);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right;font-weight:600">
            <input v-else v-model="kk.form.counted_amount" type="number" min="0" placeholder="0" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
          </label>
        </div>

        <!-- Đếm chi tiết theo mệnh giá (tùy chọn) — tổng tự điền vào Số thực tế -->
        <details style="margin-top:12px" :open="denomTotal > 0">
          <summary style="cursor:pointer;font-size:12px;font-weight:600;color:var(--muted);user-select:none">Đếm chi tiết theo mệnh giá (tùy chọn)</summary>
          <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:6px 18px;margin-top:10px">
            <div v-for="(d, i) in kk.form.denoms" :key="d.denomination" style="display:flex;align-items:center;gap:8px">
              <span style="flex:1;text-align:right;font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums">{{ fmt(d.denomination) }}</span>
              <span style="font-size:11px;color:var(--faint)">×</span>
              <input v-model="kk.form.denoms[i].quantity" type="number" min="0" placeholder="0" style="width:64px;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
              <span style="width:96px;text-align:right;font-size:12px;font-variant-numeric:tabular-nums;color:var(--text)">{{ Number(d.quantity) > 0 ? fmt(d.denomination * Number(d.quantity)) : '' }}</span>
            </div>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:10px;padding-top:8px;border-top:1px dashed var(--border);font-size:12.5px;font-weight:600">
            <span style="color:var(--muted)">Tổng đếm được:</span>
            <span style="font-variant-numeric:tabular-nums">{{ fmt(denomTotal) }}</span>
          </div>
        </details>

        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:12px">
          <button class="h-bd" @click="cancelCashCount" style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Hủy</button>
          <button class="h-prim" @click="saveCashCount" :disabled="kk.saving" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ kk.saving ? 'Đang lưu…' : 'Tạo phiếu Nháp' }}</button>
        </div>
        <div style="font-size:11px;color:var(--faint);margin-top:8px;line-height:1.5">Số dư sổ và chênh lệch được hệ thống chốt khi ghi sổ phiếu. Bút toán điều chỉnh chênh lệch (nếu cần) mở phiếu để bật.</div>
      </div>

      <!-- Toolbar danh sách -->
      <div v-if="!kk.creating" style="display:flex;align-items:center;gap:8px;padding:10px 18px;border-bottom:1px solid var(--border)">
        <button class="h-prim" @click="startCashCount" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Phiếu kiểm kê mới</button>
        <div style="flex:1"></div>
        <button class="h-bd" @click="loadCashCounts" :disabled="kk.loading" title="Tải lại" style="display:grid;place-items:center;width:32px;height:32px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M15.5 5.5A6.5 6.5 0 104 10M15.5 3v3h-3"></path></svg></button>
      </div>

      <!-- Danh sách phiếu -->
      <div style="flex:1;overflow:auto;min-height:180px">
        <div v-if="kk.loading" style="padding:34px;text-align:center;color:var(--faint);font-size:12.5px">Đang tải danh sách phiếu kiểm kê…</div>
        <div v-else-if="kk.error" style="padding:30px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh sách phiếu kiểm kê</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ kk.error }}</div>
          <button class="h-prim" @click="loadCashCounts" style="margin-top:12px;height:30px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
        </div>
        <div v-else-if="!rows.length" style="padding:34px 16px;text-align:center;color:var(--faint);font-size:12.5px">Chưa có phiếu kiểm kê quỹ nào cho công ty này.<br>Bấm "Phiếu kiểm kê mới" để tạo biên bản đầu tiên.</div>
        <table v-else style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
          <thead>
            <tr>
              <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Số phiếu</th>
              <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Ngày</th>
              <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Sổ</th>
              <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Thực tế</th>
              <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)">Chênh lệch</th>
              <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Trạng thái</th>
              <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted)"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.name">
              <td style="padding:8px 14px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums">{{ r.name }}</td>
              <td style="padding:8px 14px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums">{{ r.ngay }}</td>
              <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.book }}</td>
              <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.counted }}</td>
              <td :style="`padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600;color:${r.diffCl}`">{{ r.diff }}</td>
              <td style="padding:8px 14px;border-bottom:1px solid var(--border)"><span :style="`display:inline-flex;align-items:center;gap:5px;height:21px;padding:0 8px;border-radius:99px;background:${r.stBg};color:${r.stCl};font-size:11px;font-weight:600;white-space:nowrap`"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}</span></td>
              <td style="padding:6px 14px;border-bottom:1px solid var(--border)">
                <div style="display:flex;align-items:center;gap:6px;justify-content:flex-end">
                  <button v-if="r.draft" class="h-prim" @click="submitCashCount(r.name)" :disabled="kk.submitting === r.name" title="Ghi sổ phiếu kiểm kê (chốt số dư sổ + chênh lệch)" style="display:flex;align-items:center;gap:5px;height:28px;padding:0 10px;border:none;border-radius:6px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>{{ kk.submitting === r.name ? 'Đang ghi…' : 'Ghi sổ' }}</button>
                  <button class="h-bd" @click="printCashCount(r.name)" title="In Biên bản kiểm kê quỹ" style="display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7V3h8v4M6 14H3.5V7h13V14H14M6 11.5h8V17H6z"></path></svg></button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
</style>
