<script setup>
// AssetFormModal — WIRE THẬT ghi tăng TSCĐ (ERPNext Asset).
// Nhập asset_name, asset_category, gross_purchase_amount/purchase_amount,
// available_for_use_date; is_existing_asset=1, company. Cất (insert) / Cất và ghi sổ (submit).
// Trạng thái loading/error THẬT, toast kết quả THẬT.
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { as, closeAsset, saveAsset } from './assetStore.js'

const canSave = computed(() => !as.saving && !as.defLoading && !as.defError)
</script>

<template>
  <div
    v-if="as.open"
    style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeAsset"
  >
    <div style="width:680px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column;animation:popIn .15s ease">
      <!-- Header -->
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="width:32px;height:32px;border-radius:9px;background:var(--primary-soft, var(--surface2));color:var(--primary);display:grid;place-items:center;flex:none">
          <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 16.5h14M5 16.5V8l5-3.5L15 8v8.5M8.5 16.5v-4h3v4"></path></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Ghi tăng TSCĐ — tài sản cố định (TK 211)</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">Cất nháp rồi ghi sổ · khấu hao tự động sinh hàng tháng</div>
        </div>
        <button class="h-grayt" @click="closeAsset" title="Đóng (Esc)" style="display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
      </div>

      <!-- Body -->
      <div style="flex:1;overflow:auto;padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="as.defError" style="padding:26px 16px;text-align:center">
          <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh mục nhóm tài sản</div>
          <div style="font-size:12px;color:var(--faint);margin-top:4px">{{ as.defError }}</div>
        </div>

        <template v-else>
          <!-- Tên tài sản -->
          <div style="margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tên tài sản</span>
              <input v-model="as.assetName" type="text" placeholder="VD: Xe nâng điện Toyota 2.5 tấn" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <!-- Nhóm tài sản · nguyên giá -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Nhóm tài sản (Asset Category)</span>
              <select v-model="as.assetCategory" :disabled="as.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="as.defLoading" value="">Đang tải…</option>
                <option v-else-if="!as.categories.length" value="">Không có nhóm tài sản</option>
                <option v-for="c in as.categories" :key="c.name" :value="c.name">{{ c.name }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Nguyên giá (mua vào)</span>
              <input v-model.number="as.purchaseAmount" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
            </label>
          </div>

          <!-- Hàng hóa TSCĐ (Item) · địa điểm (Location) -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Hàng hóa TSCĐ (Item)</span>
              <select v-model="as.itemCode" :disabled="as.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="as.defLoading" value="">Đang tải…</option>
                <option v-else-if="!as.items.length" value="">Không có hàng hóa TSCĐ</option>
                <option v-for="it in as.items" :key="it.name" :value="it.name">{{ it.item_name ? (it.name + ' — ' + it.item_name) : it.name }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Địa điểm (Location)</span>
              <select v-model="as.location" :disabled="as.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-if="as.defLoading" value="">Đang tải…</option>
                <option v-else-if="!as.locations.length" value="">Không có địa điểm</option>
                <option v-for="l in as.locations" :key="l.name" :value="l.name">{{ l.name }}</option>
              </select>
            </label>
          </div>

          <!-- Đơn vị sử dụng: bộ phận (Department) · cost center -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Bộ phận sử dụng (Department)</span>
              <select v-model="as.department" :disabled="as.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option value="">— Không chọn —</option>
                <option v-for="d in as.departments" :key="d.name" :value="d.name">{{ d.name }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Đơn vị sử dụng (Cost center)</span>
              <select v-model="as.costCenter" :disabled="as.defLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option value="">— Không chọn —</option>
                <option v-for="c in as.costCenters" :key="c.name" :value="c.name">{{ c.name }}</option>
              </select>
            </label>
          </div>

          <!-- Ngày đưa vào sử dụng -->
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày đưa vào sử dụng</span>
              <input v-model="as.availableForUseDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
            <div style="display:flex;align-items:flex-end;padding-bottom:2px">
              <span style="font-size:11.5px;color:var(--faint);line-height:1.5">Tài sản hiện có (is_existing_asset) — không sinh bút toán mua, chỉ theo dõi & khấu hao.</span>
            </div>
          </div>

          <!-- Khấu hao (Asset Finance Book) -->
          <div style="margin-top:16px;border-top:1px dashed var(--border);padding-top:14px">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-bottom:12px">
              <input v-model="as.calcDep" type="checkbox" style="width:15px;height:15px;accent-color:var(--primary)">
              <span style="font-size:13px;font-weight:600">Tính khấu hao (sinh lịch khấu hao tự động)</span>
            </label>
            <template v-if="as.calcDep">
              <div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:12px;margin-bottom:12px">
                <label style="display:block">
                  <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số kỳ khấu hao</span>
                  <input v-model.number="as.depMonths" type="number" min="1" step="1" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
                </label>
                <label style="display:block">
                  <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Tần suất (tháng/kỳ)</span>
                  <input v-model.number="as.depFrequency" type="number" min="1" step="1" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
                </label>
                <label style="display:block">
                  <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày bắt đầu KH</span>
                  <input v-model="as.depStartDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                </label>
                <label style="display:block">
                  <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Phương pháp</span>
                  <select v-model="as.depMethod" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                    <option value="Straight Line">Đường thẳng</option>
                    <option value="Written Down Value">Số dư giảm dần</option>
                  </select>
                </label>
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
                <label style="display:block">
                  <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Hao mòn lũy kế đầu kỳ (nếu đã dùng)</span>
                  <input v-model.number="as.openingAccumDep" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
                </label>
                <label style="display:block">
                  <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số kỳ đã trích</span>
                  <input v-model.number="as.bookedDeps" type="number" min="0" step="1" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
                </label>
              </div>
            </template>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <div style="flex:1"></div>
        <button class="h-bd" @click="closeAsset" :disabled="as.saving" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer">Đóng</button>
        <button class="h-bd" @click="saveAsset(false)" :disabled="!canSave" style="height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:600;cursor:pointer">{{ as.saving ? 'Đang cất…' : 'Cất nháp' }}</button>
        <button class="h-prim" @click="saveAsset(true)" :disabled="!canSave" style="height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ as.saving ? 'Đang xử lý…' : 'Cất và ghi sổ' }}</button>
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
