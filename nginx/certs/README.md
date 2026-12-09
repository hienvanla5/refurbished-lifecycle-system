# SSL Certificates (`nginx/certs/`)

Thư mục này chứa cặp chứng chỉ TLS/SSL cho Nginx Reverse Proxy trong `docker-compose.prod.yml`:
- `fullchain.pem`: Chứng chỉ máy chủ (hoặc chuỗi chứng chỉ đầy đủ từ Let's Encrypt).
- `privkey.pem`: Khóa bí mật (tuyệt đối **không** đẩy lên Git — đã được chặn trong `.gitignore`).

## Kiểm thử cục bộ (Self-signed SSL)
Chạy một lệnh để sinh cặp chứng chỉ tự ký có sẵn `SAN: DNS:localhost, IP:127.0.0.1`:
```bash
make ssl-cert
```
Hoặc chạy trực tiếp script đa nền tảng:
```bash
backend/venv/Scripts/python.exe scripts/generate_ssl_cert.py --domain localhost --ip 127.0.0.1
```

## Triển khai VPS thật (Let's Encrypt)
Sao chép hoặc gắn mount trực tiếp `/etc/letsencrypt/live/<domain>/fullchain.pem` và `privkey.pem` vào `/etc/nginx/certs/` trong `docker-compose.prod.yml`.
