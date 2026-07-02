<script setup>
// VoucherGrid.vue — lưới hạch toán + toggle Hiển thị tài khoản + account picker
// + picker Khoản mục CP (Vietnam Expense Item — Accounting Dimension thật)
// (port design dòng 711-763; dữ liệu picker getList thật trong voucherFormStore)
import { computed } from 'vue'
import {
  state, fmt, accTitle, accountMatches, expenseMatches,
  addRow, addNote, delRow, clearRows, updRow, toggleTK
} from './voucherFormStore'

const tkDisp = computed(() => (state.showTK ? 'table-cell' : 'none'))

function onTien(i, e) {
  const d = e.target.value.replace(/[^\d]/g, '')
  updRow(i, 'tien', d ? parseInt(d, 10) : 0)
}
function onTienKey(i, e) {
  if (e.key === 'Enter' && i === state.rows.length - 1) addRow() // design onTienKey dòng 3327
}
function onAcc(i, field, e) {
  updRow(i, field, e.target.value.replace(/[^\d]/g, ''))
  state.picker = { i, field }
}
function openPicker(i, field) {
  state.picker = { i, field }
}
function pickAccount(i, field, a) {
  updRow(i, field, String(a.account_number || a.name.split(' - ')[0].trim()))
  state.picker = null
}
function pickerItems(i, field) {
  return accountMatches(state.rows[i][field])
}
function isPicker(i, field) {
  return !!(state.picker && state.picker.i === i && state.picker.field === field)
}
// --- picker Khoản mục CP ---
function onKm(i, e) {
  updRow(i, 'km', e.target.value)
  state.picker = { i, field: 'km' }
}
function kmItems(i) {
  return expenseMatches(state.rows[i].km)
}
function pickKm(i, it) {
  updRow(i, 'km', it.name)
  state.picker = null
}
</script>

<template>
  <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:visible">
    <div style="display:flex;align-items:center;gap:14px;padding:11px 16px;border-bottom:1px solid var(--border)">
      <span style="font-size:13px;font-weight:600">Hạch toán</span>
      <button style="display:flex;align-items:center;gap:7px;border:none;background:transparent;cursor:pointer;padding:0;font-family:inherit" @click="toggleTK">
        <span :style="{ width: '30px', height: '17px', borderRadius: '99px', background: state.showTK ? 'var(--primary)' : 'var(--border2)', position: 'relative', transition: 'background .15s', flex: 'none' }"><span :style="{ position: 'absolute', top: '2px', left: (state.showTK ? 15 : 2) + 'px', width: '13px', height: '13px', borderRadius: '99px', background: '#fff', boxShadow: '0 1px 2px rgba(0,0,0,.25)', transition: 'left .15s' }"></span></span>
        <span style="font-size:12px;color:var(--muted)">Hiển thị tài khoản</span>
      </button>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Ctrl+V dán nhiều dòng từ Excel · Enter thêm dòng · F9 thêm nhanh danh mục</span>
    </div>
    <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
      <thead>
        <tr>
          <th style="width:34px;padding:6px 0 6px 14px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">#</th>
          <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Diễn giải</th>
          <th :style="{ width: '84px', padding: '6px 10px', background: 'var(--surface2)', borderBottom: '1px solid var(--border)', textAlign: 'left', fontSize: '11.5px', fontWeight: 600, color: 'var(--muted)', display: tkDisp }">TK Nợ</th>
          <th :style="{ width: '84px', padding: '6px 10px', background: 'var(--surface2)', borderBottom: '1px solid var(--border)', textAlign: 'left', fontSize: '11.5px', fontWeight: 600, color: 'var(--muted)', display: tkDisp }">TK Có</th>
          <th style="width:130px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Số tiền</th>
          <th style="width:130px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Đối tượng</th>
          <th style="width:150px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Khoản mục CP</th>
          <th style="width:40px;padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border)"></th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="(r, i) in state.rows"
          :key="i"
          :style="{ background: state.hoverRow === i ? 'var(--surface2)' : 'transparent' }"
          @mouseenter="state.hoverRow = i"
          @mouseleave="state.hoverRow = null"
        >
          <td style="padding:3px 0 3px 14px;border-bottom:1px solid var(--border);color:var(--faint);font-size:12px;font-variant-numeric:tabular-nums">{{ i + 1 }}</td>
          <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="r.dg" class="cell-inp" placeholder="Diễn giải…" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-family:inherit;background:transparent;color:var(--text);outline:none" @input="updRow(i, 'dg', $event.target.value)"></td>
          <td :style="{ padding: '3px 4px', borderBottom: '1px solid var(--border)', display: tkDisp, position: 'relative' }">
            <input :value="r.no" class="cell-inp" :title="accTitle(r.no)" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-weight:600;font-family:inherit;background:transparent;color:var(--text);outline:none;font-variant-numeric:tabular-nums" @input="onAcc(i, 'no', $event)" @focus="openPicker(i, 'no')" @blur="state.picker = null" @click.stop>
            <div v-if="isPicker(i, 'no') && pickerItems(i, 'no').length" class="acc-pop" @click.stop>
              <button v-for="a in pickerItems(i, 'no')" :key="a.name" class="acc-item hv-surface2" @mousedown.prevent="pickAccount(i, 'no', a)">
                <span class="acc-code">{{ a.account_number || a.name.split(' - ')[0] }}</span>
                <span class="acc-name">{{ a.account_name || a.name }}</span>
              </button>
            </div>
          </td>
          <td :style="{ padding: '3px 4px', borderBottom: '1px solid var(--border)', display: tkDisp, position: 'relative' }">
            <input :value="r.co" class="cell-inp" :title="accTitle(r.co)" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-weight:600;font-family:inherit;background:transparent;color:var(--text);outline:none;font-variant-numeric:tabular-nums" @input="onAcc(i, 'co', $event)" @focus="openPicker(i, 'co')" @blur="state.picker = null" @click.stop>
            <div v-if="isPicker(i, 'co') && pickerItems(i, 'co').length" class="acc-pop" @click.stop>
              <button v-for="a in pickerItems(i, 'co')" :key="a.name" class="acc-item hv-surface2" @mousedown.prevent="pickAccount(i, 'co', a)">
                <span class="acc-code">{{ a.account_number || a.name.split(' - ')[0] }}</span>
                <span class="acc-name">{{ a.account_name || a.name }}</span>
              </button>
            </div>
          </td>
          <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="r.tien ? fmt(r.tien) : ''" class="cell-inp" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:13px;font-weight:500;font-family:inherit;background:transparent;color:var(--text);outline:none;text-align:right;font-variant-numeric:tabular-nums" @input="onTien(i, $event)" @keydown="onTienKey(i, $event)"></td>
          <td style="padding:3px 4px;border-bottom:1px solid var(--border)"><input :value="r.dt" class="cell-inp" placeholder="Mã đối tượng" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:12.5px;font-family:inherit;background:transparent;color:var(--muted);outline:none;font-variant-numeric:tabular-nums" @input="updRow(i, 'dt', $event.target.value)"></td>
          <td style="padding:3px 4px;border-bottom:1px solid var(--border);position:relative">
            <input :value="r.km" class="cell-inp" :title="r.km" placeholder="Khoản mục" style="width:100%;height:30px;border:1px solid transparent;border-radius:5px;padding:0 7px;font-size:12.5px;font-family:inherit;background:transparent;color:var(--muted);outline:none" @input="onKm(i, $event)" @focus="openPicker(i, 'km')" @blur="state.picker = null" @click.stop>
            <div v-if="isPicker(i, 'km')" class="acc-pop" @click.stop>
              <button v-for="it in kmItems(i)" :key="it.name" class="acc-item hv-surface2" @mousedown.prevent="pickKm(i, it)">
                <span class="acc-code">{{ it.name }}</span>
                <span class="acc-name">{{ it.item_name || it.name }}</span>
              </button>
              <div v-if="!kmItems(i).length" style="padding:8px 10px;font-size:12px;color:var(--faint)">{{ state.expenseItems.length ? 'Không khớp khoản mục nào' : 'Chưa có khoản mục chi phí — thêm ở Danh mục › Khoản mục CP' }}</div>
            </div>
          </td>
          <td style="padding:3px 8px;border-bottom:1px solid var(--border);text-align:center"><button class="btn-del" title="Xóa dòng" :style="{ display: 'inline-grid', placeItems: 'center', width: '24px', height: '24px', border: 'none', borderRadius: '5px', background: 'transparent', color: 'var(--faint)', cursor: 'pointer', opacity: state.hoverRow === i ? 1 : 0, transition: 'opacity .12s' }" @click="delRow(i)"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button></td>
        </tr>
      </tbody>
    </table>
    <!-- Banner "AI gợi ý tách thuế" của design là dữ liệu mẫu (hóa đơn/số tiền giả) —
         backend chưa có endpoint gợi ý định khoản nên KHÔNG render gì ở đây -->
    <div style="display:flex;gap:8px;padding:9px 14px">
      <button class="btn-add" style="display:flex;align-items:center;gap:6px;height:28px;padding:0 10px;border:1px dashed var(--border2);border-radius:7px;background:transparent;color:var(--muted);font-size:12px;font-weight:500;cursor:pointer" @click="addRow"><svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm dòng</button>
      <button class="btn-add" style="height:28px;padding:0 10px;border:1px dashed var(--border2);border-radius:7px;background:transparent;color:var(--muted);font-size:12px;font-weight:500;cursor:pointer" @click="addNote">Thêm ghi chú</button>
      <div style="flex:1"></div>
      <button class="btn-clear" style="height:28px;padding:0 10px;border:none;border-radius:7px;background:transparent;color:var(--faint);font-size:12px;cursor:pointer" @click="clearRows">Xóa hết dòng</button>
    </div>
  </div>
</template>

<style scoped>
/* style-hover / style-focus của design → class tương đương */
.cell-inp:focus { border-color: var(--primary) !important; background: var(--surface) !important; box-shadow: 0 0 0 3px var(--primary-ring); }
.btn-del:hover { background: var(--danger-soft) !important; color: var(--danger) !important; }
.btn-ai-accept:hover { background: var(--locked); color: #fff; }
.btn-ai-dismiss:hover { color: var(--text); }
.btn-add:hover { color: var(--primary); border-color: var(--primary); }
.btn-clear:hover { color: var(--danger); background: var(--danger-soft); }
.hv-surface2:hover { background: var(--surface2) !important; }
/* Popup account picker — cùng ngôn ngữ hình ảnh popup lookup của design */
.acc-pop { position: absolute; top: 36px; left: 0; width: 330px; background: var(--surface); border: 1px solid var(--border); border-radius: 10px; box-shadow: var(--shadow-lg); padding: 5px; z-index: 80; animation: popIn .12s ease; max-height: 260px; overflow: auto; }
.acc-item { display: flex; align-items: center; gap: 9px; width: 100%; padding: 7px 9px; border: none; border-radius: 6px; background: transparent; cursor: pointer; text-align: left; font-family: inherit; }
.acc-code { font-size: 11px; font-weight: 600; color: var(--primary); background: var(--primary-soft); border-radius: 5px; padding: 2px 6px; flex: none; font-variant-numeric: tabular-nums; }
.acc-name { flex: 1; font-size: 12.5px; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
