<script setup>
// CostingPeriodModal — WIRE THẬT Kỳ tính giá thành (Vietnam Costing Period).
// Chọn kỳ (từ/đến ngày) → "Tập hợp chi phí" đổ bảng theo Đối tượng tập hợp chi phí
// (dở dang đầu kỳ / phát sinh trong kỳ / đề xuất nghiệm thu editable / TK giá vốn);
// Cất (insert nháp — server tự collect lại) / Cất & Nghiệm thu (submit → JE Nợ 632 / Có 154).
// Empty-state hướng dẫn gắn dimension đối tượng THCP khi 154 không phát sinh.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { gt, closeCosting, previewCosts, saveCosting } from './costingStore.js'

const emit = defineEmits(['saved'])

const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name
const totalOpening = computed(() => gt.rows.reduce((t, r) => t + (Number(r.opening) || 0), 0))
const totalPeriod = computed(() => gt.rows.reduce((t, r) => t + (Number(r.period) || 0), 0))
const totalAcceptance = computed(() => gt.rows.reduce((t, r) => t + (Number(r.acceptance) || 0), 0))
const canSave = computed(
  () => !gt.saving && !gt.defLoading && !gt.defError && gt.previewed && gt.rows.length > 0
)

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
    <div style="width:920px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5L17.5 6 10 9.5 2.5 6zM2.5 10L10 13.5 17.5 10M2.5 14L10 17.5 17.5 14"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Kỳ tính giá thành — tập hợp chi phí TK 154 theo đối tượng</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Tập hợp trực tiếp theo Đối tượng tập hợp chi phí · nghiệm thu Nợ 632 / Có 154</div>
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

            <div style="border:1px solid var(--border);border-radius:9px;overflow:hidden">
              <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
                <thead>
                  <tr>
                    <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Đối tượng THCP</th>
                    <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:130px">Dở dang đầu kỳ</th>
                    <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:130px">Phát sinh trong kỳ</th>
                    <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:140px">Nghiệm thu kỳ này</th>
                    <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted);width:190px">TK giá vốn (632)</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in gt.rows" :key="r.cost_object">
                    <td style="padding:6px 10px;border-bottom:1px solid var(--border)">
                      <div style="font-weight:600;color:var(--primary);white-space:nowrap">{{ r.cost_object }}</div>
                      <div style="font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:260px">{{ r.cost_object_name }}</div>
                    </td>
                    <td style="padding:6px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(r.opening) }}</td>
                    <td style="padding:6px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ fmt(r.period) }}</td>
                    <td style="padding:6px 10px;border-bottom:1px solid var(--border);text-align:right">
                      <input v-model.number="r.acceptance" type="number" min="0" step="any" style="width:120px;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right" :style="r.acceptance > r.opening + r.period + 0.005 ? 'border-color:var(--danger)' : ''">
                    </td>
                    <td style="padding:6px 10px;border-bottom:1px solid var(--border)">
                      <select v-model="r.cogs_account" style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                        <option v-if="!gt.cogsAccounts.length" value="">Không có TK 632</option>
                        <option v-for="a in gt.cogsAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
                      </select>
                    </td>
                  </tr>
                </tbody>
                <tfoot>
                  <tr>
                    <td style="padding:8px 10px;text-align:right;font-size:12px;font-weight:600;color:var(--muted)">Tổng cộng</td>
                    <td style="padding:8px 10px;text-align:right;font-size:12.5px;font-weight:600;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(totalOpening) }}</td>
                    <td style="padding:8px 10px;text-align:right;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums">{{ fmt(totalPeriod) }}</td>
                    <td style="padding:8px 10px;text-align:right;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums;color:var(--primary)">{{ fmt(totalAcceptance) }}</td>
                    <td></td>
                  </tr>
                </tfoot>
              </table>
            </div>
            <div style="font-size:11.5px;color:var(--faint);line-height:1.6;margin-top:10px">Nghiệm thu sinh 1 bút toán gộp: mỗi đối tượng <b>Nợ TK giá vốn / Có TK 154</b> theo số nghiệm thu, gắn dimension đối tượng trên cả 2 dòng — dở dang kỳ sau tự trừ đúng đối tượng.</div>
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
        <button class="h-prim" @click="onSave(true)" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ gt.saving ? 'Đang xử lý…' : 'Cất & Nghiệm thu' }}</button>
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
