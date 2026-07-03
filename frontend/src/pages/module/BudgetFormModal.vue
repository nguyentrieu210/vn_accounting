<script setup>
// BudgetFormModal — WIRE THẬT Budget (lập ngân sách chi phí theo trung tâm chi phí / dự án).
// Chọn năm tài chính + đối tượng áp + hành động khi vượt; lưới dòng TK chi phí leaf
// (COA TT99: 642/641 là NHÓM — chỉ chọn được 6421, 6422…) + số tiền ngân sách.
// Cất nháp / Cất và ghi sổ qua api.budget.create_budget (server-side — v16 chặn field
// Budget qua client API). Khuôn modal nhân bản StockEntryModal. Emit 'saved' để
// GenericModuleScreen reload danh sách ngân sách.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  bg,
  BG_AGAINST,
  BG_ACTIONS,
  bgTotal,
  bgTargets,
  bgDistributions,
  closeBudget,
  setAgainst,
  addLine,
  delLine,
  saveBudget
} from './budgetStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !bg.saving && !bg.defLoading && !bg.defError)
// Nhãn option TK chi phí: "6421 — Chi phí nhân viên bán hàng"
const accLabel = (a) =>
  (a.account_number ? a.account_number + ' — ' : '') + (a.account_name || a.name)
// Nhãn option đối tượng: Cost Center hiện name; Project kèm tên dự án nếu khác mã
const targetLabel = (t) =>
  bg.against === 'Project' && t.project_name && t.project_name !== t.name
    ? t.name + ' — ' + t.project_name
    : t.name

async function onSave(alsoSubmit) {
  const name = await saveBudget(alsoSubmit)
  if (name) emit('saved')
}
</script>

<template>
  <div
    v-if="bg.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeBudget"
  >
    <div style="width:780px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 16.5h13M5.5 16.5v-6h3v6M11.5 16.5v-10h3v10M3.5 6.5l4-3 3.5 2.5 5-3.5"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Lập ngân sách (Budget)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Kiểm soát chi phí theo năm tài chính · cảnh báo / chặn khi ghi sổ chứng từ chi vượt mức</div>
        </div>
        <button class="h-grayt" @click="closeBudget" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Áp theo: Trung tâm chi phí / Dự án -->
      <div style="display:flex;gap:8px;padding:12px 18px;border-bottom:1px solid var(--border);background:var(--surface2)">
        <button
          v-for="o in BG_AGAINST"
          :key="o.value"
          class="h-seg"
          :class="{ on: bg.against === o.value }"
          @click="setAgainst(o.value)"
        >{{ o.label }}</button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="bg.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục năm tài chính / trung tâm chi phí</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ bg.defError }}</div>
        </div>

        <template v-else>
          <!-- Hàng đầu: năm tài chính + đối tượng áp -->
          <div style="display:grid;grid-template-columns:180px 1fr;gap:12px;margin-bottom:12px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Năm tài chính</span>
              <select v-model="bg.fiscalYear" :disabled="bg.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="bg.defLoading" value="">Đang tải…</option>
                <option v-else-if="!bg.fiscalYears.length" value="">Chưa có năm tài chính</option>
                <option v-for="f in bg.fiscalYears" :key="f.name" :value="f.name">{{ f.name }}</option>
              </select>
            </label>
            <label v-if="bg.against === 'Project'" style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Dự án áp ngân sách</span>
              <select v-model="bg.project" :disabled="bg.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="bg.defLoading" value="">Đang tải…</option>
                <option v-else-if="!bgTargets.length" value="">Chưa có dự án — tạo Project trước</option>
                <option v-for="t in bgTargets" :key="t.name" :value="t.name">{{ targetLabel(t) }}</option>
              </select>
            </label>
            <label v-else style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Trung tâm chi phí áp ngân sách</span>
              <select v-model="bg.costCenter" :disabled="bg.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="bg.defLoading" value="">Đang tải…</option>
                <option v-else-if="!bgTargets.length" value="">Chưa có trung tâm chi phí</option>
                <option v-for="t in bgTargets" :key="t.name" :value="t.name">{{ targetLabel(t) }}</option>
              </select>
            </label>
          </div>

          <!-- Hàng hai: hành động khi vượt + phân bổ theo tháng -->
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:16px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Vượt ngân sách NĂM</span>
              <select v-model="bg.actionAnnual" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="o in BG_ACTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Vượt lũy kế THÁNG</span>
              <select v-model="bg.actionMonthly" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="o in BG_ACTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Phân bổ theo tháng (tùy chọn)</span>
              <select v-model="bg.distribution" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option value="">— chia đều 12 tháng —</option>
                <option v-for="d in bgDistributions" :key="d.name" :value="d.name">{{ d.name }}</option>
              </select>
            </label>
          </div>

          <!-- Lưới dòng TK chi phí + số tiền ngân sách -->
          <div style="border:1px solid var(--border);border-radius:9px;overflow:hidden">
            <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
              <thead>
                <tr>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:left;font-size:11px;font-weight:600;color:var(--muted)">Tài khoản chi phí</th>
                  <th style="background:var(--surface2);padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-size:11px;font-weight:600;color:var(--muted);width:180px">Số tiền ngân sách</th>
                  <th style="background:var(--surface2);padding:8px 6px;border-bottom:1px solid var(--border);width:34px"></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(l, i) in bg.lines" :key="i">
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border)">
                    <select
                      v-model="l.account"
                      :disabled="bg.defLoading"
                      style="width:100%;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none"
                    >
                      <option value="">— chọn TK chi phí (6421, 6422…) —</option>
                      <option v-for="a in bg.expenseAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
                    </select>
                  </td>
                  <td style="padding:5px 8px;border-bottom:1px solid var(--border);text-align:right">
                    <input v-model.number="l.budget_amount" type="number" min="0" step="any" style="width:160px;height:30px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none;text-align:right">
                  </td>
                  <td style="padding:5px 6px;border-bottom:1px solid var(--border);text-align:center">
                    <button class="h-del" @click="delLine(i)" title="Xóa dòng" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
                  </td>
                </tr>
              </tbody>
              <tfoot>
                <tr>
                  <td style="padding:8px 10px;text-align:right;font-size:12px;font-weight:600;color:var(--muted)">Tổng ngân sách</td>
                  <td style="padding:8px 10px;text-align:right;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums">{{ fmt(bgTotal) }}</td>
                  <td></td>
                </tr>
              </tfoot>
            </table>
          </div>

          <button class="h-bd" @click="addLine" style="display:flex;align-items:center;gap:6px;margin-top:10px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer">
            <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm dòng
          </button>

          <div style="font-size:11.5px;color:var(--faint);line-height:1.6;margin-top:12px">Ngân sách đã ghi sổ sẽ kiểm soát khi <b>Cất chứng từ chi</b> (hạch toán thực tế) — vượt mức thì cảnh báo hoặc chặn theo cấu hình ở trên. COA TT99: 642/641 là tài khoản nhóm, chọn tài khoản chi tiết (6421, 6422…).</div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeBudget" :disabled="bg.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-bd" @click="onSave(false)" :disabled="!canSave" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">{{ bg.saving ? 'Đang cất…' : 'Cất nháp' }}</button>
        <button v-if="bg.submittable" class="h-prim" @click="onSave(true)" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ bg.saving ? 'Đang xử lý…' : 'Cất và ghi sổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.h-prim:hover{background:var(--primary-h)!important}
.h-bd:hover{border-color:var(--border2)!important}
.h-grayt:hover{background:var(--gray-soft)!important;color:var(--text)!important}
.h-del:hover{background:var(--danger-soft)!important;color:var(--danger)!important}
.h-seg{height:32px;padding:0 16px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.h-seg:hover{border-color:var(--border2)}
.h-seg.on{background:var(--primary);border-color:var(--primary);color:#fff}
.h-prim:disabled,.h-bd:disabled{opacity:.55;cursor:not-allowed}
</style>
