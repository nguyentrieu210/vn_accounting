<script setup>
// VoucherHeaderCards.vue — 2 card đầu form: đối tượng + ngày/số (port design dòng 623-709)
import { computed } from 'vue'
import {
  state, meta, loaiOpts, lkItems, hasEmpRow, fillParty, resolveNcc, pickLoai, openQuickAdd, mark
} from './voucherFormStore'

// Label theo mode — pc giữ NGUYÊN VĂN design; pt cùng pattern (design ghi chú "Phiếu thu cùng pattern")
const lbl = computed(() =>
  state.mode === 'pt'
    ? { ma: 'Mã khách hàng', ten: 'Tên khách hàng', nguoi: 'Người nộp', lydo: 'Lý do thu', loai: 'Loại phiếu thu' }
    : { ma: 'Mã nhà cung cấp', ten: 'Tên nhà cung cấp', nguoi: 'Người nhận', lydo: 'Lý do chi', loai: 'Loại phiếu chi' }
)

// Hint số kế tiếp — get_series_preview thật (loading '…' / lỗi thì nói rõ)
const nextHint = computed(() => {
  if (state.nextNoState === 'loading') return 'tiếp theo: …'
  if (state.nextNoState === 'ok' && state.nextNo) return 'tiếp theo: ' + state.nextNo
  return 'chưa đọc được số kế tiếp'
})

function onNcc(e) {
  state.ncc = e.target.value
  state.menuOpen = 'mLk'
  mark()
}
function onLydo(e) {
  state.lydo = e.target.value
  if (state.rows[0]) state.rows[0].dg = e.target.value // design chiOnLydo: đồng bộ dòng 1
  mark()
}
function onKemTheo(e) {
  state.kemTheo = e.target.value.replace(/[^\d]/g, '')
  mark()
}
</script>

<template>
  <div style="display:grid;grid-template-columns:1fr 300px;gap:14px;align-items:start">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="display:grid;grid-template-columns:190px 1fr 1fr;gap:12px">
        <div style="position:relative">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ lbl.ma }}</label>
          <div style="display:flex;gap:4px">
            <input
              :value="state.ncc"
              class="inp-focus"
              placeholder="Gõ mã / tên (F3)"
              style="flex:1;min-width:0;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--primary);outline:none;font-variant-numeric:tabular-nums"
              @input="onNcc"
              @focus="state.menuOpen = 'mLk'"
              @keydown.enter.prevent="resolveNcc()"
              @change="resolveNcc()"
              @click.stop
            >
            <button
              class="btn-quickadd"
              title="Thêm nhanh nhà cung cấp — không rời form (F9)"
              style="display:grid;place-items:center;width:32px;height:32px;flex:none;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"
              @click.stop="openQuickAdd"
            ><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg></button>
          </div>
          <div
            v-if="state.menuOpen === 'mLk'"
            style="position:absolute;top:60px;left:0;width:330px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease"
            @click.stop
          >
            <button
              v-for="i in lkItems"
              :key="i.code"
              class="hv-surface2"
              style="display:flex;align-items:center;gap:9px;width:100%;padding:7px 9px;border:none;border-radius:6px;background:transparent;cursor:pointer;text-align:left"
              @mousedown.prevent="fillParty(i.code)"
            >
              <span style="font-size:11px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:2px 6px;flex:none;font-variant-numeric:tabular-nums">{{ i.code }}</span>
              <span style="flex:1;font-size:12.5px;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ i.name }}</span>
            </button>
            <div style="border-top:1px solid var(--border);margin:4px 2px"></div>
            <button
              class="hv-primary-soft"
              style="display:flex;align-items:center;gap:8px;width:100%;padding:7px 9px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--primary);font-weight:600;text-align:left"
              @mousedown.prevent="openQuickAdd"
            ><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm nhanh "{{ state.ncc }}" — không rời form (F9)</button>
          </div>
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ lbl.ten }} <span style="color:var(--faint);font-weight:400">— tự điền</span></label>
          <input :value="state.ten" readonly style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface2);color:var(--text);outline:none">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ lbl.nguoi }}</label>
          <input :value="state.nguoiNhan" class="inp-focus" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none" @input="state.nguoiNhan = $event.target.value; mark()">
        </div>
      </div>
      <div style="display:grid;grid-template-columns:1fr;gap:12px;margin-top:12px">
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Địa chỉ <span style="color:var(--faint);font-weight:400">— tự điền</span></label>
          <input :value="state.diachi" readonly style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface2);color:var(--text);outline:none">
        </div>
      </div>
      <!-- Ô Nhân viên: chỉ hiện khi có dòng hạch toán TK 141 (tạm ứng) / 334 (phải trả NLĐ).
           JE bắt buộc party cho TK Receivable/Payable → chọn đối tượng Nhân viên cho các dòng đó. -->
      <div v-if="hasEmpRow" style="display:grid;grid-template-columns:280px 1fr;gap:12px;margin-top:12px">
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Nhân viên <span style="color:var(--faint);font-weight:400">— cho TK 141 / 334</span></label>
          <select
            :value="state.employee"
            class="inp-focus"
            style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"
            @change="state.employee = $event.target.value; mark()"
          >
            <option value="">— Chọn nhân viên —</option>
            <option v-for="e in state.employees" :key="e.name" :value="e.name">{{ e.employee_name || e.name }}</option>
          </select>
          <div v-if="!state.employees.length" style="font-size:11px;color:var(--faint);margin-top:5px">Chưa có nhân viên — thêm ở Nhân sự › Nhân viên</div>
        </div>
      </div>
      <!-- Khối UNC của design (dòng 660-666) thuộc màn Tiền gửi (Payment Entry) — route này chỉ pc/pt nên không render -->
      <div style="display:grid;grid-template-columns:280px 1fr 170px;gap:12px;margin-top:12px">
        <div style="position:relative">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ lbl.loai }} <span style="color:var(--faint);font-weight:400">— tự sinh định khoản</span></label>
          <button
            class="btn-loai"
            style="display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;height:32px;padding:0 9px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;font-family:inherit;cursor:pointer;text-align:left"
            @click.stop="state.menuOpen = state.menuOpen === 'mLoai' ? null : 'mLoai'"
          ><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ state.loai }}</span><svg viewBox="0 0 20 20" width="12" height="12" style="flex:none" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg></button>
          <div
            v-if="state.menuOpen === 'mLoai'"
            style="position:absolute;top:60px;left:0;width:300px;max-height:300px;overflow:auto;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease"
            @click.stop
          >
            <button
              v-for="l in loaiOpts"
              :key="l"
              class="hv-surface2"
              :style="{ display: 'block', width: '100%', padding: '7px 10px', border: 'none', borderRadius: '6px', background: state.loai === l ? 'var(--primary-soft)' : 'transparent', cursor: 'pointer', fontSize: '12.5px', color: 'var(--text)', textAlign: 'left', fontWeight: state.loai === l ? 600 : 400, fontFamily: 'inherit' }"
              @click="pickLoai(l)"
            >{{ l }}</button>
          </div>
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ lbl.lydo }}</label>
          <input :value="state.lydo" class="inp-focus" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none" @input="onLydo">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Kèm theo</label>
          <div style="display:flex;align-items:center;gap:7px">
            <input :value="state.kemTheo" class="inp-focus" style="width:52px;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;text-align:center;font-variant-numeric:tabular-nums" @input="onKemTheo">
            <span style="font-size:12.5px;color:var(--muted);white-space:nowrap">chứng từ gốc</span>
          </div>
        </div>
      </div>
    </div>
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày hạch toán</label>
          <input :value="state.ngayHT" class="inp-focus" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums" @input="state.ngayHT = $event.target.value; mark()">
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày chứng từ</label>
          <input :value="state.ngayCT" class="inp-focus" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums" @input="state.ngayCT = $event.target.value; mark()">
        </div>
      </div>
      <div style="margin-top:12px">
        <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">{{ meta.soL }} <span style="color:var(--faint);font-weight:400">— tự sinh, sửa tay được</span></label>
        <input :value="state.so" class="inp-focus" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums" @input="state.so = $event.target.value; mark()">
        <div style="font-size:11px;color:var(--faint);margin-top:5px">Quy tắc: {{ meta.pre }} + 5 số<template v-if="!state.name"> · {{ nextHint }}</template></div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* style-hover / style-focus của design → class :hover/:focus tương đương */
.hv-surface2:hover { background: var(--surface2) !important; }
.hv-primary-soft:hover { background: var(--primary-soft); }
.btn-quickadd:hover { color: var(--primary); border-color: var(--primary); }
.btn-loai:hover { border-color: var(--border2); }
.inp-focus:focus { border-color: var(--primary) !important; box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
