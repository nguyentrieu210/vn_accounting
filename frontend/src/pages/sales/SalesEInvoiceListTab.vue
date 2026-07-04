<script setup>
// SalesEInvoiceListTab — tab "Hóa đơn" phân hệ Bán hàng, WIRE THẬT (thay placeholder).
// List inline Sales Invoice ĐÃ GHI SỔ kèm trạng thái HĐĐT (vn_einvoice_status /
// vn_einvoice_number — tái dùng listDocs) + nút mở phân hệ Quản lý hóa đơn (/hoa-don)
// nơi thao tác phát hành / điều chỉnh / thay thế / hủy.
import { onMounted, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { listDocs, resolveCompany, fmt } from './salesUtils.js'
import { fmtDate } from '../../lib/format.js'

const router = useRouter()

const st = reactive({ loading: false, error: '', rows: [], company: '' })

// Badge theo vòng đời HĐĐT (api/einvoice.py) — trống = Chưa phát hành
const EINV_BADGE = {
  '': ['gray', 'Chưa phát hành'],
  'Đã phát hành': ['success', 'Đã phát hành'],
  'Đã điều chỉnh': ['warning', 'Đã điều chỉnh'],
  'Đã thay thế': ['warning', 'Đã thay thế'],
  'Đã hủy': ['danger', 'Đã hủy']
}
function badge(r) {
  return EINV_BADGE[(r.vn_einvoice_status || '').trim()] || ['gray', r.vn_einvoice_status || '—']
}

async function load() {
  st.loading = true
  st.error = ''
  try {
    if (!st.company) st.company = await resolveCompany()
    const rows = await listDocs('Sales Invoice', {
      filters: [
        ['company', '=', st.company],
        ['docstatus', '=', 1],
        ['is_return', '=', 0]
      ],
      fields: [
        'name', 'customer', 'customer_name', 'posting_date', 'grand_total',
        'vn_einvoice_status', 'vn_einvoice_number', 'vn_einvoice_form_no', 'vn_einvoice_serial'
      ],
      orderBy: 'posting_date desc, creation desc',
      limit: 50
    })
    st.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    st.rows = []
    st.error = e.message || 'Không tải được danh sách hóa đơn'
  } finally {
    st.loading = false
  }
}
onMounted(load)

function goManage() {
  router.push('/hoa-don')
}
</script>

<template>
  <div style="padding:18px 24px 60px;max-width:1200px;margin:0 auto">
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap">
      <button class="ei-cta" @click="goManage">
        <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3 3V17.5H5zM12 2.5v3h3M7.5 9h5M7.5 12h5"></path></svg>Mở Quản lý hóa đơn
      </button>
      <div style="flex:1"></div>
      <button class="ei-ghost" @click="load" :disabled="st.loading">{{ st.loading ? 'Đang tải…' : 'Tải lại' }}</button>
    </div>
    <div style="font-size:12px;color:var(--muted);margin-bottom:12px;line-height:1.6">Chứng từ bán hàng <b>đã ghi sổ</b> kèm trạng thái hóa đơn điện tử. Phát hành / điều chỉnh / thay thế / hủy hóa đơn thao tác tại phân hệ <b>Quản lý hóa đơn</b>.</div>

    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div style="overflow:auto;max-height:calc(100vh - 320px);min-height:240px">
        <table style="width:100%;min-width:820px;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead>
            <tr>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số chứng từ</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Khách hàng</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Giá trị</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số HĐĐT</th>
              <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái HĐĐT</th>
            </tr>
          </thead>
          <tbody>
            <template v-if="st.loading">
              <tr v-for="i in 6" :key="'ei-skel-' + i">
                <td v-for="c in 6" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="ei-skel" style="height:13px;border-radius:4px"></div></td>
              </tr>
            </template>
            <tr v-else-if="st.error">
              <td colspan="6" style="padding:24px;text-align:center">
                <div style="font-size:13.5px;font-weight:600">Không tải được danh sách hóa đơn</div>
                <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ st.error }}</div>
                <button class="ei-ghost" style="margin-top:12px" @click="load">Thử lại</button>
              </td>
            </tr>
            <tr v-else-if="!st.rows.length">
              <td colspan="6" style="padding:0;border-bottom:none">
                <div style="display:grid;place-items:center;min-height:200px;padding:32px 20px">
                  <div style="text-align:center;max-width:380px">
                    <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                      <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 2.5h7l3 3V17.5H5zM12 2.5v3h3M7.5 9h5M7.5 12h5"></path></svg>
                    </div>
                    <div style="font-size:13.5px;font-weight:600">Chưa có chứng từ bán hàng đã ghi sổ</div>
                    <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Lập và ghi sổ chứng từ tại tab Bán hàng — hóa đơn xuất hiện ở đây kèm trạng thái HĐĐT.</div>
                  </div>
                </div>
              </td>
            </tr>
            <tr v-for="r in st.rows" v-else :key="r.name" class="ei-row">
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:260px">{{ r.customer_name || r.customer }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ fmtDate(r.posting_date) }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(r.grand_total) }}</td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;white-space:nowrap">
                <template v-if="r.vn_einvoice_number">{{ r.vn_einvoice_number }}<span v-if="r.vn_einvoice_serial" style="color:var(--faint)"> · {{ r.vn_einvoice_form_no }}/{{ r.vn_einvoice_serial }}</span></template>
                <span v-else style="color:var(--faint)">—</span>
              </td>
              <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + badge(r)[0] + '-soft)', color: badge(r)[0] === 'gray' ? 'var(--muted)' : 'var(--' + badge(r)[0] + ')' }">
                  <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ badge(r)[1] }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
        <span>Sales Invoice đã ghi sổ kèm trạng thái HĐĐT — công ty hiện hành · 50 chứng từ gần nhất</span>
        <span style="font-variant-numeric:tabular-nums">{{ st.rows.length }} hóa đơn</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ei-cta{display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap;font-family:inherit}
.ei-cta:hover{background:var(--primary-h)}
.ei-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.ei-ghost:hover{border-color:var(--border2)}
.ei-ghost:disabled{opacity:.6;cursor:not-allowed}
.ei-row:hover{background:var(--surface2)}
.ei-skel{background:var(--surface2);position:relative;overflow:hidden}
.ei-skel::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,var(--surface),transparent);animation:eiShimmer 1.2s infinite}
@keyframes eiShimmer{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
</style>
