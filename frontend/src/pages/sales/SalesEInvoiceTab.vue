<script setup>
// Tab "Hóa đơn" — port pixel-faithful từ design dòng 990-1026
// Khối trái: HĐĐT (badge CHƯA PHÁT HÀNH) · Khối phải: Thông tin TMĐT
// WIRE THẬT: Sàn TMĐT đọc options từ meta Custom Field Sales Invoice.vn_marketplace;
//            "Ký số & phát hành" DISABLED + tooltip "Chưa kết nối..." (không toast giả).
import { onMounted, ref } from 'vue'
import { loadMarketplaceOptions } from './salesUtils.js'

const props = defineProps({ form: { type: Object, required: true } })

// Sàn TMĐT — options THẬT từ meta field vn_marketplace (không hardcode)
const sanState = ref('loading') // loading | ready | error
const sanOpts = ref([])
const sanErr = ref('')
const menuSan = ref(false)

async function loadSan() {
  sanState.value = 'loading'
  sanErr.value = ''
  try {
    sanOpts.value = await loadMarketplaceOptions()
    sanState.value = 'ready'
  } catch (e) {
    sanState.value = 'error'
    sanErr.value = e && e.message ? e.message : 'lỗi tải danh sách sàn'
  }
}
onMounted(loadSan)

function chonSan(l) {
  props.form.san = l
  menuSan.value = false
}
</script>

<template>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px;align-items:start">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px">
        <span style="font-size:13px;font-weight:600">Hóa đơn điện tử</span>
        <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:10.5px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>CHƯA PHÁT HÀNH</span>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mẫu số</label><input v-model="form.mauSo" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ký hiệu</label><input v-model="form.kyHieu" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      </div>
      <!-- Đối chiếu HĐĐT: nhập tay số/ngày/mã tra cứu sau khi phát hành qua provider ngoài -->
      <div style="margin-top:12px;display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Số hóa đơn</label><input v-model="form.hdSo" placeholder="Nhập sau khi phát hành" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày hóa đơn</label><input v-model="form.hdNgay" type="text" placeholder="dd/mm/yyyy" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      </div>
      <div style="margin-top:12px;display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mã tra cứu</label><input v-model="form.hdMaTC" placeholder="Mã CQT / mã tra cứu" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Đường dẫn tra cứu</label><input v-model="form.hdTraCuu" placeholder="https://…" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
      </div>
      <!-- Người mua hàng (có thể khác tên KH công nợ — khách lẻ/cá nhân đại diện) -->
      <div style="margin-top:12px;padding-top:12px;border-top:1px dashed var(--border)">
        <div style="font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:8px">Người mua hàng (in trên hóa đơn)</div>
        <input v-model="form.nguoiMua" placeholder="Tên người mua — bỏ trống nếu trùng khách hàng" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none">
        <div style="margin-top:8px;display:grid;grid-template-columns:1fr 1fr;gap:12px">
          <input v-model="form.muaCCCD" placeholder="CMND/CCCD/Hộ chiếu" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
          <input v-model="form.muaSDT" placeholder="Điện thoại người mua" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
        </div>
      </div>
      <!-- Ký số & phát hành: chưa có hạ tầng nhà cung cấp HĐĐT -> DISABLED + tooltip thật -->
      <button disabled title="Chưa kết nối nhà cung cấp HĐĐT" class="bh-softbtn-disabled" style="margin-top:14px;display:flex;align-items:center;gap:7px;height:32px;padding:0 13px;border:1px solid var(--border2);border-radius:7px;background:var(--surface2);color:var(--faint);font-size:12.5px;font-weight:600;cursor:not-allowed"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V6.5a4 4 0 018 0V9M5 9h10v7.5H5z"></path></svg>Ký số &amp; phát hành</button>
      <div style="display:flex;align-items:center;gap:6px;margin-top:8px;font-size:11px;color:var(--faint)">
        <span style="width:6px;height:6px;border-radius:99px;background:var(--warning);flex:none"></span>
        Chưa kết nối nhà cung cấp HĐĐT — phát hành pháp lý (ký số, cấp mã CQT) cần tích hợp nền tảng HĐĐT được cấp phép.
      </div>
      <div style="font-size:11px;color:var(--faint);margin-top:10px;line-height:1.5">HĐĐT có mã CQT theo NĐ 70/2025/NĐ-CP và NĐ 123/2020/NĐ-CP. Số hóa đơn do cơ quan thuế cấp khi phát hành.</div>
    </div>
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="font-size:13px;font-weight:600;margin-bottom:12px">Thông tin thương mại điện tử</div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div style="position:relative">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Sàn TMĐT</label>
          <button @click="sanState === 'ready' && (menuSan = !menuSan)" :disabled="sanState !== 'ready'" class="bh-outline" style="display:flex;align-items:center;justify-content:space-between;width:100%;height:32px;padding:0 9px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:13px;font-family:inherit;cursor:pointer">
            <span v-if="sanState === 'loading'" style="color:var(--faint)">Đang tải danh sách sàn…</span>
            <span v-else-if="sanState === 'error'" style="color:var(--danger)">Lỗi tải danh sách sàn</span>
            <span v-else>{{ form.san || '— Chọn sàn —' }}</span>
            <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="var(--faint)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8l4 4 4-4"></path></svg>
          </button>
          <div v-if="menuSan && sanState === 'ready'" style="position:absolute;top:60px;left:0;width:100%;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow-lg);padding:5px;z-index:80;animation:popIn .12s ease;max-height:230px;overflow:auto">
            <button v-for="l in sanOpts" :key="l" @click="chonSan(l)" class="bh-menuitem" :style="{ fontWeight: form.san === l ? 600 : 400 }" style="display:block;width:100%;padding:7px 10px;border:none;border-radius:6px;background:transparent;cursor:pointer;font-size:12.5px;color:var(--text);text-align:left">{{ l }}</button>
          </div>
          <div v-if="sanState === 'error'" style="margin-top:5px"><button @click="loadSan" style="border:none;background:transparent;color:var(--danger);font-size:11px;font-weight:600;cursor:pointer;padding:0" :title="sanErr">Thử lại</button></div>
        </div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Tên shop</label><input v-model="form.shop" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Số đơn hàng</label><input v-model="form.soDon" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày giao thành công</label><input v-model="form.ngayGiao" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      </div>
      <div style="font-size:11px;color:var(--faint);margin-top:12px;line-height:1.5">Khối TMĐT phục vụ đối soát doanh thu sàn và kê khai theo quy định về hóa đơn bán hàng qua sàn giao dịch TMĐT.</div>
    </div>
  </div>
</template>

<style scoped>
.bh-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
.bh-outline:hover { border-color: var(--border2); }
.bh-outline:disabled { cursor: default; opacity: 0.75; }
.bh-menuitem:hover { background: var(--surface2); }
</style>
