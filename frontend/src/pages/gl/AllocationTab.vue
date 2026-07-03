<template>
  <!-- 05b Kết chuyển lãi lỗ — port pixel-faithful từ design (dòng 1172-1230), wire thật Vietnam Profit Allocation Voucher -->
  <div style="flex:1;overflow:auto">
    <div style="max-width:1280px;margin:0 auto;padding:20px 24px 40px">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <div style="position:relative">
          <button class="btn-ghost" style="display:flex;align-items:center;gap:8px;height:34px;padding:0 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface);color:var(--text);font-size:13px;font-weight:600;cursor:pointer" @click="menuKy = !menuKy"><span style="color:var(--faint);font-weight:400">Kỳ kết chuyển:</span>{{ ky }}<svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
          <div v-if="menuKy" style="position:absolute;top:38px;left:0;width:190px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease">
            <button v-for="o in kyOpts" :key="o.label" class="menu-item" :style="{ fontWeight: ky === o.label ? 600 : 400 }" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left" @click="pickKy(o)">{{ o.label }}</button>
          </div>
        </div>
        <button class="btn-primary" :disabled="loading" style="display:flex;align-items:center;gap:7px;height:34px;padding:0 14px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="load"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 10a6 6 0 11-1.8-4.3M16 2.5V6h-3.5"></path></svg>{{ loadLabel }}</button>
        <span style="font-size:12px;color:var(--faint)">Bút toán sinh tự động — sửa được từng dòng trước khi Cất</span>
      </div>

      <div v-if="!loaded" style="margin-top:16px;border:1.5px dashed var(--border2);border-radius:12px;padding:48px 20px;text-align:center">
        <div style="width:46px;height:46px;border-radius:12px;background:var(--primary-soft);color:var(--primary);display:grid;place-items:center;margin:0 auto 12px"><svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10h4l2-5 2 8 2-3h2"></path></svg></div>
        <div style="font-size:13.5px;font-weight:600">Chưa lấy dữ liệu kết chuyển</div>
        <div style="font-size:12.5px;color:var(--muted);margin-top:4px">Chọn kỳ và bấm "Lấy dữ liệu" — hệ thống tổng hợp số dư các TK doanh thu, chi phí.</div>
      </div>

      <div v-if="loaded" style="margin-top:16px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead><tr>
            <th style="width:34px;padding:6px 0 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">#</th>
            <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Diễn giải bút toán</th>
            <th style="width:74px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">TK Nợ</th>
            <th style="width:74px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">TK Có</th>
            <th style="width:150px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Số tiền</th>
            <th style="width:140px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Số dư trước</th>
            <th style="width:140px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Số dư sau</th>
          </tr></thead>
          <tbody>
            <tr v-for="(r, i) in rows" :key="r.account + i" class="ket-row">
              <td style="padding:3px 0 3px 14px;border-bottom:1px solid var(--border);color:var(--faint);font-size:12px">{{ i + 1 }}</td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border)">{{ r.dg }}</td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border);font-weight:600;font-variant-numeric:tabular-nums">{{ r.no }}</td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border);font-weight:600;font-variant-numeric:tabular-nums">{{ r.co }}</td>
              <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="fmt(r.tien)" class="tien-input" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-weight:500;font-family:inherit;background:transparent;color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums" @change="onTien(r, $event)"></td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border);text-align:right;color:var(--muted);font-variant-numeric:tabular-nums">{{ fmt(r.truoc) }}</td>
              <td :style="{ color: r.kind === 'lai' ? 'var(--success)' : 'var(--faint)', fontWeight: r.kind === 'lai' ? 600 : 400 }" style="padding:3px 14px 3px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(sauOf(r)) }}</td>
            </tr>
          </tbody>
        </table>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:11px 16px;border-top:1px solid var(--border);background:var(--surface2);flex-wrap:wrap">
          <span style="display:flex;gap:20px;font-size:12.5px;font-variant-numeric:tabular-nums"><span style="color:var(--muted)">Tổng doanh thu: <b style="font-weight:600;color:var(--text)">{{ fmt(totDT) }}</b></span><span style="color:var(--muted)">Tổng chi phí: <b style="font-weight:600;color:var(--text)">{{ fmt(totCP) }}</b></span><span style="color:var(--muted)">{{ totDT - totCP >= 0 ? 'Lãi kỳ này' : 'Lỗ kỳ này' }}: <b :style="{ color: totDT - totCP >= 0 ? 'var(--success)' : 'var(--danger)' }" style="font-weight:600">{{ fmt(Math.abs(totDT - totCP)) }}</b></span></span>
          <button class="btn-primary" :disabled="busy" style="height:34px;padding:0 16px;border:none;border-radius:8px;background:var(--primary);color:#fff;font-size:13px;font-weight:600;cursor:pointer" @click="save">{{ busy ? 'Đang cất…' : 'Cất — sinh chứng từ ' + voucherName }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { getList, getDoc, insertDoc, submitDoc, callMethod, request, toast } from '../../api.js'
import { fmt, accNo, resolveCompany } from './glUtil.js'

const company = ref('')
const menuKy = ref(false)
const loading = ref(false)
const loaded = ref(false)
const busy = ref(false)
const voucher = ref(null) // draft Vietnam Profit Allocation Voucher đang thao tác
const rows = ref([])

function pad(x) {
  return String(x).padStart(2, '0')
}
function iso(y, m, d) {
  return y + '-' + pad(m) + '-' + pad(d)
}
function lastDay(y, m) {
  return new Date(y, m, 0).getDate()
}

// Kỳ kết chuyển tính động theo ngày hiện tại (hôm nay 02/07/2026 → đúng 4 option như design)
const kyOpts = computed(() => {
  const now = new Date()
  const y = now.getFullYear()
  const m = now.getMonth() + 1
  const pmY = m === 1 ? y - 1 : y
  const pm = m === 1 ? 12 : m - 1
  const cq = Math.ceil(m / 3)
  const pqY = cq === 1 ? y - 1 : y
  const pq = cq === 1 ? 4 : cq - 1
  const pqEndM = pq * 3
  return [
    { label: 'Tháng ' + pm + '/' + pmY, from: iso(pmY, pm, 1), to: iso(pmY, pm, lastDay(pmY, pm)) },
    { label: 'Quý ' + pq + '/' + pqY, from: iso(pqY, pqEndM - 2, 1), to: iso(pqY, pqEndM, lastDay(pqY, pqEndM)) },
    { label: '6 tháng đầu năm ' + y, from: iso(y, 1, 1), to: iso(y, 6, 30) },
    { label: 'Năm ' + y, from: iso(y, 1, 1), to: iso(y, 12, 31) }
  ]
})
const ky = ref(kyOpts.value[1].label) // mặc định quý trước — như design 'Quý 2/2026'

const voucherName = computed(() => (voucher.value && voucher.value.name) || '…')
const loadLabel = computed(() => (loading.value ? 'Đang lấy…' : loaded.value ? 'Lấy lại dữ liệu' : 'Lấy dữ liệu'))

const totDT = computed(() => rows.value.filter((r) => r.kind === 'dt').reduce((a, r) => a + r.tien, 0))
const totCP = computed(() => rows.value.filter((r) => r.kind === 'cp').reduce((a, r) => a + r.tien, 0))

function pickKy(o) {
  ky.value = o.label
  menuKy.value = false
  loaded.value = false // đổi kỳ → phải Lấy dữ liệu lại (như design)
}

// Số dư sau kết chuyển: TK 5/6/7/8 về 0 khi kết chuyển đủ; dòng 911↔4212 cộng/trừ vào LN chưa phân phối
function sauOf(r) {
  if (r.kind === 'lai') return r.lo ? r.truoc - r.tien : r.truoc + r.tien
  return r.truoc - r.tien
}

function onTien(r, e) {
  const d = e.target.value.replace(/[^\d]/g, '')
  r.tien = d ? parseInt(d, 10) : 0
  e.target.value = fmt(r.tien)
}

function vurl(name) {
  return '/api/resource/Vietnam%20Profit%20Allocation%20Voucher/' + encodeURIComponent(name)
}

// ---------------- WIRE THẬT: Lấy dữ liệu = insertDoc (draft) + run_doc_method get_allocation_lines ----------------
async function load() {
  if (loading.value) return
  loading.value = true
  try {
    if (!company.value) company.value = await resolveCompany()
    const opt = kyOpts.value.find((o) => o.label === ky.value) || kyOpts.value[1]

    let doc = voucher.value
    if (!doc) {
      // Tái dùng draft đang dở của company (tránh mỗi lần bấm sinh 1 chứng từ nháp mới)
      const drafts = await getList(
        'Vietnam Profit Allocation Voucher',
        { company: company.value, docstatus: 0 },
        ['name'],
        1
      )
      if (drafts && drafts.length) {
        doc = await getDoc('Vietnam Profit Allocation Voucher', drafts[0].name)
      } else {
        doc = await insertDoc({
          doctype: 'Vietnam Profit Allocation Voucher',
          company: company.value,
          from_date: opt.from,
          to_date: opt.to,
          posting_date: opt.to
        })
      }
    }
    if (String(doc.from_date).slice(0, 10) !== opt.from || String(doc.to_date).slice(0, 10) !== opt.to) {
      doc = await request('PUT', vurl(doc.name), {
        from_date: opt.from,
        to_date: opt.to,
        posting_date: opt.to
      })
    }
    voucher.value = doc

    const res = await callMethod('run_doc_method', {
      dt: 'Vietnam Profit Allocation Voucher',
      dn: doc.name,
      method: 'get_allocation_lines'
    })
    const lines = (res && res.lines) || []
    if (!lines.length) {
      loaded.value = false
      toast('Không có phát sinh TK đầu 5/6/7/8 trong kỳ ' + ky.value, 'warning')
      return
    }

    rows.value = lines.map((l) => {
      const acc = accNo(l.account)
      const no = accNo(l.debit_account)
      const kind = /^[57]/.test(acc) ? 'dt' : /^[68]/.test(acc) ? 'cp' : 'lai'
      return {
        account: l.account,
        debit_account: l.debit_account,
        credit_account: l.credit_account,
        dg: l.remarks,
        no,
        co: accNo(l.credit_account),
        tien: Math.round(l.balance),
        truoc: Math.round(l.balance), // TK 5/6/7/8: số dư trước = phát sinh thuần trong kỳ
        kind,
        lo: kind === 'lai' && no.indexOf('4212') === 0 // Nợ 4212/Có 911 = kết chuyển lỗ
      }
    })

    // Dòng lãi/lỗ 911↔4212: số dư trước = số dư 4212 tại cuối kỳ (trước bút toán kết chuyển)
    const lai = rows.value.find((r) => r.kind === 'lai')
    if (lai) {
      try {
        // Qua endpoint app (có @frappe.whitelist + guard) — gọi thẳng
        // erpnext.accounts.utils.get_balance_on bị 403 (không whitelist gọi trực tiếp).
        const bal = await request('POST', '/api/method/vn_accounting.api.utils.get_account_balance', {
          account: lai.account,
          company: company.value,
          date: opt.to
        })
        // get_balance_on trả dư Nợ dương — 4212 bản chất dư Có nên đảo dấu.
        // 4212 đang dư Nợ (lỗ lũy kế) → truoc âm, fmt hiển thị trong ngoặc.
        lai.truoc = -Math.round(Number(bal) || 0)
      } catch (e) {
        lai.truoc = 0
        toast('Không đọc được số dư ' + lai.account + ' — cột "Số dư trước" của dòng kết chuyển tạm hiển thị 0', 'warning')
      }
    }

    loaded.value = true
    toast('Đã tổng hợp số dư các TK doanh thu, chi phí kỳ ' + ky.value, 'success')
  } catch (e) {
    toast('Không lấy được dữ liệu kết chuyển: ' + e.message, 'danger')
  } finally {
    loading.value = false
  }
}

// ---------------- WIRE THẬT: Cất = PUT allocations + submitDoc ----------------
async function save() {
  if (busy.value || !voucher.value) return
  const alloc = rows.value
    .filter((r) => r.tien > 0)
    .map((r) => ({
      account: r.account,
      balance: r.tien,
      debit_account: r.debit_account,
      credit_account: r.credit_account,
      remarks: r.dg
    }))
  if (!alloc.length) {
    toast('Không có dòng kết chuyển hợp lệ (số tiền phải > 0)', 'warning')
    return
  }
  busy.value = true
  try {
    const name = voucher.value.name
    const doc = await request('PUT', vurl(name), { allocations: alloc })
    await submitDoc(doc)
    toast('Đã cất — sinh chứng từ kết chuyển ' + name + ', đã ghi sổ bút toán kết chuyển', 'success')
    voucher.value = null
    rows.value = []
    loaded.value = false
  } catch (e) {
    toast('Không cất được chứng từ kết chuyển: ' + e.message, 'danger')
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
/* style-hover / style-focus của design → CSS tương đương */
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default; }
.btn-ghost:hover { border-color: var(--border2) !important; }
.menu-item:hover { background: var(--surface2) !important; }
.ket-row:hover td { background: var(--surface2); }
.tien-input:focus { border-color: var(--primary) !important; background: var(--surface) !important; box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
