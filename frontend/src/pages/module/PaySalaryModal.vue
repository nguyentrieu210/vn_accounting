<script setup>
// PaySalaryModal — WIRE THẬT thanh toán bảng lương ĐÃ GHI SỔ (chi trả lương + nộp
// nghĩa vụ BH / TNCN). Chọn 1 bảng lương đã ghi sổ → hiện tổng thực lĩnh / BH / TNCN
// + trạng thái đã/chưa chi từng khoản → 3 nút: Chi trả lương (Nợ 334 từng NV / Có
// 111|112), Nộp bảo hiểm (Nợ 338 / Có 112), Nộp TNCN (Nợ 3335 / Có 112).
// Nguồn: payrollStore.js (pay state) — get_salary_settlement_status / pay_salary /
// pay_statutory. Loading/error THẬT, toast kết quả THẬT — cùng khuôn SalarySheetModal.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import {
  pay,
  closePaySalary,
  selectSheet,
  doPaySalary,
  doPayStatutory
} from './payrollStore.js'

const emit = defineEmits(['saved'])

const accLabel = (a) =>
  a.account_number ? a.account_number + ' — ' + (a.account_name || a.name) : a.name
const sheetLabel = (d) =>
  d.name + ' · Tháng ' + (d.month || '—') + '/' + (d.year || '—') + ' · ' + fmt(d.total_net) + ' đ'

const st = computed(() => pay.status)
// Còn khoản nào (số tiền > 0) chưa xử lý không → dùng để bật/tắt nút chọn TK tiền
const anyPending = computed(() => {
  const s = pay.status
  if (!s) return false
  return (
    (!s.salary_paid && Number(s.total_net) > 0) ||
    (!s.insurance_paid && Number(s.total_insurance) > 0) ||
    (!s.kpcd_paid && Number(s.total_kpcd) > 0) ||
    (!s.pit_paid && Number(s.total_pit) > 0)
  )
})

async function onSelect(e) {
  await selectSheet(e.target.value)
}
async function onPaySalary() {
  await doPaySalary()
  emit('saved')
}
async function onPayStatutory(kind) {
  await doPayStatutory(kind)
  emit('saved')
}

const sel =
  'width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none'
</script>

<template>
  <div
    v-if="pay.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closePaySalary"
  >
    <div style="width:640px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.5h14v9H3zM3 9h14M6.5 13h3"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Chi trả lương / nộp nghĩa vụ (334 / 338 / 3335)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Chọn bảng lương đã ghi sổ · chi lương thực lĩnh · nộp bảo hiểm · nộp thuế TNCN</div>
        </div>
        <button class="h-grayt" @click="closePaySalary" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Lỗi tải danh sách -->
        <div v-if="pay.listError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh sách bảng lương</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ pay.listError }}</div>
        </div>

        <template v-else>
          <!-- Chọn bảng lương đã ghi sổ -->
          <label style="display:block;margin-bottom:14px">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Bảng lương đã ghi sổ</span>
            <select :value="pay.selected" :disabled="pay.listLoading" @change="onSelect" :style="sel">
              <option value="">{{ pay.listLoading ? 'Đang tải…' : (pay.sheets.length ? '— chọn bảng lương —' : 'Chưa có bảng lương nào đã ghi sổ') }}</option>
              <option v-for="d in pay.sheets" :key="d.name" :value="d.name">{{ sheetLabel(d) }}</option>
            </select>
          </label>

          <!-- Đang tải trạng thái -->
          <div v-if="pay.statusLoading" style="padding:26px 16px;text-align:center;color:var(--faint);font-size:12.5px">Đang tải trạng thái thanh toán…</div>

          <!-- Lỗi tải trạng thái -->
          <div v-else-if="pay.statusError" style="padding:20px 16px;text-align:center">
            <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được trạng thái</div>
            <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ pay.statusError }}</div>
          </div>

          <!-- Chi tiết + hành động -->
          <template v-else-if="st">
            <!-- Các khoản: thực lĩnh / bảo hiểm / (KPCĐ nếu có) / TNCN -->
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px">
              <div style="border:1px solid var(--border);border-radius:9px;padding:10px 12px;background:var(--surface2)">
                <div style="font-size:11px;color:var(--muted)">Tổng thực lĩnh (Nợ 334)</div>
                <div style="font-size:16px;font-weight:600;font-variant-numeric:tabular-nums;margin-top:3px;color:var(--primary)">{{ fmt(st.total_net) }}</div>
                <div style="font-size:11px;margin-top:4px" :style="{ color: st.salary_paid ? 'var(--success)' : 'var(--faint)' }">{{ st.salary_paid ? '✓ Đã chi' + (st.salary_je ? ' · ' + st.salary_je : '') : 'Chưa chi' }}</div>
              </div>
              <div style="border:1px solid var(--border);border-radius:9px;padding:10px 12px;background:var(--surface2)">
                <div style="font-size:11px;color:var(--muted)">Bảo hiểm phải nộp (Nợ 3383/3384/3386)</div>
                <div style="font-size:16px;font-weight:600;font-variant-numeric:tabular-nums;margin-top:3px">{{ fmt(st.total_insurance) }}</div>
                <div style="font-size:10.5px;color:var(--faint);margin-top:3px;line-height:1.5">BHXH {{ fmt(st.fund_bhxh) }} · BHYT {{ fmt(st.fund_bhyt) }} · BHTN {{ fmt(st.fund_bhtn) }}</div>
                <div style="font-size:11px;margin-top:4px" :style="{ color: st.insurance_paid ? 'var(--success)' : 'var(--faint)' }">{{ st.insurance_paid ? '✓ Đã nộp' + (st.insurance_je ? ' · ' + st.insurance_je : '') : 'Chưa nộp' }}</div>
              </div>
              <div v-if="Number(st.total_kpcd) > 0" style="border:1px solid var(--border);border-radius:9px;padding:10px 12px;background:var(--surface2)">
                <div style="font-size:11px;color:var(--muted)">KPCĐ phải nộp (Nợ 3382)</div>
                <div style="font-size:16px;font-weight:600;font-variant-numeric:tabular-nums;margin-top:3px">{{ fmt(st.total_kpcd) }}</div>
                <div style="font-size:10.5px;color:var(--faint);margin-top:3px;line-height:1.5">Kinh phí công đoàn — phần DN đóng</div>
                <div style="font-size:11px;margin-top:4px" :style="{ color: st.kpcd_paid ? 'var(--success)' : 'var(--faint)' }">{{ st.kpcd_paid ? '✓ Đã nộp' + (st.kpcd_je ? ' · ' + st.kpcd_je : '') : 'Chưa nộp' }}</div>
              </div>
              <div style="border:1px solid var(--border);border-radius:9px;padding:10px 12px;background:var(--surface2)">
                <div style="font-size:11px;color:var(--muted)">Thuế TNCN (Nợ 3335)</div>
                <div style="font-size:16px;font-weight:600;font-variant-numeric:tabular-nums;margin-top:3px">{{ fmt(st.total_pit) }}</div>
                <div style="font-size:11px;margin-top:4px" :style="{ color: st.pit_paid ? 'var(--success)' : 'var(--faint)' }">{{ st.pit_paid ? '✓ Đã nộp' + (st.pit_je ? ' · ' + st.pit_je : '') : 'Chưa nộp' }}</div>
              </div>
            </div>

            <!-- TK chi tiền 111/112 + ngày nộp thực tế -->
            <div style="display:grid;grid-template-columns:1fr 160px;gap:10px;margin-bottom:14px">
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tài khoản chi tiền (111 tiền mặt / 112 ngân hàng)</span>
                <select v-model="pay.paidFrom" :disabled="!anyPending" :style="sel">
                  <option v-if="!pay.cashAccounts.length" value="">Không có TK tiền 111/112</option>
                  <option v-for="a in pay.cashAccounts" :key="a.name" :value="a.name">{{ accLabel(a) }}</option>
                </select>
              </label>
              <label style="display:block">
                <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày nộp thực tế</span>
                <input type="date" v-model="pay.payDate" :disabled="!anyPending" :style="sel" />
              </label>
            </div>

            <!-- Nút hành động -->
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button
                class="h-prim"
                @click="onPaySalary"
                :disabled="!!pay.paying || st.salary_paid || Number(st.total_net) <= 0 || !pay.paidFrom"
                style="height:34px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer"
              >{{ pay.paying === 'salary' ? 'Đang chi…' : 'Chi trả lương' }}</button>
              <button
                class="h-bd"
                @click="onPayStatutory('insurance')"
                :disabled="!!pay.paying || st.insurance_paid || Number(st.total_insurance) <= 0 || !pay.paidFrom"
                style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer"
              >{{ pay.paying === 'insurance' ? 'Đang nộp…' : 'Nộp bảo hiểm' }}</button>
              <button
                v-if="Number(st.total_kpcd) > 0"
                class="h-bd"
                @click="onPayStatutory('kpcd')"
                :disabled="!!pay.paying || st.kpcd_paid || Number(st.total_kpcd) <= 0 || !pay.paidFrom"
                style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer"
              >{{ pay.paying === 'kpcd' ? 'Đang nộp…' : 'Nộp KPCĐ' }}</button>
              <button
                class="h-bd"
                @click="onPayStatutory('pit')"
                :disabled="!!pay.paying || st.pit_paid || Number(st.total_pit) <= 0 || !pay.paidFrom"
                style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer"
              >{{ pay.paying === 'pit' ? 'Đang nộp…' : 'Nộp TNCN' }}</button>
            </div>
            <div style="font-size:11.5px;color:var(--faint);line-height:1.6;margin-top:12px">
              Chi lương: Nợ 334 từng nhân viên / Có 111|112 = tổng thực lĩnh · Nộp bảo hiểm: Nợ 3383/3384/3386 (BHXH/BHYT/BHTN, DN + NV) / Có TK tiền · Nộp KPCĐ: Nợ 3382 (kinh phí công đoàn, phần DN) / Có TK tiền · Nộp TNCN: Nợ 3335 / Có TK tiền. Mỗi khoản chỉ chi/nộp 1 lần, ghi theo ngày nộp thực tế.
            </div>
          </template>

          <!-- Chưa chọn bảng nào -->
          <div v-else-if="!pay.statusLoading" style="display:grid;place-items:center;padding:30px 16px">
            <div style="text-align:center;max-width:340px;color:var(--faint)">
              <div style="font-size:12.5px;font-weight:600;color:var(--muted)">Chọn 1 bảng lương đã ghi sổ ở trên</div>
              <div style="font-size:12px;line-height:1.6;margin-top:5px">Hệ thống hiện tổng thực lĩnh / bảo hiểm / TNCN và trạng thái đã chi từng khoản để bạn chi trả.</div>
            </div>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closePaySalary" :disabled="!!pay.paying" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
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
