<script setup>
// Tab "Hóa đơn đầu vào" — port pixel-faithful từ design dòng 2147-2186
// Khối trái: khai tay HĐĐT đầu vào (ghi vào custom field Purchase Invoice khi Cất).
// Khối phải: "Đối chiếu với dữ liệu CQT" — CHƯA có hạ tầng tra cứu CQT online:
//   nút Tra cứu DISABLED + tooltip, panel hiển thị trạng thái THẬT "Chưa kết nối"
//   (KHÔNG dựng kết quả đối chiếu giả).
const props = defineProps({ form: { type: Object, required: true } })
</script>

<template>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px;align-items:start">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px">
        <span style="font-size:13px;font-weight:600">Hóa đơn đầu vào — nhập tay</span>
        <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-size:10.5px;font-weight:700;letter-spacing:.05em">HĐ ĐẦU VÀO</span>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px">
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mẫu số</label><input v-model="form.hdMauSo" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ký hiệu</label><input v-model="form.hdKyHieu" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Số hóa đơn</label><input v-model="form.hdSo" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-weight:600;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 2fr;gap:12px;margin-top:12px">
        <div><label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Ngày hóa đơn</label><input v-model="form.hdNgay" class="bh-input" style="width:100%;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums"></div>
        <div>
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:5px">Mã tra cứu HĐĐT</label>
          <div style="display:flex;gap:6px">
            <input v-model="form.hdMaTC" class="bh-input" style="flex:1;min-width:0;height:32px;border:1px solid var(--border);border-radius:7px;padding:0 9px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;font-variant-numeric:tabular-nums">
            <!-- Tra cứu CQT online: chưa có hạ tầng -> DISABLED + tooltip thật -->
            <button disabled title="Chưa kết nối cổng tra cứu HĐĐT của CQT" style="height:32px;padding:0 12px;flex:none;border:1px solid var(--border2);border-radius:7px;background:var(--surface2);color:var(--faint);font-size:12px;font-weight:600;cursor:not-allowed;white-space:nowrap">Tra cứu</button>
          </div>
        </div>
      </div>
      <div style="font-size:11px;color:var(--faint);margin-top:10px;line-height:1.5">Tra cứu trên Cổng hóa đơn điện tử <span style="color:var(--primary)">hoadondientu.gdt.gov.vn</span> — đối chiếu với dữ liệu CQT trước khi ghi nhận thuế đầu vào.</div>
    </div>
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)">
      <div style="font-size:13px;font-weight:600;margin-bottom:12px">Đối chiếu với dữ liệu CQT</div>
      <!-- Chưa kết nối cổng CQT: trạng thái THẬT, không dựng kết quả đối chiếu giả -->
      <div style="display:flex;flex-direction:column;align-items:center;text-align:center;gap:8px;padding:26px 12px;border:1px dashed var(--border2);border-radius:9px">
        <svg viewBox="0 0 20 20" width="26" height="26" fill="none" stroke="var(--faint)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V6.5a4 4 0 018 0V9M5 9h10v7.5H5z"></path></svg>
        <div style="font-size:12.5px;font-weight:600;color:var(--text)">Chưa kết nối cổng tra cứu CQT</div>
        <div style="font-size:11.5px;color:var(--muted);line-height:1.5;max-width:280px">Đối chiếu tự động hóa đơn đầu vào với dữ liệu cơ quan thuế cần tích hợp cổng HĐĐT — sẽ mở khi kết nối nhà cung cấp dịch vụ tra cứu.</div>
      </div>
      <div style="font-size:11px;color:var(--faint);margin-top:12px;line-height:1.5">Khi có kết nối: đối chiếu tự động lúc nhập Mã tra cứu — chặn rủi ro kê khai hóa đơn không hợp lệ, NCC bỏ trốn.</div>
    </div>
  </div>
</template>

<style scoped>
.bh-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-ring); }
</style>
