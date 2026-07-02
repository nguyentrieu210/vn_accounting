<template>
  <!-- Bước 3: Kiểm tra — port từ design (dòng 1762-1791). Lỗi thật theo từng dòng từ validate_rows.
       Backend kiểm tra trên file đã tải lên; sửa trong file Excel gốc rồi tải lại ở bước 1. -->
  <div>
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <span style="display:inline-flex;align-items:center;gap:7px;height:30px;padding:0 12px;border-radius:99px;background:var(--success-soft);color:var(--success);font-size:12.5px;font-weight:600"><span style="width:7px;height:7px;border-radius:99px;background:currentColor"></span>{{ okN }} dòng hợp lệ</span>
      <span :style="{ background: errN ? 'var(--danger-soft)' : 'var(--gray-soft)', color: errN ? 'var(--danger)' : 'var(--muted)' }" style="display:inline-flex;align-items:center;gap:7px;height:30px;padding:0 12px;border-radius:99px;font-size:12.5px;font-weight:600"><span style="width:7px;height:7px;border-radius:99px;background:currentColor"></span>{{ errN }} dòng lỗi</span>
      <span style="font-size:12px;color:var(--faint)">Tổng {{ total }} dòng · lỗi đọc từ máy chủ theo từng dòng — sửa trong file Excel gốc rồi tải lại ở bước 1</span>
    </div>

    <!-- Không có lỗi -->
    <div v-if="!rows.length" style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:28px 16px;text-align:center">
      <div style="width:46px;height:46px;border-radius:12px;background:var(--success-soft);color:var(--success);display:grid;place-items:center;margin:0 auto 12px"><svg viewBox="0 0 20 20" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10.5l4 4 8-9"></path></svg></div>
      <div style="font-size:13px;font-weight:600">Toàn bộ {{ total }} dòng hợp lệ — sẵn sàng nhập</div>
      <div style="font-size:12px;color:var(--faint);margin-top:4px">Bấm “Nhập dữ liệu” ở dưới để ghi vào hệ thống.</div>
    </div>

    <!-- Lưới lỗi thật -->
    <div v-else style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
        <thead>
          <tr>
            <th style="padding:7px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);width:90px">Dòng</th>
            <th style="padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Lỗi phát hiện</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.row" style="background:var(--danger-soft)">
            <td style="padding:8px 16px;border-bottom:1px solid var(--border);color:var(--danger);font-weight:600;font-variant-numeric:tabular-nums">#{{ r.row }}</td>
            <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--text);font-size:12px;line-height:1.5">{{ r.msg }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
defineProps({
  total: { type: Number, default: 0 },
  okN: { type: Number, default: 0 },
  errN: { type: Number, default: 0 },
  rows: { type: Array, default: () => [] } // [{row, msg}] — lỗi thật từ validate_rows
})
</script>
