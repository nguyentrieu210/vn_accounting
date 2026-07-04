<script setup>
// AssemblyModal — phiếu Lắp ráp / Tháo dỡ (Stock Entry Repack) + Lệnh sản xuất
// giản đơn (Stock Entry Manufacture): chọn thành phẩm + kho, kê dòng linh kiện/NVL,
// ghi sổ ngay (backend vn_accounting.api.stock.create_assembly_entry /
// create_manufacture_entry — xuất + nhập đồng thời trên MỘT chứng từ).
import { computed } from 'vue'
import { asb, asbMeta, closeAssembly, saveAssembly, addAsbRow, delAsbRow } from './assemblyStore.js'

const emit = defineEmits(['saved'])
const canSave = computed(() => !asb.saving && !asb.defLoading && !asb.defError)
function onSave() {
  saveAssembly(() => emit('saved'))
}
function itemLabel(it) {
  return it.item_code + (it.item_name && it.item_name !== it.item_code ? ' — ' + it.item_name : '')
}
</script>

<template>
  <div v-if="asb.open" style="position:fixed;inset:0;z-index:120;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeAssembly">
    <div style="width:860px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg);display:flex;flex-direction:column">
      <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)">
        <div style="flex:1">
          <div style="font-size:15px;font-weight:600">Phiếu {{ asbMeta.title.toLowerCase() }}</div>
          <div style="font-size:11.5px;color:var(--faint);margin-top:1px">{{ asbMeta.hint }}</div>
        </div>
        <button class="ab-x" @click="closeAssembly" style="width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
      </div>

      <div style="flex:1;overflow:auto;padding:16px 18px">
        <div v-if="asb.defError" style="padding:20px;text-align:center;color:var(--danger);font-size:12.5px">{{ asb.defError }}</div>
        <div v-else-if="asb.defLoading" style="padding:26px;text-align:center;color:var(--muted);font-size:12.5px">Đang tải danh mục kho / hàng hóa…</div>
        <template v-else>
          <!-- Thành phẩm -->
          <div style="font-size:12px;font-weight:600;color:var(--muted);margin-bottom:8px">{{ asbMeta.targetLabel }}</div>
          <div style="display:flex;align-items:flex-end;gap:12px;margin-bottom:16px;flex-wrap:wrap">
            <label style="display:block;flex:1;min-width:240px">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Mặt hàng</span>
              <select v-model="asb.targetItem" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option value="">— Chọn mặt hàng —</option>
                <option v-for="it in asb.items" :key="it.item_code" :value="it.item_code">{{ itemLabel(it) }}</option>
              </select>
            </label>
            <label style="display:block;width:110px">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Số lượng</span>
              <input v-model.number="asb.targetQty" type="number" min="0" step="any" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;text-align:right;font-family:inherit;outline:none">
            </label>
            <label style="display:block;min-width:200px">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Kho thành phẩm</span>
              <select v-model="asb.targetWarehouse" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
                <option v-for="w in asb.warehouses" :key="w.name" :value="w.name">{{ w.name }}</option>
              </select>
            </label>
            <label style="display:block">
              <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày chứng từ</span>
              <input v-model="asb.postingDate" type="date" style="height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
            </label>
          </div>

          <!-- Linh kiện / NVL -->
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
            <div style="font-size:12px;font-weight:600;color:var(--muted);flex:1">{{ asbMeta.compLabel }}</div>
            <button class="ab-ghost" @click="addAsbRow" style="height:26px;padding:0 10px;font-size:11.5px">+ Thêm dòng</button>
          </div>
          <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
            <thead>
              <tr>
                <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border)">Mặt hàng</th>
                <th style="text-align:right;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:110px">Số lượng</th>
                <th style="text-align:left;padding:7px 10px;font-size:11px;color:var(--muted);border-bottom:1px solid var(--border);width:220px">Kho</th>
                <th style="border-bottom:1px solid var(--border);width:40px"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(r, i) in asb.rows" :key="i">
                <td style="padding:4px 10px;border-bottom:1px solid var(--border)">
                  <select v-model="r.item_code" style="width:100%;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                    <option value="">— Chọn mặt hàng —</option>
                    <option v-for="it in asb.items" :key="it.item_code" :value="it.item_code">{{ itemLabel(it) }}</option>
                  </select>
                </td>
                <td style="padding:4px 10px;border-bottom:1px solid var(--border)">
                  <input v-model.number="r.qty" type="number" min="0" step="any" style="width:100%;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;text-align:right;outline:none">
                </td>
                <td style="padding:4px 10px;border-bottom:1px solid var(--border)">
                  <select v-model="r.warehouse" style="width:100%;height:28px;padding:0 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit;outline:none">
                    <option value="">— Chọn kho —</option>
                    <option v-for="w in asb.warehouses" :key="w.name" :value="w.name">{{ w.name }}</option>
                  </select>
                </td>
                <td style="padding:4px 6px;border-bottom:1px solid var(--border);text-align:center">
                  <button class="ab-x" @click="delAsbRow(i)" title="Xóa dòng" style="width:26px;height:26px;border:none;border-radius:6px;background:transparent;color:var(--faint);cursor:pointer">✕</button>
                </td>
              </tr>
            </tbody>
          </table>
        </template>
      </div>

      <div style="display:flex;align-items:center;gap:8px;padding:12px 18px;border-top:1px solid var(--border)">
        <span style="flex:1;font-size:11.5px;color:var(--faint)">Ghi sổ tạo Stock Entry {{ asbMeta.purpose }} — tồn kho cập nhật ngay sau khi cất</span>
        <button class="ab-bd" @click="closeAssembly" :disabled="asb.saving">Đóng</button>
        <button class="ab-prim" @click="onSave" :disabled="!canSave">{{ asb.saving ? 'Đang ghi sổ…' : 'Cất và ghi sổ' }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ab-ghost{border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-weight:500;cursor:pointer;font-family:inherit}
.ab-ghost:hover{border-color:var(--border2)}
.ab-prim{height:34px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.ab-prim:hover{background:var(--primary-h)}
.ab-prim:disabled,.ab-bd:disabled{opacity:.55;cursor:not-allowed}
.ab-bd{height:34px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.ab-bd:hover{border-color:var(--border2)}
.ab-x:hover{background:var(--gray-soft)}
</style>
