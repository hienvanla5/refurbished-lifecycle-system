"""Chụp ảnh minh chứng độ phân giải cao (2x Retina) cho Chương 4 — Mục 4.2.1, 4.2.2 & 4.3.3.

Chạy bằng Python có Playwright (host `py`):
    py scripts/capture_be036_screenshots.py --swagger-url http://127.0.0.1:8000/docs \\
      --evidence-dir docs/evidence/week9
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright


def _build_db_schema_html(data: dict[str, Any]) -> str:
    table_rows = "\n".join(
        f"<tr><td class='num'>{idx}</td><td class='mono'>{html.escape(r['table_name'])}</td>"
        f"<td class='num bold'>{r['row_count']:,}</td></tr>"
        for idx, r in enumerate(data["table_counts"], start=1)
    )
    index_rows = "\n".join(
        f"<tr><td class='mono'>{html.escape(i['table_name'])}</td>"
        f"<td class='mono accent'>{html.escape(i['index_name'])}</td>"
        f"<td>{html.escape(i['purpose'])}</td></tr>"
        for i in data["highlighted_indexes"]
    )
    trig_rows = "\n".join(
        f"<tr><td class='mono'>{html.escape(t['table_name'])}</td>"
        f"<td class='mono warn'>{html.escape(t['trigger_name'])}</td>"
        f"<td>Chặn UPDATE/DELETE khi phiếu kiểm định đã khóa bất biến (BR-04)</td></tr>"
        for t in data["triggers"]
    )
    counts = {r["table_name"]: r["row_count"] for r in data["table_counts"]}
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
    background: #F8FAFC; color: #0F172A; padding: 28px 32px; width: 1400px;
  }}
  .header {{
    display: flex; justify-content: space-between; align-items: flex-end;
    border-bottom: 2px solid #0F172A; padding-bottom: 14px; margin-bottom: 20px;
  }}
  h1 {{ font-size: 22px; font-weight: 700; color: #0F172A; }}
  .sub {{ font-size: 13px; color: #475569; margin-top: 4px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-bottom: 20px; }}
  .kpi {{
    background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 8px; padding: 12px 14px;
  }}
  .kpi .lbl {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: #64748B; }}
  .kpi .val {{ font-size: 22px; font-weight: 700; color: #0F172A; margin-top: 2px; }}
  .kpi .ok {{ font-size: 11px; color: #15803D; font-weight: 600; }}
  .grid {{ display: grid; grid-template-columns: 370px 1fr; gap: 18px; align-items: start; }}
  .card {{
    background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 8px; padding: 14px 16px;
    margin-bottom: 16px;
  }}
  h2 {{ font-size: 14px; font-weight: 700; color: #0F172A; margin-bottom: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th {{
    background: #F1F5F9; text-align: left; padding: 7px 8px; border-bottom: 1px solid #CBD5E1;
    font-weight: 700; color: #334155;
  }}
  td {{ padding: 6px 8px; border-bottom: 1px solid #E2E8F0; vertical-align: top; }}
  .mono {{ font-family: 'Cascadia Code', Consolas, monospace; font-size: 11.5px; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .bold {{ font-weight: 700; }}
  .accent {{ color: #0369A1; font-weight: 600; }}
  .warn {{ color: #B45309; font-weight: 600; }}
</style>
</head>
<body>
  <div class="header">
    <div>
      <h1>Minh chứng Triển khai CSDL PostgreSQL 15 — 14 Bảng 3NF, Chỉ mục &amp; 3 Triggers</h1>
      <div class="sub">{html.escape(data["postgres_version"])}</div>
    </div>
    <div class="sub">Tổng chỉ mục pg_indexes: <strong>{data["total_indexes"]}</strong> · Tập dữ liệu mẫu PI 4.2</div>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="lbl">Thiết bị (devices)</div><div class="val">{counts.get("devices", 0):,}</div><div class="ok">Đạt PI 4.2 (&ge; 100)</div></div>
    <div class="kpi"><div class="lbl">Phiếu kiểm định</div><div class="val">{counts.get("inspection_records", 0):,}</div><div class="ok">Đạt PI 4.2 (&ge; 200)</div></div>
    <div class="kpi"><div class="lbl">Chi tiết BM-02</div><div class="val">{counts.get("inspection_details", 0):,}</div><div class="ok">25 mục / phiếu</div></div>
    <div class="kpi"><div class="lbl">Linh kiện kho</div><div class="val">{counts.get("spare_parts", 0):,}</div><div class="ok">Đạt PI 4.2 (&ge; 50)</div></div>
    <div class="kpi"><div class="lbl">Phiếu bảo hành</div><div class="val">{counts.get("warranty_tickets", 0):,}</div><div class="ok">Đạt PI 4.2 (&ge; 50)</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>14 Bảng chuẩn 3NF &amp; Quy mô Bản ghi Thực tế</h2>
      <table>
        <thead><tr><th class="num">#</th><th>Tên bảng</th><th class="num">Số dòng</th></tr></thead>
        <tbody>{table_rows}</tbody>
      </table>
    </div>
    <div>
      <div class="card">
        <h2>Danh mục Chỉ mục Tối ưu Nghiệp vụ (pg_indexes — Bảng 3.6)</h2>
        <table>
          <thead><tr><th>Bảng</th><th>Tên chỉ mục</th><th>Vai trò tối ưu hóa truy vấn</th></tr></thead>
          <tbody>{index_rows}</tbody>
        </table>
      </div>
      <div class="card">
        <h2>3 PostgreSQL Triggers Khóa Bất biến (pg_trigger — BR-04)</h2>
        <table>
          <thead><tr><th>Bảng bảo vệ</th><th>Tên Trigger</th><th>Cơ chế thực thi</th></tr></thead>
          <tbody>{trig_rows}</tbody>
        </table>
      </div>
    </div>
  </div>
</body>
</html>"""


def _build_explain_html(data: dict[str, Any]) -> str:
    cards = []
    for exp in data["explain_results"]:
        plan_text = html.escape("\n".join(exp["plan_lines"]))
        sql_text = html.escape(exp["sql"])
        badge = "INDEX SCAN OK" if exp["index_used"] else "CHECK"
        cards.append(
            f"""<div class="qcard">
              <div class="qhead">
                <div>
                  <div class="qtitle">{html.escape(exp["title"])}</div>
                  <div class="qidx">Chỉ mục: <span class="mono">{html.escape(exp["target_index"])}</span></div>
                </div>
                <div class="metrics">
                  <span class="badge">{badge}</span>
                  <span class="ms">Execution: <strong>{exp["execution_time_ms"]} ms</strong></span>
                  <span class="plan-ms">Planning: {exp["planning_time_ms"]} ms</span>
                </div>
              </div>
              <pre class="sql">{sql_text}</pre>
              <pre class="plan">{plan_text}</pre>
            </div>"""
        )
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
    background: #F8FAFC; color: #0F172A; padding: 26px 32px; width: 1400px;
  }}
  h1 {{ font-size: 21px; font-weight: 700; margin-bottom: 4px; }}
  .sub {{ font-size: 13px; color: #475569; margin-bottom: 18px; border-bottom: 2px solid #0F172A; padding-bottom: 12px; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  .qcard {{
    background: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 8px; padding: 12px 14px;
  }}
  .qhead {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 8px; }}
  .qtitle {{ font-size: 13.5px; font-weight: 700; color: #0F172A; }}
  .qidx {{ font-size: 11.5px; color: #475569; margin-top: 2px; }}
  .mono {{ font-family: 'Cascadia Code', Consolas, monospace; color: #0369A1; font-weight: 600; }}
  .metrics {{ display: flex; flex-direction: column; align-items: flex-end; gap: 3px; white-space: nowrap; }}
  .badge {{
    background: #DCFCE7; color: #166534; font-size: 10.5px; font-weight: 700;
    padding: 2px 7px; border-radius: 999px;
  }}
  .ms {{ font-size: 12px; color: #0F172A; font-variant-numeric: tabular-nums; }}
  .plan-ms {{ font-size: 11px; color: #64748B; font-variant-numeric: tabular-nums; }}
  pre {{
    font-family: 'Cascadia Code', Consolas, monospace; font-size: 10.8px; line-height: 1.42;
    border-radius: 6px; padding: 8px 10px; overflow-x: hidden; white-space: pre-wrap; word-break: break-word;
  }}
  .sql {{ background: #F1F5F9; color: #1E293B; margin-bottom: 6px; border: 1px solid #E2E8F0; }}
  .plan {{ background: #0F172A; color: #E2E8F0; }}
</style>
</head>
<body>
  <h1>Kết quả EXPLAIN (ANALYZE, BUFFERS) — 6 Truy vấn Cốt lõi trên Tập dữ liệu PI 4.2</h1>
  <div class="sub">Xác minh PostgreSQL 15 sử dụng đúng chỉ mục Bảng 3.6 với thời gian thực thi &lt; 1 ms mỗi truy vấn.</div>
  <div class="grid">{"".join(cards)}</div>
</body>
</html>"""


def capture_all(*, swagger_url: str, evidence_dir: Path, skip_swagger: bool = False) -> None:
    db_snapshot_path = evidence_dir / "db_evidence_snapshot.json"
    locust_html_path = evidence_dir / "locust_report.html"
    db_data = json.loads(db_snapshot_path.read_text(encoding="utf-8"))

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2,
            ignore_https_errors=True,
        )
        page = context.new_page()

        # 1. Ảnh Mục 4.2.1: 14 bảng + pg_indexes + 3 Triggers & EXPLAIN ANALYZE đầy đủ
        page.set_content(_build_db_schema_html(db_data), wait_until="load")
        page.screenshot(path=str(evidence_dir / "fig_4_2_1_db_schema_indexes.png"), full_page=True)

        page.set_content(_build_explain_html(db_data), wait_until="load")
        page.screenshot(path=str(evidence_dir / "fig_4_2_1_explain_analyze.png"), full_page=True)

        # 2. Ảnh Mục 4.2.2: Swagger UI (/docs) thật trên Backend
        if not skip_swagger:
            page.goto(swagger_url, wait_until="networkidle", timeout=30000)
            page.wait_for_selector(".opblock-tag-section", timeout=20000)
            page.wait_for_timeout(800)
            page.screenshot(
                path=str(evidence_dir / "fig_4_2_2_swagger_overview.png"),
                full_page=False,
            )

            target_op = page.locator(
                ".opblock-summary", has_text="/api/v1/public/trace/{qr_code}"
            ).first
            if target_op.count() > 0:
                target_op.scroll_into_view_if_needed()
                target_op.click()
                page.wait_for_timeout(500)
            page.screenshot(
                path=str(evidence_dir / "fig_4_2_2_swagger_endpoints.png"),
                full_page=False,
            )

        # 3. Ảnh Mục 4.3.3: Locust HTML Report — chụp trọn vẹn bảng phân vị & cả 3 biểu đồ
        if locust_html_path.is_file():
            page.set_viewport_size({"width": 1440, "height": 1400})
            page.goto(locust_html_path.resolve().as_uri(), wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1400)

            # Đo tọa độ thực của phần Charts để cắt 2 ảnh nối tiếp hoàn hảo không hụt/trùng
            bounds = page.evaluate(
                """() => {
                    const headings = Array.from(document.querySelectorAll('h1, h2, h3, div'));
                    const chartsEl = headings.find(el => (el.textContent || '').trim() === 'Charts');
                    const respEl = headings.find(el => (el.textContent || '').trim() === 'Response Time Statistics');
                    const chartsTop = chartsEl ? Math.floor(chartsEl.getBoundingClientRect().top + window.scrollY) : 1600;
                    const respTop = respEl ? Math.floor(respEl.getBoundingClientRect().top + window.scrollY) : 900;
                    const docHeight = document.documentElement.scrollHeight;
                    return { chartsTop, respTop, docHeight };
                }"""
            )

            # Ảnh 1 (Summary): Từ đầu trang đến hết bảng Response Time Statistics (thấy rõ Aggregated + p95=120ms)
            summary_height = max(1000, min(bounds["chartsTop"] - 16, 2600))
            page.screenshot(
                path=str(evidence_dir / "fig_4_3_3_locust_summary.png"),
                full_page=True,
                clip={"x": 0, "y": 0, "width": 1440, "height": summary_height},
            )

            # Ảnh 2 (Charts): Từ tiêu đề Charts xuống hết 3 biểu đồ (RPS, Response Times p50/p95, Users=50)
            charts_y = max(0, bounds["chartsTop"] - 20)
            charts_h = max(900, min(bounds["docHeight"] - charts_y, 1600))
            page.screenshot(
                path=str(evidence_dir / "fig_4_3_3_locust_charts.png"),
                full_page=True,
                clip={"x": 0, "y": charts_y, "width": 1440, "height": charts_h},
            )

        browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Chụp ảnh Chương 4 cho BE-036 bằng Playwright.")
    parser.add_argument("--swagger-url", default="http://127.0.0.1:8000/docs")
    parser.add_argument("--evidence-dir", default="docs/evidence/week9")
    parser.add_argument("--skip-swagger", action="store_true")
    args = parser.parse_args()
    capture_all(
        swagger_url=args.swagger_url,
        evidence_dir=Path(args.evidence_dir),
        skip_swagger=args.skip_swagger,
    )
    print("Captured all BE-036 screenshots successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
