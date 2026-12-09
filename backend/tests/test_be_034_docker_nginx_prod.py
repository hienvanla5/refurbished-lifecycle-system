from __future__ import annotations

import ipaddress
import sys
from pathlib import Path

import yaml
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.x509.oid import ExtendedKeyUsageOID

from app.core.config import BACKEND_DIR

ROOT_DIR = BACKEND_DIR.parent
_SCRIPTS_DIR = ROOT_DIR / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from generate_ssl_cert import generate_self_signed_cert  # noqa: E402


def test_rdl_10_us_001_tc_01_prod_compose_isolation_and_security_contract() -> None:
    """RDL-10-US-001-TC-01 (BE-034): Stack Prod 3 container trong app-network, ẩn cổng DB 5432."""
    compose_path = ROOT_DIR / "docker-compose.prod.yml"
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))

    # Mạng cô lập app-network & volumes tách biệt production
    assert compose["networks"]["app-network"]["driver"] == "bridge"
    assert {"postgres_prod_data", "uploads_prod_data"} <= set(compose["volumes"].keys())

    services = compose["services"]
    assert set(services.keys()) == {"db", "backend-api", "nginx"}

    # 1. PostgreSQL: ẩn hoàn toàn cổng 5432 khỏi host, chỉ expose nội bộ trong app-network
    db = services["db"]
    assert db["image"] == "postgres:15-alpine"
    assert "ports" not in db, "Cổng 5432 PostgreSQL không được phép lộ ra ngoài ở production"
    assert "5432" in [str(p) for p in db.get("expose", [])]
    assert "app-network" in db["networks"]
    assert any("pg_isready" in str(part) for part in db["healthcheck"]["test"])

    # 2. Backend API: ẩn cổng 8000 khỏi host, chạy APP_ENV=production & chờ db healthy
    backend = services["backend-api"]
    assert backend["build"]["context"] == "./backend"
    assert "ports" not in backend, "Cổng 8000 Backend không được phép lộ trực tiếp ở production"
    assert "8000" in [str(p) for p in backend.get("expose", [])]
    assert backend["depends_on"]["db"]["condition"] == "service_healthy"
    assert backend["environment"]["APP_ENV"] == "production"
    assert str(backend["environment"]["DEBUG"]).lower() == "false"
    assert "@db:5432/" in backend["environment"]["DATABASE_URL"]
    assert "app-network" in backend["networks"]
    cmd_joined = " ".join(backend["command"])
    assert "alembic upgrade head" in cmd_joined
    assert "--proxy-headers" in cmd_joined
    assert any("check_db=true" in str(part) for part in backend["healthcheck"]["test"])

    # 3. Nginx Reverse Proxy: chỉ lộ 80 & 443, build React SPA với VITE_API_BASE_URL=/
    nginx = services["nginx"]
    assert nginx["build"]["dockerfile"] == "nginx/Dockerfile"
    assert nginx["build"]["args"]["VITE_API_BASE_URL"] == "/"
    assert nginx["depends_on"]["backend-api"]["condition"] == "service_healthy"
    ports = [str(p) for p in nginx["ports"]]
    assert any(p.endswith(":80") for p in ports)
    assert any(p.endswith(":443") for p in ports)
    assert "./nginx/certs:/etc/nginx/certs:ro" in nginx["volumes"]
    assert "app-network" in nginx["networks"]
    assert any(
        "https://127.0.0.1/nginx-health" in str(part) for part in nginx["healthcheck"]["test"]
    )

    # 4. Guardrails bảo mật .gitignore & .dockerignore & .env.prod.example
    gitignore = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    for required_pattern in (".env.*", "!.env.*.example", "nginx/certs/*.pem", "nginx/certs/*.key"):
        assert required_pattern in gitignore

    dockerignore = (ROOT_DIR / ".dockerignore").read_text(encoding="utf-8")
    for ignored in (".git/", "backend/", "web-frontend/node_modules/", "nginx/certs/*.key"):
        assert ignored in dockerignore

    env_example = (ROOT_DIR / ".env.prod.example").read_text(encoding="utf-8")
    for key in ("POSTGRES_PASSWORD=", "JWT_SECRET_KEY=", "CORS_ORIGINS=", "PUBLIC_TRACE_BASE_URL="):
        assert key in env_example


def test_rdl_10_us_001_tc_02_nginx_ssl_headers_gzip_and_rate_limit_contract() -> None:
    """RDL-10-US-001-TC-02 (BE-034): Nginx SSL TLS 1.2/1.3, Gzip, Security Headers & Rate 429."""
    nginx_main = (ROOT_DIR / "nginx" / "nginx.conf").read_text(encoding="utf-8")
    nginx_site = (ROOT_DIR / "nginx" / "conf.d" / "default.conf").read_text(encoding="utf-8")
    sec_headers = (ROOT_DIR / "nginx" / "snippets" / "security-headers.conf").read_text(
        encoding="utf-8"
    )
    proxy_params = (ROOT_DIR / "nginx" / "snippets" / "proxy-params.conf").read_text(
        encoding="utf-8"
    )
    nginx_dockerfile = (ROOT_DIR / "nginx" / "Dockerfile").read_text(encoding="utf-8")

    # Tầng HTTP: ẩn version, bật gzip, upload 15m, đủ 3 zone rate limit trả 429
    assert "server_tokens off;" in nginx_main
    assert "gzip on;" in nginx_main
    assert "application/json" in nginx_main
    assert "client_max_body_size 15m;" in nginx_main
    assert "zone=public_trace_limit:10m" in nginx_main
    assert "zone=auth_login_limit:10m" in nginx_main
    assert "zone=api_general_limit:10m" in nginx_main
    assert "limit_req_status 429;" in nginx_main

    # Tầng Server: Redirect 80 -> 443, TLS 1.2/1.3, Rate Limit trả JSON Envelope 429
    assert "return 301 https://$host$request_uri;" in nginx_site
    assert "listen 443 ssl;" in nginx_site
    assert "ssl_protocols TLSv1.2 TLSv1.3;" in nginx_site
    assert "location ^~ /api/v1/public/trace/" in nginx_site
    assert "limit_req zone=public_trace_limit burst=10 nodelay;" in nginx_site
    assert "location = /api/v1/auth/login" in nginx_site
    assert "limit_req zone=auth_login_limit burst=5 nodelay;" in nginx_site
    assert "error_page 429 = @rate_limited;" in nginx_site
    assert '"success":false,"code":429' in nginx_site
    assert "Retry-After" in nginx_site
    assert "location /trace" in nginx_site
    assert "try_files $uri $uri/ /index.html;" in nginx_site

    # Security Headers & Reverse Proxy headers
    for header in (
        "Strict-Transport-Security",
        "X-Content-Type-Options",
        "X-Frame-Options",
        "Referrer-Policy",
        "Permissions-Policy",
        "Content-Security-Policy",
    ):
        assert header in sec_headers

    for proxy_hdr in ("X-Real-IP", "X-Forwarded-For", "X-Forwarded-Proto"):
        assert proxy_hdr in proxy_params

    # Multi-stage Dockerfile build web + đảm bảo LF cho entrypoint script
    assert "ARG VITE_API_BASE_URL=/" in nginx_dockerfile
    assert "EXPOSE 80 443" in nginx_dockerfile
    assert "10-ensure-ssl-cert.sh" in nginx_dockerfile


def test_be_034_ssl_cert_generator_creates_valid_x509_san_and_is_idempotent(
    tmp_path: Path,
) -> None:
    """BE-034: Script generate_ssl_cert.py tạo chứng chỉ X.509 RSA 2048 SAN chuẩn & idempotent."""
    cert_path, key_path, created = generate_self_signed_cert(
        output_dir=tmp_path,
        domains=["localhost", "rdl.local"],
        ips=["127.0.0.1"],
        days=365,
    )
    assert created is True
    assert cert_path.is_file()
    assert key_path.is_file()

    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    private_key = load_pem_private_key(key_path.read_bytes(), password=None)
    assert isinstance(private_key, rsa.RSAPrivateKey)
    assert private_key.key_size == 2048
    assert cert.public_key().public_numbers() == private_key.public_key().public_numbers()

    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert set(san.get_values_for_type(x509.DNSName)) == {"localhost", "rdl.local"}
    assert set(san.get_values_for_type(x509.IPAddress)) == {ipaddress.ip_address("127.0.0.1")}

    eku = cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    assert ExtendedKeyUsageOID.SERVER_AUTH in eku

    # Chạy lần 2 không force: giữ nguyên chứng chỉ cũ (idempotent)
    first_cert_bytes = cert_path.read_bytes()
    _, _, created_again = generate_self_signed_cert(output_dir=tmp_path)
    assert created_again is False
    assert cert_path.read_bytes() == first_cert_bytes

    # Chạy với force=True: tái sinh chứng chỉ mới
    _, _, recreated = generate_self_signed_cert(output_dir=tmp_path, force=True)
    assert recreated is True
    assert cert_path.read_bytes() != first_cert_bytes
