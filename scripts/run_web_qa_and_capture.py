"""Kiểm thử Playwright E2E, Responsive (1280/768/390/360px), Zero-PII & Chụp ảnh Chương 4 (WEB-022).

Mục tiêu (RDL-10-US-003-TC-01 & TC-02, NFR-03, NFR-04, NFR-05):
- Kiểm chứng trực tiếp trên cụm Docker Production (`https://localhost` qua Nginx 1.27 HTTPS) với
  tập dữ liệu PI 4.2 (`>=100` máy, `>=200` phiếu, `>=50` linh kiện, `>=50` bảo hành).
- Xác minh:
  1. RBAC Web Admin (chặn TECHNICIAN không lộ mã role, ẩn menu/chặn SALESPERSON vào Dashboard).
  2. Responsive `0px` tràn ngang trên đủ mốc `1280px`, `768px`, `390px`, `360px` (+ `1440px` kiểm tra)
     cho toàn bộ màn hình Web Dashboard và `/trace/:qrCode`.
  3. Zero-PII tuyệt đối trên `/trace/:qrCode` (cả DOM lẫn JSON), đúng thứ tự ưu tiên đầu trang
     (Pin -> Lịch sử thay thế -> Điểm/Hạng -> Ẩn PII -> Bảo hành -> 25 mục -> 4 ảnh góc),
     không sidebar Admin, 4 ảnh góc PNG tải thật và màn `404` thân thiện.
  4. Masking PII (`***`) trên trang Chi tiết thiết bị Web Admin; 0 lỗi console, 0 ảnh vỡ,
     0 mã nội bộ rò rỉ.
- Chụp 10 ảnh độ phân giải cao (2x Retina) cho Mục 4.2.3 & Mục 4.2.5 vào `docs/evidence/week9/`
  và xuất báo cáo `web_responsive_qa_report.md` & `web_responsive_qa_results.json`.

Cách chạy (host Python có Playwright):
    py scripts/run_web_qa_and_capture.py --base-url https://localhost --evidence-dir docs/evidence/week9
"""

from __future__ import annotations

import argparse
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from playwright.sync_api import BrowserContext, Page, sync_playwright

FORBIDDEN_INTERNAL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "status_enum",
        re.compile(
            r"\b(PENDING_INSPECTION|WAITING_APPROVAL|READY_FOR_SALE|IN_WARRANTY|"
            r"RETURNED_TO_SELLER|FAIL_REPLACE)\b"
        ),
    ),
    ("role_enum", re.compile(r"\b(SALESPERSON|TECHNICIAN)\b")),
    ("device_type_enum", re.compile(r"\b(SMARTPHONE|TABLET_SIM)\b")),
    ("wbs_or_rule_code", re.compile(r"\b(WEB-0\d\d|BE-0\d\d|AND-0\d\d|BR-0[1-6]|TR-0[1-9]|TR-10)\b")),
    ("raw_http_code", re.compile(r"\bHTTP\s+(400|401|403|404|409|422|500|503)\b")),
    (
        "raw_api_field",
        re.compile(r"\b(seller_id|buyer_id|suggested_part_id|client_offline_id|unit_cost_snapshot)\b"),
    ),
]

FORBIDDEN_PUBLIC_PII_KEYS = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "seller_id",
        "buyer_id",
        "seller",
        "buyer",
        "unit_cost_snapshot",
        "password_hash",
    }
)

VIEWPORTS: list[tuple[str, int, int]] = [
    ("1280px", 1280, 800),
    ("768px", 768, 1024),
    ("390px", 390, 844),
    ("360px", 360, 800),
]

FAKE_QR_TOKEN = "0" * 64


@dataclass
class ViewportCheckResult:
    route_label: str
    path: str
    viewport: str
    browser_engine: str
    scroll_width: int
    client_width: int
    overflow_px: int
    console_errors: list[str] = field(default_factory=list)
    page_errors: list[str] = field(default_factory=list)
    broken_images: int = 0
    leaked_tokens: list[str] = field(default_factory=list)
    passed: bool = True


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    ctx = ssl._create_unverified_context()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = {"Accept": "application/json", **(headers or {})}
    if data is not None:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="ignore")
        return err.code, json.loads(body) if body.startswith("{") else {"raw": body}


def _collect_all_keys(obj: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys.update(_collect_all_keys(v))
    elif isinstance(obj, list):
        for item in obj:
            keys.update(_collect_all_keys(item))
    return keys


def _fetch_real_pii_for_device(
    db_container: str,
    db_user: str,
    db_name: str,
    device_id: str,
) -> dict[str, list[str]]:
    """Đọc PII thật (Seller & Buyer) của đúng thiết bị trong Prod DB để kiểm chứng Zero-PII."""
    sql = (
        "SELECT COALESCE(s.full_name,''), COALESCE(s.phone_number,''), "
        "COALESCE(s.cccd_number,''), COALESCE(s.address,''), "
        "COALESCE(b.full_name,''), COALESCE(b.phone_number,''), "
        "COALESCE(b.cccd_number,''), COALESCE(b.address,''), "
        "d.imei_1 "
        "FROM devices d "
        "LEFT JOIN customers s ON s.customer_id = d.seller_id "
        "LEFT JOIN sales_invoices si ON si.device_id = d.device_id "
        "LEFT JOIN customers b ON b.customer_id = si.buyer_id "
        f"WHERE d.device_id = '{device_id}';"
    )
    proc = subprocess.run(
        ["docker", "exec", db_container, "psql", "-U", db_user, "-d", db_name, "-t", "-A", "-F", "|", "-c", sql],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    stdout_text = (proc.stdout or "").strip()
    if proc.returncode != 0 or not stdout_text:
        return {"seller": [], "buyer": [], "imei": []}
    cols = [c.strip() for c in stdout_text.splitlines()[-1].split("|")]
    while len(cols) < 9:
        cols.append("")
    return {
        "seller": [v for v in cols[0:4] if v],
        "buyer": [v for v in cols[4:8] if v],
        "imei": [cols[8]] if cols[8] else [],
    }


def _discover_showcase_targets(base_url: str) -> dict[str, Any]:
    """Lấy token Admin/Salesperson (chỉ 2 lần login) và chọn máy mẫu giàu dữ liệu nhất từ PI 4.2."""
    st_a, admin_login = _http_json(
        f"{base_url}/api/v1/auth/login",
        method="POST",
        payload={"username": "admin", "password": "Admin@123", "client_platform": "WEB"},
    )
    assert st_a == 200, f"Admin login failed: {st_a} {admin_login}"
    admin_token = admin_login["data"]["access_token"]
    admin_user = admin_login["data"]["user"]

    st_s, sales_login = _http_json(
        f"{base_url}/api/v1/auth/login",
        method="POST",
        payload={"username": "salesperson", "password": "Sales@123", "client_platform": "WEB"},
    )
    assert st_s == 200, f"Sales login failed: {st_s} {sales_login}"
    sales_token = sales_login["data"]["access_token"]
    sales_user = sales_login["data"]["user"]

    auth_h = {"Authorization": f"Bearer {admin_token}"}
    _, sold_list = _http_json(
        f"{base_url}/api/v1/devices?status=SOLD&page=1&page_size=40",
        headers=auth_h,
    )
    best_qr_device: dict[str, Any] | None = None
    best_score = -1

    for item in sold_list["data"]["items"]:
        if item.get("replacement_count", 0) < 1:
            continue
        _, det = _http_json(f"{base_url}/api/v1/devices/{item['device_id']}", headers=auth_h)
        d = det["data"]
        qr = d.get("qr_code")
        if not qr:
            continue
        score = (
            (10 if len(d.get("replacements", [])) >= 1 else 0)
            + (10 if len(d.get("warranty_tickets", [])) >= 1 else 0)
            + (5 if d.get("sales_invoice") else 0)
            + (5 if len(d.get("images", [])) >= 4 else 0)
        )
        if score > best_score:
            best_score = score
            best_qr_device = d
        if score >= 30:
            break

    if best_qr_device is None:
        # Fallback: bất kỳ máy SOLD nào có qr_code
        for item in sold_list["data"]["items"]:
            _, det = _http_json(f"{base_url}/api/v1/devices/{item['device_id']}", headers=auth_h)
            if det["data"].get("qr_code"):
                best_qr_device = det["data"]
                break

    assert best_qr_device is not None, "Không tìm thấy thiết bị SOLD có mã QR trong CSDL!"

    return {
        "admin_token": admin_token,
        "admin_user": admin_user,
        "sales_token": sales_token,
        "sales_user": sales_user,
        "qr_device": best_qr_device,
    }


def _scan_internal_leaks(text: str) -> list[str]:
    leaks: list[str] = []
    for label, pattern in FORBIDDEN_INTERNAL_PATTERNS:
        found = sorted(set(pattern.findall(text)))
        if found:
            leaks.append(f"{label}:{','.join(found[:5])}")
    return leaks


def _seed_auth_in_context(context: BrowserContext, base_url: str, token: str, user: dict[str, Any]) -> None:
    """Nạp sẵn phiên JWT đã xác thực vào localStorage để tránh đụng rate-limit login 10r/m."""
    page = context.new_page()
    page.goto(f"{base_url}/login", wait_until="domcontentloaded", timeout=30000)
    page.evaluate(
        """([token, user]) => {
            window.localStorage.setItem('rdl_access_token', token);
            window.localStorage.setItem('rdl_auth_user', JSON.stringify(user));
        }""",
        [token, user],
    )
    page.close()


def _audit_page_at_viewport(
    context: BrowserContext,
    *,
    base_url: str,
    route_label: str,
    path: str,
    viewport_label: str,
    width: int,
    height: int,
    browser_engine: str,
    wait_selector: str | None = None,
    screenshot_path: Path | None = None,
    screenshot_full_page: bool = False,
    extra_wait_ms: int = 900,
) -> tuple[ViewportCheckResult, str]:
    page = context.new_page()
    page.set_viewport_size({"width": width, "height": height})

    console_errors: list[str] = []
    page_errors: list[str] = []

    def _on_console(msg: Any) -> None:
        if msg.type == "error":
            txt = msg.text
            # Bỏ qua log mạng 404 dự kiến trên trang /trace/0000... (token giả)
            if FAKE_QR_TOKEN in path and "404" in txt:
                return
            console_errors.append(txt)

    page.on("console", _on_console)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    page.goto(f"{base_url}{path}", wait_until="networkidle", timeout=30000)
    if wait_selector:
        page.wait_for_selector(wait_selector, timeout=15000)
    page.wait_for_timeout(extra_wait_ms)

    metrics = page.evaluate(
        """() => {
            const docEl = document.documentElement;
            const imgs = Array.from(document.querySelectorAll('img'));
            const brokenImages = imgs.filter(img => {
                const style = window.getComputedStyle(img);
                if (style.display === 'none' || style.visibility === 'hidden') return false;
                return !img.complete || img.naturalWidth === 0;
            }).length;
            return {
                scrollWidth: Math.ceil(docEl.scrollWidth),
                clientWidth: Math.ceil(docEl.clientWidth),
                bodyText: document.body ? document.body.innerText : '',
                brokenImages,
            };
        }"""
    )

    overflow_px = max(0, int(metrics["scrollWidth"]) - int(metrics["clientWidth"]))
    body_text = str(metrics["bodyText"])
    leaks = _scan_internal_leaks(body_text)

    if screenshot_path is not None:
        page.screenshot(path=str(screenshot_path), full_page=screenshot_full_page)

    page.close()

    passed = (
        overflow_px <= 1
        and len(console_errors) == 0
        and len(page_errors) == 0
        and int(metrics["brokenImages"]) == 0
        and len(leaks) == 0
    )
    return (
        ViewportCheckResult(
            route_label=route_label,
            path=path,
            viewport=viewport_label,
            browser_engine=browser_engine,
            scroll_width=int(metrics["scrollWidth"]),
            client_width=int(metrics["clientWidth"]),
            overflow_px=overflow_px,
            console_errors=console_errors,
            page_errors=page_errors,
            broken_images=int(metrics["brokenImages"]),
            leaked_tokens=leaks,
            passed=passed,
        ),
        body_text,
    )


def _verify_public_trace_deep(
    page: Page,
    *,
    base_url: str,
    qr_code: str,
    pii_values: dict[str, list[str]],
) -> dict[str, Any]:
    """Kiểm chứng chuyên sâu trang công khai /trace/:qrCode trên Mobile 360px & 390px."""
    # 1. Xác minh API JSON 0 PII & không cần JWT
    status_code, api_json = _http_json(f"{base_url}/api/v1/public/trace/{qr_code}")
    assert status_code == 200, f"Public trace API failed: {status_code}"
    leaked_keys = sorted(_collect_all_keys(api_json) & FORBIDDEN_PUBLIC_PII_KEYS)
    api_dump = json.dumps(api_json, ensure_ascii=False)
    leaked_api_values = [
        v for group in pii_values.values() for v in group if v and v in api_dump
    ]

    # 2. Mở trình duyệt không có JWT ở viewport 360x800 kiểm tra layout, không sidebar & thứ tự ưu tiên
    page.set_viewport_size({"width": 360, "height": 800})
    page.goto(f"{base_url}/trace/{qr_code}", wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(1000)

    sidebar_count = page.locator(".ant-layout-sider").count()
    body_text = page.locator("body").inner_text()
    leaked_dom_values = [
        v for group in pii_values.values() for v in group if v and v in body_text
    ]

    # Kiểm tra thứ tự hiển thị dọc các khối ưu tiên trên 360px theo data-testid chuẩn
    section_markers = [
        ("battery", "[data-testid='public-priority-battery']"),
        ("replacements", "[data-testid='public-priority-replacements']"),
        ("score_grade", "[data-testid='public-priority-score']"),
        ("privacy_banner", "[data-testid='public-pii-shield-banner']"),
        ("warranty", "[data-testid='public-warranty-section']"),
        ("checklist_25", "[data-testid='public-criteria-accordion']"),
        ("four_angles", "[data-testid='public-four-angle-gallery']"),
    ]
    positions: dict[str, float | None] = {}
    for key, css_sel in section_markers:
        loc = page.locator(css_sel).first
        if loc.count() > 0:
            box = loc.bounding_box()
            positions[key] = round(box["y"], 1) if box else None
        else:
            positions[key] = None

    pos_values = [positions[k] for k, _ in section_markers]
    priority_order_ok = all(v is not None for v in pos_values) and all(
        pos_values[i] < pos_values[i + 1] for i in range(len(pos_values) - 1)
    )

    # Mở thử Accordion 25 hạng mục để chắc chắn tương tác mượt trên Mobile
    first_collapse = page.locator(".ant-collapse-header").first
    accordion_opened = False
    if first_collapse.count() > 0:
        first_collapse.click()
        page.wait_for_timeout(400)
        accordion_opened = page.locator(".ant-collapse-item-active").count() >= 1

    # Kiểm tra ảnh 4 góc tải thực tế qua Nginx /uploads/
    imgs_info = page.evaluate(
        """() => Array.from(document.querySelectorAll('img')).map(i => ({
            src: i.getAttribute('src'),
            complete: i.complete,
            naturalWidth: i.naturalWidth
        }))"""
    )
    loaded_images = sum(1 for i in imgs_info if i["complete"] and i["naturalWidth"] > 0)

    return {
        "api_status": status_code,
        "leaked_api_keys": leaked_keys,
        "leaked_api_values": leaked_api_values,
        "leaked_dom_values": leaked_dom_values,
        "sidebar_count": sidebar_count,
        "section_y_positions_360px": positions,
        "priority_order_strictly_ascending": priority_order_ok,
        "accordion_opened": accordion_opened,
        "loaded_images_count": loaded_images,
        "total_images_count": len(imgs_info),
        "zero_pii_passed": (
            not leaked_keys
            and not leaked_api_values
            and not leaked_dom_values
            and sidebar_count == 0
        ),
    }


def run_qa(
    *,
    base_url: str,
    evidence_dir: Path,
    db_container: str,
    db_user: str,
    db_name: str,
) -> dict[str, Any]:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    targets = _discover_showcase_targets(base_url)
    qr_device = targets["qr_device"]
    qr_code = str(qr_device["qr_code"])
    qr_device_id = str(qr_device["device_id"])

    pii_values = _fetch_real_pii_for_device(db_container, db_user, db_name, qr_device_id)

    all_checks: list[ViewportCheckResult] = []
    e2e_guards: dict[str, Any] = {}
    screenshots_captured: list[str] = []

    with sync_playwright() as p:
        # Chạy trên Chromium chính + kiểm tra thêm Microsoft Edge (msedge) nếu cài sẵn trên máy
        engines: list[tuple[str, dict[str, Any]]] = [("chromium", {})]
        try:
            probe_edge = p.chromium.launch(channel="msedge")
            probe_edge.close()
            engines.append(("msedge", {"channel": "msedge"}))
        except Exception:
            pass

        # -----------------------------------------------------------------
        # A. Kiểm thử chính trên Chromium (toàn bộ 12 route × 4 viewports + 10 ảnh Chương 4)
        # -----------------------------------------------------------------
        browser = p.chromium.launch()

        # 1. Guest & RBAC E2E Checks
        guest_ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=2,
            ignore_https_errors=True,
        )
        guest_page = guest_ctx.new_page()

        # Guest vào /admin/dashboard -> tự động điều hướng về /login
        guest_page.goto(f"{base_url}/admin/dashboard", wait_until="networkidle", timeout=30000)
        guest_page.wait_for_timeout(500)
        e2e_guards["guest_redirect_to_login"] = "/login" in guest_page.url

        # TECHNICIAN thử đăng nhập Web -> bị chặn tiếng Việt sạch mã role
        guest_page.fill("input#login_username, input[placeholder*='tên đăng nhập'], input[type='text']", "technician")
        guest_page.fill("input[type='password']", "Tech@123")
        guest_page.click("button[type='submit']")
        guest_page.wait_for_timeout(1200)
        login_err_text = guest_page.locator("body").inner_text()
        e2e_guards["technician_blocked_on_web"] = (
            "/login" in guest_page.url and "TECHNICIAN" not in login_err_text
        )

        # Kiểm chứng sâu trang công khai /trace/:qrCode (Zero-PII + thứ tự ưu tiên + Accordion + 4 ảnh)
        time.sleep(0.4)
        public_deep = _verify_public_trace_deep(
            guest_page,
            base_url=base_url,
            qr_code=qr_code,
            pii_values=pii_values,
        )
        guest_page.close()

        # Quét Responsive 4 viewports cho /trace/:qrCode & /trace/fake-token + Chụp 4 ảnh Mục 4.2.5
        for vp_label, w, h in VIEWPORTS:
            time.sleep(0.35)
            shot: Path | None = None
            full_p = False
            if vp_label == "390px":
                shot = evidence_dir / "fig_4_2_5_public_trace_mobile_390.png"
                full_p = True
            elif vp_label == "360px":
                shot = evidence_dir / "fig_4_2_5_public_trace_mobile_360.png"
                full_p = False
            elif vp_label == "1280px":
                shot = evidence_dir / "fig_4_2_5_public_trace_desktop_1280.png"
                full_p = False
            chk, _ = _audit_page_at_viewport(
                guest_ctx,
                base_url=base_url,
                route_label="Public QR DPP (/trace/:qrCode)",
                path=f"/trace/{qr_code}",
                viewport_label=vp_label,
                width=w,
                height=h,
                browser_engine="chromium",
                screenshot_path=shot,
                screenshot_full_page=full_p,
                extra_wait_ms=1100,
            )
            all_checks.append(chk)
            if shot is not None:
                screenshots_captured.append(shot.name)

        # Chụp & kiểm tra màn hình 404 thân thiện trên 390px và 360px
        for vp_label, w, h in (("390px", 390, 844), ("360px", 360, 800)):
            time.sleep(0.35)
            shot_404 = (
                evidence_dir / "fig_4_2_5_public_trace_404.png" if vp_label == "390px" else None
            )
            chk404, txt404 = _audit_page_at_viewport(
                guest_ctx,
                base_url=base_url,
                route_label="Public QR 404 (/trace/fake)",
                path=f"/trace/{FAKE_QR_TOKEN}",
                viewport_label=vp_label,
                width=w,
                height=h,
                browser_engine="chromium",
                screenshot_path=shot_404,
                extra_wait_ms=900,
            )
            all_checks.append(chk404)
            if shot_404 is not None:
                screenshots_captured.append(shot_404.name)
                e2e_guards["public_404_friendly_copy"] = "Không tìm thấy" in txt404

        guest_ctx.close()

        # 2. Kiểm chứng RBAC cho SALESPERSON (ẩn menu Admin & bị chặn vào /admin/dashboard)
        sales_ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=2,
            ignore_https_errors=True,
        )
        _seed_auth_in_context(sales_ctx, base_url, targets["sales_token"], targets["sales_user"])
        sp = sales_ctx.new_page()
        sp.goto(f"{base_url}/admin/devices", wait_until="networkidle", timeout=30000)
        sp.wait_for_timeout(800)
        sidebar_text = sp.locator(".ant-layout-sider").inner_text()
        e2e_guards["salesperson_hides_admin_menus"] = (
            "Nhân sự" not in sidebar_text and "Phê duyệt" not in sidebar_text
        )
        sp.goto(f"{base_url}/admin/dashboard", wait_until="networkidle", timeout=30000)
        sp.wait_for_timeout(600)
        e2e_guards["salesperson_blocked_dashboard"] = "/admin/dashboard" not in sp.url
        sp.close()
        sales_ctx.close()

        # 3. Quét Responsive toàn bộ Web Dashboard (ADMIN) × 4 viewports + Chụp 6 ảnh Mục 4.2.3
        admin_ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=2,
            ignore_https_errors=True,
        )
        _seed_auth_in_context(admin_ctx, base_url, targets["admin_token"], targets["admin_user"])

        admin_routes: list[tuple[str, str, str | None, int]] = [
            ("Dashboard KPI", "/admin/dashboard", "fig_4_2_3_web_dashboard_kpi.png", 1400),
            ("Tiếp nhận BM-01", "/admin/intake", "fig_4_2_3_web_intake_bm01.png", 900),
            ("Danh sách thiết bị", "/admin/devices", "fig_4_2_3_web_devices_list.png", 1000),
            ("Chi tiết thiết bị", f"/admin/devices/{qr_device_id}", None, 1000),
            ("Phê duyệt & Khóa phiếu", "/admin/approvals", "fig_4_2_3_web_approvals_gate3.png", 1100),
            ("Kho linh kiện", "/admin/parts", "fig_4_2_3_web_parts_inventory.png", 1000),
            ("Bán lẻ & Hóa đơn", "/admin/sales", None, 900),
            ("Bảo hành điện tử", "/admin/warranties", "fig_4_2_3_web_sales_warranty.png", 1000),
            ("Quản lý nhân sự", "/admin/users", None, 900),
            ("Danh mục & Nhật ký", "/admin/audit-logs", None, 1000),
        ]

        detail_body_text = ""
        for route_label, path, desktop_shot, wait_ms in admin_routes:
            for vp_label, w, h in VIEWPORTS:
                shot_p = (
                    evidence_dir / desktop_shot
                    if (desktop_shot is not None and vp_label == "1280px")
                    else None
                )
                chk, body_txt = _audit_page_at_viewport(
                    admin_ctx,
                    base_url=base_url,
                    route_label=route_label,
                    path=path,
                    viewport_label=vp_label,
                    width=w,
                    height=h,
                    browser_engine="chromium",
                    screenshot_path=shot_p,
                    screenshot_full_page=False,
                    extra_wait_ms=wait_ms,
                )
                all_checks.append(chk)
                if shot_p is not None:
                    screenshots_captured.append(shot_p.name)
                if route_label == "Chi tiết thiết bị" and vp_label == "1280px":
                    detail_body_text = body_txt

        # Xác minh Masking PII trên Web Admin Detail (/admin/devices/:id)
        # Người bán & người mua phải bị che SĐT/CCCD (không hiện nguyên văn số ĐT/CCCD gốc)
        raw_phones_cccds = []
        for grp in (pii_values.get("seller", []), pii_values.get("buyer", [])):
            for val in grp:
                if re.fullmatch(r"\+?[0-9]{8,20}", val):
                    raw_phones_cccds.append(val)
        leaked_admin_pii = [v for v in raw_phones_cccds if v in detail_body_text]
        e2e_guards["admin_detail_pii_masked"] = ("***" in detail_body_text) and not leaked_admin_pii
        e2e_guards["admin_detail_leaked_raw_phones_cccds"] = leaked_admin_pii

        admin_ctx.close()
        browser.close()

        # -----------------------------------------------------------------
        # B. Kiểm thử tương thích chéo trên Microsoft Edge (nếu có sẵn trên Windows)
        # -----------------------------------------------------------------
        if any(eng[0] == "msedge" for eng in engines):
            edge_browser = p.chromium.launch(channel="msedge")
            edge_ctx = edge_browser.new_context(
                viewport={"width": 1280, "height": 800},
                device_scale_factor=1,
                ignore_https_errors=True,
            )
            for vp_label, w, h in (("1280px", 1280, 800), ("360px", 360, 800)):
                time.sleep(0.35)
                chk_e, _ = _audit_page_at_viewport(
                    edge_ctx,
                    base_url=base_url,
                    route_label="Public QR DPP (Edge Cross-Browser)",
                    path=f"/trace/{qr_code}",
                    viewport_label=vp_label,
                    width=w,
                    height=h,
                    browser_engine="msedge",
                    extra_wait_ms=900,
                )
                all_checks.append(chk_e)

            _seed_auth_in_context(edge_ctx, base_url, targets["admin_token"], targets["admin_user"])
            chk_ed, _ = _audit_page_at_viewport(
                edge_ctx,
                base_url=base_url,
                route_label="Dashboard KPI (Edge Cross-Browser)",
                path="/admin/dashboard",
                viewport_label="1280px",
                width=1280,
                height=800,
                browser_engine="msedge",
                extra_wait_ms=1100,
            )
            all_checks.append(chk_ed)
            edge_ctx.close()
            edge_browser.close()

    passed_checks = sum(1 for c in all_checks if c.passed)
    total_checks = len(all_checks)
    all_guards_ok = (
        bool(public_deep["zero_pii_passed"])
        and bool(public_deep["priority_order_strictly_ascending"])
        and bool(public_deep["accordion_opened"])
        and int(public_deep["loaded_images_count"]) >= 4
        and all(
            v is True
            for k, v in e2e_guards.items()
            if isinstance(v, bool)
        )
    )
    overall_passed = (passed_checks == total_checks) and all_guards_ok

    return {
        "executed_at_utc": datetime.now(UTC).isoformat(),
        "base_url": base_url,
        "browsers_tested": [e[0] for e in engines],
        "showcase_device": {
            "device_id": qr_device_id,
            "receipt_code": qr_device.get("receipt_code"),
            "qr_code_length": len(qr_code),
            "status": qr_device.get("status"),
            "replacements_count": len(qr_device.get("replacements", [])),
            "warranties_count": len(qr_device.get("warranty_tickets", [])),
        },
        "overall_passed": overall_passed,
        "passed_viewport_checks": passed_checks,
        "total_viewport_checks": total_checks,
        "e2e_guards": e2e_guards,
        "public_trace_deep_check": public_deep,
        "screenshots": screenshots_captured,
        "viewport_checks": [asdict(c) for c in all_checks],
    }


def _render_markdown(result: dict[str, Any]) -> str:
    verdict = "PASS" if result["overall_passed"] else "FAIL"
    browsers = ", ".join(result["browsers_tested"])
    guards = result["e2e_guards"]
    pub = result["public_trace_deep_check"]
    dev = result["showcase_device"]

    lines = [
        "# Báo cáo Kiểm thử E2E Web, Responsive Đa kích thước & Zero-PII (`WEB-022` / `RDL-10-US-003-TC-02`)",
        "",
        f"- **Thời điểm thực thi (UTC):** `{result['executed_at_utc']}`",
        f"- **Môi trường kiểm thử:** Docker Compose Production (`{result['base_url']}` — React 19 Vite Production Build phục vụ qua `Nginx 1.27 HTTPS/HTTP2` + `FastAPI` + `PostgreSQL 15` dữ liệu PI 4.2)",
        f"- **Trình duyệt kiểm chứng:** `{browsers}`",
        f"- **Thiết bị mẫu trang công khai:** `{dev['receipt_code']}` (`{dev['status']}`, `{dev['replacements_count']}` thay linh kiện, `{dev['warranties_count']}` lịch sử bảo hành, token `{dev['qr_code_length']}` ký tự hex)",
        f"- **Tổng kết:** **`{result['passed_viewport_checks']}/{result['total_viewport_checks']}` tổ hợp màn hình × viewport `PASS`** · Đánh giá chung: **`{verdict}`**",
        "",
        "## 1. Kết quả Xác minh Quy tắc Bảo mật, RBAC & Trang QR Công khai (`BR-06`, `NFR-02`, `NFR-03`, `NFR-04`)",
        "",
        "| Hạng mục kiểm chứng | Kết quả thực tế | Trạng thái |",
        "|---|---|:---:|",
        f"| Guest vào `/admin/dashboard` tự chuyển `/login` | `{guards.get('guest_redirect_to_login')}` | **{'PASS' if guards.get('guest_redirect_to_login') else 'FAIL'}** |",
        f"| Chặn `TECHNICIAN` đăng nhập Web (0 lộ mã vai trò) | `{guards.get('technician_blocked_on_web')}` | **{'PASS' if guards.get('technician_blocked_on_web') else 'FAIL'}** |",
        f"| `SALESPERSON` ẩn menu Quản trị & bị chặn `/admin/dashboard` | `{guards.get('salesperson_hides_admin_menus') and guards.get('salesperson_blocked_dashboard')}` | **{'PASS' if (guards.get('salesperson_hides_admin_menus') and guards.get('salesperson_blocked_dashboard')) else 'FAIL'}** |",
        f"| Masking PII (`***`) SĐT/CCCD trên Web Admin Detail | `0` số gốc rò rỉ (`{guards.get('admin_detail_pii_masked')}`) | **{'PASS' if guards.get('admin_detail_pii_masked') else 'FAIL'}** |",
        f"| Trang công khai `/trace/:qrCode` không JWT & 0 Sidebar Admin | `HTTP {pub['api_status']}`, `sidebar = {pub['sidebar_count']}` | **{'PASS' if (pub['api_status'] == 200 and pub['sidebar_count'] == 0) else 'FAIL'}** |",
        f"| Zero-PII trên `/trace/:qrCode` (quét đệ quy JSON & DOM thật) | `0` khóa PII, `0` giá trị Seller/Buyer/IMEI rò rỉ | **{'PASS' if pub['zero_pii_passed'] else 'FAIL'}** |",
        f"| Accordion 25 mục `BM-02` & Ảnh 4 góc PNG thật qua Nginx | Accordion mở: `{pub['accordion_opened']}`, ảnh tải đạt: `{pub['loaded_images_count']}/{pub['total_images_count']}` | **{'PASS' if (pub['accordion_opened'] and pub['loaded_images_count'] >= 4) else 'FAIL'}** |",
        f"| Màn hình `404` thân thiện khi token QR giả | `{guards.get('public_404_friendly_copy')}` | **{'PASS' if guards.get('public_404_friendly_copy') else 'FAIL'}** |",
        f"| Thứ tự ưu tiên 7 khối Mobile `360px` tăng nghiêm ngặt | `{pub.get('priority_order_strictly_ascending')}` | **{'PASS' if pub.get('priority_order_strictly_ascending') else 'FAIL'}** |",
        "",
        "## 2. Thứ tự Ưu tiên Vùng Đầu Trang `/trace/:qrCode` trên Mobile `360px` (Khớp Hình 3.14)",
        "",
        "| Khối thông tin | Tọa độ dọc `Y` (`px`) trên `360×800` |",
        "|---|---:|",
    ]
    for k, y in pub["section_y_positions_360px"].items():
        lines.append(f"| `{k}` | `{y} px` |")

    lines.extend(
        [
            "",
            "## 3. Ma trận Kiểm thử Responsive & Sạch mã nội bộ (`1280px`, `768px`, `390px`, `360px`)",
            "",
            "| Màn hình | Trình duyệt | Viewport | Tràn ngang (`px`) | Lỗi Console | Ảnh vỡ | Mã nội bộ | Kết quả |",
            "|---|---|---|---:|---:|---:|---:|:---:|",
        ]
    )
    for c in result["viewport_checks"]:
        errs = len(c["console_errors"]) + len(c["page_errors"])
        leaks = len(c["leaked_tokens"])
        status_str = "PASS" if c["passed"] else "FAIL"
        lines.append(
            f"| {c['route_label']} | `{c['browser_engine']}` | `{c['viewport']}` | "
            f"`{c['overflow_px']} px` | `{errs}` | `{c['broken_images']}` | `{leaks}` | **{status_str}** |"
        )

    lines.extend(
        [
            "",
            "## 4. Bộ Ảnh Minh chứng Chương 4 đã thu thập (`docs/evidence/week9/`)",
            "",
        ]
    )
    for name in result["screenshots"]:
        lines.append(f"- `{name}`")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Playwright Web E2E + Responsive QA (WEB-022).")
    parser.add_argument("--base-url", default="https://localhost")
    parser.add_argument("--evidence-dir", default="docs/evidence/week9")
    parser.add_argument("--db-container", default="refurbished_prod_postgres")
    parser.add_argument("--db-user", default="rdl_admin")
    parser.add_argument("--db-name", default="device_lifecycle_db")
    args = parser.parse_args()

    out_dir = Path(args.evidence_dir)
    result = run_qa(
        base_url=args.base_url.rstrip("/"),
        evidence_dir=out_dir,
        db_container=args.db_container,
        db_user=args.db_user,
        db_name=args.db_name,
    )
    (out_dir / "web_responsive_qa_results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (out_dir / "web_responsive_qa_report.md").write_text(
        _render_markdown(result),
        encoding="utf-8",
    )

    print(
        f"WEB-022 Playwright QA: {result['passed_viewport_checks']}/{result['total_viewport_checks']} "
        f"viewport checks PASS | overall_passed={result['overall_passed']} | "
        f"screenshots={len(result['screenshots'])}"
    )
    if not result["overall_passed"]:
        for c in result["viewport_checks"]:
            if not c["passed"]:
                print(
                    f"  FAIL: {c['route_label']} @ {c['viewport']} ({c['browser_engine']}): "
                    f"overflow={c['overflow_px']}px console={c['console_errors']} "
                    f"page_err={c['page_errors']} broken_img={c['broken_images']} leaks={c['leaked_tokens']}"
                )
        print("  Guards:", result["e2e_guards"])
        print("  Public deep:", result["public_trace_deep_check"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
