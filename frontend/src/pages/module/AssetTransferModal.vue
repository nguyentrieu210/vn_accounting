<script setup>
// AssetTransferModal — WIRE THẬT điều chuyển TSCĐ (MISA "Điều chuyển tài sản").
// Chọn địa điểm / bộ phận / cost center ĐÍCH + ngày điều chuyển. Gọi
// vn_accounting.api.asset_ccdc.transfer_asset:
//   - đổi ĐỊA ĐIỂM → tạo Asset Movement (purpose 'Transfer', submit) cập nhật Asset.location
//   - đổi BỘ PHẬN / COST CENTER → db_set trên Asset + ghi comment
// Điều chuyển KHÔNG sinh bút toán tài chính (chỉ đổi thông tin quản lý). Toast kết quả THẬT.
import { computed } from 'vue'
import { as, closeTransfer, doTransfer } from './assetStore.js'

// Ít nhất 1 đích được chọn mới cho lưu
const canSave = computed(
  () =>
    !as.transferSaving &&
    !as.transferDefLoading &&
    (as.transferToLocation || as.transferToDepartment || as.transferToCostCenter)
)
</script>

<template>
  <div
    v-if="as.transferOpen"
    style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeTransfer"
  >
    <div style="width:480px;max-width:calc(100vw - 40px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);animation:popIn .15s ease">
      <!-- Header -->
      <div style="padding:16px 18px;border-bottom:1px solid var(--border)">
        <div style="font-size:15px;font-weight:600">Điều chuyển tài sản cố định</div>
        <div style="font-size:12px;color:var(--faint);margin-top:2px">{{ as.transferAsset }} — {{ as.transferAssetName }}</div>
      </div>

      <!-- Body -->
      <div style="padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="as.transferDefError" style="font-size:12px;color:var(--danger);margin-bottom:12px">{{ as.transferDefError }}</div>

        <!-- Ngày điều chuyển -->
        <label style="display:block;margin-bottom:12px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày điều chuyển</span>
          <input v-model="as.transferDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
        </label>

        <!-- Địa điểm đích -->
        <label style="display:block;margin-bottom:12px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Địa điểm đích (Location)</span>
          <select v-model="as.transferToLocation" :disabled="as.transferDefLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            <option value="">— Giữ nguyên —</option>
            <option v-for="l in as.transferLocations" :key="l.name" :value="l.name">{{ l.name }}</option>
          </select>
        </label>

        <!-- Bộ phận đích -->
        <label style="display:block;margin-bottom:12px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Bộ phận sử dụng đích (Department)</span>
          <select v-model="as.transferToDepartment" :disabled="as.transferDefLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            <option value="">— Giữ nguyên —</option>
            <option v-for="d in as.transferDepartments" :key="d.name" :value="d.name">{{ d.name }}</option>
          </select>
        </label>

        <!-- Cost center đích -->
        <label style="display:block;margin-bottom:12px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Cost center đích</span>
          <select v-model="as.transferToCostCenter" :disabled="as.transferDefLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            <option value="">— Giữ nguyên —</option>
            <option v-for="c in as.transferCostCenters" :key="c.name" :value="c.name">{{ c.name }}</option>
          </select>
        </label>

        <div style="font-size:11.5px;color:var(--faint);line-height:1.6">Điều chuyển chỉ đổi thông tin quản lý (địa điểm / bộ phận / cost center), <b>không sinh bút toán tài chính</b>. Đổi địa điểm sẽ tạo phiếu điều chuyển (Asset Movement) để lưu vết.</div>
      </div>

      <!-- Footer -->
      <div style="display:flex;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
        <button class="tf-ghost" @click="closeTransfer" :disabled="as.transferSaving">Đóng</button>
        <button class="tf-cta" @click="doTransfer" :disabled="!canSave">{{ as.transferSaving ? 'Đang điều chuyển…' : 'Điều chuyển' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tf-cta{height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.tf-cta:hover{background:var(--primary-h)}
.tf-cta:disabled{opacity:.55;cursor:not-allowed}
.tf-ghost{height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.tf-ghost:hover{border-color:var(--border2)}
.tf-ghost:disabled{opacity:.55;cursor:not-allowed}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
@keyframes popIn{from{opacity:0;transform:translateY(6px) scale(.98)}to{opacity:1;transform:none}}
</style>
