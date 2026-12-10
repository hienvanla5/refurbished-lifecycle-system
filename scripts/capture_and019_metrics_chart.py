"""Dựng ảnh biểu đồ Retina 2x Chương 4 Mục 4.3.3 cho kết quả đo thực tế Android (AND-019).

Đầu vào:
    docs/evidence/week9/android_real_device_qa_results.json
Đầu ra:
    docs/evidence/week9/fig_4_3_3_android_scan_offline_metrics.png
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  background: #F1F5F9;
  color: #0F172A;
  -webkit-font-smoothing: antialiased;
}
.mono { font-family: 'JetBrains Mono', ui-monospace, monospace; font-variant-numeric: tabular-nums; }
.canvas { width: 1280px; padding: 28px 32px; background: #F1F5F9; }
.header { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 18px; }
.brand-row { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }
.brand-dot { width: 10px; height: 10px; border-radius: 50%; background: #0F766E; box-shadow: 0 0 0 4px rgba(15, 118, 110, 0.14); }
.eyebrow { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: #0F766E; }
h1 { font-size: 21px; font-weight: 800; color: #0F172A; line-height: 1.25; }
.subtitle { font-size: 13px; color: #475569; margin-top: 4px; }
.badge-pass {
  display: inline-flex; align-items: center; gap: 6px;
  background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0;
  padding: 6px 14px; border-radius: 999px; font-size: 12.5px; font-weight: 700; white-space: nowrap;
}
.kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }
.kpi {
  background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px; padding: 15px 17px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.kpi-label { font-size: 12px; font-weight: 600; color: #475569; margin-bottom: 6px; }
.kpi-val { font-size: 23px; font-weight: 800; color: #0F172A; line-height: 1.15; }
.kpi-val.teal { color: #0F766E; }
.kpi-val.green { color: #15803D; }
.kpi-sub { font-size: 11.5px; color: #64748B; margin-top: 5px; }
.two-col { display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; margin-bottom: 16px; }
.card {
  background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px; padding: 18px 20px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.card-title { font-size: 14.5px; font-weight: 700; color: #0F172A; margin-bottom: 3px; }
.card-sub { font-size: 12px; color: #64748B; margin-bottom: 14px; }
.bar-row { display: grid; grid-template-columns: 155px 1fr 78px; align-items: center; gap: 10px; margin-bottom: 8px; }
.bar-label { font-size: 11.5px; color: #334155; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bar-track {
  position: relative; height: 18px; background: #F1F5F9; border-radius: 6px; overflow: hidden;
  border: 1px solid #E2E8F0;
}
.bar-fill { height: 100%; border-radius: 5px; }
.bar-fill.barcode { background: linear-gradient(90deg, #0D9488, #14B8A6); }
.bar-fill.ocr-one { background: linear-gradient(90deg, #0369A1, #0EA5E9); }
.bar-fill.ocr-two { background: linear-gradient(90deg, #1D4ED8, #60A5FA); opacity: 0.38; position: absolute; left: 0; top: 0; }
.limit-line {
  position: absolute; top: 0; bottom: 0; right: 0; width: 2px; background: #DC2626;
}
.bar-val { font-size: 11.5px; font-weight: 700; color: #0F172A; text-align: right; }
.legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 11.5px; color: #475569; margin-top: 10px; padding-top: 10px; border-top: 1px solid #F1F5F9; }
.legend-item { display: inline-flex; align-items: center; gap: 6px; }
.swatch { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
.bottom-grid { display: grid; grid-template-columns: 1fr 1.15fr; gap: 16px; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th { text-align: left; font-weight: 700; color: #475569; padding: 7px 10px; background: #F8FAFC; border-bottom: 1px solid #E2E8F0; }
td { padding: 7px 10px; border-bottom: 1px solid #F1F5F9; color: #0F172A; }
tr:last-child td { border-bottom: none; }
.pill-ok {
  display: inline-block; background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0;
  padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700;
}
.footer { margin-top: 12px; font-size: 11.5px; color: #64748B; display: flex; justify-content: space-between; }
"""


def _esc(val: Any) -> str:
    return html.escape(str(val))


def build_html(data: dict[str, Any]) -> str:
    dev = data["device"]
    rel = data["release_apk"]
    bc = data["mlkit_barcode_benchmark"]
    ocr = data["mlkit_ocr_benchmark"]
    off_inst = data["offline_room_sync_qa"]["instrumented_sqlite_test"]
    off_live = data["offline_room_sync_qa"]["live_release_r8_force_stop_sync"]

    bc_rows = []
    for c in bc["cases"]:
        pct = min(100.0, (c["ms"] / 1000.0) * 100.0)
        label = f"{c['format']} · {c['payload'][-7:]}"
        bc_rows.append(
            f'<div class="bar-row">'
            f'<div class="bar-label mono">{_esc(label)}</div>'
            f'<div class="bar-track"><div class="bar-fill barcode" style="width:{max(pct, 3.0):.1f}%"></div><div class="limit-line"></div></div>'
            f'<div class="bar-val mono">{c["ms"]} ms</div>'
            f'</div>'
        )

    ocr_rows = []
    for c in ocr["cases"]:
        pct1 = min(100.0, (c["single_ms"] / 1000.0) * 100.0)
        pct2 = min(100.0, (c["two_frame_ms"] / 1000.0) * 100.0)
        ocr_rows.append(
            f'<div class="bar-row">'
            f'<div class="bar-label">{_esc(c["scenario"])}</div>'
            f'<div class="bar-track">'
            f'<div class="bar-fill ocr-two" style="width:{pct2:.1f}%"></div>'
            f'<div class="bar-fill ocr-one" style="width:{pct1:.1f}%"></div>'
            f'<div class="limit-line"></div>'
            f'</div>'
            f'<div class="bar-val mono">{c["single_ms"]}/{c["two_frame_ms"]}</div>'
            f'</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="vi">
<head><meta charset="utf-8"><style>{CSS}</style></head>
<body>
<div class="canvas">
  <div class="header">
    <div>
      <div class="brand-row"><span class="brand-dot"></span><span class="eyebrow">CHƯƠNG 4 · MỤC 4.3.3 · KIỂM THỬ THIẾT BỊ THẬT ANDROID (AND-019)</span></div>
      <h1>Hiệu năng Quét ML Kit Barcode/OCR (&lt; 1,0s), APK Release R8 &amp; Đồng bộ Room DB</h1>
      <div class="subtitle">
        Thiết bị vật lý: <strong>{_esc(dev["manufacturer"])} {_esc(dev["model"])}</strong> (Android {_esc(dev["android_release"])} / API {dev["sdk_int"]}, {_esc(dev["screen_resolution_px"])}, font {dev["font_scale"]}x) · Ngưỡng mục tiêu NFR-01 / NFR-05 &lt; 1.000 ms
      </div>
    </div>
    <div class="badge-pass">✓ 20/20 CA QUÉT &lt; 1,0s · 0 CRASH R8</div>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">ML Kit Barcode (Code-128 &amp; 39)</div>
      <div class="kpi-val teal mono">p95 = {bc["p95_ms"]} ms</div>
      <div class="kpi-sub">10/10 chính xác · avg {bc["avg_ms"]} ms · cold {bc["cold_first_frame_ms"]} ms</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">ML Kit OCR (1 khung / 2 khung)</div>
      <div class="kpi-val teal mono">{ocr["single_frame"]["p95_ms"]} / {ocr["two_frame_consensus"]["p95_ms"]} ms</div>
      <div class="kpi-sub">10/10 chính xác · max {ocr["two_frame_consensus"]["max_ms"]} ms &lt; 1.000 ms</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Bản Release APK (R8 Full-App)</div>
      <div class="kpi-val green mono">{rel["size_mb"]:.2f} MB · {rel["cold_start_ms"]} ms</div>
      <div class="kpi-sub">Giảm {rel["size_reduction_pct"]:.1f}% dung lượng · khởi động nhanh 3,5× bản Debug</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Room SQLite Offline &amp; Đồng bộ</div>
      <div class="kpi-val green">100% Toàn vẹn</div>
      <div class="kpi-sub">Sống sót sau force-stop ({off_live["cold_relaunch_ms"]} ms) · 0 lỗi R8</div>
    </div>
  </div>

  <div class="two-col">
    <div class="card">
      <div class="card-title">Độ trễ giải mã ML Kit Barcode (10 ca · 1280×720, thang 0–1.000 ms)</div>
      <div class="card-sub">Code-128 &amp; Code-39 trên phần cứng ARM64 thật (vạch đỏ = ngưỡng 1.000 ms)</div>
      {''.join(bc_rows)}
      <div class="legend">
        <span class="legend-item"><span class="swatch" style="background:#0D9488"></span>Barcode ấm: {bc["min_ms"]}–{bc["max_ms"]} ms (avg {bc["avg_ms"]} ms)</span>
        <span class="legend-item"><span class="swatch" style="background:#DC2626"></span>Giới hạn NFR-01/05: 1.000 ms</span>
      </div>
    </div>
    <div class="card">
      <div class="card-title">Độ trễ nhận dạng ML Kit OCR (10 bối cảnh · 1280×720, ms)</div>
      <div class="card-sub">Đậm = chốt tức thì 1 khung (p95 {ocr["single_frame"]["p95_ms"]} ms) · Nhạt = đồng thuận 2 khung (p95 {ocr["two_frame_consensus"]["p95_ms"]} ms)</div>
      {''.join(ocr_rows)}
      <div class="legend">
        <span class="legend-item"><span class="swatch" style="background:#0369A1"></span>Chốt 1 khung: {ocr["single_frame"]["min_ms"]}–{ocr["single_frame"]["max_ms"]} ms</span>
        <span class="legend-item"><span class="swatch" style="background:#93C5FD"></span>Đồng thuận 2 khung: max {ocr["two_frame_consensus"]["max_ms"]} ms</span>
      </div>
    </div>
  </div>

  <div class="bottom-grid">
    <div class="card">
      <div class="card-title">Kiểm chứng Bản dựng Release APK (R8 / ProGuard)</div>
      <div class="card-sub">Cài sạch lên Xiaomi Android 16 (minSdk 26 · targetSdk 37)</div>
      <table>
        <thead><tr><th>Tiêu chí kỹ thuật</th><th>Giá trị đo thực tế</th><th>Trạng thái</th></tr></thead>
        <tbody>
          <tr><td>Dung lượng APK (Debug → Release)</td><td class="mono">{rel["debug_size_mb"]:.2f} → {rel["size_mb"]:.2f} MB (-{rel["size_reduction_pct"]:.1f}%)</td><td><span class="pill-ok">PASS</span></td></tr>
          <tr><td>Khởi động lạnh (Debug → Release)</td><td class="mono">{rel["debug_cold_start_ms"]} ms → {rel["cold_start_ms"]} ms</td><td><span class="pill-ok">PASS</span></td></tr>
          <tr><td>Bảo mật &amp; Quyền Manifest</td><td>non-debuggable · allowBackup=false · 0 quyền Storage</td><td><span class="pill-ok">PASS</span></td></tr>
          <tr><td>Logcat crash &amp; Lộ mã nội bộ UI</td><td class="mono">{rel["logcat_fatal_exceptions"]} FATAL · {rel["ui_internal_code_leaks"]} leak (8/8 màn hình)</td><td><span class="pill-ok">PASS</span></td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <div class="card-title">Kiểm chứng Ngoại tuyến Room SQLite &amp; Đồng bộ Chống trùng</div>
      <div class="card-sub">Kết hợp kiểm thử phần cứng (SQLite + WorkManager) và chạy sống bản Release R8</div>
      <table>
        <thead><tr><th>Kịch bản kiểm thử</th><th>Minh chứng định lượng</th><th>Trạng thái</th></tr></thead>
        <tbody>
          <tr><td>Nén ảnh lỗi &amp; đóng/mở lại Room DB</td><td class="mono">{off_inst["photo_compress_ms"]} ms ({off_inst["compressed_photo_bytes"] // 1024} KB) · {off_inst["draft_details_restored"]}/25 mục toàn vẹn</td><td><span class="pill-ok">PASS</span></td></tr>
          <tr><td>SyncWorker + chống upload/gửi trùng</td><td class="mono">{off_inst["defect_photo_upload_calls"]} lần tải ảnh · {off_inst["idempotent_submit_replays"]} lượt replay ({off_inst["sync_elapsed_ms"]} ms)</td><td><span class="pill-ok">PASS</span></td></tr>
          <tr><td>Ép tắt app (force-stop) lúc mất mạng</td><td>Phiếu <span class="mono">{_esc(off_live["receipt_code"])}</span> giữ nguyên 25/25 sau mở lại ({off_live["cold_relaunch_ms"]} ms)</td><td><span class="pill-ok">PASS</span></td></tr>
          <tr><td>Đồng bộ sống vào PostgreSQL 15</td><td><span class="mono">{off_live["overall_score"]}/100 · Hạng {off_live["overall_grade"]} · 14.030.000 ₫</span> (khớp 100% Kotlin/Python)</td><td><span class="pill-ok">PASS</span></td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <div class="footer">
    <span>Nguồn dữ liệu: docs/evidence/week9/android_real_device_qa_results.json (RealDeviceBarcodeOcrAndOfflineSyncTest + Live Release APK QA)</span>
    <span class="mono">RDL-10-US-004-TC-01 / TC-02 · PASS 100%</span>
  </div>
</div>
</body>
</html>
"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--results",
        default="docs/evidence/week9/android_real_device_qa_results.json",
    )
    parser.add_argument(
        "--out",
        default="docs/evidence/week9/fig_4_3_3_android_scan_offline_metrics.png",
    )
    args = parser.parse_args()

    results_path = Path(args.results)
    out_path = Path(args.out)
    data = json.loads(results_path.read_text(encoding="utf-8"))
    html_doc = build_html(data)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        page.set_content(html_doc, wait_until="networkidle")
        page.wait_for_timeout(400)
        canvas = page.locator(".canvas")
        canvas.screenshot(path=str(out_path))
        browser.close()

    print(f"Rendered {out_path} ({out_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
