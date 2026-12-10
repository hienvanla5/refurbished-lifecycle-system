"""Sinh Release Keystore chuẩn PKCS12 (RSA 2048-bit, SHA256withRSA) cho Android App (AND-020).

Mặc định tạo:
    - android-app/refurbcheck-release.jks  (gitignored bởi *.jks)
    - android-app/keystore.properties      (gitignored bởi keystore.properties)

Không ghi cứng mật khẩu trong mã nguồn: tự sinh mật khẩu ngẫu nhiên an toàn bằng `secrets`
trừ khi truyền qua tham số dòng lệnh / biến môi trường.
"""

from __future__ import annotations

import argparse
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path


def _find_keytool() -> str:
    direct = shutil.which("keytool")
    if direct:
        return direct
    java_home = os.environ.get("JAVA_HOME", "").strip()
    if java_home:
        candidate = Path(java_home) / "bin" / ("keytool.exe" if os.name == "nt" else "keytool")
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError(
        "Không tìm thấy lệnh `keytool`. Hãy cài JDK 17/21 hoặc bổ sung JAVA_HOME/bin vào PATH."
    )


def _check_git_ignored(repo_root: Path, paths: list[Path]) -> None:
    if shutil.which("git") is None:
        return
    for target in paths:
        rel = target.relative_to(repo_root).as_posix()
        proc = subprocess.run(
            ["git", "check-ignore", "-q", rel],
            cwd=repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"CẢNH BÁO BẢO MẬT: Tệp nhạy cảm `{rel}` chưa bị .gitignore chặn!"
            )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    repo_root = Path(__file__).resolve().parent.parent
    android_dir = repo_root / "android-app"

    parser = argparse.ArgumentParser(description="Generate Android Release Keystore (AND-020)")
    parser.add_argument("--keystore-name", default="refurbcheck-release.jks")
    parser.add_argument("--alias", default="refurbcheck_release")
    parser.add_argument(
        "--dname",
        default="CN=RefurbCheck Release, OU=Refurbished Device Lifecycle, O=ICTU DATN, L=Thai Nguyen, S=Thai Nguyen, C=VN",
    )
    parser.add_argument("--validity-days", type=int, default=10000)
    parser.add_argument("--force", action="store_true", help="Ghi đè keystore/properties nếu đã tồn tại")
    args = parser.parse_args()

    keystore_path = android_dir / args.keystore_name
    props_path = android_dir / "keystore.properties"

    _check_git_ignored(repo_root, [keystore_path, props_path])

    if keystore_path.is_file() and props_path.is_file() and not args.force:
        print(f"Release keystore đã tồn tại và sẵn sàng: {keystore_path.relative_to(repo_root)}")
        print(f"Cấu hình ký số đã tồn tại: {props_path.relative_to(repo_root)}")
        print("Dùng --force nếu muốn sinh lại cặp khóa mới.")
        return 0

    if args.force:
        if keystore_path.exists():
            keystore_path.unlink()
        if props_path.exists():
            props_path.unlink()

    keytool = _find_keytool()
    store_password = os.environ.get("ANDROID_KEYSTORE_PASSWORD", "").strip() or (
        "Rdl-" + secrets.token_hex(12)
    )
    key_password = os.environ.get("ANDROID_KEY_PASSWORD", "").strip() or store_password

    cmd = [
        keytool,
        "-genkeypair",
        "-v",
        "-storetype",
        "PKCS12",
        "-keystore",
        str(keystore_path),
        "-alias",
        args.alias,
        "-keyalg",
        "RSA",
        "-keysize",
        "2048",
        "-sigalg",
        "SHA256withRSA",
        "-validity",
        str(args.validity_days),
        "-storepass",
        store_password,
        "-keypass",
        key_password,
        "-dname",
        args.dname,
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        print("LỖI khi tạo release keystore bằng keytool:", file=sys.stderr)
        print(proc.stderr or proc.stdout, file=sys.stderr)
        return proc.returncode

    props_content = (
        "# Sinh tự động bởi scripts/generate_android_keystore.py (gitignored)\n"
        f"storeFile={args.keystore_name}\n"
        f"storePassword={store_password}\n"
        f"keyAlias={args.alias}\n"
        f"keyPassword={key_password}\n"
    )
    props_path.write_text(props_content, encoding="utf-8")

    # Đọc thông tin công khai (DN + SHA-256 fingerprint) không in mật khẩu
    list_proc = subprocess.run(
        [
            keytool,
            "-list",
            "-v",
            "-keystore",
            str(keystore_path),
            "-alias",
            args.alias,
            "-storepass",
            store_password,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    print(f"Đã tạo thành công Release Keystore PKCS12 (RSA 2048): {keystore_path.relative_to(repo_root)}")
    print(f"Đã ghi cấu hình ký số cục bộ (đã gitignore): {props_path.relative_to(repo_root)}")
    for line in (list_proc.stdout or "").splitlines():
        stripped = line.strip()
        if any(
            stripped.startswith(prefix)
            for prefix in ("Owner:", "Valid from:", "SHA256:", "Signature algorithm name:")
        ):
            print(f"  {stripped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
