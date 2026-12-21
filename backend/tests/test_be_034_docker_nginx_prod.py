from __future__ import annotations

import ipaddress
import os
import shutil
import subprocess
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
    """RDL-10-US-001-TC-01 (BE-034/IMP-16): Stack Prod 3 container cô lập, không ghi đè .env."""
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
    assert "rdl_prod_change_me" not in str(db["environment"].get("POSTGRES_PASSWORD", ""))

    # 2. Backend API: ẩn cổng 8000, đọc secret từ .env.prod không bị environment: ghi đè (IMP-16)
    backend = services["backend-api"]
    assert backend["build"]["context"] == "./backend"
    assert "ports" not in backend, "Cổng 8000 Backend không được phép lộ trực tiếp ở production"
    assert "8000" in [str(p) for p in backend.get("expose", [])]
    assert backend["depends_on"]["db"]["condition"] == "service_healthy"
    assert backend["environment"]["APP_ENV"] == "production"
    assert str(backend["environment"]["DEBUG"]).lower() == "false"
    assert "@db:5432/" in backend["environment"]["DATABASE_URL"]
    assert "rdl_prod_change_me" not in backend["environment"]["DATABASE_URL"]
    for env_file_owned_key in (
        "JWT_SECRET_KEY",
        "CORS_ORIGINS",
        "PUBLIC_TRACE_BASE_URL",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "ENABLE_API_DOCS",
        "ALLOW_LOCALHOST_PROD",
    ):
        assert env_file_owned_key not in backend["environment"], (
            f"Không được khai báo {env_file_owned_key} trong backend-api.environment "
            "vì sẽ ghi đè giá trị từ .env.prod (IMP-16)"
        )
    assert "app-network" in backend["networks"]
    cmd_joined = " ".join(backend["command"])
    assert "alembic upgrade head" in cmd_joined
    assert "--proxy-headers" in cmd_joined
    assert any("check_db=true" in str(part) for part in backend["healthcheck"]["test"])

    # 3. Nginx Reverse Proxy: chỉ lộ 80 & 443, mount /var/www/certbot & letsencrypt (IMP-17)
    nginx = services["nginx"]
    assert nginx["build"]["dockerfile"] == "nginx/Dockerfile"
    assert nginx["build"]["args"]["VITE_API_BASE_URL"] == "/"
    assert nginx["depends_on"]["backend-api"]["condition"] == "service_healthy"
    ports = [str(p) for p in nginx["ports"]]
    assert any(p.endswith(":80") for p in ports)
    assert any(p.endswith(":443") for p in ports)
    assert "./nginx/certs:/etc/nginx/certs:ro" in nginx["volumes"]
    assert "./certbot/www:/var/www/certbot:ro" in nginx["volumes"]
    assert any(str(v).endswith(":/etc/letsencrypt:ro") for v in nginx["volumes"])
    assert "app-network" in nginx["networks"]
    assert any(
        "https://127.0.0.1/nginx-health" in str(part) for part in nginx["healthcheck"]["test"]
    )

    # 4. Guardrails bảo mật .gitignore & .dockerignore & .env.prod.example & Makefile
    gitignore = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    for required_pattern in (
        ".env.*",
        "!.env.*.example",
        "nginx/certs/*.pem",
        "nginx/certs/*.key",
        "certbot/",
        "backups/",
    ):
        assert required_pattern in gitignore

    dockerignore = (ROOT_DIR / ".dockerignore").read_text(encoding="utf-8")
    for ignored in (
        ".git/",
        "backend/",
        "web-frontend/node_modules/",
        "nginx/certs/*.key",
        "certbot/",
        "backups/",
    ):
        assert ignored in dockerignore

    env_example = (ROOT_DIR / ".env.prod.example").read_text(encoding="utf-8")
    for key in (
        "POSTGRES_PASSWORD=",
        "JWT_SECRET_KEY=",
        "CORS_ORIGINS=",
        "PUBLIC_TRACE_BASE_URL=",
        "ENABLE_API_DOCS=",
        "ALLOW_LOCALHOST_PROD=",
        "LETSENCRYPT_DIR=",
    ):
        assert key in env_example

    makefile = (ROOT_DIR / "Makefile").read_text(encoding="utf-8")
    assert "--env-file $(PROD_ENV_FILE) -f docker-compose.prod.yml" in makefile
    assert "\nup-prod:\n" in makefile.replace("\r\n", "\n")
    assert "\nup-prod-local: ssl-cert\n" in makefile.replace("\r\n", "\n")


def test_rdl_10_us_001_tc_02_nginx_ssl_headers_gzip_and_rate_limit_contract() -> None:
    """RDL-10-US-001-TC-02 (BE-034 / IMP-17): Nginx template envsubst, ACME, symlink SSL & 429."""
    nginx_main = (ROOT_DIR / "nginx" / "nginx.conf").read_text(encoding="utf-8")
    template_path = ROOT_DIR / "nginx" / "conf.d" / "default.conf.template"
    legacy_static_conf = ROOT_DIR / "nginx" / "conf.d" / "default.conf"
    assert template_path.is_file(), "Phải chuyển sang nginx/conf.d/default.conf.template (IMP-17)"
    assert not legacy_static_conf.exists(), "Không giữ file tĩnh default.conf song song template"

    nginx_site = template_path.read_text(encoding="utf-8")
    sec_headers = (ROOT_DIR / "nginx" / "snippets" / "security-headers.conf").read_text(
        encoding="utf-8"
    )
    proxy_params = (ROOT_DIR / "nginx" / "snippets" / "proxy-params.conf").read_text(
        encoding="utf-8"
    )
    nginx_dockerfile = (ROOT_DIR / "nginx" / "Dockerfile").read_text(encoding="utf-8")
    ssl_script = (ROOT_DIR / "nginx" / "10-ensure-ssl-cert.sh").read_text(encoding="utf-8")

    # Tầng HTTP: ẩn version, bật gzip, upload 15m, đủ 3 zone rate limit trả 429
    assert "server_tokens off;" in nginx_main
    assert "gzip on;" in nginx_main
    assert "application/json" in nginx_main
    assert "client_max_body_size 15m;" in nginx_main
    assert "zone=public_trace_limit:10m" in nginx_main
    assert "zone=auth_login_limit:10m" in nginx_main
    assert "zone=api_general_limit:10m" in nginx_main
    assert "limit_req_status 429;" in nginx_main

    # Tầng Server (IMP-17): envsubst ${DOMAIN_NAME}, chống phản xạ Host, ACME webroot & Rate 429
    assert "server_name ${DOMAIN_NAME};" in nginx_site
    assert "return 301 https://${DOMAIN_NAME}$request_uri;" in nginx_site
    assert "return 301 https://$host$request_uri;" not in nginx_site
    assert "location ^~ /.well-known/acme-challenge/" in nginx_site
    assert "root /var/www/certbot;" in nginx_site
    assert "listen 443 ssl default_server;" in nginx_site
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

    # Symlink cert trực tiếp thay cho cp tĩnh để `nginx -s reload` nhận cert gia hạn ngay
    assert "ln -sfn" in ssl_script
    assert "/etc/letsencrypt/live/" in ssl_script
    assert 'cp "${MOUNTED_CERT}"' not in ssl_script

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

    # Multi-stage Dockerfile build web với NODE_OPTIONS chống OOM + envsubst filter
    assert "ARG VITE_API_BASE_URL=/" in nginx_dockerfile
    assert "NODE_OPTIONS=--max-old-space-size=1024" in nginx_dockerfile
    assert "NGINX_ENVSUBST_FILTER=^DOMAIN_NAME$" in nginx_dockerfile
    assert "/etc/nginx/templates/default.conf.template" in nginx_dockerfile
    assert "EXPOSE 80 443" in nginx_dockerfile
    assert "10-ensure-ssl-cert.sh" in nginx_dockerfile


def test_imp_16_docker_compose_prod_config_preserves_env_prod_values(tmp_path: Path) -> None:
    """IMP-16: `docker compose --env-file .env.prod config` giữ nguyên 100% giá trị .env.prod."""
    if shutil.which("docker") is None:
        return

    secret_jwt = "a9f1c3e5b7d9" * 6
    env_file = tmp_path / ".env.prod"
    env_file.write_text(
        "\n".join(
            [
                "POSTGRES_USER=ec2_prod_user",
                "POSTGRES_PASSWORD=SuperStrongProdPass98765",
                "POSTGRES_DB=refurbcheck_prod_db",
                f"JWT_SECRET_KEY={secret_jwt}",
                "DOMAIN_NAME=refurbcheck.example",
                'CORS_ORIGINS=["https://refurbcheck.example"]',
                "PUBLIC_TRACE_BASE_URL=https://refurbcheck.example/trace",
                "ENABLE_API_DOCS=false",
                "ALLOW_LOCALHOST_PROD=false",
                "GEMINI_API_KEY=AIza-test-key-from-env-prod",
                "LETSENCRYPT_DIR=/etc/letsencrypt",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    proc = subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(env_file),
            "-f",
            str(ROOT_DIR / "docker-compose.prod.yml"),
            "config",
        ],
        capture_output=True,
        text=True,
        cwd=str(ROOT_DIR),
        env={**os.environ, "PROD_ENV_FILE": str(env_file)},
        check=False,
    )
    assert proc.returncode == 0, f"docker compose config thất bại: {proc.stderr}"

    rendered = yaml.safe_load(proc.stdout)
    db_env = rendered["services"]["db"]["environment"]
    be_env = rendered["services"]["backend-api"]["environment"]
    nginx_env = rendered["services"]["nginx"]["environment"]

    assert db_env["POSTGRES_USER"] == "ec2_prod_user"
    assert db_env["POSTGRES_PASSWORD"] == "SuperStrongProdPass98765"
    assert db_env["POSTGRES_DB"] == "refurbcheck_prod_db"
    assert (
        be_env["DATABASE_URL"]
        == "postgresql+psycopg2://ec2_prod_user:SuperStrongProdPass98765@db:5432/refurbcheck_prod_db"
    )
    assert be_env["APP_ENV"] == "production"
    assert be_env["DEBUG"] == "false"
    assert be_env["JWT_SECRET_KEY"] == secret_jwt
    assert be_env["CORS_ORIGINS"] == '["https://refurbcheck.example"]'
    assert be_env["PUBLIC_TRACE_BASE_URL"] == "https://refurbcheck.example/trace"
    assert be_env["ENABLE_API_DOCS"] == "false"
    assert be_env["ALLOW_LOCALHOST_PROD"] == "false"
    assert be_env["GEMINI_API_KEY"] == "AIza-test-key-from-env-prod"
    assert nginx_env["DOMAIN_NAME"] == "refurbcheck.example"


def test_imp_18_19_backup_restore_ec2_doc_and_github_ci_workflow_contract() -> None:
    """IMP-18 & IMP-19: Script backup/restore, hướng dẫn EC2 và GitHub Actions CI chuẩn cấu trúc."""
    backup_sh = (ROOT_DIR / "scripts" / "backup_prod.sh").read_text(encoding="utf-8")
    restore_sh = (ROOT_DIR / "scripts" / "restore_prod.sh").read_text(encoding="utf-8")
    deploy_doc = (ROOT_DIR / "docs" / "deploy-aws-ec2.md").read_text(encoding="utf-8")
    ci_path = ROOT_DIR / ".github" / "workflows" / "ci.yml"
    ci_yaml = yaml.safe_load(ci_path.read_text(encoding="utf-8"))

    # IMP-18: Backup/Restore + tài liệu deploy EC2
    assert "pg_dump" in backup_sh
    assert "uploads" in backup_sh
    assert "BACKUP_S3_BUCKET" in backup_sh
    assert "RETENTION_COUNT" in backup_sh
    assert "psql" in restore_sh
    assert "DROP SCHEMA public CASCADE" in restore_sh
    assert "tar -xzf -" in restore_sh

    for required_section in (
        "Security Group",
        "Swap",
        "Namecheap",
        "certbot certonly --webroot",
        "nginx -s reload",
        "backup_prod.sh",
        "restore_prod.sh",
    ):
        assert required_section in deploy_doc

    # IMP-19: GitHub Actions CI workflow đủ 3 job (backend + postgres:15-alpine, web + guard, specs)
    jobs = ci_yaml["jobs"]
    assert {"specs-and-wbs", "backend", "web-frontend"} <= set(jobs.keys())
    assert jobs["backend"]["services"]["postgres"]["image"] == "postgres:15-alpine"
    backend_steps = " ".join(str(s.get("run", "")) for s in jobs["backend"]["steps"])
    assert "ruff check" in backend_steps
    assert "pytest" in backend_steps
    web_steps = " ".join(str(s.get("run", "")) for s in jobs["web-frontend"]["steps"])
    assert "npm run lint" in web_steps
    assert "npm run build" in web_steps
    assert "localhost:5173" in web_steps
    specs_steps = " ".join(str(s.get("run", "")) for s in jobs["specs-and-wbs"]["steps"])
    assert "validate_specs.py" in specs_steps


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
