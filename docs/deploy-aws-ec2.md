# Hướng dẫn Triển khai Production lên AWS EC2 (Namecheap + Let's Encrypt HTTPS)

Tài liệu triển khai thực chiến cho hệ thống **Quản lý Kiểm định & Truy xuất Vòng đời Thiết bị Điện tử Cũ (RefurbCheck)** bám sát tiêu chí **PI 4.1 & PI 4.2** của Đề cương `H01` (3 container `db`, `backend-api`, `nginx` cô lập trong `app-network`, HTTPS Let's Encrypt, Android APK chạy qua 4G/5G).

---

## 1. Khởi tạo Máy chủ AWS EC2 & Security Group

1. Chọn vùng **`ap-southeast-1` (Singapore)** để đạt độ trễ thấp nhất từ Việt Nam.
2. Tạo instance **Ubuntu Server 24.04 LTS**:
   - Khuyến nghị **`t3.small` (2 vCPU · 2 GB RAM · 20 GB gp3)** để build Vite & chạy mượt.
   - Nếu dùng gói Free Tier **`t3.micro` (1 GB RAM)**, **bắt buộc** tạo thêm **2 GB Swap** ở Bước 2 để tránh OOM khi build Docker (kết hợp sẵn `NODE_OPTIONS=--max-old-space-size=1024` trong `nginx/Dockerfile`).
3. Cấp **Elastic IP** cố định và gắn vào EC2 instance.
4. Cấu hình **Inbound Rules (Security Group)** ở mức tối thiểu:
   - `TCP 80` (`HTTP`) — Source `0.0.0.0/0` *(phục vụ ACME HTTP-01 & redirect 301 sang HTTPS)*
   - `TCP 443` (`HTTPS`) — Source `0.0.0.0/0`
   - `TCP 22` (`SSH`) — Source **`My IP`**
   - **TUYỆT ĐỐI KHÔNG mở cổng `5432` (PostgreSQL) và `8000` (FastAPI)** ra Internet.

---

## 2. Cài đặt Swap 2 GB, Docker Engine & Clone Mã nguồn

SSH vào EC2 bằng khóa `.pem` và chạy các lệnh sau:

```bash
# (Bắt buộc nếu dùng t3.micro 1 GB RAM) Tạo 2 GB Swapfile
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
free -h

# Cài Docker Engine + Docker Compose v2 + Certbot
sudo apt-get update && sudo apt-get install -y ca-certificates curl git certbot
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker
docker compose version

# Clone dự án về /opt/refurbcheck
sudo mkdir -p /opt/refurbcheck && sudo chown "$USER:$USER" /opt/refurbcheck
git clone https://github.com/hienvanla5/refurbished-lifecycle-system.git /opt/refurbcheck
cd /opt/refurbcheck
mkdir -p certbot/www certbot/conf backups
```

---

## 3. Trỏ Tên miền Namecheap về Elastic IP

Trong **Namecheap → Domain List → Manage → Advanced DNS**, tạo bản ghi:

| Type | Host | Value | TTL |
| :--- | :--- | :--- | :--- |
| `A Record` | `@` | `<ELASTIC_IP_CUA_EC2>` | `5 min` |
| `CNAME Record` *(tùy chọn)* | `www` | `<domain-cua-ban>.` | `5 min` |

Xác minh DNS đã trỏ đúng trước khi cấp SSL:

```bash
dig +short <domain-cua-ban>
```

---

## 4. Tạo tệp `.env.prod` Bảo mật (không commit Git)

```bash
cd /opt/refurbcheck
cp .env.prod.example .env.prod
chmod 600 .env.prod

# Sinh JWT_SECRET_KEY ngẫu nhiên 64 ký tự hex và mật khẩu PostgreSQL mạnh
python3 -c 'import secrets; print("JWT_SECRET_KEY=" + secrets.token_hex(32)); print("POSTGRES_PASSWORD=" + secrets.token_urlsafe(24))'
```

Mở `.env.prod` (`nano .env.prod`) và cập nhật đầy đủ các giá trị thật (thay `<domain>` bằng tên miền đã mua):

```env
POSTGRES_USER=rdl_admin
POSTGRES_PASSWORD=<MAT_KHAU_MANH_VUA_SINH>
POSTGRES_DB=device_lifecycle_db

JWT_SECRET_KEY=<CHUOI_64_HEX_VUA_SINH>
ACCESS_TOKEN_EXPIRE_MINUTES=480
ROOT_ADMIN_USERNAME=admin
SEED_ADMIN_PASSWORD=<MAT_KHAU_ADMIN_IT_NHAT_12_KY_TU>
SEED_ADMIN_FULL_NAME=Quản trị viên Hệ thống

ENABLE_API_DOCS=false
ALLOW_LOCALHOST_PROD=false

DOMAIN_NAME=<domain>
CORS_ORIGINS=["https://<domain>"]
PUBLIC_TRACE_BASE_URL=https://<domain>/trace

NGINX_HTTP_PORT=80
NGINX_HTTPS_PORT=443
LETSENCRYPT_DIR=/etc/letsencrypt

BACKUP_DIR=./backups
BACKUP_RETENTION_COUNT=7
BACKUP_S3_BUCKET=

LLM_PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite
LLM_TIMEOUT_SECONDS=5.0
GEMINI_API_KEY=<API_KEY_GEMINI_CUA_BAN>
```

---

## 5. Cấp Chứng chỉ SSL Let's Encrypt & Khởi chạy Production Stack

**Bước 5.1 — Khởi chạy stack lần đầu (Nginx tự tạo cert tạm để mở webroot ACME cổng 80):**

```bash
cd /opt/refurbcheck
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

**Bước 5.2 — Cấp chứng chỉ Let's Encrypt qua ACME HTTP-01 webroot:**

```bash
sudo certbot certonly --webroot \
  -w /opt/refurbcheck/certbot/www \
  -d <domain> \
  --email <email-cua-ban> \
  --agree-tos --no-eff-email
```

**Bước 5.3 — Tái tạo container Nginx để gắn symlink trực tiếp tới `/etc/letsencrypt/live/<domain>/`:**

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --force-recreate nginx
curl -I https://<domain>/nginx-health
```

> Vì `10-ensure-ssl-cert.sh` dùng **symlink trực tiếp (`ln -sfn`)** thay vì copy tĩnh, các lần gia hạn SSL về sau chỉ cần `nginx -s reload` mà **không cần khởi động lại container**.

---

## 6. Khởi tạo Dữ liệu & Kiểm thử E2E trên HTTPS thật

**Chọn 1 trong 2 chế độ nạp dữ liệu:**

```bash
# Chế độ A — Sạch hoàn toàn cho vận hành thật (25 tiêu chí BM-02 + 1 Root Admin từ SEED_ADMIN_PASSWORD)
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend-api \
  python app/db/seed.py --criteria-only

# Chế độ B — Dữ liệu mẫu quy mô PI 4.2 (>=100 máy, >=200 phiếu, >=50 linh kiện/bảo hành) để demo bảo vệ
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend-api \
  python scripts/seed_sample_data.py
```

*(Nếu dùng Chế độ B, đăng nhập Web Dashboard bằng tài khoản Quản trị gốc và đổi mật khẩu các tài khoản quản trị/demo trước khi đưa công khai.)*

Kiểm thử nhanh từ máy cá nhân:

```bash
curl -sS https://<domain>/api/v1/health?check_db=true
curl -I http://<domain>/          # Kỳ vọng HTTP 301 -> https://<domain>/
curl -I https://<domain>/docs     # Kỳ vọng 404 khi ENABLE_API_DOCS=false
```

---

## 7. Cấu hình Crontab Tự động Gia hạn SSL & Sao lưu Hàng đêm

Cấp quyền thực thi script và cấu hình `crontab`:

```bash
chmod +x /opt/refurbcheck/scripts/backup_prod.sh /opt/refurbcheck/scripts/restore_prod.sh

# Kiểm thử chạy thử gia hạn SSL (dry-run) và chạy thử sao lưu
sudo certbot renew --dry-run
/opt/refurbcheck/scripts/backup_prod.sh
ls -lh /opt/refurbcheck/backups/
```

Thêm 2 dòng lịch tự động (`sudo crontab -e`):

```cron
# Tự gia hạn chứng chỉ Let's Encrypt lúc 03:30 hằng ngày và reload Nginx không gián đoạn
30 3 * * * certbot renew --quiet --deploy-hook "docker compose --env-file /opt/refurbcheck/.env.prod -f /opt/refurbcheck/docker-compose.prod.yml exec -T nginx nginx -s reload"

# Sao lưu CSDL PostgreSQL + uploads lúc 02:00 hằng đêm (giữ 7 bản gần nhất)
0 2 * * * /opt/refurbcheck/scripts/backup_prod.sh >> /var/log/refurbcheck-backup.log 2>&1
```

**Phục hồi dữ liệu khi cần:**

```bash
/opt/refurbcheck/scripts/restore_prod.sh backups/db_<TIMESTAMP>.sql.gz backups/uploads_<TIMESTAMP>.tar.gz
```

---

## 8. Đóng gói Android Release APK kết nối 4G/5G

Trên máy phát triển (đã có `android-app/keystore.properties`), build & kiểm định bản Release trỏ thẳng tới tên miền HTTPS thật:

```bash
make build-android-release API_BASE_URL=https://<domain>/
make verify-android-release
```

Cài `android-app/app/build/outputs/apk/release/app-release.apk` lên điện thoại Android thật, tắt Wi-Fi dùng **4G/5G**, đăng nhập `TECHNICIAN` và kiểm thử toàn luồng kiểm định + in tem QR.

---

## 9. Phương án Dự phòng Cục bộ (Plan B — Mất mạng tại Hội trường)

Nếu cần chạy cụm Production dự phòng hoàn toàn ngoại tuyến trên laptop cá nhân:

1. Đặt `ALLOW_LOCALHOST_PROD=true`, `DOMAIN_NAME=localhost`, `CORS_ORIGINS=["https://localhost","https://127.0.0.1"]`, `PUBLIC_TRACE_BASE_URL=https://localhost/trace`, `LETSENCRYPT_DIR=./certbot/conf` cùng `JWT_SECRET_KEY` (64 hex) và `POSTGRES_PASSWORD` mạnh trong `.env.prod`.
2. Khởi chạy 1 lệnh:
   ```bash
   make up-prod-local
   ```
