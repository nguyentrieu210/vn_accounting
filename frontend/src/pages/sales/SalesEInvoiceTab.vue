<script setup>
// Tab "Hóa đơn" — port pixel-faithful từ design dòng 990-1026
// Khối trái: HĐĐT (badge CHƯA PHÁT HÀNH) · Khối phải: Thông tin TMĐT
// WIRE THẬT: Sàn TMĐT đọc options từ meta Custom Field Sales Invoice.vn_marketplace;
//            Mẫu số / Ký hiệu = SELECT từ danh mục Vietnam E-Invoice Template
//            (api/einvoice.get_templates — chỉ mẫu Đang sử dụng), không nhập tự do;
//            "Ký số & phát hành" DISABLED + tooltip "Chưa kết nối..." (không toast giả).
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod } from '../../api.js'
import { loadMarketplaceOptions } from './salesUtils.js'

const props = defineProps({ form: { type: Object, required: true } })
const router = useRouter()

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

// ---------- Mẫu số / Ký hiệu từ danh mục Vietnam E-Invoice Template ----------
const tplState = ref('loading') // loading | ready | error
const tplErr = ref('')
const templates = ref([])

async function loadTemplates() {
  if (!props.form.company) return // đợi form boot xong (watch bên dưới)
  tplState.value = 'loading'
  tplErr.value = ''
  try {
    templates.value = await callMethod('vn_accounting.api.einvoice.get_templates', {
      company: props.form.company
    }) || []
    tplState.value = 'ready'
    // Mặc định: chưa chọn gì (hoặc giá trị cũ không còn trong danh mục) → chọn mẫu đầu
    const hasCurrent = templates.value.some(
      (t) => t.form_no === props.form.mauSo && t.serial === props.form.kyHieu
    )
    if (!hasCurrent && !props.form.kyHieu && templates.value.length) {
      props.form.mauSo = templates.value[0].form_no
      props.form.kyHieu = templates.value[0].serial
    }
  } catch (e) {
    tplState.value = 'error'
    tplErr.value = e && e.message ? e.message : 'lỗi tải danh mục mẫu hóa đơn'
  }
}
onMounted(loadTemplates)
watch(() => props.form.company, loadTemplates)

// Mẫu số: các form_no duy nhất trong danh mục (+ giá trị cũ của chứng từ nhân bản nếu lệch)
const formNos = computed(() => {
  const s = [...new Set(templates.value.map((t) => t.form_no))]
  if (props.form.mauSo && !s.includes(props.form.mauSo)) s.push(props.form.mauSo)
  return s.sort()
})
// Ký hiệu: lọc theo mẫu số đang chọn (+ giá trị cũ nếu lệch danh mục)
const serials = computed(() => {
  const s = templates.value.filter((t) => t.form_no === props.form.mauSo).map((t) => t.serial)
  if (props.form.kyHieu && !s.includes(props.form.kyHieu)) s.push(props.form.kyHieu)
  return s
})
function onFormNoChange() {
  const first = templates.value.find((t) => t.form_no === props.form.mauSo)
  props.form.kyHieu = first ? first.serial : ''
}
function goTemplates() {
  router.push('/hoa-don/mau-so')
}
</script>

<template>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px;align-items:start">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px">
        <span style="font-size:13px;font-weight:600">Hóa đơn điện tử</span>
        <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:10.5px;font-weight:700;letter-spacing:.05em"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>CHƯA PHÁT HÀNH</span>
      </div>
      <!-- Mẫu số / Ký hiệu: SELECT từ danh mục mẫu hóa đơn đã khai báo (không nhập tự do) -->
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mẫu số</label>
          <select v-model="form.mauSo" :disabled="tplState !== 'ready' || !templates.length" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 6px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums" @change="onFormNoChange">
            <option v-for="n in formNos" :key="n" :value="n">{{ n }}</option>
          </select>
        </div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ký hiệu</label>
          <select v-model="form.kyHieu" :disabled="tplState !== 'ready' || !templates.length" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 6px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
            <option v-for="s in serials" :key="s" :value="s">{{ s }}</option>
          </select>
        </div>
      </div>
      <div v-if="tplState === 'loading'" style="margin-top:6px;font-size:11px;color:var(--faint)">Đang tải danh mục mẫu số / ký hiệu…</div>
      <div v-else-if="tplState === 'error'" style="margin-top:6px;font-size:11px;color:var(--danger)">Lỗi tải danh mục mẫu hóa đơn — <button style="border:none;background:transparent;color:var(--danger);font-size:11px;font-weight:600;cursor:pointer;padding:0;text-decoration:underline" :title="tplErr" @click="loadTemplates">thử lại</button></div>
      <div v-else-if="!templates.length" style="margin-top:6px;font-size:11px;color:var(--warning)">Chưa khai báo mẫu số / ký hiệu hóa đơn — <button style="border:none;background:transparent;color:var(--primary);font-size:11px;font-weight:600;cursor:pointer;padding:0;text-decoration:underline" @click="goTemplates">khai báo tại Quản lý hóa đơn › Mẫu số / Ký hiệu</button></div>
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
