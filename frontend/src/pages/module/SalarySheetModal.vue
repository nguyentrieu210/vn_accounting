<script setup>
// SalarySheetModal — WIRE THẬT lập bảng lương (Vietnam Salary Sheet — TK 334/338/3335).
// Form kỳ lương + bảng dòng nhân viên (chọn NV → điền tên, nhập gross / phụ cấp /
// TNCN — bảo hiểm + thực lĩnh tự tính client MIRROR logic server, tổng cột chân bảng);
// Cất (insert) / Cất & Ghi sổ (insert + submit) → hiện số chứng từ + JE sau khi ghi sổ.
// Trạng thái loading/error THẬT, toast kết quả THẬT — cùng khuôn CcdcFormModal.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  pr,
  prTotals,
  lineCalc,
  addLine,
  removeLine,
  onPickEmployee,
  closeSalarySheet,
  saveSalarySheet
} from './payrollStore.js'

const emit = defineEmits(['saved'])

const canSave = computed(() => !pr.saving && !pr.defLoading && !pr.defError && !pr.saved)
const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name
const MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

async function onSave(alsoSubmit) {
  const name = await saveSalarySheet(alsoSubmit)
  if (name) emit('saved')
}

const inp =
  'width:100%;height:30px;padding:0 7px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right'
const th =
  'position:sticky;top:0;z-index:2;padding:6px 8px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11px;font-weight:600;color:var(--muted);white-space:nowrap'
const td = 'padding:5px 6px;border-bottom:1px solid var(--border);vertical-align:middle'
const roCell =
  'height:30px;padding:0 7px;border:1px solid var(--border);border-radius:6px;background:var(--surface2);color:var(--text);font-size:12.5px;display:flex;align-items:center;justify-content:flex-end;font-variant-numeric:tabular-nums'
</script>

<template>
  <div
    v-if="pr.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeSalarySheet"
  >
    <div style="width:1180px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7.5 8.8a2.6 2.6 0 100-5.2 2.6 2.6 0 000 5.2zM2.5 16.5a5 5 0 0110 0M12.8 4a2.6 2.6 0 010 4.5M14.3 11.7a5 5 0 013.2 4.8"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Lập bảng lương (TK 334 / 338 / 3335)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Nhập lương gross từng nhân viên · bảo hiểm tự tính · ghi sổ sinh bút toán lương</div>
        </div>
        <button class="h-grayt" @click="closeSalarySheet" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="pr.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục nhân viên / tài khoản</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ pr.defError }}</div>
        </div>

        <!-- Đã ghi sổ xong: hiện số chứng từ + bút toán -->
        <div v-else-if="pr.saved" style="display:grid;place-items:center;padding:36px 16px">
          <div style="text-align:center;max-width:420px">
            <div style="width:44px;height:44px;border-radius:12px;background:var(--success-soft);display:grid;place-items:center;margin:0 auto 12px;color:var(--success)">
              <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg>
            </div>
            <div style="font-size:14.5px;font-weight:600">Đã ghi sổ bảng lương</div>
            <div style="font-size:12.5px;color:var(--muted);line-height:1.7;margin-top:8px">
              Số chứng từ: <b style="color:var(--primary)">{{ pr.savedName }}</b><br>
              Bút toán lương: <b style="color:var(--primary)">{{ pr.savedJe || '—' }}</b>
            </div>
            <div style="font-size:11.5px;color:var(--faint);line-height:1.6;margin-top:8px">Nợ TK chi phí lương (lương + phụ cấp + BH phần DN) / Có 334 từng nhân viên · Có 3383/3384/3386 (BHXH/BHYT/BHTN) · khấu trừ Nợ 334 / Có 3383/3384/3386, 3335</div>
          </div>
        </div>

        <template v-else>
          <!-- Kỳ lương · ngày hạch toán · TK chi phí · tỷ lệ BH · KPCĐ -->
          <div style="display:grid;grid-template-columns:100px 90px 140px 1fr 130px 130px 130px;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tháng lương</span>
              <select v-model.number="pr.month" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="m in MONTHS" :key="m" :value="m">Tháng {{ m }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Năm</span>
              <input v-model.number="pr.year" type="number" min="2000" step="1" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày hạch toán</span>
              <input v-model="pr.postingDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">TK chi phí lương (642 / 641 / 627)</span>
              <select v-model="pr.expenseAccount" :disabled="pr.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="pr.defLoading" value="">Đang tải…</option>
                <option v-else-if="!pr.expenseAccounts.length" value="">Không có TK chi phí</option>
                <option v-for="a in pr.expenseAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">BH doanh nghiệp đóng (%)</span>
              <input v-model.number="pr.insuranceCompanyRate" type="number" min="0" max="100" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">BH trừ lương NV (%)</span>
              <input v-model.number="pr.insuranceEmployeeRate" type="number" min="0" max="100" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px" title="Kinh phí công đoàn (TK 3382) — phần DN chịu, cộng thêm vào chi phí lương. Người lao động không đóng. Mặc định 0.">KPCĐ (%) — DN</span>
              <input v-model.number="pr.kpcdDnRate" type="number" min="0" max="100" step="any" title="Bỏ trống / 0 = không tính KPCĐ. Theo luật 2% trên lương đóng BH." style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
          </div>

          <!-- Bảng dòng nhân viên -->
          <div style="border:1px solid var(--border);border-radius:10px;overflow:hidden">
            <div style="overflow:auto;max-height:calc(100vh - 420px);min-height:180px">
              <table style="width:100%;min-width:1080px;border-collapse:separate;border-spacing:0;font-size:12.5px">
                <thead>
                  <tr>
                    <th :style="th + ';text-align:left;min-width:190px'">Nhân viên</th>
                    <th :style="th + ';text-align:right;min-width:110px'">Lương gross</th>
                    <th :style="th + ';text-align:right;min-width:100px'">Phụ cấp</th>
                    <th :style="th + ';text-align:right;min-width:110px'">Lương đóng BH</th>
                    <th :style="th + ';text-align:right;min-width:100px'">BH DN ({{ pr.insuranceCompanyRate }}%)</th>
                    <th :style="th + ';text-align:right;min-width:100px'">BH NV ({{ pr.insuranceEmployeeRate }}%)</th>
                    <th :style="th + ';text-align:right;min-width:100px'">Thuế TNCN</th>
                    <th :style="th + ';text-align:right;min-width:100px'">Khấu trừ khác</th>
                    <th :style="th + ';text-align:right;min-width:110px'">Thực lĩnh</th>
                    <th :style="th + ';width:36px'"></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(l, i) in pr.lines" :key="i">
                    <td :style="td">
                      <select v-model="l.employee" :disabled="pr.defLoading" @change="onPickEmployee(l)" style="width:100%;height:30px;padding:0 7px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                        <option value="">{{ pr.defLoading ? 'Đang tải…' : '— chọn nhân viên —' }}</option>
                        <option v-for="e in pr.employees" :key="e.name" :value="e.name">{{ e.employee_name || e.name }} ({{ e.name }})</option>
                      </select>
                    </td>
                    <td :style="td"><input v-model.number="l.gross" type="number" min="0" step="any" :style="inp"></td>
                    <td :style="td"><input v-model.number="l.allowance" type="number" min="0" step="any" :style="inp"></td>
                    <td :style="td"><input v-model.number="l.insuranceBase" type="number" min="0" step="any" :placeholder="String(l.gross || 0)" :style="inp" title="Bỏ trống / 0 = lấy bằng lương gross"></td>
                    <td :style="td"><div :style="roCell + ';color:var(--muted)'">{{ fmt(lineCalc(l).insCo) }}</div></td>
                    <td :style="td"><div :style="roCell + ';color:var(--muted)'">{{ fmt(lineCalc(l).insEmp) }}</div></td>
                    <td :style="td"><input v-model.number="l.pit" type="number" min="0" step="any" :style="inp"></td>
                    <td :style="td"><input v-model.number="l.other" type="number" min="0" step="any" :style="inp"></td>
                    <td :style="td"><div :style="roCell + ';font-weight:600' + (lineCalc(l).net < 0 ? ';color:var(--danger)' : '')">{{ fmt(lineCalc(l).net) }}</div></td>
                    <td :style="td + ';text-align:center'">
                      <button @click="removeLine(i)" title="Xóa dòng" style="display:grid;place-items:center;width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer" class="h-grayt"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
                    </td>
                  </tr>
                </tbody>
                <tfoot>
                  <tr>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);font-size:12px;font-weight:600;color:var(--muted)">Tổng {{ pr.lines.filter((l) => l.employee).length }} NV</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);text-align:right;font-weight:600;font-variant-numeric:tabular-nums">{{ fmt(prTotals.gross) }}</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(prTotals.allowance) }}</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border)"></td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(prTotals.insCo) }}</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmt(prTotals.insEmp) }}</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(prTotals.pit) }}</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ fmt(prTotals.other) }}</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border);text-align:right;font-weight:700;font-variant-numeric:tabular-nums;color:var(--primary)">{{ fmt(prTotals.net) }}</td>
                    <td style="padding:7px 8px;border-top:1px solid var(--border)"></td>
                  </tr>
                </tfoot>
              </table>
            </div>
            <div style="display:flex;align-items:center;gap:10px;padding:8px 12px;border-top:1px solid var(--border);background:var(--surface2)">
              <button @click="addLine" class="h-bd" style="display:flex;align-items:center;gap:6px;height:28px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer">
                <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Thêm dòng
              </button>
              <span v-if="Number(pr.kpcdDnRate) > 0" style="font-size:11.5px;color:var(--muted)">KPCĐ (3382, phần DN): <b style="font-variant-numeric:tabular-nums">{{ fmt(prTotals.kpcd) }}</b></span>
              <span style="flex:1"></span>
              <span style="font-size:11.5px;color:var(--faint)">Ghi sổ: Nợ TK chi phí (lương + phụ cấp + BH DN{{ Number(pr.kpcdDnRate) > 0 ? ' + KPCĐ' : '' }}) / Có 334 từng NV · Có 3383/3384/3386{{ Number(pr.kpcdDnRate) > 0 ? ' · Có 3382 (KPCĐ)' : '' }} · Có 3335 (TNCN)</span>
            </div>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeSalarySheet" :disabled="pr.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <template v-if="!pr.saved">
          <button class="h-bd" @click="onSave(false)" :disabled="!canSave" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">{{ pr.saving ? 'Đang cất…' : 'Cất nháp' }}</button>
          <button class="h-prim" @click="onSave(true)" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ pr.saving ? 'Đang xử lý…' : 'Cất & Ghi sổ' }}</button>
        </template>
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
