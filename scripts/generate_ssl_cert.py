"""Sinh chứng chỉ SSL tự ký X.509 v3 (RSA 2048-bit) cho kiểm thử HTTPS cục bộ (BE-034).

Sử dụng:
    backend/venv/Scripts/python.exe scripts/generate_ssl_cert.py
    backend/venv/Scripts/python.exe scripts/generate_ssl_cert.py --domain demo.local --ip 192.168.1.10 --force

Ưu tiên dùng thư viện `cryptography` (có sẵn trong `backend/venv`, chạy tốt trên Windows/Linux/macOS
không cần cài đặt OpenSSL rời); tự động fallback sang `openssl` CLI nếu không có `cryptography`.
"""

from __future__ import annotations

import argparse
import ipaddress
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CERT_DIR = ROOT_DIR / "nginx" / "certs"


def _generate_with_cryptography(
    *,
    cert_path: Path,
    key_path: Path,
    domains: list[str],
    ips: list[str],
    days: int,
) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    primary_cn = domains[0] if domains else "localhost"
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "VN"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Refurbished Device Lifecycle System"),
            x509.NameAttribute(NameOID.COMMON_NAME, primary_cn),
        ]
    )

    san_entries: list[x509.GeneralName] = []
    for domain in dict.fromkeys(d.strip() for d in domains if d.strip()):
        san_entries.append(x509.DNSName(domain))
    for ip_str in dict.fromkeys(ip.strip() for ip in ips if ip.strip()):
        san_entries.append(x509.IPAddress(ipaddress.ip_address(ip_str)))

    now = datetime.now(UTC)
    cert_builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=days))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_encipherment=True,
                content_commitment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
    )
    if san_entries:
        cert_builder = cert_builder.add_extension(
            x509.SubjectAlternativeName(san_entries),
            critical=False,
        )

    certificate = cert_builder.sign(private_key=private_key, algorithm=hashes.SHA256())

    key_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )
    cert_bytes = certificate.public_bytes(serialization.Encoding.PEM)

    key_path.write_bytes(key_bytes)
    cert_path.write_bytes(cert_bytes)
    try:
        key_path.chmod(0o600)
    except OSError:
        pass


def _generate_with_openssl(
    *,
    cert_path: Path,
    key_path: Path,
    domains: list[str],
    ips: list[str],
    days: int,
) -> None:
    openssl_bin = shutil.which("openssl")
    if not openssl_bin:
        raise RuntimeError(
            "Không tìm thấy thư viện `cryptography` lẫn lệnh `openssl`. "
            "Hãy chạy bằng `backend/venv/Scripts/python.exe scripts/generate_ssl_cert.py`."
        )

    primary_cn = domains[0] if domains else "localhost"
    san_parts = [f"DNS:{d}" for d in dict.fromkeys(domains) if d] + [
        f"IP:{ip}" for ip in dict.fromkeys(ips) if ip
    ]
    cmd = [
        openssl_bin,
        "req",
        "-x509",
        "-nodes",
        "-newkey",
        "rsa:2048",
        "-days",
        str(days),
        "-keyout",
        str(key_path),
        "-out",
        str(cert_path),
        "-subj",
        f"/C=VN/O=Refurbished Device Lifecycle System/CN={primary_cn}",
    ]
    if san_parts:
        cmd.extend(["-addext", f"subjectAltName={','.join(san_parts)}"])

    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"openssl thất bại ({result.returncode}): {result.stderr.strip()}")


def generate_self_signed_cert(
    output_dir: Path = DEFAULT_CERT_DIR,
    *,
    domains: list[str] | None = None,
    ips: list[str] | None = None,
    days: int = 365,
    force: bool = False,
) -> tuple[Path, Path, bool]:
    """Sinh cặp `fullchain.pem` & `privkey.pem`; trả về `(cert_path, key_path, created)`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cert_path = output_dir / "fullchain.pem"
    key_path = output_dir / "privkey.pem"

    if cert_path.exists() and key_path.exists() and not force:
        return cert_path, key_path, False

    resolved_domains = domains or ["localhost"]
    resolved_ips = ips or ["127.0.0.1"]

    try:
        import cryptography  # noqa: F401
    except ImportError:
        _generate_with_openssl(
            cert_path=cert_path,
            key_path=key_path,
            domains=resolved_domains,
            ips=resolved_ips,
            days=days,
        )
    else:
        _generate_with_cryptography(
            cert_path=cert_path,
            key_path=key_path,
            domains=resolved_domains,
            ips=resolved_ips,
            days=days,
        )

    return cert_path, key_path, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sinh chứng chỉ SSL tự ký (fullchain.pem & privkey.pem) cho Nginx Production"
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_CERT_DIR,
        help="Thư mục lưu chứng chỉ (mặc định: nginx/certs)",
    )
    parser.add_argument(
        "--domain",
        action="append",
        dest="domains",
        help="Tên miền SAN (có thể truyền nhiều lần; mặc định: localhost)",
    )
    parser.add_argument(
        "--ip",
        action="append",
        dest="ips",
        help="Địa chỉ IP SAN (có thể truyền nhiều lần; mặc định: 127.0.0.1)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=365,
        help="Số ngày hiệu lực chứng chỉ (mặc định: 365)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Ghi đè nếu chứng chỉ đã tồn tại",
    )
    args = parser.parse_args(argv)

    cert_path, key_path, created = generate_self_signed_cert(
        output_dir=args.out_dir,
        domains=args.domains,
        ips=args.ips,
        days=args.days,
        force=args.force,
    )
    status_label = "Da tao moi" if created else "Da ton tai (bo qua, dung --force de tao lai)"
    print(f"{status_label}: {cert_path} & {key_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
