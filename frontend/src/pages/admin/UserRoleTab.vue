<template>
  <!-- Tab 1 — Người dùng & vai trò (nhân bản MISA Quản lý người dùng và phân quyền) -->
  <div>
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px">
      <div style="flex:1;font-size:12.5px;color:var(--faint)">Quản lý tài khoản đăng nhập và bộ 16 vai trò nghiệp vụ (Vietnam *) — role hệ thống Frappe không sửa được tại đây</div>
      <button class="btn-ghost" :disabled="usersTab.loading" @click="loadUsers" style="height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;font-family:inherit">Tải lại</button>
      <button class="btn-primary" @click="openAddUser" style="height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer">+ Thêm người dùng</button>
    </div>

    <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
      <div v-if="usersTab.loading" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Đang tải danh sách người dùng…</div>
      <div v-else-if="usersTab.error" style="padding:24px 16px;text-align:center">
        <div style="font-size:12.5px;font-weight:600;color:var(--danger)">Không tải được danh sách người dùng</div>
        <div style="font-size:12px;color:var(--faint);margin-top:3px">{{ usersTab.error }}</div>
      </div>
      <div v-else-if="!usersTab.users.length" style="padding:24px 16px;text-align:center;font-size:12.5px;color:var(--faint)">Chưa có người dùng nào ngoài Administrator — bấm "Thêm người dùng"</div>
      <div v-else style="overflow-x:auto">
        <table style="width:100%;border-collapse:collapse;font-size:12.5px">
          <thead>
            <tr style="background:var(--surface2)">
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Họ tên</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Email</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Vai trò</th>
              <th style="text-align:left;padding:9px 14px;font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.03em">Trạng thái</th>
              <th style="padding:9px 14px"></th>
            </tr>
          </thead>
          <tbody>
            <template v-for="u in usersTab.users" :key="u.name">
              <tr style="border-top:1px solid var(--border)">
                <td style="padding:10px 14px;font-weight:500;white-space:nowrap">{{ u.full_name || '—' }}</td>
                <td style="padding:10px 14px;color:var(--muted);white-space:nowrap">{{ u.name }}</td>
                <td style="padding:10px 14px">
                  <span v-if="!u.roles.length && !u.system_roles.length" style="color:var(--faint)">Chưa gán vai trò</span>
                  <span v-for="r in u.roles" :key="r" style="display:inline-block;margin:1px 4px 1px 0;padding:2px 8px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-size:11px;font-weight:600">{{ roleVi(r) }}</span>
                  <span v-for="r in u.system_roles" :key="r" :title="'Role hệ thống — chỉ sửa được trong Frappe desk'" style="display:inline-block;margin:1px 4px 1px 0;padding:2px 8px;border-radius:99px;background:var(--gray-soft);color:var(--muted);font-size:11px;font-weight:600">{{ r }}</span>
                </td>
                <td style="padding:10px 14px;white-space:nowrap">
                  <span :style="{ background: u.enabled ? 'var(--success-soft)' : 'var(--danger-soft)', color: u.enabled ? 'var(--success)' : 'var(--danger)' }" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11px;font-weight:600"><span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ u.enabled ? 'Đang hoạt động' : 'Đã khóa' }}</span>
                </td>
                <td style="padding:10px 14px;white-space:nowrap;text-align:right">
                  <button class="btn-ghost" @click="openEditRoles(u)" style="height:26px;padding:0 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--muted);font-size:11.5px;font-weight:600;cursor:pointer;font-family:inherit;margin-right:6px">Vai trò</button>
                  <button class="btn-ghost" :disabled="usersTab.toggling === u.name" @click="toggleUser(u)" :style="{ color: u.enabled ? 'var(--danger)' : 'var(--success)' }" style="height:26px;padding:0 10px;border:1px solid var(--border);border-radius:6px;background:var(--surface);font-size:11.5px;font-weight:600;cursor:pointer;font-family:inherit">{{ usersTab.toggling === u.name ? 'Đang xử lý…' : u.enabled ? 'Khóa' : 'Mở khóa' }}</button>
                </td>
              </tr>
              <!-- Panel sửa vai trò inline dưới dòng user đang chọn -->
              <tr v-if="usersTab.editUser === u.name" style="border-top:1px dashed var(--border)">
                <td colspan="5" style="padding:12px 14px;background:var(--surface2)">
                  <div style="font-size:12px;font-weight:600;margin-bottom:8px">Vai trò nghiệp vụ của {{ u.full_name || u.name }}</div>
                  <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:5px 14px">
                    <label v-for="r in usersTab.availableRoles" :key="r" style="display:flex;align-items:center;gap:7px;font-size:12.5px;cursor:pointer">
                      <input type="checkbox" :checked="usersTab.editRoles.includes(r)" @change="toggleEditRole(r)" style="accent-color:var(--primary)">
                      <span>{{ roleVi(r) }} <span style="color:var(--faint);font-size:11px">({{ r }})</span></span>
                    </label>
                  </div>
                  <div style="display:flex;gap:8px;margin-top:10px">
                    <button class="btn-primary" :disabled="usersTab.saving" @click="saveUserRoles" style="height:28px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer">{{ usersTab.saving ? 'Đang ghi…' : 'Ghi vai trò' }}</button>
                    <button class="btn-ghost" @click="usersTab.editUser = ''" style="height:28px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:600;cursor:pointer;font-family:inherit">Đóng</button>
                  </div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Modal Thêm người dùng -->
    <div v-if="usersTab.addOpen" style="position:fixed;inset:0;background:rgba(15,23,42,.45);z-index:120;display:grid;place-items:center" @click.self="usersTab.addOpen = false">
      <div style="width:520px;max-width:calc(100vw - 40px);max-height:calc(100vh - 60px);overflow:auto;background:var(--surface);border-radius:12px;box-shadow:0 20px 50px rgba(0,0,0,.25);padding:18px 20px">
        <div style="font-size:15px;font-weight:600;letter-spacing:-.01em">Thêm người dùng</div>
        <div style="font-size:12px;color:var(--faint);margin-top:2px">Tài khoản System User — không gửi email chào mừng (site chưa cấu hình SMTP)</div>
        <div style="margin-top:14px">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Email đăng nhập *</label>
          <input v-model="usersTab.addEmail" type="email" placeholder="vd: ketoan@congty.vn" style="width:100%;height:34px;border:1px solid var(--border);border-radius:8px;padding:0 11px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;box-sizing:border-box">
        </div>
        <div style="margin-top:10px">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:4px">Họ tên *</label>
          <input v-model="usersTab.addFullName" placeholder="vd: Nguyễn Thị Kế Toán" style="width:100%;height:34px;border:1px solid var(--border);border-radius:8px;padding:0 11px;font-size:13px;font-family:inherit;background:var(--surface);color:var(--text);outline:none;box-sizing:border-box">
        </div>
        <div style="margin-top:12px">
          <label style="display:block;font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:6px">Vai trò nghiệp vụ</label>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:5px 14px">
            <label v-for="r in usersTab.availableRoles" :key="r" style="display:flex;align-items:center;gap:7px;font-size:12.5px;cursor:pointer">
              <input type="checkbox" :checked="usersTab.addRoles.includes(r)" @change="toggleAddRole(r)" style="accent-color:var(--primary)">
              <span>{{ roleVi(r) }}</span>
            </label>
          </div>
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px">
          <button class="btn-ghost" @click="usersTab.addOpen = false" style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit">Hủy</button>
          <button class="btn-primary" :disabled="usersTab.saving" @click="createUser" style="height:32px;padding:0 16px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer">{{ usersTab.saving ? 'Đang tạo…' : 'Tạo người dùng' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import {
  usersTab, loadUsers, openAddUser, toggleAddRole, createUser,
  toggleUser, openEditRoles, toggleEditRole, saveUserRoles, roleVi
} from './adminStore.js'

onMounted(() => {
  if (!usersTab.users.length) loadUsers()
})
</script>

<style scoped>
.btn-primary:hover { background: var(--primary-h) !important; }
.btn-primary:disabled { opacity: .6; cursor: default !important; }
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.btn-ghost:disabled { opacity: .55; cursor: default !important; }
</style>
