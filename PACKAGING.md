# PACKAGING — Đóng gói thành sản phẩm cài cho khách dùng ngay

> Mọi chi tiết trong file này đã kiểm chứng trên source thật: frappe_docker main (commit 9d31a2d2, 01/07/2026), frappe/crm, ERPNext nhánh version-16.

## 0. Bức tranh tổng thể

**Sản phẩm giao cho 1 khách = 4 thứ:**

| # | Deliverable | Là gì |
|---|---|---|
| 1 | **1 Docker image duy nhất** `ghcr.io/<org>/vn-accounting-erpnext:v16.x` | Đã nướng sẵn bên trong: frappe + erpnext + vn_accounting + toàn bộ frontend asset (kể cả SPA nếu có). Khách KHÔNG cần Python/Node/bench. |
| 2 | File `compose.yaml` + `khach.env` | Định nghĩa stack chạy trên VPS khách |
| 3 | Script `provision` 1 lệnh | Tạo site + company + COA TT200 + năm tài chính + naming series → đăng nhập là làm việc được |
| 4 | Runbook: backup / update / SSL | Vận hành |

**Stack app bên trong bench — chỉ 3 app, không cần gì thêm:**

```
frappe          (framework — luôn có)
erpnext         (kế toán lõi, GL/Stock/Asset — bắt buộc)
vn_accounting   (app của mình: nghiệp vụ VN)
```
Không cần `payments`, `hrms`... (đã xác nhận: image chính thống v16 chỉ chứa frappe + erpnext; app mình chạy tốt — test 02/07/2026).

**Frontend — 2 tầng, chọn theo giai đoạn:**

| Tầng | Là gì | Build? | Trạng thái |
|---|---|---|---|
| **Desk** (Frappe UI mặc định) | Toàn bộ DocType/Report/Print Format của app dùng được ngay tại `/app` | Không phải build gì — `bench build` chạy tự động lúc build image | ✅ Có ngay hôm nay |
| **SPA riêng** (Vue 3 + Vite + frappe-ui, theo design/00_UI_Design_Spec.md) | Giao diện "đẳng cấp hơn MISA" tại `/kt`, thay Desk cho người dùng cuối; Desk chỉ còn cho admin | Có — nhưng build **lúc build image**, khách không cần Node | 🔨 Giai đoạn 2 |

Các service khi chạy (docker compose): `frontend` (nginx serve asset + proxy), `backend` (gunicorn), `websocket` (socketio), `queue-short`, `queue-long`, `scheduler`, `configurator` (one-shot), `db` (MariaDB), `redis-cache`, `redis-queue`, (khuyên dùng) `migrator` (tự chạy `bench --site all migrate` mỗi lần stack start — phục vụ update).

---

## 1. Việc còn thiếu trong app trước khi đóng gói (theo thứ tự)

1. **Commit + push repo** lên git private (GitHub/GitLab) — image build kéo app từ git.
2. **Module provision + COA TT200** (quan trọng nhất — hiện app CHƯA có, khách cài xong vẫn phải tự import 213 tài khoản):
   - `vn_accounting/data/vn_tt200_coa.json` — cây 213 TK theo format chart template của ERPNext (`{"country_code":"vn","name":"Vietnam TT200","tree":{...}}`). BẮT BUỘC gán `account_number` đủ 213 TK và `account_type`: Receivable cho 131, Payable cho 331, Cash cho 111, Bank cho 112, Stock cho 15x — để ERPNext tự dò default accounts.
   - `doc_events` trên **Company** (thêm vào hooks.py):
     - `before_insert` → tạo Warehouse Type "Transit" nếu thiếu (đã xác minh từ code v16: record này chỉ được tạo khi chạy setup wizard — đúng lỗi ta gặp khi test Docker).
     - `on_update` → nếu `country == "Vietnam"` và chưa có GL Entry: `unset_existing_data(company)` + `create_charts(company, custom_chart=tree_tt200)` + `doc.set_default_accounts()`. Idempotent (check đã có account 111 thì bỏ qua). Lưu ý v16: KHÔNG gán `chart_of_accounts` = tên template ảo (crash ở `sync_financial_report_templates`) — cứ để "Standard" rồi thay đè.
   - `vn_accounting/provision.py` — hàm `provision_site(company_name, abbr, fy_start, fy_end)`: `install_fixtures.install("Vietnam")` → Fiscal Year → Company (hook tự thay COA) → naming series. Gọi bằng `bench execute`.
3. *(Giai đoạn 2)* **SPA frontend** trong repo app — xem mục 3.
4. **CI build image** theo tag release (GitHub Actions).

---

## 2. Build Docker image (cách hiện hành — BuildKit secret)

> ⚠️ Cách cũ `APPS_JSON_BASE64` đã bị XÓA khỏi frappe_docker main (lộ token qua `docker image history`). Dùng secret mount. Cần Docker ≥ v23.

```bash
git clone https://github.com/frappe/frappe_docker && cd frappe_docker

# apps.json — PHẢI liệt kê erpnext tường minh; PAT đứng trước @ cho repo private
cat > apps.json <<'EOF'
[
  { "url": "https://github.com/frappe/erpnext", "branch": "version-16" },
  { "url": "https://<GITHUB_PAT>@github.com/<org>/vn_accounting.git", "branch": "main" }
]
EOF

docker build \
  --build-arg=FRAPPE_PATH=https://github.com/frappe/frappe \
  --build-arg=FRAPPE_BRANCH=version-16 \
  --build-arg=CACHE_BUST="$(sha256sum apps.json | awk '{print $1}')" \
  --secret=id=apps_json,src=apps.json \
  --tag=ghcr.io/<org>/vn-accounting-erpnext:v16.26.1-vn0.0.1 \
  --file=images/layered/Containerfile .

docker push ghcr.io/<org>/vn-accounting-erpnext:v16.26.1-vn0.0.1
```

- `images/layered/Containerfile`: build nhanh từ base prebuilt `frappe/build:version-16` — khuyên dùng. (`images/custom/` chỉ khi cần pin Python/Node riêng.)
- Trong builder: `bench init --apps_path=apps.json` cài app + **build toàn bộ asset** (kể cả SPA — xem mục 3), xóa sạch `.git` (PAT không còn dấu vết), copy `sites/assets` vào image. Khách chạy không cần Node.
- Tag image nên ghép version ERPNext + version app: `v16.26.1-vn0.0.1`.

---

## 3. SPA frontend (giai đoạn 2) — build ở đâu, khi nào

Pattern chuẩn của frappe/crm & helpdesk (đã đối chiếu repo thật):

```
vn_accounting/            # repo app
  frontend/               # Vue 3 + Vite + frappe-ui + Tailwind (scaffold: bench add-spa của doppio,
                          #   hoặc npx degit netchampfaris/frappe-ui-starter frontend)
  package.json            # Ở ROOT repo — BẮT BUỘC: {"build": "cd frontend && yarn build"}
  vn_accounting/
    public/frontend/      # ← Vite build output (tự động)
    www/kt.html           # ← index.html sinh lúc build (gitignore file này)
    hooks.py              # website_route_rules = [{"from_route": "/kt/<path:app_path>", "to_route": "kt"}]
```

- Vite config dùng plugin `frappe-ui/vite`: `frappeProxy` (dev proxy về :8000), `jinjaBootData` (inject CSRF token vào html khi build), `buildConfig.indexHtmlPath: '../vn_accounting/www/kt.html'`.
- Auth: dùng chung session cookie của Frappe (cùng origin), `www/kt.py` check quyền server-side + redirect `/login?redirect-to=/kt`.
- **Chuỗi build tự động trong image**: `bench build` → frappe đọc `package.json` root của từng app → thấy script `build` → chạy `yarn build` → SPA vào `public/frontend` + `www/kt.html` → nướng vào image. Bẫy lớn nhất: THIẾU script `build` ở package.json root = image ra không có SPA (trắng trang).
- Dev local: `yarn dev` (Vite :8080) + thêm `"ignore_csrf": 1` vào site_config.json (bỏ khi production).

---

## 4. Cài cho 1 khách (single-tenant trên VPS khách)

```bash
cd frappe_docker
cp example.env khach1.env
# Sửa trong khach1.env:
#   CUSTOM_IMAGE=ghcr.io/<org>/vn-accounting-erpnext
#   CUSTOM_TAG=v16.26.1-vn0.0.1
#   DB_PASSWORD=<mạnh>
#   SITES_RULE=Host(`erp.khach1.vn`)
#   LETSENCRYPT_EMAIL=admin@khach1.vn

# Sinh compose cuối: MariaDB + Redis + HTTPS (traefik + Let's Encrypt) + auto-migrate
docker compose --env-file khach1.env \
  -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.https.yaml \
  -f overrides/compose.migrator.yaml \
  config > khach1.compose.yaml

docker compose -p khach1 -f khach1.compose.yaml up -d

# Tạo site + cài app
docker compose -p khach1 exec backend bench new-site erp.khach1.vn \
  --mariadb-user-host-login-scope=% --db-root-password=$DB_PASSWORD \
  --install-app erpnext --install-app vn_accounting --admin-password <pass>

# Provision 1 lệnh → dùng được ngay (sau khi làm mục 1.2)
docker compose -p khach1 exec backend bench --site erp.khach1.vn \
  execute vn_accounting.provision.provision_site \
  --kwargs "{'company_name': 'Công ty TNHH ABC', 'abbr': 'ABC', 'fy_start': '2026-01-01', 'fy_end': '2026-12-31'}"
```

**Định nghĩa "dùng được ngay"** (checklist nghiệm thu sau provision): đăng nhập → đã có Company + COA TT200 213 TK + Fiscal Year + 9 role VN + naming series PT-/PC-/UNC- + 2 template B01/B02-DN → lập được Phiếu thu và in ra mẫu 01-TT có chữ ký 5 chức danh.

## 5. Update phiên bản cho khách

```bash
# 1. Build + push image tag mới (vd v16.26.1-vn0.1.0)
# 2. Trên VPS khách: đổi CUSTOM_TAG trong khach1.env
docker compose --env-file khach1.env -f ... config > khach1.compose.yaml
docker compose -p khach1 -f khach1.compose.yaml up -d
# service migrator (compose.migrator.yaml) tự chạy `bench --site all migrate` khi stack start
```

## 6. Biến thể multi-tenant (bán SaaS — 1 VPS nhiều khách)

1 stack, mỗi khách 1 site (1 DB riêng), nginx resolve site theo hostname (`FRAPPE_SITE_NAME_HEADER=$host` là mặc định):

```bash
docker compose -p saas exec backend bench new-site erp.khach2.vn --install-app erpnext --install-app vn_accounting ...
# rồi thêm Host(`erp.khach2.vn`) vào SITES_RULE trong env → regenerate config → up -d
```
Thêm khách mới ≈ 2 lệnh, không thêm RAM đáng kể. Dùng `overrides/compose.mariadb-shared.yaml` + `compose.multi-bench*.yaml` khi chạy nhiều bench sau 1 traefik.

---

## 7. Lộ trình chốt

| Bước | Việc | Trạng thái |
|---|---|---|
| 1 | Commit + push repo `vn_accounting` | ⬜ chờ lệnh |
| 2 | Module provision + COA TT200 JSON (mục 1.2) | ⬜ **việc code tiếp theo** |
| 3 | Build image lần đầu bằng layered Containerfile, test cài sạch bằng quy trình Docker như đã làm 02/07 | ⬜ |
| 4 | CI GitHub Actions: tag → build → push GHCR | ⬜ |
| 5 | SPA frontend theo design/ (route `/kt`) | ⬜ giai đoạn 2 |
| 6 | Khách đầu tiên: compose + provision + runbook backup (`overrides/compose.backup-cron.yaml`) | ⬜ |
