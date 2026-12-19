#!/usr/bin/env python3
"""Sync both WBS Excel workbooks (.xlsx) into clean Markdown files under docs/wbs/."""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import openpyxl

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PRIMARY_XLSX = (
    ROOT_DIR
    / "docs"
    / "Phân Rã Công Việc ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx"
)
DEFAULT_IMPROVEMENT_XLSX = (
    ROOT_DIR
    / "docs"
    / "WBS Cải Tiến & Hoàn Thiện ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx"
)
DEFAULT_SHEETS_XLSX = ROOT_DIR / "docs" / "wbs" / "source.xlsx"
WBS_OUT_DIR = ROOT_DIR / "docs" / "wbs"
IMP_OUT_DIR = WBS_OUT_DIR / "improvement"

TASK_SHEET_MAP = [
    ("Tasks - Backend API", "tasks-backend.md", "Backend API Tasks (`Tasks - Backend API`)"),
    ("Tasks - Web Dashboard", "tasks-web.md", "Web Dashboard Tasks (`Tasks - Web Dashboard`)"),
    ("Tasks - Android App", "tasks-android.md", "Android Technician App Tasks (`Tasks - Android App`)"),
    ("Tasks - Tích hợp AI", "tasks-ai.md", "AI Integration Tasks (`Tasks - Tích hợp AI`)"),
]

WEEK_ORDER = [f"Tuần {i}" for i in range(1, 11)]


def resolve_source_path(cli_source: str | None) -> Path:
    """Resolve primary v1 WBS Excel path."""
    if cli_source:
        p = Path(cli_source)
        return p if p.is_absolute() else (ROOT_DIR / p)

    candidates = [p for p in (DEFAULT_SHEETS_XLSX, DEFAULT_PRIMARY_XLSX) if p.exists()]
    if not candidates:
        raise FileNotFoundError(
            f"Không tìm thấy file WBS .xlsx tại '{DEFAULT_PRIMARY_XLSX}' hoặc '{DEFAULT_SHEETS_XLSX}'."
        )
    return max(candidates, key=lambda p: p.stat().st_mtime)


def resolve_improvement_path(cli_imp: str | None) -> Path | None:
    """Resolve Improvement WBS Excel path if present."""
    if cli_imp:
        p = Path(cli_imp)
        return p if p.is_absolute() else (ROOT_DIR / p)
    return DEFAULT_IMPROVEMENT_XLSX if DEFAULT_IMPROVEMENT_XLSX.exists() else None


def clean_cell(val: object, inline: bool = True) -> str:
    """Format cell value safely for Markdown."""
    if val is None:
        return "—"
    text = str(val).strip()
    if not text:
        return "—"
    text = text.replace("|", "\\|")
    if inline:
        text = re.sub(r"\s*\r?\n\s*", "<br>", text)
    return text


def read_rows(ws, start_row: int = 2) -> list[tuple]:
    """Read non-empty rows starting at start_row."""
    rows = []
    for row in ws.iter_rows(min_row=start_row, values_only=True):
        if any(cell is not None and str(cell).strip() != "" for cell in row):
            rows.append(row)
    return rows


def extract_tasks(wb) -> dict[str, list[dict]]:
    """Extract normalized tasks across the 4 separated v1 task sheets."""
    task_id_re = re.compile(r"^(BE|WEB|AND|AI)-\d+$")
    all_tasks: dict[str, list[dict]] = {}

    for sheet_name, _, _ in TASK_SHEET_MAP:
        ws = wb[sheet_name]
        items = []
        for row in read_rows(ws, start_row=2):
            task_id = str(row[2]).strip() if len(row) > 2 and row[2] is not None else ""
            if not task_id_re.match(task_id):
                continue
            sp_val = row[10] if len(row) > 10 and isinstance(row[10], (int, float)) else 0
            items.append(
                {
                    "no": row[0],
                    "story_id": str(row[1]).strip(),
                    "task_id": task_id,
                    "module": clean_cell(row[3]),
                    "name": clean_cell(row[4]),
                    "expected": clean_cell(row[5]),
                    "task_type": clean_cell(row[6]),
                    "doc_ref": clean_cell(row[7]),
                    "assignee": clean_cell(row[8]),
                    "priority": clean_cell(row[9]),
                    "sp": int(sp_val),
                    "sprint": clean_cell(row[11]),
                    "status": clean_cell(row[12]),
                    "notes": clean_cell(row[13] if len(row) > 13 else None),
                    "h01_scope": clean_cell(row[14] if len(row) > 14 else None),
                }
            )
        all_tasks[sheet_name] = items
    return all_tasks


def compute_story_rollups(all_tasks: dict[str, list[dict]]) -> tuple[dict[str, int], dict[str, str]]:
    """Compute Story Point and live Story Status rollups directly from child tasks."""
    sp_by_story: dict[str, int] = defaultdict(int)
    statuses_by_story: dict[str, list[str]] = defaultdict(list)
    for items in all_tasks.values():
        for t in items:
            sp_by_story[t["story_id"]] += t["sp"]
            statuses_by_story[t["story_id"]].append(t["status"])

    status_by_story: dict[str, str] = {}
    for sid, sts in statuses_by_story.items():
        if all(s == "Hoàn thành" for s in sts):
            status_by_story[sid] = "Hoàn thành"
        elif any(s in ("Hoàn thành", "Đang thực hiện") for s in sts):
            status_by_story[sid] = "Đang thực hiện"
        else:
            status_by_story[sid] = "Chưa thực hiện"
    return sp_by_story, status_by_story


def write_md(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def render_task_file(sheet_name: str, heading: str, tasks: list[dict], source_name: str) -> str:
    total_sp = sum(t["sp"] for t in tasks)
    done_cnt = sum(1 for t in tasks if t["status"] == "Hoàn thành")
    wip_cnt = sum(1 for t in tasks if t["status"] == "Đang thực hiện")
    todo_cnt = sum(1 for t in tasks if t["status"] == "Chưa thực hiện")
    pct = (done_cnt / len(tasks) * 100.0) if tasks else 0.0

    lines = [
        f"# {heading}",
        "",
        f"> Đồng bộ từ `{source_name}` (Sheet `{sheet_name}`).",
        f"> Tổng: **{len(tasks)} tasks** | **{total_sp} SP** | Hoàn thành: **{done_cnt}** | Đang làm: **{wip_cnt}** | Chưa làm: **{todo_cnt}** (**{pct:.1f}%**)",
        "",
        "| Task ID | Story ID | Phân hệ / Module | Tên công việc | Kết quả cần đạt | Ánh xạ FR/UC/API | Ưu tiên | SP | Tuần | Trạng thái | Phân loại H01 | Ghi chú |",
        "|---|---|---|---|---|---|---|---|---:|---|---|---|",
    ]
    for t in tasks:
        lines.append(
            f"| `{t['task_id']}` | `{t['story_id']}` | {t['module']} | {t['name']} | {t['expected']} | "
            f"{t['doc_ref']} | {t['priority']} | {t['sp']} | {t['sprint']} | {t['status']} | {t['h01_scope']} | {t['notes']} |"
        )
    return "\n".join(lines)


def render_roles_file(wb, source_name: str) -> tuple[str, int]:
    rows = read_rows(wb["User Roles (Vai trò)"])
    lines = [
        "# Danh mục Vai trò Hệ thống (`User Roles`)",
        "",
        f"> Đồng bộ từ `{source_name}` (`User Roles (Vai trò)` — `{len(rows)}` vai trò).",
        "",
        "| Role ID | Vai trò | Mô tả | Mục tiêu | Quyền hạn chính | Dữ liệu truy cập | Giới hạn |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| `{clean_cell(r[0])}` | **{clean_cell(r[1])}** | {clean_cell(r[2])} | {clean_cell(r[3])} | "
            f"{clean_cell(r[4])} | {clean_cell(r[5])} | {clean_cell(r[6])} |"
        )
    return "\n".join(lines), len(rows)


def render_epics_file(wb, source_name: str) -> tuple[str, int]:
    rows = read_rows(wb["Epics (Nhóm chức năng)"])
    first_id = clean_cell(rows[0][0]) if rows else "N/A"
    last_id = clean_cell(rows[-1][0]) if rows else "N/A"
    lines = [
        f"# Danh mục Epics (`{first_id}..{last_id}` — `{len(rows)}` Epics)",
        "",
        f"> Đồng bộ từ `{source_name}` (`Epics (Nhóm chức năng)` — `{len(rows)}` Epics).",
        "",
        "| Epic ID | Tên Epic | Mục tiêu nghiệp vụ | Giá trị | Vai trò | Phạm vi | Ánh xạ | Definition of Done | Ưu tiên | Phân loại H01 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        h01_cls = clean_cell(r[9] if len(r) > 9 else None)
        lines.append(
            f"| `{clean_cell(r[0])}` | **{clean_cell(r[1])}** | {clean_cell(r[2])} | {clean_cell(r[3])} | "
            f"{clean_cell(r[4])} | {clean_cell(r[5])} | {clean_cell(r[6])} | {clean_cell(r[7])} | {clean_cell(r[8])} | {h01_cls} |"
        )
    return "\n".join(lines), len(rows)


def render_stories_file(
    wb,
    sp_by_story: dict[str, int],
    status_by_story: dict[str, str],
    source_name: str,
) -> tuple[str, int]:
    rows = read_rows(wb["Product Backlog (User Stories)"])
    lines = [
        f"# Product Backlog — User Stories (`{len(rows)}` Stories)",
        "",
        f"> Đồng bộ từ `{source_name}` (`Product Backlog (User Stories)`).",
        "",
        "## Bảng tổng hợp nhanh",
        "",
        "| Story ID | Epic | Tên User Story | Vai trò | Phân hệ | SP | Phụ thuộc | Tuần | Trạng thái | Ưu tiên | Phân loại H01 |",
        "|---|---|---|---|---|---:|---|---|---|---|---|",
    ]

    details = ["", "---", "", "## Đặc tả chi tiết từng User Story", ""]
    for r in rows:
        epic_id = clean_cell(r[1])
        story_id = str(r[3]).strip()
        title = clean_cell(r[4])
        story_text = clean_cell(r[5], inline=False)
        role = clean_cell(r[6])
        comps = clean_cell(r[7])
        biz_val = clean_cell(r[8], inline=False)
        desc = clean_cell(r[9], inline=False)
        pre = clean_cell(r[10], inline=False)
        post = clean_cell(r[11], inline=False)
        rules = clean_cell(r[12])
        refs = clean_cell(r[13])
        prio = clean_cell(r[14])
        raw_sp = r[15]
        sp = int(raw_sp) if isinstance(raw_sp, (int, float)) else sp_by_story.get(story_id, 0)
        dep = clean_cell(r[16])
        sprint = clean_cell(r[17])
        raw_status = clean_cell(r[18])
        status = raw_status if raw_status != "—" else status_by_story.get(story_id, "Chưa thực hiện")
        notes = clean_cell(r[19] if len(r) > 19 else None)
        h01_cls = clean_cell(r[20] if len(r) > 20 else None)

        lines.append(
            f"| `{story_id}` | `{epic_id}` | {title} | {role} | {comps} | {sp} | {dep} | {sprint} | {status} | {prio} | {h01_cls} |"
        )

        details.extend(
            [
                f"### `{story_id}` — {title}",
                f"- **Epic:** `{epic_id}` ({clean_cell(r[2])}) | **Vai trò:** {role} | **Phân hệ:** {comps} | **Phân loại H01:** {h01_cls}",
                f"- **Ưu tiên:** {prio} | **Story Point:** {sp} | **Tuần:** {sprint} | **Trạng thái:** {status} | **Phụ thuộc:** {dep}",
                f"- **Quy tắc liên quan:** {rules} | **Ánh xạ:** {refs}",
                f"- **User Story:** {story_text}",
                f"- **Giá trị nghiệp vụ:** {biz_val}",
                f"- **Mô tả chi tiết:** {desc}",
                f"- **Precondition:** {pre}",
                f"- **Postcondition:** {post}",
                f"- **Ghi chú:** {notes}",
                "",
            ]
        )

    return "\n".join(lines + details), len(rows)


def render_ac_file(wb, source_name: str) -> tuple[str, int]:
    rows = read_rows(wb["Acceptance Criteria"])
    grouped: dict[str, list[tuple]] = defaultdict(list)
    for r in rows:
        grouped[str(r[1]).strip()].append(r)

    lines = [
        "# Acceptance Criteria (`Given / When / Then`)",
        "",
        f"> Đồng bộ từ `{source_name}` (`Acceptance Criteria` — `{len(rows)}` kịch bản).",
        "",
    ]
    for story_id, items in grouped.items():
        lines.extend(
            [
                f"## `{story_id}` ({len(items)} kịch bản)",
                "",
                "| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        for r in items:
            lines.append(
                f"| `{clean_cell(r[2])}` | {clean_cell(r[3])} | {clean_cell(r[4])} | {clean_cell(r[5])} | "
                f"{clean_cell(r[6])} | {clean_cell(r[7])} | {clean_cell(r[8])} |"
            )
        lines.append("")
    return "\n".join(lines), len(rows)


def render_rules_file(wb, source_name: str) -> tuple[str, int]:
    rows = read_rows(wb["Business Rules (Quy tắc)"])
    lines = [
        "# Quy tắc Nghiệp vụ & Triển khai (`Business Rules`)",
        "",
        f"> Đồng bộ từ `{source_name}` (`Business Rules (Quy tắc)` — `{len(rows)}` quy tắc).",
        "",
        "| Rule ID | Tên quy tắc | Mô tả đầy đủ | Vai trò | Đối tượng dữ liệu | Điều kiện áp dụng | Kết quả thỏa mãn | Xử lý vi phạm | User Stories |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| `{clean_cell(r[0])}` | **{clean_cell(r[1])}** | {clean_cell(r[2])} | {clean_cell(r[3])} | "
            f"{clean_cell(r[4])} | {clean_cell(r[5])} | {clean_cell(r[6])} | {clean_cell(r[7])} | {clean_cell(r[8])} |"
        )
    return "\n".join(lines), len(rows)


# ==============================================================================
# Improvement WBS (.xlsx -> docs/wbs/improvement/*.md)
# ==============================================================================
def sync_improvement_wbs(imp_path: Path) -> dict | None:
    """Sync Improvement WBS Excel workbook into docs/wbs/improvement/*.md."""
    wb = openpyxl.load_workbook(imp_path, data_only=True)
    source_rel = imp_path.relative_to(ROOT_DIR).as_posix() if imp_path.is_relative_to(ROOT_DIR) else str(imp_path)

    # 1. Extract tasks from Sheet 'Chi tiết Công việc'
    ws_tasks = wb["Chi tiết Công việc"]
    imp_id_re = re.compile(r"^IMP-\d+$")
    imp_tasks: list[dict] = []
    for row in read_rows(ws_tasks, start_row=5):
        tid = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
        if not imp_id_re.match(tid):
            continue
        hrs = float(row[11]) if len(row) > 11 and isinstance(row[11], (int, float)) else 0.0
        imp_tasks.append(
            {
                "no": row[0],
                "task_id": tid,
                "stage": clean_cell(row[2]),
                "subsystem": clean_cell(row[3]),
                "priority": clean_cell(row[4]),
                "h01_cls": clean_cell(row[5]),
                "clo_pi": clean_cell(row[6]),
                "desc": clean_cell(row[7]),
                "files": clean_cell(row[8]),
                "depends_on": clean_cell(row[9]),
                "dod": clean_cell(row[10]),
                "hours": hrs,
                "status": clean_cell(row[12]),
            }
        )

    total_tasks = len(imp_tasks)
    total_hours = sum(t["hours"] for t in imp_tasks)
    done_cnt = sum(1 for t in imp_tasks if t["status"] == "Hoàn thành")
    wip_cnt = sum(1 for t in imp_tasks if t["status"] == "Đang làm")
    wait_cnt = sum(1 for t in imp_tasks if t["status"] == "Chờ tài nguyên")
    todo_cnt = sum(1 for t in imp_tasks if t["status"] == "Chưa thực hiện")
    pct = (done_cnt / total_tasks * 100.0) if total_tasks else 0.0

    # Render tasks-improvement.md
    t_lines = [
        f"# WBS Cải tiến — Chi tiết `{total_tasks}` Công việc (`IMP-00..IMP-27`)",
        "",
        f"> Đồng bộ từ `{source_rel}` (Sheet `Chi tiết Công việc`).",
        f"> Tổng: **{total_tasks} tasks** | **{total_hours:.1f} giờ** | Hoàn thành: **{done_cnt}** | Đang làm: **{wip_cnt}** | Chờ EC2: **{wait_cnt}** | Chưa làm: **{todo_cnt}** (**{pct:.1f}%**)",
        "",
        "| Mã Task | Chặng | Phân hệ | Ưu tiên | Phân loại H01 | CLO/PI | Nội dung công việc | File tác động | Phụ thuộc | Tiêu chí nghiệm thu (DoD) | Giờ | Trạng thái |",
        "|---|---|---|---|---|---|---|---|---|---|---:|---|",
    ]
    for t in imp_tasks:
        t_lines.append(
            f"| `{t['task_id']}` | `{t['stage']}` | {t['subsystem']} | `{t['priority']}` | {t['h01_cls']} | "
            f"{t['clo_pi']} | {t['desc']} | {t['files']} | `{t['depends_on']}` | {t['dod']} | {t['hours']:.2f} | {t['status']} |"
        )
    write_md(IMP_OUT_DIR / "tasks-improvement.md", "\n".join(t_lines))

    # 2. Extract Stages from Sheet 'Chuỗi Phụ thuộc (Stages)' -> README.md
    ws_stages = wb["Chuỗi Phụ thuộc (Stages)"]
    stage_rows = []
    for row in read_rows(ws_stages, start_row=5):
        code = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
        if code.startswith("Stage "):
            stage_rows.append(row)

    r_lines = [
        "# WBS Cải tiến & Triển khai AWS EC2 (`docs/wbs/improvement/`)",
        "",
        f"- **Nguồn đồng bộ:** `{source_rel}`",
        f"- **Cập nhật lúc:** `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
        f"- **Tiến độ tổng thể:** **{done_cnt}/{total_tasks} tasks ({pct:.1f}%)** | **{total_hours:.1f} giờ ước lượng** | Đang làm: `{wip_cnt}` | Chờ EC2: `{wait_cnt}` | Chưa làm: `{todo_cnt}`",
        "",
        "## Bản đồ 7 Chặng Phụ thuộc (`Stage 0` → `Stage 6`)",
        "",
        "| Chặng | Tên Chặng | Dải Task | Tiền điều kiện | Cổng nghiệm thu (Exit Gate) | Lệnh kiểm chứng | CLO/PI H01 | Tiến độ |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for sr in stage_rows:
        st_code = clean_cell(sr[1])
        st_items = [t for t in imp_tasks if t["stage"] == st_code]
        st_done = sum(1 for t in st_items if t["status"] == "Hoàn thành")
        st_pct = (st_done / len(st_items) * 100.0) if st_items else 0.0
        r_lines.append(
            f"| `{st_code}` | **{clean_cell(sr[2])}** | `{clean_cell(sr[4])}` | {clean_cell(sr[5])} | "
            f"{clean_cell(sr[7])} | `{clean_cell(sr[8])}` | {clean_cell(sr[9])} | {st_done}/{len(st_items)} ({st_pct:.0f}%) |"
        )

    r_lines.extend(
        [
            "",
            "## Tài liệu liên kết",
            "- [tasks-improvement.md](./tasks-improvement.md) — Chi tiết toàn bộ công việc `IMP-00..27`",
            "- [h01-scope-audit.md](./h01-scope-audit.md) — Ma trận đối chiếu 12/12 PI `H01` & Ranh giới chống lan man",
            "- [ec2-checklist.md](./ec2-checklist.md) — Checklist thực chiến AWS EC2 + Namecheap + Ngày bảo vệ",
            "- [../README.md](../README.md) — Quay lại mục lục tổng `docs/wbs/`",
        ]
    )
    write_md(IMP_OUT_DIR / "README.md", "\n".join(r_lines))

    # 3. Sheet 'Đối chiếu H01 & Phạm vi' -> h01-scope-audit.md
    ws_h01 = wb["Đối chiếu H01 & Phạm vi"]
    h_lines = [
        "# Ma trận Đối chiếu Đề cương H01 & Kiểm soát Phạm vi Chống Lan Man",
        "",
        f"> Đồng bộ từ `{source_rel}` (Sheet `Đối chiếu H01 & Phạm vi`).",
        "",
        "## 1. Ma trận Phủ 12/12 PI của Đề cương H01",
        "",
        "| CLO (%) | PI (%) | Yêu cầu tối thiểu H01 | Hiện trạng trước cải tiến | Điểm lệch / Lỗi phát hiện | Task xử lý | Kết quả sau cải tiến |",
        "|---|---|---|---|---|---|---|",
    ]
    for r_idx in range(6, 18):
        row = [ws_h01.cell(r_idx, c).value for c in range(1, 8)]
        if any(row):
            h_lines.append(
                f"| {clean_cell(row[0])} | **{clean_cell(row[1])}** | {clean_cell(row[2])} | {clean_cell(row[3])} | "
                f"{clean_cell(row[4])} | `{clean_cell(row[5])}` | {clean_cell(row[6])} |"
            )

    h_lines.extend(
        [
            "",
            "## 2. Phân định Ranh giới Phạm vi — Chống Lan Man & Chống Bịa Đặt",
            "",
            "| Nhóm phạm vi | Thành phần cụ thể | Quy mô | Cơ sở đối chiếu H01 | Chính sách xử lý | Ghi chú Hội đồng | Trạng thái |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for r_idx in range(21, 24):
        row = [ws_h01.cell(r_idx, c).value for c in range(1, 8)]
        if any(row):
            h_lines.append(
                f"| **{clean_cell(row[0])}** | {clean_cell(row[1])} | {clean_cell(row[2])} | {clean_cell(row[3])} | "
                f"{clean_cell(row[4])} | {clean_cell(row[5])} | {clean_cell(row[6])} |"
            )
    write_md(IMP_OUT_DIR / "h01-scope-audit.md", "\n".join(h_lines))

    # 4. Sheet 'Checklist AWS EC2 & Bảo vệ' -> ec2-checklist.md
    ws_chk = wb["Checklist AWS EC2 & Bảo vệ"]
    chk_rows = []
    for row in read_rows(ws_chk, start_row=6):
        if row[0] is not None and isinstance(row[0], (int, float)):
            chk_rows.append(row)
    chk_done = sum(1 for r in chk_rows if clean_cell(r[5]) == "Đã xong")
    c_lines = [
        "# Checklist Thực chiến Triển khai AWS EC2 (Namecheap + Let's Encrypt) & Ngày Bảo vệ",
        "",
        f"> Đồng bộ từ `{source_rel}` (Sheet `Checklist AWS EC2 & Bảo vệ`) — Tiến độ: **{chk_done}/{len(chk_rows)} mục**.",
        "",
        "| STT | Giai đoạn | Hạng mục thực hiện | Chi tiết kỹ thuật / Lệnh tham chiếu | Task | Trạng thái |",
        "|---:|---|---|---|---|---|",
    ]
    for r in chk_rows:
        c_lines.append(
            f"| {int(r[0])} | **{clean_cell(r[1])}** | {clean_cell(r[2])} | {clean_cell(r[3])} | `{clean_cell(r[4])}` | {clean_cell(r[5])} |"
        )
    write_md(IMP_OUT_DIR / "ec2-checklist.md", "\n".join(c_lines))

    return {
        "source": source_rel,
        "total": total_tasks,
        "hours": total_hours,
        "done": done_cnt,
        "wip": wip_cnt,
        "wait": wait_cnt,
        "todo": todo_cnt,
        "pct": pct,
    }


def render_readme_file(
    all_tasks: dict[str, list[dict]],
    role_cnt: int,
    epic_cnt: int,
    story_cnt: int,
    ac_cnt: int,
    rule_cnt: int,
    source_name: str,
    imp_summary: dict | None,
) -> str:
    flat_tasks = [t for items in all_tasks.values() for t in items]
    total_tasks = len(flat_tasks)
    total_sp = sum(t["sp"] for t in flat_tasks)
    done_cnt = sum(1 for t in flat_tasks if t["status"] == "Hoàn thành")
    wip_cnt = sum(1 for t in flat_tasks if t["status"] == "Đang thực hiện")
    todo_cnt = sum(1 for t in flat_tasks if t["status"] == "Chưa thực hiện")
    pct = (done_cnt / total_tasks * 100.0) if total_tasks else 0.0

    lines = [
        "# WBS Snapshot (`docs/wbs/`)",
        "",
        f"- **Nguồn đồng bộ WBS nền v1:** `{source_name}`",
        f"- **Cập nhật lúc:** `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
        f"- **Chỉ số nền v1:** `{role_cnt}` Roles | `{epic_cnt}` Epics | `{rule_cnt}` Business/Tech Rules | `{story_cnt}` User Stories | `{ac_cnt}` Acceptance Criteria | **{total_tasks} Tasks / {total_sp} SP** (`{pct:.1f}%` xong)",
    ]
    if imp_summary:
        lines.append(
            f"- **WBS Cải tiến & AWS EC2 (`docs/wbs/improvement/`):** `{imp_summary['source']}` — **{imp_summary['done']}/{imp_summary['total']} Tasks ({imp_summary['pct']:.1f}%)** | **{imp_summary['hours']:.1f} giờ** | Chờ EC2: `{imp_summary['wait']}` ([Xem chi tiết](./improvement/README.md))"
        )

    lines.extend(
        [
            "",
            "## 1. WBS Nền v1 — Tổng hợp theo 4 Phân hệ",
            "",
            "| Sheet | File Markdown | Số Task | SP | Bắt buộc | Quan trọng | Nên có | Hoàn thành | Đang làm | Chưa làm |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for sheet_name, filename, _ in TASK_SHEET_MAP:
        items = all_tasks[sheet_name]
        lines.append(
            f"| `{sheet_name}` | [`{filename}`](./{filename}) | {len(items)} | {sum(t['sp'] for t in items)} | "
            f"{sum(1 for t in items if t['priority'] == 'Bắt buộc')} | "
            f"{sum(1 for t in items if t['priority'] == 'Quan trọng')} | "
            f"{sum(1 for t in items if t['priority'] == 'Nên có')} | "
            f"{sum(1 for t in items if t['status'] == 'Hoàn thành')} | "
            f"{sum(1 for t in items if t['status'] == 'Đang thực hiện')} | "
            f"{sum(1 for t in items if t['status'] == 'Chưa thực hiện')} |"
        )
    lines.append(
        f"| **TỔNG CỘNG** | — | **{total_tasks}** | **{total_sp}** | "
        f"**{sum(1 for t in flat_tasks if t['priority'] == 'Bắt buộc')}** | "
        f"**{sum(1 for t in flat_tasks if t['priority'] == 'Quan trọng')}** | "
        f"**{sum(1 for t in flat_tasks if t['priority'] == 'Nên có')}** | "
        f"**{done_cnt}** | **{wip_cnt}** | **{todo_cnt}** |"
    )

    lines.extend(
        [
            "",
            "## 2. WBS Nền v1 — Tổng hợp theo Lộ trình 10 Tuần",
            "",
            "| Tuần | Backend | Web | Android | AI | Tổng Task | SP | Tiến độ |",
            "|---|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for wk in WEEK_ORDER:
        be_c = sum(1 for t in all_tasks["Tasks - Backend API"] if t["sprint"] == wk)
        web_c = sum(1 for t in all_tasks["Tasks - Web Dashboard"] if t["sprint"] == wk)
        and_c = sum(1 for t in all_tasks["Tasks - Android App"] if t["sprint"] == wk)
        ai_c = sum(1 for t in all_tasks["Tasks - Tích hợp AI"] if t["sprint"] == wk)
        wk_items = [t for t in flat_tasks if t["sprint"] == wk]
        wk_done = sum(1 for t in wk_items if t["status"] == "Hoàn thành")
        wk_wip = sum(1 for t in wk_items if t["status"] == "Đang thực hiện")
        if not wk_items:
            wk_state = "Chưa có task"
        elif wk_done == len(wk_items):
            wk_state = "Hoàn thành"
        elif (wk_done + wk_wip) > 0:
            wk_state = f"Đang thực hiện ({wk_done}/{len(wk_items)})"
        else:
            wk_state = "Chưa thực hiện"
        lines.append(
            f"| {wk} | {be_c} | {web_c} | {and_c} | {ai_c} | {len(wk_items)} | {sum(t['sp'] for t in wk_items)} | {wk_state} |"
        )

    lines.extend(
        [
            "",
            "## 3. Tài liệu liên kết",
            "- **WBS Cải tiến & Triển khai AWS EC2 (đang hoạt động):**",
            "  - [improvement/README.md](./improvement/README.md)",
            "  - [improvement/tasks-improvement.md](./improvement/tasks-improvement.md)",
            "  - [improvement/h01-scope-audit.md](./improvement/h01-scope-audit.md)",
            "  - [improvement/ec2-checklist.md](./improvement/ec2-checklist.md)",
            "- **WBS Nền v1 (lưu vết 36 User Stories & 75 Acceptance Criteria `TC-xx`):**",
            "  - [roles.md](./roles.md)",
            "  - [epics.md](./epics.md)",
            "  - [business-rules.md](./business-rules.md)",
            "  - [stories.md](./stories.md)",
            "  - [acceptance-criteria.md](./acceptance-criteria.md)",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sync WBS v1 & Improvement WBS .xlsx into docs/wbs/ & docs/wbs/improvement/"
    )
    parser.add_argument("--source", help="Path to primary v1 .xlsx WBS file", default=None)
    parser.add_argument("--improvement", help="Path to Improvement .xlsx WBS file", default=None)
    args = parser.parse_args()

    source_path = resolve_source_path(args.source)
    source_rel = (
        source_path.relative_to(ROOT_DIR).as_posix()
        if source_path.is_relative_to(ROOT_DIR)
        else str(source_path)
    )

    wb = openpyxl.load_workbook(source_path, data_only=True)
    all_tasks = extract_tasks(wb)
    sp_by_story, status_by_story = compute_story_rollups(all_tasks)

    roles_md, role_cnt = render_roles_file(wb, source_rel)
    epics_md, epic_cnt = render_epics_file(wb, source_rel)
    rules_md, rule_cnt = render_rules_file(wb, source_rel)
    stories_md, story_cnt = render_stories_file(wb, sp_by_story, status_by_story, source_rel)
    ac_md, ac_cnt = render_ac_file(wb, source_rel)

    write_md(WBS_OUT_DIR / "roles.md", roles_md)
    write_md(WBS_OUT_DIR / "epics.md", epics_md)
    write_md(WBS_OUT_DIR / "business-rules.md", rules_md)
    write_md(WBS_OUT_DIR / "stories.md", stories_md)
    write_md(WBS_OUT_DIR / "acceptance-criteria.md", ac_md)

    for sheet_name, filename, heading in TASK_SHEET_MAP:
        md = render_task_file(sheet_name, heading, all_tasks[sheet_name], source_rel)
        write_md(WBS_OUT_DIR / filename, md)

    imp_path = resolve_improvement_path(args.improvement)
    imp_summary = sync_improvement_wbs(imp_path) if imp_path is not None else None

    readme_md = render_readme_file(
        all_tasks, role_cnt, epic_cnt, story_cnt, ac_cnt, rule_cnt, source_rel, imp_summary
    )
    write_md(WBS_OUT_DIR / "README.md", readme_md)

    total_tasks = sum(len(v) for v in all_tasks.values())
    total_sp = sum(t["sp"] for items in all_tasks.values() for t in items)
    print(
        f"Synced v1 '{source_rel}' -> docs/wbs/: {role_cnt} roles, {epic_cnt} epics, {rule_cnt} rules, "
        f"{story_cnt} stories, {ac_cnt} ACs, {total_tasks} tasks ({total_sp} SP)."
    )
    if imp_summary:
        print(
            f"Synced Improvement '{imp_summary['source']}' -> docs/wbs/improvement/: "
            f"{imp_summary['done']}/{imp_summary['total']} tasks ({imp_summary['pct']:.1f}%, {imp_summary['hours']:.1f}h)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
