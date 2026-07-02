<script setup>
// Tab "Phiếu nhập" — port pixel-faithful từ design dòng 2110-2145
// Hàng đồng bộ tự động từ tab Chứng từ mua hàng (form.rows).
// Nhập kho tại ĐƠN GIÁ MUA của từng dòng (giá trị nhập TK 156 = SL * đơn giá) —
// dùng trực tiếp số dòng người dùng nhập. Kho nhận = kho thật của công ty.
import { computed } from 'vue'
import { fmt } from './purchaseUtils.js'

const props = defineProps({ form: { type: Object, required: true } })

const nhapRows = computed(() =>
  props.form.rows
    .filter((r) => r.ma && r.ma.trim())
    .map((r) => ({
      ma: r.ma.trim(),
      ten: r.ten,
      kho: r.kho,
      sl: fmt(r.sl),
      gia: fmt(r.gia),
      tt: fmt(r.sl * r.gia)
    }))
)
</script>

<template>
  <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
    <div style="display:grid;grid-template-columns:170px 1fr 190px;gap:12px">
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Số phiếu nhập</label><input v-model="form.soPhieuNhap" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Kho nhận hàng</label><input :value="form.khoNhap || '— Chưa có kho —'" readonly style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface2);color:var(--text);outline:none"></div>
      <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày nhập kho</label><input v-model="form.ngayNhap" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
    </div>
    <div style="display:flex;align-items:center;gap:7px;margin-top:12px;padding:8px 11px;background:var(--primary-soft);border-radius:8px;font-size:12px;color:var(--primary)">
      <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 9v5M10 6.2v.1M10 17.5a7.5 7.5 0 110-15 7.5 7.5 0 010 15"></path></svg>
      Danh sách hàng đồng bộ từ tab Chứng từ mua hàng — mẫu in phiếu nhập kho 01-VT
    </div>
    <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:13px;margin-top:12px">
      <thead><tr>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Mã hàng</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Tên hàng</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Kho</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">SL nhập</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Đơn giá</th>
        <th style="padding:6px 10px;background:var(--surface2);border-bottom:1px solid var(--border);border-top:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted)">Giá trị nhập kho (TK 156)</th>
      </tr></thead>
      <tbody>
        <tr v-if="!nhapRows.length">
          <td colspan="6" style="padding:28px 10px;text-align:center;color:var(--muted);font-size:12.5px">Chưa có dòng hàng nào — nhập mã hàng ở tab Chứng từ mua hàng để lập phiếu nhập kho</td>
        </tr>
        <tr v-for="(r, i) in nhapRows" :key="i">
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-size:12.5px;font-variant-numeric:tabular-nums">{{ r.ma }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border)">{{ r.ten }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);color:var(--muted);font-size:12.5px">{{ r.kho }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.sl }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ r.gia }}</td>
          <td style="padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ r.tt }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.bh-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
