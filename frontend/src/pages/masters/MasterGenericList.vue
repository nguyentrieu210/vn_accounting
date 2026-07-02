<script setup>
// MasterGenericList.vue — bảng generic cho các danh mục còn lại (Kho, ĐVT, Hệ thống TK, Nhân viên...)
// Cùng layout breadcrumb + table như MasterList (design dòng 1475-1511); dữ liệu thật /api/resource/<doctype>
// 3 state thật: loading (skeleton) / empty (CTA) / error (thử lại); doctype không có trên site → missing
import { ref, watch } from 'vue'
import { getList } from '../../api.js'

const props = defineProps({
  cfg: { type: Object, required: true } // config từ masterConfig.GENERIC_TYPES
})
const emit = defineEmits(['back', 'loaded'])

const state = ref('loading') // 'loading' | 'ready' | 'empty' | 'error' | 'missing'
const errorMsg = ref('')
const rows = ref([])

function deskNewUrl() {
  return '/app/' + props.cfg.doctype.toLowerCase().replace(/ /g, '-') + '/new'
}
function deskUrl(code) {
  return '/app/' + props.cfg.doctype.toLowerCase().replace(/ /g, '-') + '/' + encodeURIComponent(code)
}

async function load() {
  const cfg = props.cfg
  if (!cfg.doctype) {
    state.value = 'missing'
    return
  }
  state.value = 'loading'
  errorMsg.value = ''
  try {
    const data = await getList(cfg.doctype, {}, cfg.fields, cfg.limit || 100, cfg.order_by)
    const list = Array.isArray(data) ? data : []
    rows.value = list.map((r) => {
      const m = cfg.map(r)
      return {
        code: m.code,
        raw: r.name,
        cells: m.cells,
        st: m.active === null || m.active === undefined ? null : m.active ? cfg.st.on : cfg.st.off,
        stBg: m.active ? 'var(--success-soft)' : 'var(--gray-soft)',
        stCl: m.active ? 'var(--success)' : 'var(--muted)'
      }
    })
    state.value = rows.value.length ? 'ready' : 'empty'
    emit('loaded', rows.value.length)
  } catch (e) {
    if (e && e.status === 404) {
      state.value = 'missing'
    } else {
      state.value = 'error'
      errorMsg.value = e.message || 'Không tải được dữ liệu'
    }
  }
}

watch(() => props.cfg, load, { immediate: true })
</script>

<template>
  <div style="flex:1;overflow:auto">
    <div style="max-width:1280px;margin:0 auto;padding:18px 24px 40px">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px">
        <button class="back-btn" @click="emit('back')" style="display:grid;place-items:center;width:28px;height:28px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l-6 6 6 6"></path></svg></button>
        <nav style="display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--faint)"><a class="bc-link" @click="emit('back')" style="color:var(--muted);cursor:pointer">Danh mục</a><span>/</span><span style="color:var(--text);font-weight:600">{{ cfg.label }}</span></nav>
        <div style="flex:1"></div>
        <a v-if="cfg.doctype && state !== 'missing'" class="add-btn" :href="deskNewUrl()" target="_blank" rel="noopener" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;text-decoration:none"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ cfg.addLabel || 'Thêm mới' }}</a>
        <button v-else disabled title="Danh mục chưa có trên hệ thống" style="display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface2);color:var(--faint);font-size:12.5px;font-weight:600;cursor:not-allowed">Chưa khả dụng</button>
      </div>

      <!-- missing: doctype chưa có trên site — trạng thái thật, không bảng giả -->
      <div v-if="state === 'missing'" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:48px 24px;text-align:center">
        <svg viewBox="0 0 20 20" width="28" height="28" fill="none" stroke="var(--faint)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom:10px"><path d="M4.5 16.5v-6M9.5 16.5v-12M14.5 16.5v-8.5M2.5 18.2h15"></path></svg>
        <div style="font-size:13.5px;font-weight:600;margin-bottom:4px">Danh mục "{{ cfg.label }}" chưa có trên hệ thống</div>
        <div style="font-size:12px;color:var(--faint)">Chưa có doctype tương ứng trên site — cần khởi tạo trong phần thiết lập hệ thống trước khi sử dụng.</div>
      </div>

      <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px">
          <thead><tr>
            <th
              v-for="(c, ci) in cfg.cols"
              :key="c.label"
              :style="{
                padding: ci === 0 || ci === cfg.cols.length - 1 ? '7px 16px' : '7px 12px',
                background: 'var(--surface2)',
                borderBottom: '1px solid var(--border)',
                textAlign: c.align === 'right' ? 'right' : 'left',
                fontSize: '11.5px',
                fontWeight: 600,
                color: 'var(--muted)'
              }"
            >{{ c.label }}</th>
          </tr></thead>
          <tbody>
            <!-- loading: skeleton nhẹ -->
            <template v-if="state === 'loading'">
              <tr v-for="i in 6" :key="'sk' + i">
                <td v-for="(c, ci) in cfg.cols" :key="ci" :style="{ padding: ci === 0 || ci === cfg.cols.length - 1 ? '11px 16px' : '11px 12px', borderBottom: '1px solid var(--border)' }">
                  <div class="sk" :style="{ width: ci === 1 ? '70%' : '46%' }"></div>
                </td>
              </tr>
            </template>
            <!-- error: thông báo + thử lại -->
            <tr v-else-if="state === 'error'">
              <td :colspan="cfg.cols.length" style="padding:40px 16px;text-align:center">
                <div style="font-size:13px;font-weight:600;color:var(--danger);margin-bottom:4px">Không tải được danh mục {{ cfg.label.toLowerCase() }}</div>
                <div style="font-size:11.5px;color:var(--faint);margin-bottom:12px">{{ errorMsg }}</div>
                <button class="retry-btn" @click="load" style="height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:600;cursor:pointer">Thử lại</button>
              </td>
            </tr>
            <!-- empty: CTA thêm mới -->
            <tr v-else-if="state === 'empty'">
              <td :colspan="cfg.cols.length" style="padding:44px 16px;text-align:center">
                <div style="font-size:13px;font-weight:600;margin-bottom:4px">Chưa có bản ghi nào</div>
                <div style="font-size:11.5px;color:var(--faint);margin-bottom:12px">Danh mục {{ cfg.label.toLowerCase() }} đang trống — thêm bản ghi đầu tiên để bắt đầu.</div>
                <a class="add-btn" :href="deskNewUrl()" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 12px;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;text-decoration:none"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ cfg.addLabel || 'Thêm mới' }}</a>
              </td>
            </tr>
            <!-- ready -->
            <template v-else>
              <tr v-for="r in rows" :key="r.raw" class="row-hover">
                <td style="padding:9px 16px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums"><a :href="deskUrl(r.raw)" target="_blank" rel="noopener" style="color:inherit;text-decoration:none">{{ r.code }}</a></td>
                <td v-for="(cell, ci) in r.cells" :key="ci" :style="{ padding: '9px 12px', borderBottom: '1px solid var(--border)', color: ci === 0 ? 'var(--text)' : 'var(--muted)', fontWeight: ci === 0 ? 500 : 400, textAlign: cfg.cols[ci + 1] && cfg.cols[ci + 1].align === 'right' ? 'right' : 'left', fontVariantNumeric: 'tabular-nums' }">{{ cell }}</td>
                <td v-if="r.st !== null" style="padding:9px 16px;border-bottom:1px solid var(--border)"><span :style="{ display: 'inline-flex', alignItems: 'center', gap: '6px', height: '21px', padding: '0 9px', borderRadius: '99px', background: r.stBg, color: r.stCl, fontSize: '11px', fontWeight: 600 }"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}</span></td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
      <div v-if="state === 'ready'" style="font-size:11.5px;color:var(--faint);margin-top:10px">Click mã để mở bản ghi — thêm/sửa chi tiết thực hiện trên form hệ thống.</div>
    </div>
  </div>
</template>

<style scoped>
.back-btn:hover { color: var(--text); border-color: var(--border2); }
.bc-link:hover { color: var(--primary); }
.add-btn:hover { background: var(--primary-h); }
.retry-btn:hover { border-color: var(--border2); }
.row-hover:hover { background: var(--surface2); }
.sk { height: 10px; border-radius: 5px; background: var(--surface2); animation: skPulse 1.2s ease-in-out infinite; }
@keyframes skPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
</style>
