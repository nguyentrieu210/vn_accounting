<script setup>
// Tab "Chứng từ ghi nợ" — port pixel-faithful từ design dòng 875-950
// WIRE THẬT: Mã khách hàng -> getList('Customer') tự điền tên + MST;
//            Mã hàng -> getDoc('Item') tự điền tên, đơn giá và KHO MẶC ĐỊNH thật
//            (Item Default theo company, fallback kho đầu tiên của công ty)
import { getList, toast } from '../../api.js'
import { fmt, parseDigits, fetchItem } from './salesUtils.js'

const props = defineProps({ form: { type: Object, required: true } })

async function onKhChange(e) {
  const code = e.target.value.trim()
  props.form.kh = code
  if (!code) return
  try {
    const list = await getList('Customer', { name: code }, ['name', 'customer_name', 'tax_id'], 1)
    if (list && list.length) {
      props.form.khTen = list[0].customer_name || ''
      props.form.khMst = list[0].tax_id || ''
    } else {
      toast(`Không tìm thấy khách hàng ${code}`, 'warning')
    }
  } catch (err) {
    toast('Lỗi tra cứu khách hàng: ' + (err.message || ''), 'danger')
  }
}

async function onMaChange(r, e) {
  const code = e.target.value.trim()
  r.ma = code
  if (!code) return
  try {
    const it = await fetchItem(code, props.form.company)
    r.ten = it.item_name
    r.gia = Math.round(it.standard_rate)
    r.kho = it.default_warehouse || props.form.defaultWarehouse || ''
  } catch (err) {
    if (err && err.status === 404) toast(`Không tìm thấy mã hàng ${code}`, 'warning')
    else toast('Lỗi tra cứu mã hàng: ' + (err.message || ''), 'danger')
  }
}

function onSl(r, e) {
  r.sl = parseDigits(e.target.value)
}
function onGia(r, e) {
  r.gia = parseDigits(e.target.value)
}
function onVat(r, e) {
  r.vat = Math.min(100, parseDigits(e.target.value))
}
function onChietKhau(e) {
  props.form.chietKhau = parseDigits(e.target.value)
}
function addRow() {
  props.form.rows.push({ ma: '', ten: '', kho: props.form.defaultWarehouse || '', sl: 1, gia: 0, vat: 8 })
}
</script>

<template>
  <div>
    <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="display:grid;grid-template-columns:170px 1fr 190px 150px;gap:12px">
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mã khách hàng</label>
          <input :value="form.kh" @change="onKhChange" placeholder="Mã KH" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--primary);outline:none;font-variant-numeric:tabular-nums">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Tên khách hàng — tự điền</label>
          <input :value="form.khTen" readonly style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface2);color:var(--text);outline:none">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mã số thuế</label>
          <input :value="form.khMst" readonly style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface2);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Số chứng từ</label>
          <input :value="form.soCT" readonly placeholder="Tự sinh khi Cất" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface2);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
        </div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 150px 190px 150px;gap:12px;margin-top:12px">
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Diễn giải</label>
          <input v-model="form.dienGiai" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Chiết khấu (tiền)</label>
          <input :value="fmt(form.chietKhau)" @change="onChietKhau" placeholder="0" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày hạch toán</label>
          <input v-model="form.ngayHT" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Hạn thanh toán</label>
          <input v-model="form.hanTT" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
        </div>
      </div>
    </div>
    <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div style="overflow-x:auto">
        <table style="width:100%;min-width:1050px;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead><tr>
            <th style="width:34px;padding:6px 0 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">#</th>
            <th style="width:120px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Mã hàng</th>
            <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Tên hàng</th>
            <th style="width:92px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Kho</th>
            <th style="width:72px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">TK Nợ</th>
            <th style="width:72px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">TK Có</th>
            <th style="width:70px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">SL</th>
            <th style="width:110px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Đơn giá</th>
            <th style="width:120px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Thành tiền</th>
            <th style="width:64px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">%VAT</th>
            <th style="width:110px;padding:6px 14px 6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Tiền thuế</th>
          </tr></thead>
          <tbody>
            <tr v-for="(r, i) in form.rows" :key="i" class="bh-row">
              <td style="padding:3px 0 3px 14px;border-bottom:1px solid var(--border);color:var(--faint);font-size:12px">{{ i + 1 }}</td>
              <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="r.ma" @change="onMaChange(r, $event)" placeholder="Mã hàng" class="bh-cell" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:12.5px;font-weight:600;font-family:inherit;background:transparent;color:var(--primary);outline:none;font-variant-numeric:tabular-nums"></td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:260px">{{ r.ten }}</td>
              <td :title="r.kho" style="padding:3px 10px;border-bottom:1px solid var(--border);color:var(--muted);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:92px">{{ r.kho }}</td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border);font-weight:600;font-variant-numeric:tabular-nums">131</td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border);font-weight:600;font-variant-numeric:tabular-nums">5111</td>
              <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="fmt(r.sl)" @change="onSl(r, $event)" class="bh-cell" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-family:inherit;background:transparent;color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums"></td>
              <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="fmt(r.gia)" @change="onGia(r, $event)" class="bh-cell" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-family:inherit;background:transparent;color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums"></td>
              <td style="padding:3px 10px;border-bottom:1px solid var(--border);text-align:right;font-weight:500;font-variant-numeric:tabular-nums">{{ fmt(r.sl * r.gia) }}</td>
              <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="String(r.vat)" @change="onVat(r, $event)" class="bh-cell" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-family:inherit;background:transparent;color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums"></td>
              <td style="padding:3px 14px 3px 10px;border-bottom:1px solid var(--border);text-align:right;color:var(--muted);font-variant-numeric:tabular-nums">{{ fmt(Math.round(r.sl * r.gia * r.vat / 100)) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div style="display:flex;gap:8px;padding:9px 14px">
        <button @click="addRow" class="bh-addrow" style="display:flex;align-items:center;gap:6px;height:28px;padding:0 10px;border:1px dashed var(--border2);border-radius:7px;background:transparent;color:var(--muted);font-size:12px;font-weight:500;cursor:pointer"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm dòng</button>
        <span style="font-size:11.5px;color:var(--faint);align-self:center">Ctrl+V dán từ Excel · F9 thêm nhanh mã hàng</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bh-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
.bh-cell:focus { border-color: var(--primary); background: var(--surface); box-shadow: 0 0 0 3px var(--primary-ring); }
.bh-row:hover { background: var(--surface2); }
.bh-addrow:hover { color: var(--primary); border-color: var(--primary); }
</style>
