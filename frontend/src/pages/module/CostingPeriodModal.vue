<script setup>
// CostingPeriodModal — WIRE THẬT Kỳ tính giá thành (Vietnam Costing Period).
// Chọn kỳ (từ/đến ngày) → "Tập hợp chi phí" đổ bảng theo Đối tượng tập hợp chi phí
// (dở dang đầu kỳ / phát sinh trong kỳ / đề xuất nghiệm thu editable / TK giá vốn);
// Cất (insert nháp — server tự collect lại) / Cất & Nghiệm thu (submit → JE Nợ 632 / Có 154).
// Empty-state hướng dẫn gắn dimension đối tượng THCP khi 154 không phát sinh.
import { computed, ref } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  gt,
  closeCosting,
  previewCosts,
  saveCosting,
  reallocateOverhead,
  allocateByCoefficient,
  addCoeffProductRow,
  unitCost,
  methodHint,
  MODE_COGS,
  MODE_FG,
  BASIS_DIRECT,
  BASIS_621,
  BASIS_622,
  BASIS_HESO,
  BASIS_MANUAL,
  METHOD_COEFF,
  COSTING_METHODS
} from './costingStore.js'

const emit = defineEmits(['saved'])

const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name
const itemLabel = (it) => (it.item_name ? it.item_name + ' (' + it.item_code + ')' : it.item_code)
const totalOpening = computed(() => gt.rows.reduce((t, r) => t + (Number(r.opening) || 0), 0))
const totalPeriod = computed(() => gt.rows.reduce((t, r) => t + (Number(r.period) || 0), 0))
const totalOverhead = computed(() => gt.rows.reduce((t, r) => t + (Number(r.overhead) || 0), 0))
const totalWipNew = computed(() =>
  gt.rows.reduce(
    (t, r) => t + (Number(r.opening) || 0) + (Number(r.period) || 0) + (Number(r.overhead) || 0),
    0
  )
)
const totalAcceptance = computed(() => gt.rows.reduce((t, r) => t + (Number(r.acceptance) || 0), 0))
const canSave = computed(
  () => !gt.saving && !gt.defLoading && !gt.defError && gt.previewed && gt.rows.length > 0
)

// Dở dang mới của 1 dòng = dở dang đầu kỳ + tập hợp + CP chung phân bổ
const wipNew = (r) => (Number(r.opening) || 0) + (Number(r.period) || 0) + (Number(r.overhead) || 0)

// User sửa tỷ lệ % → đánh dấu đã chạm rồi phân bổ lại toàn bảng
function onRatioInput(r) {
  r._ratioTouched = true
  reallocateOverhead()
}

// User sửa Hệ số phân bổ (tiêu thức Định mức) → phân bổ lại CP chung theo hệ số
function onHeSoInput() {
  reallocateOverhead()
}

// -------- Phương pháp tính giá thành --------
const isCoeff = computed(() => gt.costingMethod === METHOD_COEFF)
// Số cột của bảng (để colspan dòng phụ nhập kho 155 luôn khớp):
// 6 cột cơ bản + 2 khi bật phân bổ CP chung + 3 khi phương pháp Hệ số, tỷ lệ
const colCount = computed(() => 6 + (gt.applyOverhead ? 2 : 0) + (isCoeff.value ? 3 : 0))

// Đổi phương pháp: đã tập hợp rồi → tập hợp lại (Đơn hàng/Công trình lọc lại đối tượng
// server-side; Giản đơn/Hệ số trả về đủ). Chưa tập hợp → chỉ đổi nhãn/cột.
function onMethodChange() {
  if (gt.previewed) previewCosts()
}

// Thêm dòng thành phẩm (phương pháp Hệ số, tỷ lệ — dòng không có phát sinh 154)
const newProductObject = ref('')
const addableObjects = computed(() =>
  gt.costObjects.filter((o) => !gt.rows.some((r) => r.cost_object === o.name))
)
function onAddProductRow() {
  if (!newProductObject.value) return
  addCoeffProductRow(newProductObject.value)
  newProductObject.value = ''
}

// Sửa Hệ số SP / Sản lượng → chỉ tính lại khi bấm "Phân bổ theo hệ số" (nút riêng,
// giống MISA); giá thành đơn vị hiển thị realtime qua unitCost(r).

async function onSave(alsoSubmit) {
  const name = await saveCosting(alsoSubmit)
  if (name) emit('saved', name)
}
</script>

<template>
  <div
    v-if="gt.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeCosting"
  >
    <div style="width:1140px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5L17.5 6 10 9.5 2.5 6zM2.5 10L10 13.5 17.5 10M2.5 14L10 17.5 17.5 14"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Kỳ tính giá thành — tập hợp 154 + phân bổ CP chung 627 theo đối tượng</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Phân bổ 627 → 154 · kết chuyển Nghiệm thu 632 hoặc Nhập kho thành phẩm 155</div>
        </div>
        <button class="h-grayt" @click="closeCosting" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="gt.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục đối tượng / tài khoản</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ gt.defError }}</div>
        </div>

        <!-- Site chưa cài dimension Đối tượng tập hợp chi phí trên GL -->
        <div v-else-if="!gt.hasDimension" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--warning)">Chưa cài chiều phân tích "Đối tượng tập hợp chi phí" trên sổ cái</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px;line-height:1.6">Chạy lại thiết lập app (vn_accounting.setup.dimensions.create_accounting_dimensions) rồi mở lại màn này.</div>
        </div>

        <template v-else>
          <!-- Phương pháp tính giá thành (đầu form — nhân bản MISA 4 phương pháp) -->
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px;flex-wrap:wrap">
            <span style="font-size:11.5px;color:var(--muted);white-space:nowrap;font-weight:600">Phương pháp tính giá thành</span>
            <select v-model="gt.costingMethod" @change="onMethodChange" :title="methodHint(gt.costingMethod)" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;min-width:180px">
              <option v-for="m in COSTING_METHODS" :key="m.value" :value="m.value" :title="m.hint">{{ m.value }}</option>
            </select>
            <span style="font-size:11px;color:var(--faint);line-height:1.5;flex:1;min-width:240px">{{ methodHint(gt.costingMethod) }}</span>
          </div>

          <!-- Kỳ + TK 154 + nút tập hợp -->
          <div style="display:grid;grid-template-columns:140px 140px 140px 1fr auto;gap:12px;margin-bottom:14px;align-items:end">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Từ ngày</span>
              <input v-model="gt.fromDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Đến ngày</span>
              <input v-model="gt.toDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày nghiệm thu</span>
              <input v-model="gt.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">TK dở dang (154 — ghi Có khi nghiệm thu)</span>
              <select v-model="gt.wipAccount" :disabled="gt.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="gt.defLoading" value="">Đang tải…</option>
                <option v-else-if="!gt.wipAccounts.length" value="">Không có TK 154</option>
                <option v-for="a in gt.wipAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
              </select>
            </label>
            <button class="h-prim" @click="previewCosts" :disabled="gt.previewLoading || gt.defLoading" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap">{{ gt.previewLoading ? 'Đang tập hợp…' : 'Tập hợp chi phí' }}</button>
            <label style="display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted);cursor:pointer;white-space:nowrap" title="Bật để gom CP SX chung TK 627 chưa gắn đối tượng trong kỳ và phân bổ về các đối tượng (Nợ 154 / Có 627)">
              <input type="checkbox" v-model="gt.applyOverhead" @change="gt.previewed && previewCosts()" style="cursor:pointer">
              Phân bổ CP chung 627
            </label>
          </div>

          <!-- Tiêu thức phân bổ CP chung (hiện khi bật phân bổ) -->
          <div v-if="gt.applyOverhead" style="display:flex;align-items:center;gap:10px;margin-bottom:12px;flex-wrap:wrap">
            <span style="font-size:11.5px;color:var(--muted);white-space:nowrap">Tiêu thức phân bổ CP chung</span>
            <select v-model="gt.overheadBasis" @change="gt.previewed && previewCosts()" style="height:30px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;min-width:260px">
              <option :value="BASIS_DIRECT">{{ BASIS_DIRECT }}</option>
              <option :value="BASIS_621">{{ BASIS_621 }}</option>
              <option :value="BASIS_622">{{ BASIS_622 }}</option>
              <option :value="BASIS_HESO">{{ BASIS_HESO }}</option>
              <option :value="BASIS_MANUAL">{{ BASIS_MANUAL }}</option>
            </select>
            <span style="font-size:11px;color:var(--faint);line-height:1.5">{{ gt.overheadBasis === BASIS_MANUAL ? 'Nhập tỷ lệ % trên từng dòng (tổng nên = 100%).' : (gt.overheadBasis === BASIS_HESO ? 'Nhập hệ số phân bổ trên từng dòng — CP chung chia theo tỷ trọng hệ số (tổng > 0).' : (gt.overheadBasis === BASIS_621 || gt.overheadBasis === BASIS_622 ? 'Phân bổ theo tổng phát sinh TK tiêu thức của từng đối tượng trong kỳ.' : 'Phân bổ theo tổng CP trực tiếp trên 154 của từng đối tượng.')) }}</span>
          </div>

          <!-- Lỗi tập hợp -->
          <div v-if="gt.previewError" style="padding:18px 16px;text-align:center;border:1px dashed var(--border2);border-radius:9px">
            <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tập hợp được chi phí</div>
            <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ gt.previewError }}</div>
          </div>

          <!-- Empty-state: 154 không phát sinh theo đối tượng trong kỳ -->
          <div v-else-if="gt.previewed && !gt.rows.length" style="display:grid;place-items:center;min-height:200px;border:1px dashed var(--border2);border-radius:9px;padding:28px 20px">
            <div style="text-align:center;max-width:420px">
              <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5L17.5 6 10 9.5 2.5 6zM2.5 10L10 13.5 17.5 10M2.5 14L10 17.5 17.5 14"></path></svg>
              </div>
              <div style="font-size:13.5px;font-weight:600">TK 154 không có phát sinh theo đối tượng trong kỳ</div>
              <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Khi lập chứng từ chi phí (bút toán Nợ 154), hãy gắn <b>Đối tượng tập hợp chi phí</b> trên từng dòng — hệ thống mới tập hợp được giá thành theo công trình / sản phẩm / đơn hàng.</div>
              <div v-if="gt.unassignedPeriod > 0" style="font-size:12px;color:var(--warning);margin-top:8px">Trong kỳ có {{ fmt(gt.unassignedPeriod) }} phát sinh TK 154 <b>chưa gắn đối tượng</b> — bổ sung dimension rồi tập hợp lại.</div>
            </div>
          </div>

          <!-- Bảng tập hợp theo đối tượng -->
          <template v-else-if="gt.rows.length">
            <div v-if="gt.unassignedPeriod > 0" style="display:flex;align-items:center;gap:8px;padding:8px 12px;margin-bottom:10px;border:1px solid var(--warning);border-radius:8px;background:var(--warning-soft);font-size:12px;color:var(--text)">
              <svg viewBox="0 0 20 20" width="14" height="14" style="flex:none;color:var(--warning)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg>
              <span>Trong kỳ còn <b>{{ fmt(gt.unassignedPeriod) }}</b> phát sinh TK 154 <b>chưa gắn đối tượng tập hợp chi phí</b> — số này KHÔNG nằm trong bảng dưới. Bổ sung dimension trên chứng từ gốc rồi bấm "Tập hợp chi phí" lại.</span>
            </div>

            <!-- CP chung 627 chưa phân bổ -->
            <div v-if="gt.applyOverhead" style="display:flex;align-items:center;gap:8px;padding:8px 12px;margin-bottom:10px;border:1px solid var(--border2);border-radius:8px;background:var(--surface2);font-size:12px;color:var(--text)">
              <svg viewBox="0 0 20 20" width="14" height="14" style="flex:none;color:var(--primary)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5L17.5 6 10 9.5 2.5 6zM2.5 10L10 13.5 17.5 10"></path></svg>
              <span>Chi phí SX chung <b>TK 627</b> chưa gắn đối tượng trong kỳ: <b>{{ fmt(gt.totalOverhead) }}</b> — đang phân bổ về các đối tượng theo tiêu thức <b>{{ gt.overheadBasis }}</b>. Ghi sổ sinh JE <b>Nợ 154 / Có 627</b>.</span>
            </div>

            <!-- Thanh thao tác phương pháp Hệ số, tỷ lệ: thêm dòng thành phẩm + phân bổ -->
            <div v-if="isCoeff" style="display:flex;align-items:center;gap:8px;padding:8px 12px;margin-bottom:10px;border:1px solid var(--border2);border-radius:8px;background:var(--surface2);font-size:12px;flex-wrap:wrap">
              <span style="color:var(--text)">Nhóm chi phí phân cho <b>dòng thành phẩm</b> theo <b>(SL × Hệ số SP)</b> — thêm dòng thành phẩm rồi nhập hệ số + sản lượng:</span>
              <select v-model="newProductObject" style="height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:11.5px;font-family:inherit;outline:none;min-width:200px">
                <option value="">— chọn đối tượng thành phẩm —</option>
                <option v-for="o in addableObjects" :key="o.name" :value="o.name">{{ o.name }} — {{ o.object_name }}{{ o.object_type ? ' (' + o.object_type + ')' : '' }}</option>
              </select>
              <button class="h-bd" @click="onAddProductRow" :disabled="!newProductObject" style="height:28px;padding:0 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:11.5px;font-weight:600;cursor:pointer">+ Thêm dòng thành phẩm</button>
              <button class="h-prim" @click="allocateByCoefficient" style="height:28px;padding:0 12px;border:none;border-radius:6px;background:var(--primary);color:#fff;font-size:11.5px;font-weight:600;cursor:pointer" title="Tổng chi phí khả dụng toàn kỳ phân cho từng dòng thành phẩm theo (SL × hệ số quy đổi) / Σ(SL × hệ số)">Phân bổ theo hệ số</button>
            </div>

            <div style="border:1px solid var(--border);border-radius:9px;overflow-x:auto">
              <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px;min-width:1040px">
                <thead>
                  <tr>
                    <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Đối tượng THCP</th>
                    <th style="background:var(--surface2);padding:8px 8px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:110px">Dở dang đầu kỳ</th>
                    <th style="background:var(--surface2);padding:8px 8px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:110px">Tập hợp trong kỳ</th>
                    <th v-if="gt.applyOverhead && gt.overheadBasis !== BASIS_HESO" style="background:var(--surface2);padding:8px 6px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:78px">Tỷ lệ %</th>
                    <th v-if="gt.applyOverhead && gt.overheadBasis === BASIS_HESO" style="background:var(--surface2);padding:8px 6px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:78px">Hệ số</th>
                    <th v-if="gt.applyOverhead" style="background:var(--surface2);padding:8px 8px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:110px">CP chung phân bổ</th>
                    <th style="background:var(--surface2);padding:8px 8px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:120px">Dở dang mới</th>
                    <th v-if="isCoeff" style="background:var(--surface2);padding:8px 6px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:70px" title="Hệ số quy đổi thành phẩm — dòng có hệ số > 0 và SL > 0 mới nhận phân bổ">Hệ số SP</th>
                    <th v-if="isCoeff" style="background:var(--surface2);padding:8px 6px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:80px" title="Sản lượng hoàn thành trong kỳ của thành phẩm">Sản lượng</th>
                    <th style="background:var(--surface2);padding:8px 8px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:130px">Kết chuyển kỳ này</th>
                    <th v-if="isCoeff" style="background:var(--surface2);padding:8px 6px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:100px" title="Giá thành đơn vị = giá trị kết chuyển / sản lượng">Giá thành ĐV</th>
                    <th style="background:var(--surface2);padding:8px 8px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted);width:170px">Chế độ / TK - Kho</th>
                  </tr>
                </thead>
                <tbody>
                  <template v-for="r in gt.rows" :key="r.cost_object">
                    <tr>
                      <td style="padding:6px 10px;border-bottom:1px solid var(--border)">
                        <div style="font-weight:600;color:var(--primary);white-space:nowrap">{{ r.cost_object }}</div>
                        <div style="font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:200px">{{ r.cost_object_name }}</div>
                      </td>
                      <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.opening) }}</td>
                      <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(r.period) }}</td>
                      <td v-if="gt.applyOverhead && gt.overheadBasis !== BASIS_HESO" style="padding:6px 6px;border-bottom:1px solid var(--border);text-align:right">
                        <input v-if="gt.overheadBasis === BASIS_MANUAL" v-model.number="r.ratio" @input="onRatioInput(r)" type="number" min="0" step="any" style="width:60px;height:28px;padding:0 4px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                        <span v-else style="font-variant-numeric:tabular-nums;color:var(--muted)" title="Tỷ lệ tự tính theo tiêu thức — sửa được khi chọn tiêu thức Nhập tay (%)">{{ fmt(r.ratio) }}</span>
                      </td>
                      <td v-if="gt.applyOverhead && gt.overheadBasis === BASIS_HESO" style="padding:6px 6px;border-bottom:1px solid var(--border);text-align:right">
                        <input v-model.number="r.he_so" @input="onHeSoInput" type="number" min="0" step="any" title="Hệ số phân bổ định mức — CP chung 627 chia theo tỷ trọng hệ số (tổng > 0)" style="width:60px;height:28px;padding:0 4px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                      </td>
                      <td v-if="gt.applyOverhead" style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--primary)">{{ fmt(r.overhead) }}</td>
                      <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(wipNew(r)) }}</td>
                      <td v-if="isCoeff" style="padding:6px 6px;border-bottom:1px solid var(--border);text-align:right">
                        <input v-model.number="r.sp_he_so" type="number" min="0" step="any" title="Hệ số quy đổi thành phẩm" style="width:56px;height:28px;padding:0 4px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                      </td>
                      <td v-if="isCoeff" style="padding:6px 6px;border-bottom:1px solid var(--border);text-align:right">
                        <input v-model.number="r.so_luong" type="number" min="0" step="any" title="Sản lượng hoàn thành trong kỳ" style="width:66px;height:28px;padding:0 4px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                      </td>
                      <td style="padding:6px 8px;border-bottom:1px solid var(--border);text-align:right">
                        <input v-model.number="r.acceptance" type="number" min="0" step="any" style="width:110px;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right" :style="!isCoeff && r.acceptance > wipNew(r) + 0.005 ? 'border-color:var(--danger)' : ''">
                      </td>
                      <td v-if="isCoeff" style="padding:6px 6px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600;color:var(--primary)">{{ fmt(unitCost(r)) }}</td>
                      <td style="padding:6px 8px;border-bottom:1px solid var(--border)">
                        <select v-model="r.mode" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                          <option :value="MODE_COGS">Nghiệm thu 632</option>
                          <option :value="MODE_FG">Nhập kho TP 155</option>
                        </select>
                        <select v-if="r.mode === MODE_COGS" v-model="r.cogs_account" style="width:100%;height:28px;margin-top:4px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:11.5px;font-family:inherit;outline:none">
                          <option v-if="!gt.cogsAccounts.length" value="">Không có TK 632</option>
                          <option v-for="a in gt.cogsAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
                        </select>
                      </td>
                    </tr>
                    <!-- Dòng phụ nhập kho thành phẩm 155: Item + Kho + Số lượng + giá thành đơn vị -->
                    <tr v-if="r.mode === MODE_FG">
                      <td :colspan="colCount" style="padding:0 10px 8px 10px;border-bottom:1px solid var(--border)">
                        <div style="display:flex;flex-wrap:wrap;align-items:end;gap:8px;padding:8px 10px;background:var(--surface2);border-radius:7px">
                          <label style="display:block">
                            <span style="font-size:10.5px;color:var(--muted);display:block;margin-bottom:3px">Thành phẩm</span>
                            <select v-model="r.fg_item" style="width:220px;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:11.5px;font-family:inherit;outline:none" :style="!r.fg_item ? 'border-color:var(--danger)' : ''">
                              <option value="">— chọn Item —</option>
                              <option v-for="it in gt.fgItems" :key="it.item_code" :value="it.item_code">{{ itemLabel(it) }}</option>
                            </select>
                          </label>
                          <label style="display:block">
                            <span style="font-size:10.5px;color:var(--muted);display:block;margin-bottom:3px">Kho nhập</span>
                            <select v-model="r.fg_warehouse" style="width:180px;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:11.5px;font-family:inherit;outline:none" :style="!r.fg_warehouse ? 'border-color:var(--danger)' : ''">
                              <option value="">— chọn kho —</option>
                              <option v-for="w in gt.warehouses" :key="w.name" :value="w.name">{{ w.name }}</option>
                            </select>
                          </label>
                          <label style="display:block">
                            <span style="font-size:10.5px;color:var(--muted);display:block;margin-bottom:3px">Số lượng nhập</span>
                            <input v-model.number="r.so_luong" type="number" min="0" step="any" style="width:100px;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:11.5px;font-family:inherit;outline:none;text-align:right" :style="(Number(r.so_luong) || 0) <= 0 ? 'border-color:var(--danger)' : ''">
                          </label>
                          <div style="display:block">
                            <span style="font-size:10.5px;color:var(--muted);display:block;margin-bottom:3px">Giá thành đơn vị</span>
                            <div style="height:28px;min-width:120px;display:flex;align-items:center;justify-content:flex-end;padding:0 8px;background:var(--surface);border:1px solid var(--border);border-radius:6px;font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;color:var(--primary)">{{ fmt(unitCost(r)) }}</div>
                          </div>
                          <div style="font-size:11px;color:var(--faint);line-height:1.5;flex:1;min-width:180px">Nhập kho sinh <b>Stock Entry</b> (Material Receipt) tăng tồn kho + <b>JE đảo</b> về 154 — NET Nợ 155 / Có 154, giá nhập = giá thành đơn vị. Item cần cấu hình TK kho 155.</div>
                        </div>
                      </td>
                    </tr>
                  </template>
                </tbody>
                <tfoot>
                  <tr>
                    <td style="padding:8px 10px;text-align:right;font-size:12px;font-weight:600;color:var(--muted)">Tổng cộng</td>
                    <td style="padding:8px 8px;text-align:right;font-size:12.5px;font-weight:600;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(totalOpening) }}</td>
                    <td style="padding:8px 8px;text-align:right;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums">{{ fmt(totalPeriod) }}</td>
                    <td v-if="gt.applyOverhead"></td>
                    <td v-if="gt.applyOverhead" style="padding:8px 8px;text-align:right;font-size:12.5px;font-weight:700;font-variant-numeric:tabular-nums;color:var(--primary)">{{ fmt(totalOverhead) }}</td>
                    <td style="padding:8px 8px;text-align:right;font-size:12.5px;font-weight:700;font-variant-numeric:tabular-nums">{{ fmt(totalWipNew) }}</td>
                    <td v-if="isCoeff"></td>
                    <td v-if="isCoeff"></td>
                    <td style="padding:8px 8px;text-align:right;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums;color:var(--primary)">{{ fmt(totalAcceptance) }}</td>
                    <td v-if="isCoeff"></td>
                    <td></td>
                  </tr>
                </tfoot>
              </table>
            </div>
            <div style="font-size:11.5px;color:var(--faint);line-height:1.6;margin-top:10px">Ghi sổ (Cất &amp; Kết chuyển): (1) phân bổ CP chung <b>Nợ 154 / Có 627</b> theo tiêu thức; (2) mỗi đối tượng — <b>Nghiệm thu 632</b> gộp JE Nợ 632 / Có 154, hoặc <b>Nhập kho TP 155</b> sinh Stock Entry (tăng tồn kho) + JE đảo → NET Nợ 155 / Có 154. Dimension đối tượng gắn trên mọi bút toán 154.</div>
          </template>

          <!-- Chưa bấm tập hợp lần nào -->
          <div v-else style="display:grid;place-items:center;min-height:160px;border:1px dashed var(--border2);border-radius:9px;padding:24px 20px">
            <div style="text-align:center;max-width:380px">
              <div style="font-size:13px;font-weight:600">Chọn kỳ rồi bấm "Tập hợp chi phí"</div>
              <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Hệ thống quét sổ cái TK 154 trong kỳ, gom Nợ − Có theo từng Đối tượng tập hợp chi phí và đề xuất giá trị nghiệm thu.</div>
            </div>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeCosting" :disabled="gt.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-bd" @click="onSave(false)" :disabled="!canSave" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">{{ gt.saving ? 'Đang cất…' : 'Cất nháp' }}</button>
        <button class="h-prim" @click="onSave(true)" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ gt.saving ? 'Đang xử lý…' : 'Cất & Kết chuyển' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.h-prim:disabled,.h-bd:disabled{opacity:.55;cursor:not-allowed}
</style>
