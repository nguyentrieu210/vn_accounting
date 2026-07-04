<script setup>
// ReceiveInvoiceTab — tab "Nhận hóa đơn" phân hệ Mua hàng, WIRE THẬT.
// Nghiệp vụ: hàng đã về / chứng từ mua đã ghi sổ nhưng hóa đơn NCC đến sau →
// liệt kê Purchase Invoice docstatus=1 CHƯA có số hóa đơn đầu vào
// (api/einvoice.list_pending_purchase_einvoices) + form gắn số HĐ / ngày HĐ /
// mã tra cứu (api/einvoice.attach_purchase_einvoice — field allow_on_submit).
import { onMounted, reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { fmt, resolveCompany } from './purchaseUtils.js'
import { fmtDate } from '../../lib/format.js'

const st = reactive({
  loading: false,
  error: '',
  rows: [],
  company: ''
})

// Form gắn hóa đơn cho 1 chứng từ (mở dạng modal nhỏ)
const attach = reactive({
  open: false,
  pi: '',
  supplierName: '',
  number: '',
  date: '',
  lookup: '',
  saving: false
})

async function load() {
  st.loading = true
  st.error = ''
  try {
    if (!st.company) st.company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.einvoice.list_pending_purchase_einvoices', {
      company: st.company,
      limit: 50
    })
    st.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    st.rows = []
    st.error = e.message || 'Không tải được danh sách chứng từ chờ nhận hóa đơn'
  } finally {
    st.loading = false
  }
}
onMounted(load)

function openAttach(row) {
  attach.open = true
  attach.pi = row.name
  attach.supplierName = row.supplier_name || row.supplier || ''
  attach.number = ''
  attach.date = ''
  attach.lookup = ''
  attach.saving = false
}
function closeAttach() {
  if (attach.saving) return
  attach.open = false
}

async function saveAttach() {
  if (attach.saving) return
  if (!attach.number.trim()) {
    toast('Nhập số hóa đơn trên hóa đơn NCC gửi', 'warning')
    return
  }
  attach.saving = true
  try {
    const res = await callMethod('vn_accounting.api.einvoice.attach_purchase_einvoice', {
      purchase_invoice: attach.pi,
      number: attach.number.trim(),
      invoice_date: attach.date || undefined,
      lookup_code: attach.lookup.trim() || undefined
    })
    let msg = 'Đã gắn hóa đơn số ' + attach.number.trim() + ' cho ' + attach.pi
    if (res && res.duplicate_of) {
      msg += ' — CẢNH BÁO: trùng số HĐ với ' + res.duplicate_of + ' (cùng NCC)'
    }
    toast(msg, res && res.duplicate_of ? 'warning' : 'success')
    attach.open = false
    await load()
  } catch (e) {
    toast('Không gắn được hóa đơn: ' + (e.message || ''), 'danger')
  } finally {
    attach.saving = false
  }
}
</script>

<template>
  <div style="padding:18px 24px 60px;max-width:1200px;margin:0 auto">
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap">
      <div style="flex:1"></div>
      <button class="rv-ghost" @click="load" :disabled="st.loading">{{ st.loading ? 'Đang tải…' : 'Tải lại' }}</button>
    </div>
    <div style="font-size:12px;color:var(--muted);margin-bottom:12px;line-height:1.6">Chứng từ mua hàng <b>đã ghi sổ</b> nhưng <b>chưa gắn hóa đơn đầu vào</b> — khi hóa đơn NCC về, bấm "Nhận hóa đơn" để gắn số HĐ / ngày HĐ / mã tra cứu (ghi log tra soát trên chứng từ).</div>

    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div style="overflow:auto;max-height:calc(100vh - 320px);min-height:240px">
        <table style="width:100%;min-width:720px;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead>
            <tr>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số chứng từ</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Nhà cung cấp</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày ghi sổ</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Giá trị</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right"></th>
            </tr>
          </thead>
          <tbody>
            <template v-if="st.loading">
              <tr v-for="i in 6" :key="'rv-skel-' + i">
                <td v-for="c in 5" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="rv-skel" style="height:13px;border-radius:4px"></div></td>
              </tr>
            </template>
            <tr v-else-if="st.error">
              <td colspan="5" style="padding:24px;text-align:center">
                <div style="font-size:13.5px;font-weight:600">Không tải được danh sách</div>
                <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ st.error }}</div>
                <button class="rv-ghost" style="margin-top:12px" @click="load">Thử lại</button>
              </td>
            </tr>
            <tr v-else-if="!st.rows.length">
              <td colspan="5" style="padding:0;border-bottom:none">
                <div style="display:grid;place-items:center;min-height:200px;padding:32px 20px">
                  <div style="text-align:center;max-width:380px">
                    <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                      <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3 3V17.5H5zM12 2.5v3h3M7.5 9h5M7.5 12h5"></path></svg>
                    </div>
                    <div style="font-size:13.5px;font-weight:600">Không có chứng từ chờ nhận hóa đơn</div>
                    <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Mọi chứng từ mua hàng đã ghi sổ đều đã gắn số hóa đơn đầu vào (hoặc chưa có chứng từ nào ghi sổ).</div>
                  </div>
                </div>
              </td>
            </tr>
            <tr v-for="r in st.rows" v-else :key="r.name" class="rv-row">
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:280px">{{ r.supplier_name || r.supplier }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ fmtDate(r.posting_date) }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(r.grand_total) }}</td>
              <td style="padding:6px 12px;border-bottom:1px solid var(--border);text-align:right">
                <button class="rv-cta" @click="openAttach(r)" style="height:28px;padding:0 12px;font-size:11.5px">Nhận hóa đơn</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
        <span>Purchase Invoice đã ghi sổ chưa có số hóa đơn đầu vào — công ty hiện hành</span>
        <span style="font-variant-numeric:tabular-nums">{{ st.rows.length }} chứng từ</span>
      </div>
    </div>

    <!-- Modal gắn hóa đơn đầu vào -->
    <div v-if="attach.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeAttach">
      <div style="width:440px;max-width:calc(100vw - 40px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg)">
        <div style="padding:16px 18px;border-bottom:1px solid var(--border)">
          <div style="font-size:15px;font-weight:600">Nhận hóa đơn đầu vào</div>
          <div style="font-size:12px;color:var(--faint);margin-top:2px">{{ attach.pi }} — {{ attach.supplierName }}</div>
        </div>
        <div style="padding:16px 18px">
          <label style="display:block;margin-bottom:10px">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số hóa đơn *</span>
            <input v-model="attach.number" placeholder="Số trên hóa đơn NCC" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;font-variant-numeric:tabular-nums">
          </label>
          <label style="display:block;margin-bottom:10px">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày hóa đơn</span>
            <input v-model="attach.date" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <label style="display:block;margin-bottom:10px">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Mã tra cứu HĐĐT</span>
            <input v-model="attach.lookup" placeholder="Mã tra cứu trên cổng HĐĐT bên bán" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <div style="font-size:11.5px;color:var(--faint);line-height:1.6">Thông tin ghi vào chứng từ đã ghi sổ (field cho phép cập nhật sau ghi sổ) kèm log tra soát; hệ thống cảnh báo nếu trùng số hóa đơn với chứng từ khác của cùng NCC.</div>
        </div>
        <div style="display:flex;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
          <button class="rv-ghost" @click="closeAttach" :disabled="attach.saving">Đóng</button>
          <button class="rv-cta" @click="saveAttach" :disabled="attach.saving">{{ attach.saving ? 'Đang gắn…' : 'Gắn hóa đơn' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.rv-cta{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap;font-family:inherit}
.rv-cta:hover{background:var(--primary-h)}
.rv-cta:disabled{opacity:.6;cursor:not-allowed}
.rv-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.rv-ghost:hover{border-color:var(--border2)}
.rv-row:hover{background:var(--surface2)}
.rv-skel{background:var(--surface2);position:relative;overflow:hidden}
.rv-skel::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,var(--surface),transparent);animation:rvShimmer 1.2s infinite}
@keyframes rvShimmer{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
</style>
