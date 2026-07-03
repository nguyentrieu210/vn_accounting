<script setup>
// AssetSellModal — WIRE THẬT nhượng bán TSCĐ (MISA "Ghi giảm — nhượng bán").
// Chọn khách hàng + giá bán + ngày bán. Gọi vn_accounting.api.asset_ccdc.sell_asset:
//   - tạo Sales Invoice bán tài sản (luồng chuẩn ERPNext: item is_fixed_asset + asset)
//     → tự trích nốt khấu hao đến ngày bán, GL ghi giảm, Asset → Sold;
//   - sinh thêm bút toán kết chuyển Nợ 811 / Có 711 = giá bán → tổng hợp đúng
//     định khoản VN: Nợ 131 / Có 711 (giá bán) + Nợ 214, Nợ 811 (GTCL) / Có 211.
// Toast kết quả THẬT (số hóa đơn + số bút toán).
import { computed } from 'vue'
import { fmt } from '../../lib/format.js'
import { as, closeSell, doSell } from './assetStore.js'

const canSave = computed(
  () =>
    !as.sellSaving &&
    !as.sellDefLoading &&
    !!as.sellCustomer &&
    Number(as.sellAmount) > 0
)
</script>

<template>
  <div
    v-if="as.sellOpen"
    style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center;animation:fadeIn .12s ease"
    @click.self="closeSell"
  >
    <div style="width:480px;max-width:calc(100vw - 40px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);animation:popIn .15s ease">
      <!-- Header -->
      <div style="padding:16px 18px;border-bottom:1px solid var(--border)">
        <div style="font-size:15px;font-weight:600">Nhượng bán tài sản cố định</div>
        <div style="font-size:12px;color:var(--faint);margin-top:2px">{{ as.sellAsset }} — {{ as.sellAssetName }}</div>
      </div>

      <!-- Body -->
      <div style="padding:16px 18px">
        <!-- Lỗi tải danh mục -->
        <div v-if="as.sellDefError" style="font-size:12px;color:var(--danger);margin-bottom:12px">{{ as.sellDefError }}</div>

        <!-- Giá trị còn lại tham khảo -->
        <div style="font-size:12px;color:var(--muted);margin-bottom:12px">Giá trị còn lại hiện tại: <b style="color:var(--text)">{{ fmt(as.sellBookValue) }}</b></div>

        <!-- Khách hàng mua -->
        <label style="display:block;margin-bottom:12px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Khách hàng mua (Customer)</span>
          <select v-model="as.sellCustomer" :disabled="as.sellDefLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            <option value="">{{ as.sellDefLoading ? 'Đang tải…' : '— Chọn khách hàng —' }}</option>
            <option v-for="c in as.sellCustomers" :key="c.name" :value="c.name">{{ c.customer_name && c.customer_name !== c.name ? (c.customer_name + ' (' + c.name + ')') : c.name }}</option>
          </select>
        </label>

        <!-- Giá bán · ngày bán -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Giá bán (chưa thuế)</span>
            <input v-model.number="as.sellAmount" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none;text-align:right">
          </label>
          <label style="display:block">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày bán</span>
            <input v-model="as.sellDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
        </div>

        <!-- TK thu nhập 711 -->
        <label style="display:block;margin-bottom:12px">
          <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">TK thu nhập khác (711)</span>
          <select v-model="as.sellIncomeAccount" :disabled="as.sellDefLoading" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            <option v-if="!as.sellIncomeAccounts.length" value="">Không có TK 711</option>
            <option v-for="a2 in as.sellIncomeAccounts" :key="a2.name" :value="a2.name">{{ a2.account_number }} — {{ a2.account_name }}</option>
          </select>
        </label>

        <div style="font-size:11.5px;color:var(--faint);line-height:1.6">Hệ thống sẽ tạo <b>hóa đơn bán tài sản</b> (trích nốt khấu hao đến ngày bán, chuyển trạng thái "Đã bán") và <b>bút toán kết chuyển</b>. Định khoản tổng hợp: Nợ 131 / Có 711 (giá bán) + Nợ 214, Nợ 811 (giá trị còn lại) / Có 211 (nguyên giá). Giá bán chưa gồm thuế GTGT — hóa đơn GTGT đầu ra lập ở phân hệ bán hàng.</div>
      </div>

      <!-- Footer -->
      <div style="display:flex;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
        <button class="sl-ghost" @click="closeSell" :disabled="as.sellSaving">Đóng</button>
        <button class="sl-cta" @click="doSell" :disabled="!canSave">{{ as.sellSaving ? 'Đang nhượng bán…' : 'Nhượng bán' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sl-cta{height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.sl-cta:hover{background:var(--primary-h)}
.sl-cta:disabled{opacity:.55;cursor:not-allowed}
.sl-ghost{height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.sl-ghost:hover{border-color:var(--border2)}
.sl-ghost:disabled{opacity:.55;cursor:not-allowed}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
@keyframes popIn{from{opacity:0;transform:translateY(6px) scale(.98)}to{opacity:1;transform:none}}
</style>
