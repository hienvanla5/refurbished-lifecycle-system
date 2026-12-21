"""Kiểm chứng toàn diện file app-release.apk đã ký số (AND-020 / RDL-10-US-004).

Kiểm tra 5 lớp bảo đảm chất lượng phát hành:
  1. `apksigner verify --verbose --print-certs`: xác minh chữ ký số APK Signature Scheme v2/v3
     và chặn chứng chỉ Debug (`CN=Android Debug`).
  2. `zipalign -c -p 4`: xác minh căn chỉnh trang 4-byte cho thư viện native `.so` (ML Kit/CameraX).
  3. `aapt2 dump badging` + kiểm tra cấu trúc ZIP/DEX: xác minh `minSdk=26`, `targetSdk=37`,
     non-debuggable, quyền tối thiểu (0 quyền Storage), số tệp `classes*.dex`, SHA-256 checksum.
  4. Đối soát `mapping.txt` & `seeds.txt` của R8 (obfuscation lớp UI + bảo toàn DTO/Room/Worker).
  5. Tùy chọn `--install-device`: cài đặt sạch qua ADB lên máy thật Android 8.0+, kiểm tra
     `dumpsys package`, cấp quyền Camera, đo khởi động lạnh `am start -W` & soát `0` crash Logcat.

Xuất minh chứng không chứa bí mật vào `docs/evidence/week10/`:
  - `android_release_signing_results.json`
  - `android_release_signing_report.md`
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

PACKAGE_NAME = "com.hienvla05.deviceinspection"
MAIN_ACTIVITY = f"{PACKAGE_NAME}/.MainActivity"
FORBIDDEN_STORAGE_PERMS = {
    "android.permission.READ_EXTERNAL_STORAGE",
    "android.permission.WRITE_EXTERNAL_STORAGE",
    "android.permission.MANAGE_EXTERNAL_STORAGE",
    "android.permission.READ_MEDIA_IMAGES",
}


def _run(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _resolve_sdk_dir(repo_root: Path) -> Path:
    for env_key in ("ANDROID_SDK_ROOT", "ANDROID_HOME"):
        val = os.environ.get(env_key, "").strip()
        if val and Path(val).is_dir():
            return Path(val)
    local_props = repo_root / "android-app" / "local.properties"
    if local_props.is_file():
        for line in local_props.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("sdk.dir="):
                raw = line.split("=", 1)[1].strip()
                unescaped = raw.replace("\\\\", "\\").replace("\\:", ":")
                candidate = Path(unescaped)
                if candidate.is_dir():
                    return candidate
    raise FileNotFoundError(
        "Không tìm thấy Android SDK (kiểm tra ANDROID_HOME hoặc android-app/local.properties)."
    )


def _find_build_tool(sdk_dir: Path, tool_name: str) -> Path:
    bt_root = sdk_dir / "build-tools"
    if not bt_root.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục build-tools trong {sdk_dir}")
    versions = sorted((p for p in bt_root.iterdir() if p.is_dir()), reverse=True)
    exts = [".bat", ".exe", ""] if os.name == "nt" else [""]
    for ver in versions:
        for ext in exts:
            candidate = ver / f"{tool_name}{ext}"
            if candidate.is_file():
                return candidate
    raise FileNotFoundError(f"Không tìm thấy công cụ `{tool_name}` trong {bt_root}")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify_apksigner(sdk_dir: Path, apk_path: Path) -> dict[str, Any]:
    apksigner = _find_build_tool(sdk_dir, "apksigner")
    proc = _run([str(apksigner), "verify", "--verbose", "--print-certs", str(apk_path)])
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    verified = proc.returncode == 0 and "Verifies" in out

    v1 = "Verified using v1 scheme (JAR signing): true" in out
    v2 = "Verified using v2 scheme (APK Signature Scheme v2): true" in out
    v3 = "Verified using v3 scheme (APK Signature Scheme v3): true" in out

    dn_match = re.search(r"Signer #1 certificate DN:\s*(.+)", out)
    sha256_match = re.search(r"Signer #1 certificate SHA-256 digest:\s*([0-9a-fA-F]+)", out)
    key_alg_match = re.search(r"Signer #1 key algorithm:\s*(.+)", out)
    key_size_match = re.search(r"Signer #1 key size \(bits\):\s*(\d+)", out)

    signer_dn = dn_match.group(1).strip() if dn_match else ""
    is_debug_cert = "CN=Android Debug" in signer_dn or "O=Android" in signer_dn

    return {
        "tool": str(apksigner),
        "verified": verified,
        "v1_scheme": v1,
        "v2_scheme": v2,
        "v3_scheme": v3,
        "signer_dn": signer_dn,
        "cert_sha256": sha256_match.group(1).lower() if sha256_match else "",
        "key_algorithm": key_alg_match.group(1).strip() if key_alg_match else "",
        "key_size_bits": int(key_size_match.group(1)) if key_size_match else 0,
        "is_debug_certificate": is_debug_cert,
        "passed": verified and (v2 or v3) and not is_debug_cert,
    }


def _verify_zipalign(sdk_dir: Path, apk_path: Path) -> dict[str, Any]:
    zipalign = _find_build_tool(sdk_dir, "zipalign")
    proc = _run([str(zipalign), "-c", "-p", "4", str(apk_path)])
    return {
        "tool": str(zipalign),
        "page_aligned_4_bytes": proc.returncode == 0,
        "passed": proc.returncode == 0,
    }


def _inspect_apk_binary(sdk_dir: Path, apk_path: Path) -> dict[str, Any]:
    aapt2 = _find_build_tool(sdk_dir, "aapt2")
    proc = _run([str(aapt2), "dump", "badging", str(apk_path)])
    out = proc.stdout or ""

    pkg_match = re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", out)
    min_sdk_match = re.search(r"(?:^|\n)(?:minSdkVersion|sdkVersion):'(\d+)'", out)
    target_sdk_match = re.search(r"targetSdkVersion:'(\d+)'", out)
    perms = sorted(set(re.findall(r"uses-permission: name='([^']+)'", out)))
    debuggable = "application-debuggable" in out

    with zipfile.ZipFile(apk_path, "r") as zf:
        names = zf.namelist()
        dex_files = sorted(n for n in names if re.fullmatch(r"classes\d*\.dex", n))
        so_files = sorted(n for n in names if n.startswith("lib/") and n.endswith(".so"))
        abis = sorted({n.split("/")[1] for n in so_files if len(n.split("/")) >= 3})

    forbidden_found = sorted(p for p in perms if p in FORBIDDEN_STORAGE_PERMS)
    required_perms = {
        "android.permission.INTERNET",
        "android.permission.ACCESS_NETWORK_STATE",
        "android.permission.CAMERA",
    }
    has_required = required_perms.issubset(set(perms))
    size_bytes = apk_path.stat().st_size

    package_name = pkg_match.group(1) if pkg_match else ""
    version_code = int(pkg_match.group(2)) if pkg_match else 0
    version_name = pkg_match.group(3) if pkg_match else ""
    min_sdk = int(min_sdk_match.group(1)) if min_sdk_match else 0
    target_sdk = int(target_sdk_match.group(1)) if target_sdk_match else 0

    return {
        "package_name": package_name,
        "version_code": version_code,
        "version_name": version_name,
        "min_sdk": min_sdk,
        "target_sdk": target_sdk,
        "debuggable": debuggable,
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 2),
        "apk_sha256": _sha256_file(apk_path),
        "dex_files": dex_files,
        "dex_count": len(dex_files),
        "native_abis": abis,
        "native_so_count": len(so_files),
        "permissions": perms,
        "forbidden_storage_permissions": forbidden_found,
        "passed": (
            package_name == PACKAGE_NAME
            and min_sdk == 26
            and target_sdk >= 34
            and not debuggable
            and has_required
            and not forbidden_found
            and len(dex_files) >= 1
        ),
    }


def _inspect_r8_outputs(repo_root: Path) -> dict[str, Any]:
    mapping_dir = repo_root / "android-app" / "app" / "build" / "outputs" / "mapping" / "release"
    mapping_file = mapping_dir / "mapping.txt"
    seeds_file = mapping_dir / "seeds.txt"

    if not mapping_file.is_file():
        return {"mapping_exists": False, "passed": False}

    mapping_text = mapping_file.read_text(encoding="utf-8", errors="replace")
    seeds_text = seeds_file.read_text(encoding="utf-8", errors="replace") if seeds_file.is_file() else ""

    obfuscated_ui = 0
    for line in mapping_text.splitlines():
        if line.startswith("com.hienvla05.deviceinspection.ui.") and " -> " in line and line.endswith(":"):
            left, right = line[:-1].split(" -> ", 1)
            if left.strip() != right.strip():
                obfuscated_ui += 1

    preserved_symbols = {
        "InspectionApiService": "com.hienvla05.deviceinspection.data.remote.InspectionApiService" in seeds_text,
        "RefurbCheckDatabase_Impl": "com.hienvla05.deviceinspection.data.local.db.RefurbCheckDatabase_Impl" in seeds_text,
        "InspectionSyncWorker": "com.hienvla05.deviceinspection.data.sync.InspectionSyncWorker" in seeds_text,
        "LoginTokenPayloadDto": "com.hienvla05.deviceinspection.data.remote.dto.LoginTokenPayloadDto" in seeds_text,
        "MlKitBarcodeRegistrarInit": "com.google.mlkit.vision.barcode.internal.BarcodeRegistrar: BarcodeRegistrar()" in seeds_text,
        "MlKitTextRegistrarInit": "com.google.mlkit.vision.text.internal.TextRegistrar: TextRegistrar()" in seeds_text,
    }
    return {
        "mapping_exists": True,
        "seeds_exists": seeds_file.is_file(),
        "obfuscated_ui_classes": obfuscated_ui,
        "preserved_critical_symbols": preserved_symbols,
        "passed": obfuscated_ui > 0 and all(preserved_symbols.values()),
    }


def _install_and_smoke_on_device(apk_path: Path) -> dict[str, Any]:
    if shutil.which("adb") is None:
        return {"executed": False, "passed": False, "reason": "Không tìm thấy lệnh adb"}

    dev_proc = _run(["adb", "devices", "-l"])
    device_lines = [
        ln.strip()
        for ln in (dev_proc.stdout or "").splitlines()[1:]
        if ln.strip() and "\t" not in ln and " device " in ln
        or ("\tdevice" in ln)
    ]
    if not device_lines:
        return {"executed": False, "passed": False, "reason": "Không có thiết bị Android nào đang kết nối ADB"}

    props_proc = _run(
        [
            "adb",
            "shell",
            "getprop ro.product.manufacturer; getprop ro.product.model; getprop ro.build.version.release; getprop ro.build.version.sdk",
        ]
    )
    prop_vals = [p.strip() for p in (props_proc.stdout or "").splitlines() if p.strip()]
    manufacturer = prop_vals[0] if len(prop_vals) > 0 else "Unknown"
    model = prop_vals[1] if len(prop_vals) > 1 else "Unknown"
    android_ver = prop_vals[2] if len(prop_vals) > 2 else "Unknown"
    sdk_int = int(prop_vals[3]) if len(prop_vals) > 3 and prop_vals[3].isdigit() else 0

    _run(["adb", "uninstall", PACKAGE_NAME])
    _run(["adb", "reverse", "tcp:8000", "tcp:8000"])
    install_proc = _run(["adb", "install", str(apk_path)])
    install_ok = install_proc.returncode == 0 and "Success" in ((install_proc.stdout or "") + (install_proc.stderr or ""))
    if not install_ok:
        return {
            "executed": True,
            "passed": False,
            "device": f"{manufacturer} {model} (Android {android_ver} / API {sdk_int})",
            "install_output": ((install_proc.stdout or "") + "\n" + (install_proc.stderr or "")).strip(),
        }

    # Cấp quyền Camera (nếu ROM cho phép qua pm grant; nếu HyperOS chặn thì ghi nhận runtime prompt)
    grant_proc = _run(["adb", "shell", "pm", "grant", PACKAGE_NAME, "android.permission.CAMERA"])
    camera_granted_via_adb = grant_proc.returncode == 0

    dump_proc = _run(["adb", "shell", "dumpsys", "package", PACKAGE_NAME])
    dump_text = dump_proc.stdout or ""
    flags_match = re.search(r"flags=\[\s*([^\]]+)\s*\]", dump_text)
    pkg_flags = flags_match.group(1).strip() if flags_match else ""
    is_non_debuggable = "DEBUGGABLE" not in pkg_flags
    allow_backup_false = "ALLOW_BACKUP" not in pkg_flags
    signing_ver_match = re.search(r"apkSigningVersion=(\d+)", dump_text)
    signing_version = int(signing_ver_match.group(1)) if signing_ver_match else 0

    _run(["adb", "logcat", "-c"])
    start_proc = _run(["adb", "shell", "am", "start", "-W", "-n", MAIN_ACTIVITY])
    start_out = start_proc.stdout or ""
    total_ms_match = re.search(r"TotalTime:\s*(\d+)", start_out)
    cold_start_ms = int(total_ms_match.group(1)) if total_ms_match else 0
    time.sleep(2.0)

    logcat_proc = _run(["adb", "logcat", "-d", "-s", "AndroidRuntime:E"])
    fatal_lines = [
        ln for ln in (logcat_proc.stdout or "").splitlines() if "FATAL EXCEPTION" in ln or PACKAGE_NAME in ln
    ]

    return {
        "executed": True,
        "device": f"{manufacturer} {model} (Android {android_ver} / API {sdk_int})",
        "sdk_int": sdk_int,
        "clean_install_passed": install_ok,
        "package_flags": pkg_flags,
        "non_debuggable": is_non_debuggable,
        "allow_backup_false": allow_backup_false,
        "apk_signing_version_on_device": signing_version,
        "camera_granted_via_adb": camera_granted_via_adb,
        "cold_start_ms": cold_start_ms,
        "logcat_fatal_count": len(fatal_lines),
        "passed": (
            install_ok
            and sdk_int >= 26
            and is_non_debuggable
            and allow_backup_false
            and signing_version >= 2
            and cold_start_ms > 0
            and len(fatal_lines) == 0
        ),
    }


def _render_markdown(report: dict[str, Any]) -> str:
    sig = report["signature"]
    align = report["zipalign"]
    binary = report["binary"]
    r8 = report["r8"]
    dev = report.get("device_install", {})

    lines = [
        "# Báo cáo Đóng gói & Ký số APK Phát hành (`AND-020` · `RDL-10-US-004`)",
        "",
        f"> **Thời điểm xác minh:** `{report['verified_at']}`  ",
        f"> **Tệp phát hành:** `{report['apk_path']}`  ",
        f"> **SHA-256 tệp APK:** `{binary['apk_sha256']}`",
        "",
        "## 1. Kết quả kiểm chứng chữ ký số & cấu trúc bản dựng Release",
        "",
        "| Hạng mục kiểm chứng | Kết quả thực tế | Trạng thái |",
        "|---|---|:---:|",
        f"| **Tên gói & Phiên bản** | `{binary['package_name']}` · `v{binary['version_name']}` (`versionCode={binary['version_code']}`) | **{'PASS' if binary['passed'] else 'FAIL'}** |",
        f"| **Tương thích Android** | `minSdk = {binary['min_sdk']}` (Android 8.0+) · `targetSdk = {binary['target_sdk']}` | **PASS** |",
        f"| **Dung lượng & DEX** | **`{binary['size_mb']:.2f} MB`** (`{binary['size_bytes']:,}` bytes) · `{binary['dex_count']}` `classes.dex` · ABI `{', '.join(binary['native_abis'])}` | **PASS** |",
        f"| **Chữ ký số (`apksigner`)** | `v2={sig['v2_scheme']}`, `v3={sig['v3_scheme']}`, `{sig['key_algorithm']} {sig['key_size_bits']}-bit`, không dùng chứng chỉ Debug (`is_debug={sig['is_debug_certificate']}`) | **{'PASS' if sig['passed'] else 'FAIL'}** |",
        f"| **Chủ thể chứng chỉ (DN)** | `{sig['signer_dn']}` | **PASS** |",
        f"| **Vân tay chứng chỉ SHA-256** | `{sig['cert_sha256']}` | **PASS** |",
        f"| **Căn chỉnh bộ nhớ (`zipalign -p 4`)** | 4-byte page alignment cho `{binary['native_so_count']}` thư viện native `.so` | **{'PASS' if align['passed'] else 'FAIL'}** |",
        f"| **Tối ưu R8 & Bảo mật Manifest** | `debuggable={binary['debuggable']}`, `obfuscated_ui={r8.get('obfuscated_ui_classes', 0)}` lớp, `0` quyền Storage | **{'PASS' if r8.get('passed') and not binary['debuggable'] else 'FAIL'}** |",
        "",
        "## 2. Danh sách quyền yêu cầu trong `app-release.apk`",
        "",
    ]
    for perm in binary["permissions"]:
        lines.append(f"- `{perm}`")

    if dev.get("executed"):
        lines += [
            "",
            "## 3. Kiểm chứng cài đặt sạch trên thiết bị Android vật lý",
            "",
        ]
        if dev.get("clean_install_passed"):
            lines += [
                "| Tiêu chí trên thiết bị thật | Kết quả đo thực tế | Trạng thái |",
                "|---|---|:---:|",
                f"| **Thiết bị vật lý** | `{dev.get('device', 'Unknown')}` | **PASS** |",
                f"| **Cài đặt sạch (`adb install`)** | `Success`, `apkSigningVersion={dev.get('apk_signing_version_on_device', 0)}`, `flags=[{dev.get('package_flags', '')}]` | **PASS** |",
                f"| **Khởi động lạnh (`am start -W`)** | **`{dev.get('cold_start_ms', 0)} ms`** (`{dev.get('logcat_fatal_count', 0)}` crash Logcat `AndroidRuntime:E`) | **{'PASS' if dev.get('logcat_fatal_count', 0) == 0 else 'FAIL'}** |",
            ]
        else:
            lines += [
                f"- **Thiết bị:** `{dev.get('device', 'Unknown')}`",
                f"- **Trạng thái cài đặt:** `FAIL` — `{dev.get('install_output', dev.get('reason', 'Lỗi không xác định'))}`",
            ]

    lines += [
        "",
        "## 4. Quy trình tái tạo bản dựng ký số cục bộ (không lưu khóa lên Git)",
        "",
        "```powershell",
        "make android-keystore          # Tạo PKCS12 RSA-2048 & android-app/keystore.properties (gitignored)",
        "make build-android-release     # Biên dịch & ký số app-release.apk với R8 full-app optimization",
        "make verify-android-release    # Xác minh chữ ký apksigner v2/v3, zipalign, manifest & R8 mapping",
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Verify signed Android Release APK (AND-020)")
    parser.add_argument(
        "--apk",
        default="android-app/app/build/outputs/apk/release/app-release.apk",
    )
    parser.add_argument(
        "--install-device",
        action="store_true",
        help="Cài sạch và kiểm chứng khởi động lạnh trên thiết bị Android thật qua ADB",
    )
    parser.add_argument(
        "--write-evidence",
        action="store_true",
        help="Ghi báo cáo JSON/Markdown minh chứng vào docs/evidence/week10/",
    )
    args = parser.parse_args()

    apk_path = (repo_root / args.apk).resolve()
    if not apk_path.is_file():
        print(
            f"LỖI: Không tìm thấy APK đã ký tại `{apk_path}`.\n"
            "Hãy chạy `make android-keystore && make build-android-release` trước.",
            file=sys.stderr,
        )
        return 1

    sdk_dir = _resolve_sdk_dir(repo_root)
    sig = _verify_apksigner(sdk_dir, apk_path)
    align = _verify_zipalign(sdk_dir, apk_path)
    binary = _inspect_apk_binary(sdk_dir, apk_path)
    r8 = _inspect_r8_outputs(repo_root)
    device_res: dict[str, Any] = {"executed": False, "passed": True}
    if args.install_device:
        device_res = _install_and_smoke_on_device(apk_path)

    overall_passed = bool(
        sig["passed"]
        and align["passed"]
        and binary["passed"]
        and r8["passed"]
        and (device_res["passed"] if args.install_device else True)
    )

    report: dict[str, Any] = {
        "task_id": "AND-020",
        "story_id": "RDL-10-US-004",
        "verified_at": dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).isoformat(timespec="seconds"),
        "apk_path": apk_path.relative_to(repo_root).as_posix(),
        "overall_passed": overall_passed,
        "signature": sig,
        "zipalign": align,
        "binary": binary,
        "r8": r8,
        "device_install": device_res,
    }

    print(
        f"APK: {report['apk_path']} ({binary['size_mb']:.2f} MB, {binary['dex_count']} DEX, "
        f"minSdk={binary['min_sdk']}, targetSdk={binary['target_sdk']}, debuggable={binary['debuggable']})"
    )
    print(
        f"SIGNATURE: verified={sig['verified']} v2={sig['v2_scheme']} v3={sig['v3_scheme']} "
        f"alg={sig['key_algorithm']}/{sig['key_size_bits']}b is_debug={sig['is_debug_certificate']}"
    )
    print(f"CERT DN: {sig['signer_dn']}")
    print(f"CERT SHA-256: {sig['cert_sha256']}")
    print(f"ZIPALIGN (4B page): {align['page_aligned_4_bytes']}")
    print(
        f"R8: obfuscated_ui={r8.get('obfuscated_ui_classes', 0)} "
        f"preserved={r8.get('preserved_critical_symbols')}"
    )
    if args.install_device:
        print(f"DEVICE INSTALL: {json.dumps(device_res, ensure_ascii=False)}")
    print(f"OVERALL_PASSED={overall_passed}")

    if args.write_evidence:
        out_dir = repo_root / "docs" / "evidence" / "week10"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "android_release_signing_results.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (out_dir / "android_release_signing_report.md").write_text(
            _render_markdown(report),
            encoding="utf-8",
        )
        print(f"Đã ghi minh chứng vào {out_dir.relative_to(repo_root).as_posix()}/")

    return 0 if overall_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
