#!/usr/bin/env python3
"""Tao bo Slide Trinh chieu Bao ve DATN (.pptx) tu minh chung thuc nghiem Tuan 9-10.

Chay bang Python host (co san python-pptx & Pillow):
    py scripts/build_defense_slides_pptx.py

Dau ra:
    docs/report/RefurbCheck_Slide_Bao_Ve_DATN.pptx (14 slide 16:9 kem Speaker Notes).
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_W9 = REPO_ROOT / "docs" / "evidence" / "week9"
BRAND_LOGO_DARK = REPO_ROOT / "docs" / "brand" / "refurbcheck-horizontal-dark.png"
OUTPUT_PPTX = REPO_ROOT / "docs" / "report" / "RefurbCheck_Slide_Bao_Ve_DATN.pptx"

# Bang mau Precision Slate & Teal dong bo tuyet doi voi bieu do Tuan 9
SLATE_950 = RGBColor(0x0B, 0x12, 0x20)
SLATE_900 = RGBColor(0x0F, 0x17, 0x2A)
SLATE_800 = RGBColor(0x1E, 0x29, 0x3B)
SLATE_700 = RGBColor(0x33, 0x41, 0x55)
SLATE_600 = RGBColor(0x47, 0x55, 0x69)
SLATE_500 = RGBColor(0x64, 0x74, 0x8B)
SLATE_300 = RGBColor(0xCB, 0xD5, 0xE1)
SLATE_200 = RGBColor(0xE2, 0xE8, 0xF0)
SLATE_100 = RGBColor(0xF1, 0xF5, 0xF9)
SLATE_50 = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

TEAL_800 = RGBColor(0x11, 0x5E, 0x59)
TEAL_700 = RGBColor(0x0F, 0x76, 0x6E)
TEAL_600 = RGBColor(0x0D, 0x94, 0x88)
TEAL_300 = RGBColor(0x5E, 0xEA, 0xD4)
TEAL_100 = RGBColor(0xCC, 0xFB, 0xF1)
TEAL_50 = RGBColor(0xF0, 0xFD, 0xFA)

AMBER_700 = RGBColor(0xB4, 0x53, 0x09)
AMBER_600 = RGBColor(0xD9, 0x77, 0x06)
AMBER_100 = RGBColor(0xFE, 0xF3, 0xC7)
AMBER_50 = RGBColor(0xFF, 0xFB, 0xEB)

GREEN_700 = RGBColor(0x15, 0x80, 0x3D)
GREEN_100 = RGBColor(0xDC, 0xFC, 0xE7)
GREEN_50 = RGBColor(0xF0, 0xFD, 0xF4)

BLUE_700 = RGBColor(0x1D, 0x4E, 0xD8)
BLUE_100 = RGBColor(0xDB, 0xEA, 0xFE)

ROSE_700 = RGBColor(0xBE, 0x12, 0x3C)
ROSE_100 = RGBColor(0xFF, 0xE4, 0xE6)

FONT_MAIN = "Segoe UI"
TOTAL_SLIDES = 14


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def new_presentation() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


def add_blank_slide(prs: Presentation, bg_color: RGBColor = SLATE_50):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = bg_color
    return slide


def set_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text.strip()


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_color: RGBColor,
    line_color: RGBColor | None = None,
    line_pt: float = 1.0,
    rounded: bool = False,
    radius: float = 0.022,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded and shape.adjustments:
        shape.adjustments[0] = radius
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is not None:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    else:
        shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float = 13,
    bold: bool = False,
    color: RGBColor = SLATE_800,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    font_name: str = FONT_MAIN,
    line_spacing: float = 1.15,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.name = font_name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    items: list[tuple[str, str]],
    size: float = 12,
    lead_color: RGBColor = SLATE_900,
    body_color: RGBColor = SLATE_700,
    bullet_char: str = "• ",
    space_after: float = 6,
    line_spacing: float = 1.18,
):
    """Add formatted bullets where each item is (bold_lead, normal_body)."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if bullet_char:
            r0 = p.add_run()
            r0.text = bullet_char
            r0.font.name = FONT_MAIN
            r0.font.size = Pt(size)
            r0.font.bold = True
            r0.font.color.rgb = TEAL_700
        if lead:
            r1 = p.add_run()
            r1.text = lead
            r1.font.name = FONT_MAIN
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = lead_color
        if body:
            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_MAIN
            r2.font.size = Pt(size)
            r2.font.bold = False
            r2.font.color.rgb = body_color
    return tb


def add_pill(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    bg_color: RGBColor,
    text_color: RGBColor,
    size: float = 10.5,
    bold: bool = True,
    line_color: RGBColor | None = None,
):
    shape = add_rect(
        slide,
        x,
        y,
        w,
        h,
        fill_color=bg_color,
        line_color=line_color,
        line_pt=0.8,
        rounded=True,
    )
    if shape.adjustments:
        shape.adjustments[0] = 0.45
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    run.font.name = FONT_MAIN
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = text_color
    return shape


def add_header_footer(
    slide,
    slide_no: int,
    section_tag: str,
    title: str,
    subtitle: str | None = None,
    dark: bool = False,
) -> None:
    if not dark:
        add_rect(slide, 0, 0, 13.333, 0.08, fill_color=TEAL_600)
        add_text(
            slide,
            0.55,
            0.20,
            7.5,
            0.28,
            section_tag.upper(),
            size=9.5,
            bold=True,
            color=TEAL_700,
        )
        add_text(
            slide,
            0.55,
            0.44,
            12.2,
            0.48,
            title,
            size=22,
            bold=True,
            color=SLATE_900,
        )
        if subtitle:
            add_text(
                slide,
                0.55,
                0.89,
                12.2,
                0.30,
                subtitle,
                size=11.5,
                color=SLATE_600,
            )
            sep_y = 1.21
        else:
            sep_y = 0.96
        add_rect(slide, 0.55, sep_y, 12.23, 0.015, fill_color=SLATE_200)

        # Footer
        add_rect(slide, 0.55, 7.05, 12.23, 0.012, fill_color=SLATE_200)
        add_text(
            slide,
            0.55,
            7.10,
            9.0,
            0.28,
            "RefurbCheck · Hệ thống Quản lý Kiểm định & Truy xuất Vòng đời Thiết bị Cũ · SV: La Văn Hiến (ICTU)",
            size=9,
            color=SLATE_500,
        )
        add_text(
            slide,
            11.4,
            7.10,
            1.38,
            0.28,
            f"Slide {slide_no:02d} / {TOTAL_SLIDES:02d}",
            size=9.5,
            bold=True,
            color=TEAL_700,
            align=PP_ALIGN.RIGHT,
        )
    else:
        add_rect(slide, 0, 0, 13.333, 0.08, fill_color=TEAL_600)
        add_text(
            slide,
            0.55,
            7.10,
            9.0,
            0.28,
            "Đồ án Tốt nghiệp Đại học · Trường ĐH CNTT & Truyền thông (ICTU) · Hướng H01",
            size=9,
            color=SLATE_500,
        )
        add_text(
            slide,
            11.4,
            7.10,
            1.38,
            0.28,
            f"Slide {slide_no:02d} / {TOTAL_SLIDES:02d}",
            size=9.5,
            bold=True,
            color=TEAL_300,
            align=PP_ALIGN.RIGHT,
        )


def add_image_card(
    slide,
    img_path: Path,
    x: float,
    y: float,
    w: float,
    h: float,
    caption: str | None = None,
    crop_rel: tuple[float, float, float, float] | None = None,
    pad: float = 0.08,
    bg_color: RGBColor = WHITE,
    border_color: RGBColor = SLATE_200,
) -> None:
    """Dat anh trong khung the co vien, giu nguyen ty le khung hinh (khong keo meo)."""
    if not img_path.exists():
        raise FileNotFoundError(f"Thieu anh minh chung: {img_path}")

    add_rect(slide, x, y, w, h, fill_color=bg_color, line_color=border_color, line_pt=1.0, rounded=True)

    caption_h = 0.34 if caption else 0.0
    box_x = x + pad
    box_y = y + pad
    box_w = max(0.2, w - 2 * pad)
    box_h = max(0.2, h - 2 * pad - caption_h)

    with Image.open(img_path) as im:
        if crop_rel is not None:
            iw, ih = im.size
            l_px = int(iw * crop_rel[0])
            t_px = int(ih * crop_rel[1])
            r_px = int(iw * crop_rel[2])
            b_px = int(ih * crop_rel[3])
            im = im.crop((l_px, t_px, r_px, b_px))
        img_w, img_h = im.size
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        buf.seek(0)

    ratio_img = img_w / img_h
    ratio_box = box_w / box_h
    if ratio_img > ratio_box:
        draw_w = box_w
        draw_h = box_w / ratio_img
    else:
        draw_h = box_h
        draw_w = box_h * ratio_img

    draw_x = box_x + (box_w - draw_w) / 2
    draw_y = box_y + (box_h - draw_h) / 2
    slide.shapes.add_picture(buf, Inches(draw_x), Inches(draw_y), width=Inches(draw_w), height=Inches(draw_h))

    if caption:
        add_text(
            slide,
            x + 0.10,
            y + h - caption_h - 0.02,
            w - 0.20,
            caption_h,
            caption,
            size=9.5,
            bold=False,
            color=SLATE_600,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
        )


def add_kpi_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    value: str,
    label: str,
    detail: str,
    accent: RGBColor = TEAL_600,
    value_size: float = 26,
) -> None:
    add_rect(slide, x, y, w, h, fill_color=WHITE, line_color=SLATE_200, line_pt=1.0, rounded=True)
    add_rect(slide, x, y, w, 0.07, fill_color=accent)
    add_text(slide, x + 0.16, y + 0.16, w - 0.32, 0.50, value, size=value_size, bold=True, color=accent)
    add_text(slide, x + 0.16, y + 0.66, w - 0.32, 0.32, label, size=11.5, bold=True, color=SLATE_900)
    add_text(slide, x + 0.16, y + 0.96, w - 0.32, h - 1.05, detail, size=10, color=SLATE_600, line_spacing=1.15)


def add_styled_table(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    font_size: float = 10.5,
    header_bg: RGBColor = SLATE_900,
) -> None:
    table_shape = slide.shapes.add_table(
        len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h)
    )
    table = table_shape.table
    for idx, cw in enumerate(col_widths):
        table.columns[idx].width = Inches(cw)

    # Header row
    for c_idx, h_text in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.08)
        cell.margin_right = Inches(0.08)
        cell.margin_top = Inches(0.04)
        cell.margin_bottom = Inches(0.04)
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if c_idx < len(headers) - 1 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h_text
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    # Data rows
    for r_idx, row in enumerate(rows, start=1):
        row_bg = WHITE if r_idx % 2 == 1 else SLATE_50
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = row_bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c_idx < len(headers) - 1 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_size)
            is_pass = "ĐẠT" in val or "PASS" in val
            r.font.bold = c_idx == 0 or is_pass
            r.font.color.rgb = GREEN_700 if is_pass else (SLATE_900 if c_idx == 0 else SLATE_700)


# =============================================================================
# 14 SLIDES
# =============================================================================


def build_slide_01_cover(prs: Presentation) -> None:
    slide = add_blank_slide(prs, bg_color=SLATE_900)
    # Thanh nhan hinh hoc ben phai tao chieu sau
    add_rect(slide, 9.65, 0.08, 3.683, 7.42, fill_color=SLATE_800)
    add_rect(slide, 9.65, 0.08, 0.08, 7.42, fill_color=TEAL_600)

    # Tieu de truong / khoa
    add_text(
        slide,
        0.70,
        0.48,
        8.6,
        0.30,
        "TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN VÀ TRUYỀN THÔNG (ICTU)",
        size=12,
        bold=True,
        color=TEAL_300,
    )
    add_text(
        slide,
        0.70,
        0.78,
        8.6,
        0.28,
        "KHOA CÔNG NGHỆ THÔNG TIN  ·  BỘ MÔN CÔNG NGHỆ PHẦN MỀM",
        size=10.5,
        bold=False,
        color=SLATE_300,
    )
    add_rect(slide, 0.70, 1.15, 2.2, 0.04, fill_color=TEAL_600)

    add_pill(
        slide,
        0.70,
        1.44,
        6.15,
        0.38,
        "ĐỒ ÁN TỐT NGHIỆP ĐẠI HỌC  ·  HƯỚNG H01 — PHÁT TRIỂN ỨNG DỤNG",
        bg_color=TEAL_800,
        text_color=TEAL_100,
        size=9.8,
    )
    if BRAND_LOGO_DARK.exists():
        slide.shapes.add_picture(str(BRAND_LOGO_DARK), Inches(7.08), Inches(1.40), width=Inches(2.18))

    add_text(
        slide,
        0.70,
        2.02,
        8.65,
        1.78,
        "XÂY DỰNG HỆ THỐNG QUẢN LÝ KIỂM ĐỊNH\nVÀ TRUY XUẤT VÒNG ĐỜI\nTHIẾT BỊ ĐIỆN TỬ CŨ",
        size=26.5,
        bold=True,
        color=WHITE,
        line_spacing=1.22,
    )
    add_text(
        slide,
        0.70,
        3.96,
        8.5,
        0.42,
        "Refurbished Device Lifecycle & Inspection System  (RefurbCheck)",
        size=15,
        bold=False,
        color=TEAL_300,
    )

    # Hop thong tin SV & GVHD
    add_rect(slide, 0.70, 4.72, 8.55, 1.88, fill_color=SLATE_800, line_color=SLATE_700, line_pt=1.0, rounded=False)
    add_rect(slide, 0.70, 4.72, 0.09, 1.88, fill_color=TEAL_600)

    meta_lines = [
        ("Sinh viên thực hiện: ", "La Văn Hiến   ·   MSSV: DTC235210019   ·   Lớp: KTPM K22B"),
        ("Giảng viên hướng dẫn: ", "ThS. Trần Hải Thanh"),
        ("Triển khai thực tế: ", "https://refurbcheck.store (AWS EC2 · Let's Encrypt HTTPS)  ·  APK 4G ký số v2/v3"),
    ]
    add_bullets(
        slide,
        0.96,
        4.96,
        8.15,
        1.48,
        meta_lines,
        size=12,
        lead_color=TEAL_300,
        body_color=WHITE,
        bullet_char="",
        space_after=12,
        line_spacing=1.22,
    )

    # Cot phai: 4 chi so noi bat tong quan du an
    add_text(
        slide,
        10.02,
        0.65,
        2.95,
        0.35,
        "ĐIỂM NHẤN KỸ THUẬT",
        size=11,
        bold=True,
        color=TEAL_300,
    )
    highlights = [
        ("3 Phân hệ", "Web Dashboard · Android KTV · Hộ chiếu QR Công khai"),
        ("14 Bảng 3NF", "PostgreSQL 15 · 3 Triggers BR-04 · 39 Paths OpenAPI 3.1"),
        ("120 ms p95", "Locust 50 người dùng đồng thời · 0% lỗi · Barcode p95 76 ms"),
        ("0,0% Bịa mã", "AI Gemini Function Calling · Fallback DB cắt cứng 5,0 giây"),
    ]
    cur_y = 1.18
    for big, desc in highlights:
        add_rect(
            slide,
            10.00,
            cur_y,
            2.95,
            1.26,
            fill_color=SLATE_900,
            line_color=SLATE_700,
            line_pt=1.0,
            rounded=True,
        )
        add_text(slide, 10.18, cur_y + 0.14, 2.6, 0.42, big, size=20, bold=True, color=TEAL_300)
        add_text(slide, 10.18, cur_y + 0.58, 2.6, 0.58, desc, size=10.5, color=SLATE_300, line_spacing=1.18)
        cur_y += 1.44

    add_header_footer(slide, 1, "", "", dark=True)
    set_notes(
        slide,
        """Kính thưa Quý thầy cô trong Hội đồng chấm đồ án tốt nghiệp.
Em tên là La Văn Hiến, sinh viên lớp KTPM K22B, khoa CNTT, trường ĐH CNTT và Truyền thông ICTU.
Hôm nay em xin phép trình bày đề tài tốt nghiệp hướng H01 Phát triển ứng dụng:
"Xây dựng Hệ thống Quản lý Kiểm định và Truy xuất Vòng đời Thiết bị Điện tử Cũ — RefurbCheck", dưới sự hướng dẫn của ThS. Trần Hải Thanh.
Hệ thống gồm 3 phân hệ đồng bộ dùng chung 1 Backend FastAPI, đã triển khai thực tế trên AWS EC2 với tên miền https://refurbcheck.store (chứng chỉ Let's Encrypt HTTPS) và đóng gói APK ký số chạy 4G, đáp ứng đầy đủ 4 chuẩn đầu ra và 12 chỉ số hiệu năng của đề cương H01.""",
    )


def build_slide_02_problem(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        2,
        "01 · Đặt vấn đề & Khảo sát hiện trạng",
        "Bài toán thực tế thị trường thiết bị cũ & Mục tiêu đề tài",
        "Kết quả khảo sát thực địa (n = 54 người tham gia: khách mua, người bán & kỹ thuật viên cửa hàng)",
    )

    kpis = [
        ("92,6%", "Cần hồ sơ kiểm định minh bạch", "50/54 người mua muốn xem chi tiết linh kiện đã thay & điểm chất lượng trước khi chốt đơn", TEAL_600),
        ("94,4%", "Yêu cầu ẩn tuyệt đối PII", "51/54 người bán lo ngại rò rỉ CCCD, số điện thoại, họ tên khi bán lại máy cũ", BLUE_700),
        ("15–20 phút", "Tra chéo mã IC thủ công (KS04)", "Kỹ thuật viên tra bảng Excel/nhắn tin kho để tìm mã linh kiện tương thích cho từng dòng máy", AMBER_600),
        ("6 Điểm nghẽn", "Vận hành rời rạc (KS01–KS07)", "Thiếu 4 ảnh đầu vào, định giá cảm tính, lệch tồn kho khi thay thế, sửa phiếu sau khi khóa", ROSE_700),
    ]
    x = 0.55
    for val, lbl, det, acc in kpis:
        add_kpi_card(slide, x, 1.38, 2.91, 1.92, val, lbl, det, accent=acc, value_size=24)
        x += 3.105

    # 2 the ben duoi
    add_rect(slide, 0.55, 3.52, 5.95, 3.32, fill_color=WHITE, line_color=SLATE_200, rounded=True)
    add_rect(slide, 0.55, 3.52, 0.08, 3.32, fill_color=AMBER_600)
    add_text(slide, 0.80, 3.68, 5.5, 0.36, "Thực trạng & Rủi ro nghiệp vụ tại cửa hàng", size=14.5, bold=True, color=SLATE_900)
    add_bullets(
        slide,
        0.80,
        4.10,
        5.50,
        2.62,
        [
            ("Tiếp nhận thiếu bằng chứng: ", "Không ràng buộc IMEI 15 số & ảnh 4 góc lúc thu mua dẫn đến tranh chấp ngoại quan."),
            ("Định giá không nhất quán: ", "Mỗi kỹ thuật viên trừ điểm khác nhau, thiếu công thức chuẩn cho 25 hạng mục BM-02."),
            ("Lệch kho & gian lận hậu kỳ: ", "Xuất linh kiện không đồng bộ phiếu sửa; hồ sơ đã kiểm định vẫn có thể sửa điểm."),
            ("Mù thông tin bảo hành: ", "Không phân biệt lỗi cũ đã thay linh kiện với lỗi phát sinh mới khi khách mang bảo hành."),
        ],
        size=11.5,
        space_after=8,
    )

    add_rect(slide, 6.83, 3.52, 5.95, 3.32, fill_color=WHITE, line_color=SLATE_200, rounded=True)
    add_rect(slide, 6.83, 3.52, 0.08, 3.32, fill_color=TEAL_600)
    add_text(slide, 7.08, 3.68, 5.5, 0.36, "4 Mục tiêu cốt lõi của hệ thống RefurbCheck", size=14.5, bold=True, color=SLATE_900)
    add_bullets(
        slide,
        7.08,
        4.10,
        5.50,
        2.62,
        [
            ("Số hóa khép kín 9 trạng thái: ", "Từ tiếp nhận BM-01, kiểm định BM-02, duyệt kho Cổng 3 đến bán lẻ BM-04 & bảo hành."),
            ("Minh bạch & Bất biến dữ liệu: ", "Chấm điểm tự động đồng nhất Python/Kotlin; 3 Trigger PostgreSQL khóa cứng bản ghi."),
            ("Tăng tốc hiện trường cho KTV: ", "App Android một tay, quét ML Kit < 1s, làm việc ngoại tuyến Room DB & AI Chatbot hỗ trợ."),
            ("Hộ chiếu Sản phẩm Số Zero-PII: ", "Khách quét mã QR 64 hex xem lịch sử linh kiện & 25 mục kiểm định mà không lộ PII."),
        ],
        size=11.5,
        space_after=8,
    )

    set_notes(
        slide,
        """Xuất phát từ khảo sát 54 người tham gia gồm khách mua, người bán và kỹ thuật viên cửa hàng thiết bị cũ:
- 92,6% người mua mong muốn xem hồ sơ kiểm định và lịch sử thay linh kiện minh bạch.
- 94,4% người bán yêu cầu tuyệt đối không để lộ CCCD, SĐT, họ tên trên tem truy xuất công khai.
- Trong khâu kỹ thuật, kỹ thuật viên mất trung bình 15–20 phút để tra chéo mã IC/linh kiện tương thích thủ công.
Từ đó, đề tài đặt ra 4 mục tiêu trọng tâm nhằm số hóa khép kín vòng đời thiết bị từ thu mua, kiểm định 25 tiêu chí, khóa bất biến dữ liệu đến tra cứu Hộ chiếu Số Zero-PII.""",
    )


def build_slide_03_architecture(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        3,
        "02 · Kiến trúc Hệ thống & Máy trạng thái Vòng đời",
        "Kiến trúc Monorepo 3 Phân hệ & Quy trình 9 Trạng thái (BR-02)",
        "1 lõi Backend FastAPI phục vụ đồng thời Web Quản trị, Android Kỹ thuật viên và Hộ chiếu QR Công khai",
    )

    # TANG 1: 3 Client Apps
    clients = [
        (0.55, "Web Dashboard (Quản trị & Bán hàng)", "React 19 · Vite · Ant Design 6 · Recharts\nTiếp nhận USB BM-01 · Cổng 3 · Kho · Bảo hành", TEAL_700),
        (4.74, "Android App RefurbCheck (Kỹ thuật viên)", "Kotlin · Jetpack Compose M3 · CameraX/ML Kit\nPhiếu BM-02 · Room Offline · AI · Xem/In tem QR", BLUE_700),
        (8.93, "Hộ chiếu Số Công khai (/trace/:qrCode)", "Mobile-First Responsive (360–1440 px)\nKhông cần đăng nhập · DTO độc lập Zero-PII", GREEN_700),
    ]
    for cx, ctitle, cdesc, ccol in clients:
        add_rect(slide, cx, 1.38, 3.85, 1.10, fill_color=WHITE, line_color=ccol, line_pt=1.4, rounded=True)
        add_rect(slide, cx, 1.38, 3.85, 0.32, fill_color=ccol)
        add_text(slide, cx + 0.12, 1.40, 3.60, 0.28, ctitle, size=10.5, bold=True, color=WHITE, valign=MSO_ANCHOR.MIDDLE)
        add_text(slide, cx + 0.12, 1.74, 3.60, 0.68, cdesc, size=10, color=SLATE_700, line_spacing=1.2)
        # Mui ten xuong Nginx
        add_text(slide, cx + 1.72, 2.45, 0.4, 0.26, "▼", size=12, bold=True, color=SLATE_500, align=PP_ALIGN.CENTER)

    # TANG 2: Nginx Reverse Proxy
    add_rect(slide, 0.55, 2.72, 12.23, 0.56, fill_color=SLATE_900, rounded=True)
    add_text(
        slide,
        0.75,
        2.78,
        11.83,
        0.44,
        "NGINX 1.27 (AWS EC2 · refurbcheck.store)  ·  Let's Encrypt TLS 1.3 & HTTP/2  ·  6 Security Headers  ·  Rate Limit (Auth 10r/m · QR 5r/s · API 60r/s)",
        size=10.2,
        bold=True,
        color=TEAL_300,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_text(slide, 6.45, 3.25, 0.4, 0.26, "▼", size=12, bold=True, color=SLATE_500, align=PP_ALIGN.CENTER)

    # TANG 3: PostgreSQL <- FastAPI Backend -> LLM Gateway (can giua dung topo)
    add_rect(slide, 0.55, 3.52, 3.22, 1.15, fill_color=WHITE, line_color=BLUE_700, line_pt=1.4, rounded=True)
    add_text(slide, 0.71, 3.60, 2.90, 0.30, "POSTGRESQL 15 (3NF)", size=11.5, bold=True, color=BLUE_700)
    add_text(
        slide,
        0.71,
        3.92,
        2.90,
        0.68,
        "14 bảng · 13 chỉ mục nghiệp vụ\n3 Triggers khóa bất biến BR-04\nLưu ảnh cục bộ & AuditLog JSONB",
        size=10,
        color=SLATE_700,
        line_spacing=1.18,
    )

    add_text(slide, 3.79, 3.92, 0.34, 0.32, "⇄", size=14, bold=True, color=BLUE_700, align=PP_ALIGN.CENTER)

    add_rect(slide, 4.15, 3.52, 5.18, 1.15, fill_color=TEAL_50, line_color=TEAL_600, line_pt=1.6, rounded=True)
    add_text(slide, 4.32, 3.60, 4.86, 0.30, "FASTAPI ASGI BACKEND  (39 Paths OpenAPI 3.1)", size=11.5, bold=True, color=TEAL_800)
    add_text(
        slide,
        4.32,
        3.92,
        4.86,
        0.68,
        "JWT RBAC (Admin gốc / Ủy quyền / Sales / KTV) · Scoring Engine BR-03\nACID Transaction FOR UPDATE · AIAssistantService (Timeout 5,0s)",
        size=10,
        color=SLATE_700,
        line_spacing=1.22,
    )

    add_text(slide, 9.35, 3.92, 0.34, 0.32, "⇄", size=14, bold=True, color=AMBER_600, align=PP_ALIGN.CENTER)

    add_rect(slide, 9.71, 3.52, 3.07, 1.15, fill_color=AMBER_50, line_color=AMBER_600, line_pt=1.4, rounded=True)
    add_text(slide, 9.86, 3.60, 2.78, 0.30, "LLM GATEWAY (AI)", size=11, bold=True, color=AMBER_700)
    add_text(
        slide,
        9.86,
        3.92,
        2.78,
        0.68,
        "Gemini 3.5 Flash-Lite\nFunction Calling đọc DB\nLỗi/Quá 5s → Fallback DB",
        size=10,
        color=SLATE_700,
        line_spacing=1.18,
    )

    # PHAN DUOI: MAY TRANG THAI 9 BUOC (BR-02)
    add_rect(slide, 0.55, 4.86, 12.23, 2.02, fill_color=WHITE, line_color=SLATE_200, rounded=True)
    add_text(
        slide,
        0.74,
        4.96,
        11.8,
        0.30,
        "MÁY TRẠNG THÁI 9 BƯỚC & 3 CỔNG QUYẾT ĐỊNH (BR-02 · TR-02 · TR-05 · TR-06)",
        size=11.5,
        bold=True,
        color=SLATE_900,
    )

    # Hang tren (luong chinh 6 trang thai)
    main_states = [
        ("1. Chờ kiểm định", SLATE_100, SLATE_800),
        ("2. Đang kiểm định", BLUE_100, BLUE_700),
        ("3. Chờ duyệt LK", AMBER_100, AMBER_700),
        ("4. Đang tân trang", AMBER_100, AMBER_700),
        ("5. Đã khóa (BR-04)", TEAL_100, TEAL_800),
        ("6. Sẵn sàng bán", GREEN_100, GREEN_700),
    ]
    sx = 0.74
    for idx, (label, bg, fg) in enumerate(main_states):
        add_pill(slide, sx, 5.38, 1.78, 0.44, label, bg_color=bg, text_color=fg, size=9.8)
        if idx < len(main_states) - 1:
            add_text(slide, sx + 1.78, 5.42, 0.24, 0.34, "→", size=12, bold=True, color=SLATE_500, align=PP_ALIGN.CENTER)
        sx += 2.02

    # Hang duoi (nhanh re + ban/bao hanh + chu thich cong)
    add_pill(slide, 0.74, 6.08, 2.35, 0.42, "7. Hoàn trả người bán (Cổng 1/2)", bg_color=ROSE_100, text_color=ROSE_700, size=9.5)
    add_pill(slide, 3.30, 6.08, 2.45, 0.42, "Nhánh tắt: Không thay LK → Khóa", bg_color=TEAL_50, text_color=TEAL_700, size=9.5, line_color=TEAL_600)
    add_pill(slide, 5.96, 6.08, 2.75, 0.42, "Cổng 3: Duyệt LK trừ kho FOR UPDATE", bg_color=AMBER_50, text_color=AMBER_700, size=9.5, line_color=AMBER_600)
    add_pill(slide, 8.92, 6.08, 1.70, 0.42, "8. Đã bán lẻ", bg_color=GREEN_100, text_color=GREEN_700, size=9.8)
    add_text(slide, 10.63, 6.10, 0.26, 0.34, "⇄", size=13, bold=True, color=TEAL_700, align=PP_ALIGN.CENTER)
    add_pill(slide, 10.90, 6.08, 1.70, 0.42, "9. Đang bảo hành", bg_color=BLUE_100, text_color=BLUE_700, size=9.8)

    add_text(
        slide,
        0.74,
        6.56,
        11.85,
        0.26,
        "Ghi chú: Thiết bị ở trạng thái 7 (Hoàn trả) hoặc 8 (Đã bán) được phép thu mua lại theo cùng IMEI nhờ Partial Unique Index (BR-01).",
        size=9.5,
        color=SLATE_600,
    )

    set_notes(
        slide,
        """Về kiến trúc tổng thể, hệ thống được tổ chức theo mô hình Monorepo gồm 3 phân hệ ứng dụng phía khách: Web Dashboard cho quản trị và bán hàng, ứng dụng Android RefurbCheck chuyên biệt cho kỹ thuật viên, và trang Hộ chiếu Sản phẩm Số công khai cho người mua.
Toàn bộ lưu lượng đi qua Nginx 1.27 triển khai trên AWS EC2 (tên miền refurbcheck.store, chứng chỉ Let's Encrypt TLS 1.3) với 6 Security Headers và 3 vùng Rate Limit (đăng nhập 10 yêu cầu/phút, tra cứu QR 5 yêu cầu/giây, API chung 60 yêu cầu/giây) vào lõi FastAPI Backend, kết nối PostgreSQL 15 và dịch vụ LLM Gemini qua lớp AIAssistantService có timeout cứng 5 giây.
Bên dưới là máy trạng thái 9 bước khép kín kèm 3 cổng kiểm soát bắt buộc: Cổng 1/2 lọc máy lỗi nặng để hoàn trả, Cổng 3 duyệt xuất kho nguyên tử và hoàn tất tân trang trước khi khóa bất biến dữ liệu.""",
    )


def build_slide_04_db_and_rules(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        4,
        "03 · Thiết kế Cơ sở dữ liệu & Quy tắc Nghiệp vụ",
        "CSDL 14 Bảng Chuẩn 3NF & 6 Quy tắc Bất di bất dịch (BR-01..06)",
        "Toàn vẹn dữ liệu được bảo vệ đồng thời ở tầng Backend Service và tầng PostgreSQL 15",
    )

    # Cot trai: 6 quy tac BR-01..06
    add_rect(slide, 0.55, 1.38, 5.15, 5.48, fill_color=WHITE, line_color=SLATE_200, rounded=False)
    add_rect(slide, 0.55, 1.38, 5.15, 0.40, fill_color=SLATE_900)
    add_text(slide, 0.72, 1.44, 4.8, 0.30, "6 QUY TẮC NGHIỆP VỤ CỐT LÕI (RED LINES)", size=11, bold=True, color=TEAL_300)

    rules = [
        ("BR-01 · IMEI & 4 Ảnh góc: ", "IMEI 15 số; Partial Unique Index chặn trùng máy đang xử lý nhưng cho phép thu mua lại máy đã bán/trả; đủ 4 ảnh góc (TR-01)."),
        ("BR-02 · Vòng đời 9 bước: ", "Khóa luồng chuyển trạng thái hợp lệ; tách rõ bước duyệt kho, xác nhận thay thế & khóa hồ sơ."),
        ("BR-03 · Chấm điểm chuẩn hóa: ", "Điểm = max(0, 100 - Σ trừ); ưu tiên REJECTED → A → B → C; khớp 16/16 vector giữa Python và Kotlin."),
        ("BR-04 · Khóa bất biến 3 bảng: ", "Chặn UPDATE/DELETE khi is_locked=true ở cả Service (403/409) & 3 Triggers PostgreSQL."),
        ("BR-05 · Tồn kho nguyên tử: ", "Duyệt Cổng 3 khóa hàng SELECT ... FOR UPDATE; thiếu bất kỳ linh kiện nào lập tức rollback HTTP 409."),
        ("BR-06 · QR 64 hex & Zero-PII: ", "Token secrets.token_hex(32); Public DTO độc lập 0 trường PII; Web Admin masking CCCD/SĐT."),
    ]
    add_bullets(
        slide,
        0.72,
        1.92,
        4.82,
        4.84,
        rules,
        size=11.1,
        space_after=12,
        line_spacing=1.20,
    )

    # Cot phai: anh minh chung DB 14 bang + 13 chi muc + 3 triggers
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_1_db_schema_indexes.png",
        5.90,
        1.38,
        6.88,
        5.48,
        caption="Hình 4.1: Minh chứng PostgreSQL 15 — 14 bảng 3NF (tập PI 4.2), 13 chỉ mục nghiệp vụ & 3 Triggers BR-04",
    )

    set_notes(
        slide,
        """Tầng dữ liệu được thiết kế gồm 14 bảng đạt chuẩn 3NF trên PostgreSQL 15 với tập dữ liệu thực nghiệm vượt định mức PI 4.2: 169 thiết bị, 258 phiếu kiểm định tương ứng 6.450 dòng tiêu chí, 57 linh kiện và 68 phiếu bảo hành.
Điểm cốt lõi của đề tài là 6 quy tắc nghiệp vụ bất di bất dịch được ép buộc ngay ở cả tầng ứng dụng lẫn tầng CSDL: nổi bật là Partial Unique Index trên IMEI cho phép thu mua lại thiết bị cũ đã bán, 3 Trigger khóa bất biến chặn sửa/xóa sau khi niêm phong, và giao dịch SELECT FOR UPDATE bảo đảm xuất kho nguyên tử.""",
    )


def build_slide_05_backend_api(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        5,
        "04 · Phân hệ Backend FastAPI & Tối ưu Truy vấn",
        "RESTful API 39 Đường dẫn OpenAPI 3.1 & Truy vấn EXPLAIN < 0,20 ms",
        "Kiến trúc Router → Service → Repository tách lớp, đồng bộ OpenAPI tự động và kiểm chứng 176/176 ca Pytest",
    )

    # Dai 4 KPI nho phia tren
    strip = [
        ("39 Paths OpenAPI 3.1", "JSON Envelope 4 trường thống nhất", TEAL_700),
        ("176 / 176 Pytest PASS", "Phủ đủ 6 BR, 10 TR, CI & AI Fallback", GREEN_700),
        ("6 / 6 EXPLAIN < 0,20 ms", "100% Index Scan trên dữ liệu PI 4.2", BLUE_700),
        ("Phân cấp Quản trị gốc", "1 Quản trị gốc + Quản trị ủy quyền", AMBER_700),
    ]
    sx = 0.55
    for title_s, sub_s, col_s in strip:
        add_rect(slide, sx, 1.35, 2.91, 0.78, fill_color=WHITE, line_color=SLATE_200, rounded=True)
        add_rect(slide, sx, 1.35, 0.08, 0.78, fill_color=col_s)
        add_text(slide, sx + 0.16, 1.41, 2.66, 0.30, title_s, size=12, bold=True, color=col_s)
        add_text(slide, sx + 0.16, 1.72, 2.66, 0.34, sub_s, size=9.5, color=SLATE_600)
        sx += 3.105

    # Anh trai: Swagger UI (Hinh 4.3 trong .docx)
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_2_swagger_overview.png",
        0.55,
        2.30,
        5.98,
        4.56,
        caption="Hình 4.3: Tài liệu OpenAPI 3.1 / Swagger UI thực tế (12 nhóm nghiệp vụ · 39 endpoints)",
    )

    # Anh phai: EXPLAIN ANALYZE (Hinh 4.2 trong .docx — cat 4 the dau Q1-Q4 sac net + chu thich Q5/Q6)
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_1_explain_analyze.png",
        6.75,
        2.30,
        6.03,
        3.92,
        crop_rel=(0.0, 0.0, 1.0, 0.56),
        caption="Hình 4.2: EXPLAIN — Q1 QR 0,04 ms · Q2 IMEI 0,064 ms · Q3 0,122 ms · Q4 DPP 0,034 ms",
    )

    add_rect(slide, 6.75, 6.32, 6.03, 0.54, fill_color=TEAL_50, line_color=TEAL_600, line_pt=1.0, rounded=True)
    add_text(
        slide,
        6.92,
        6.38,
        5.70,
        0.42,
        "Q5 (AI tra linh kiện tương thích): 0,185 ms  ·  Q6 (Partial Index cảnh báo tồn kho thấp): 0,07 ms — Không phát sinh Seq Scan",
        size=10,
        bold=True,
        color=TEAL_800,
        valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        slide,
        """Backend được xây dựng bằng FastAPI theo kiến trúc phân lớp Router - Service - Repository gồm 39 đường dẫn OpenAPI 3.1 chuẩn hóa theo cấu trúc JSON Envelope 4 trường.
Về an toàn quản trị, hệ thống áp dụng mô hình phân cấp 1 Quản trị gốc duy nhất và các Quản trị ủy quyền để tránh tình huống tài khoản ủy quyền tự khóa ngược người tạo, đồng thời kiểm thử tự động đạt 176/176 ca Pytest trên PostgreSQL 15.
Qua lệnh EXPLAIN ANALYZE trên tập dữ liệu thực nghiệm, toàn bộ 6 truy vấn cốt lõi đều chạy Index Scan với thời gian thực thi dưới 0,20 mili-giây, trong đó tra cứu QR công khai chỉ mất 0,04 mili-giây.""",
    )


def build_slide_06_web_dashboard(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        6,
        "05 · Phân hệ Web Dashboard (Quản trị & Bán hàng)",
        "Giao diện Điều hành, Duyệt Cổng 3, Kho Linh kiện & Bảo hành",
        "React 19 + Ant Design 6 + Recharts · Kiểm định giao diện 100% tiếng Việt tối giản & không lộ mã nội bộ",
    )

    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_3_web_dashboard_kpi.png",
        0.55,
        1.38,
        5.98,
        3.95,
        caption="Hình 4.4: Dashboard KPI thời gian thực (Recharts), tỷ lệ Hạng A/B/C & cảnh báo kho",
    )
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_3_web_approvals_gate3.png",
        6.80,
        1.38,
        5.98,
        3.95,
        caption="Hình 4.6: Màn hình Cổng 3 — Duyệt xuất kho nguyên tử (BR-05) & khóa bất biến phiếu",
    )

    cards = [
        ("Tiếp nhận BM-01 + USB", "Quét IMEI 15 số bằng đầu đọc USB, bắt buộc 4 ảnh góc (TR-01) và tự động che CCCD/SĐT."),
        ("Kho Linh kiện N–M", "Quản lý danh mục linh kiện, ma trận tương thích dòng máy, nhập kho & cảnh báo sắp hết."),
        ("Bán hàng & Bảo hành", "Xuất hóa đơn BM-04, in nhãn QR, tra cứu IMEI bảo hành 2 chiều & chặn mở phiếu trùng."),
        ("Thông báo & AuditLog", "Chuông thông báo thời gian thực theo vai trò & nhật ký AuditLog JSONB truy vết mọi tác động."),
    ]
    cx = 0.55
    for title_c, body_c in cards:
        add_rect(slide, cx, 5.50, 2.91, 1.38, fill_color=WHITE, line_color=SLATE_200, rounded=True)
        add_rect(slide, cx, 5.50, 2.91, 0.06, fill_color=TEAL_600)
        add_text(slide, cx + 0.14, 5.62, 2.63, 0.28, title_c, size=11, bold=True, color=SLATE_900)
        add_text(slide, cx + 0.14, 5.92, 2.63, 0.90, body_c, size=9.8, color=SLATE_600, line_spacing=1.18)
        cx += 3.105

    set_notes(
        slide,
        """Phân hệ Web Dashboard dành cho Quản trị viên và Nhân viên bán hàng được xây dựng bằng React 19 và Ant Design 6.
Trên màn hình là ảnh chụp thực tế trang tổng quan KPI dùng thư viện Recharts theo dõi tồn kho, cơ cấu hạng chất lượng A/B/C và màn hình duyệt xuất kho Cổng 3.
Ngoài ra, Web còn tích hợp tiếp nhận BM-01 kết hợp đầu đọc mã vạch USB yêu cầu đủ 4 ảnh góc, quản lý kho linh kiện tương thích N-M, bán hàng xuất nhãn QR, bảo hành 2 chiều và hệ thống chuông thông báo kết hợp AuditLog JSONB.""",
    )


def build_slide_07_android_app(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        7,
        "06 · Phân hệ Android Kỹ thuật viên (RefurbCheck)",
        "Ứng dụng Kiểm định Hiện trường, Quét ML Kit & Lưu trữ Ngoại tuyến",
        "Ảnh chụp trực tiếp bản Release R8 trên thiết bị vật lý Xiaomi 24069RA21C (Android 16 · cỡ chữ 1,25×)",
    )

    # Cot trai: 4 the tinh nang cot loi
    feats = [
        ("Quét CameraX + ML Kit (< 1,0s)", "Giải mã Barcode Code-128/39 (p95 = 76 ms) và nhận dạng OCR IMEI đồng thuận 2 khung (p95 = 531 ms); thao tác 1 tay, ẩn đơn giá vốn (TR-07).", TEAL_600),
        ("Phiếu BM-02 & Chấm điểm tức thời", "Đủ 25 hạng mục, tự tính Điểm/Hạng/Giá gợi ý khớp 16/16 vector Backend; luôn chọn được linh kiện kho thủ công độc lập với AI.", BLUE_700),
        ("Xem, In & Chia sẻ Tem kiểm định (H01 7a)", "KTV quét IMEI máy đã khóa để mở tem QR chỉ đọc, in/lưu PDF khổ A6–A4 qua Android PrintManager hoặc xuất ảnh PNG 1080×1500 px mà không đổi trạng thái.", AMBER_600),
        ("Room SQLite + WorkManager Offline", "Lưu ảnh lỗi bền vững tại filesDir, sống sót sau force-stop và đồng bộ toàn bộ hàng đợi nhiều máy chống trùng qua client_offline_id.", GREEN_700),
    ]
    fy = 1.38
    for ft, fb, fc in feats:
        add_rect(slide, 0.55, fy, 4.35, 1.24, fill_color=WHITE, line_color=SLATE_200, rounded=True)
        add_rect(slide, 0.55, fy, 0.08, 1.24, fill_color=fc)
        add_text(slide, 0.74, fy + 0.12, 4.04, 0.28, ft, size=11.5, bold=True, color=SLATE_900)
        add_text(slide, 0.74, fy + 0.42, 4.04, 0.74, fb, size=10, color=SLATE_600, line_spacing=1.18)
        fy += 1.40

    # Ben phai: 3 anh dien thoai doc that (ty le 1220x2712 -> rat dep trong khung 2.42 x 5.48)
    phones = [
        ("fig_4_2_4_android_queue_home.png", "Hàng đợi & bản nháp Offline"),
        ("fig_4_2_4_android_checklist_bm02.png", "Phiếu BM-02 & chấm điểm live"),
        ("fig_4_2_4_android_offline_room_sync.png", "Ngoại tuyến Room DB & đồng bộ"),
    ]
    px = 5.14
    for fname, cap in phones:
        add_image_card(
            slide,
            EVIDENCE_W9 / fname,
            px,
            1.38,
            2.44,
            5.44,
            caption=cap,
            pad=0.06,
        )
        px += 2.60

    set_notes(
        slide,
        """Đối với kỹ thuật viên tại bàn thao tác, ứng dụng Android RefurbCheck được thiết kế tối ưu bằng Jetpack Compose Material 3 cho thao tác một tay và đã kiểm thử trực tiếp trên máy thật Xiaomi Android 16 ở cỡ chữ hệ thống 1,25 lần.
Ứng dụng hỗ trợ quét IMEI bằng CameraX kết hợp ML Kit dưới 1 giây, chấm 25 tiêu chí BM-02 tự động hiển thị điểm và hạng tức thời, hỗ trợ xem và in/lưu ảnh tem kiểm định chỉ đọc ngay trên điện thoại qua Android PrintManager đáp ứng sát yêu cầu Mục 7a đề cương H01, đồng thời lưu bền vững toàn bộ hàng đợi bản nháp nhiều máy cùng ảnh lỗi xuống Room SQLite và tự đồng bộ chống trùng khi có mạng trở lại.""",
    )


def build_slide_08_public_qr(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        8,
        "07 · Hộ chiếu Sản phẩm Số Công khai (Digital Product Passport)",
        "Trang Tra cứu QR /trace/:qrCode — Mobile-First & Zero-PII (BR-06)",
        "Khách mua quét tem QR trên máy để kiểm chứng lịch sử kiểm định, tình trạng pin và linh kiện đã thay mà không cần đăng nhập",
    )

    # Anh 1: Mobile 360px
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_5_public_trace_mobile_360.png",
        0.55,
        1.38,
        2.78,
        5.46,
        caption="Mobile 360 px (Không tràn ngang)",
        pad=0.06,
    )

    # Anh 2: Desktop 1280px + dai chi so QA
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_5_public_trace_desktop_1280.png",
        3.53,
        1.38,
        5.55,
        4.60,
        caption="Hình 4.12: Trang công khai refurbcheck.store/trace/:qrCode (Desktop)",
    )
    add_rect(slide, 3.53, 6.12, 5.55, 0.72, fill_color=GREEN_50, line_color=GREEN_700, line_pt=1.0, rounded=True)
    add_text(
        slide,
        3.70,
        6.18,
        5.22,
        0.60,
        "KIỂM CHỨNG PLAYWRIGHT (360–1440 px): 49/49 kịch bản ĐẠT\n0 px tràn ngang · 0 PII (DOM/JSON) · Khóa xanh HTTPS trên refurbcheck.store",
        size=9.8,
        bold=True,
        color=GREEN_700,
        line_spacing=1.22,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # Cot phai: Co che bao ve & thu tu 7 khoi
    add_rect(slide, 9.28, 1.38, 3.50, 5.46, fill_color=WHITE, line_color=SLATE_200, rounded=False)
    add_rect(slide, 9.28, 1.38, 3.50, 0.40, fill_color=TEAL_700)
    add_text(slide, 9.44, 1.44, 3.18, 0.28, "KIẾN TRÚC BẢO MẬT BR-06", size=11, bold=True, color=WHITE)

    add_bullets(
        slide,
        9.44,
        1.92,
        3.18,
        4.78,
        [
            ("Token QR 64 ký tự hex: ", "Sinh ngẫu nhiên bằng secrets.token_hex(32), ngăn chặn dò quét tuần tự."),
            ("Public DTO tách biệt: ", "API /api/v1/public/trace/{qr} không kết xuất họ tên, SĐT, CCCD, địa chỉ, giá vốn."),
            ("Ẩn 11 chữ số đầu IMEI: ", "Chỉ hiện 4 số cuối (****0059) giúp khách đối chiếu đúng máy trên tay."),
            ("Ưu tiên thông tin khách cần: ", "Hiển thị ngay Pin thực tế & Lịch sử thay linh kiện ở vùng nhìn đầu tiên."),
            ("Trạng thái 404 an toàn: ", "Mã QR sai hoặc thiết bị chưa khóa trả về màn hình thân thiện, không lộ lỗi hệ thống."),
        ],
        size=10.5,
        space_after=9,
        line_spacing=1.18,
    )

    set_notes(
        slide,
        """Hộ chiếu Sản phẩm Số công khai giải quyết trực tiếp nỗi lo của cả người mua lẫn người bán.
Khi quét tem QR 64 ký tự hex, giao diện Mobile-First hiển thị ngay ở màn hình đầu tiên tên thiết bị, 4 số cuối IMEI để đối chiếu, tình trạng pin thực tế và danh sách linh kiện đã thay thế, phía dưới là 25 mục kiểm định và 4 ảnh góc.
Toàn bộ phản hồi đi qua DTO công khai độc lập nên tuyệt đối không chứa bất kỳ trường PII nào của chủ cũ hay giá vốn cửa hàng — đã kiểm chứng tự động qua Playwright trên 49 kịch bản đa kích thước với 0 pixel tràn ngang và 0 rò rỉ PII.""",
    )


def build_slide_09_ai_chatbot(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        9,
        "08 · Trợ lý AI Chatbot (Function Calling & Chống Bịa mã)",
        "Thực nghiệm 12 Kịch bản Chẩn đoán Lỗi trên Google Gemini 3.5 Flash-Lite",
        "Truy vấn trực tiếp bảng part_compatibilities qua Tool Calling — 0% bịa mã linh kiện, 100% cảnh báo hết hàng",
    )

    # Dai 4 KPI nho
    ai_kpis = [
        ("12 / 12 ĐẠT", "Kịch bản lỗi thực tế (6 nhóm LK)", GREEN_700),
        ("0,0% Bịa mã", "0 mã ngoài CSDL PostgreSQL", TEAL_700),
        ("5 / 5 (100%)", "Cảnh báo rõ linh kiện stock = 0", AMBER_700),
        ("1.923 ms TB", "p95 = 2.111 ms (ngưỡng < 5.000 ms)", BLUE_700),
    ]
    ax = 0.55
    for v, d, c in ai_kpis:
        add_rect(slide, ax, 1.34, 2.91, 0.72, fill_color=WHITE, line_color=SLATE_200, rounded=True)
        add_rect(slide, ax, 1.34, 0.08, 0.72, fill_color=c)
        add_text(slide, ax + 0.16, 1.39, 2.66, 0.30, v, size=13.5, bold=True, color=c)
        add_text(slide, ax + 0.16, 1.70, 2.66, 0.30, d, size=9.5, color=SLATE_600)
        ax += 3.105

    # Trai: Bieu do danh gia 12 ca
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_6_ai_eval_summary_latency.png",
        0.55,
        2.22,
        6.50,
        4.66,
        caption="Hình 4.14: Tổng hợp đánh giá 12 kịch bản chẩn đoán AI (0% bịa mã · Min 1.727 ms · Max 2.238 ms)",
    )

    # Giua: 4 lop bao ve chong bia ma
    add_rect(slide, 7.22, 2.22, 3.24, 4.66, fill_color=WHITE, line_color=SLATE_200, rounded=False)
    add_rect(slide, 7.22, 2.22, 3.24, 0.38, fill_color=SLATE_900)
    add_text(slide, 7.36, 2.28, 2.96, 0.26, "4 LỚP CHỐNG ẢO GIÁC AI", size=10.5, bold=True, color=TEAL_300)
    add_bullets(
        slide,
        7.36,
        2.76,
        2.96,
        4.00,
        [
            ("1. Ngữ cảnh tối giản: ", "Chỉ gửi model & mục lỗi BM-02 (< 150 từ), cấm tuyệt đối PII."),
            ("2. Function Calling DB: ", "Gọi tool search_compatible_spare_parts lọc đúng dòng máy & nhóm linh kiện."),
            ("3. Hậu kiểm cắt mã lạ: ", "Regex lọc bỏ mọi mã không tồn tại trong tập kết quả DB (unverified = 0)."),
            ("4. Cảnh báo tồn kho 0: ", "Tự động gắn cờ hết hàng & khuyên báo quản lý nhập bổ sung."),
        ],
        size=10.6,
        space_after=13,
        line_spacing=1.22,
    )

    # Phai: Anh man hinh AI Chatbot tren Xiaomi that
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_4_android_ai_assistant.png",
        10.62,
        2.22,
        2.16,
        4.66,
        caption="AI trên Android thật",
        pad=0.05,
    )

    set_notes(
        slide,
        """Để rút ngắn thời gian tra mã linh kiện từ 15–20 phút xuống dưới 2 giây, mô-đun AI Chatbot được cài đặt theo cơ chế LLM Function Calling trên Backend.
Thay vì cho mô hình ngôn ngữ tự suy đoán mã linh kiện, hệ thống áp dụng 4 lớp bảo vệ chống bịa mã: chỉ nạp ngữ cảnh kỹ thuật không chứa PII, buộc gọi công cụ đọc trực tiếp bảng part_compatibilities theo đúng dòng máy và nhóm lỗi, hậu kiểm loại bỏ mọi mã không có trong kết quả CSDL, và tự động gắn cờ cảnh báo khi tồn kho bằng 0.
Kết quả thực nghiệm 12 kịch bản sống trên Gemini 3.5 Flash-Lite đạt 12/12 thành công, 0% bịa mã, 5/5 ca hết hàng được cảnh báo chính xác và độ trễ trung bình chỉ 1,92 giây (xác minh trực tiếp trên AWS EC2 refurbcheck.store đạt 2,97 giây < 5,0 giây).""",
    )


def build_slide_10_fallback_and_e2e(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        10,
        "09 · Kiểm chứng Fallback 5s AI & Tích hợp E2E Bảng 4.5",
        "An toàn khi LLM gián đoạn (NFR-07) & 6/6 Kịch bản E2E HTTPS",
        "Hệ thống vẫn vận hành thông suốt khi dịch vụ AI quá tải, vượt qua 45/45 bước E2E trên cả Docker cục bộ và AWS EC2",
    )

    # Trai: Minh chung Fallback 5s
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_2_6_ai_fallback_5s_evidence.png",
        0.55,
        1.38,
        6.55,
        5.48,
        caption="Hình 4.15: Kiểm chứng tiêm lỗi AI (trễ 5,016 s · HTTP 503 · HTTP 429) → tự động Fallback kho CSDL",
    )

    # Phai: Bang tong hop E2E Bang 4.5 (dung 5 UC theo H01 + Tra cuu QR cong khai)
    add_text(
        slide,
        7.30,
        1.38,
        5.48,
        0.34,
        "KẾT QUẢ KIỂM THỬ E2E BẢNG 4.5 (5 UC CHÍNH + QR)",
        size=11.5,
        bold=True,
        color=SLATE_900,
    )

    headers = ["Kịch bản", "Trọng tâm kiểm chứng (Red Lines)", "Bước", "Kết quả"]
    rows = [
        ["UC01", "Tiếp nhận BM-01, đủ 4 ảnh góc, chặn trùng IMEI (BR-01)", "7/7", "ĐẠT"],
        ["UC02", "Kiểm định 25 mục BM-02, điểm/hạng/giá gợi ý (BR-03)", "9/9", "ĐẠT"],
        ["UC03", "Cổng 3 trừ kho FOR UPDATE, rollback 409 & thay LK (BR-05)", "8/8", "ĐẠT"],
        ["UC04", "Khóa bất biến (3 Triggers BR-04), in tem QR & bán lẻ BM-04", "9/9", "ĐẠT"],
        ["UC05", "Bảo hành điện tử 2 chiều & chặn mở phiếu trùng (TR-08)", "6/6", "ĐẠT"],
        ["QR Public", "Tra cứu /trace/:qrCode không JWT, 0 PII & thu mua lại IMEI", "6/6", "ĐẠT"],
    ]
    add_styled_table(
        slide,
        7.30,
        1.76,
        5.48,
        3.32,
        headers,
        rows,
        col_widths=[0.88, 3.22, 0.65, 0.73],
        font_size=9.8,
    )

    # Hop tong ket ben duoi bang
    add_rect(slide, 7.30, 5.24, 5.48, 1.62, fill_color=TEAL_50, line_color=TEAL_600, line_pt=1.2, rounded=True)
    add_text(slide, 7.48, 5.32, 5.15, 0.26, "TỔNG KẾT XÁC MINH TÍCH HỢP END-TO-END", size=10.5, bold=True, color=TEAL_800)
    add_bullets(
        slide,
        7.48,
        5.60,
        5.15,
        1.18,
        [
            ("6 / 6 kịch bản (45 bước) ĐẠT: ", "Docker cục bộ (4,53s) & AWS EC2 refurbcheck.store (12,00s, verify TLS)."),
            ("3 / 3 Triggers BR-04: ", "Chặn UPDATE/DELETE trên cả DB cục bộ & AWS EC2."),
            ("Chọn linh kiện thủ công: ", "Hoạt động độc lập trên Android, không lệ thuộc AI."),
        ],
        size=9.5,
        space_after=3,
        line_spacing=1.12,
    )

    set_notes(
        slide,
        """Về độ tin cậy của AI theo yêu cầu NFR-07, chúng em đã tiêm 3 tình huống lỗi thực tế: ép trễ 5,8 giây, trả về HTTP 503 và vượt hạn mức HTTP 429.
Trong cả 3 trường hợp, Backend tự động ngắt ở ngưỡng cứng 5 giây (5.015 ms) hoặc vài mili-giây với lỗi HTTP, lập tức chuyển sang truy vấn dự phòng trên PostgreSQL và giữ nguyên cảnh báo hết hàng để không làm gián đoạn công việc của kỹ thuật viên.
Bên phải là kết quả chạy kiểm thử tích hợp đầu-cuối cho trọn vẹn 5 Use Case chính của đề cương H01 cùng kịch bản tra cứu QR công khai Zero-PII trong Bảng 4.5: toàn bộ 6/6 kịch bản (45 bước) đều đạt trên cả cụm Docker cục bộ lẫn máy chủ AWS EC2 HTTPS thật refurbcheck.store.""",
    )


def build_slide_11_performance(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        11,
        "10 · Kiểm thử Tải API & Hiệu năng Phần cứng Android",
        "Locust 50 Người dùng Đồng thời (p95 = 120 ms) & Máy thật Android (< 1,0s)",
        "Tất cả chỉ số độ trễ đều đạt dư biên an toàn so với mục tiêu phi chức năng NFR-01 (< 200 ms API, < 1.000 ms quét)",
    )

    # Dai 4 KPI
    perf_kpis = [
        ("132,78 req/s", "5.897 req · 50 users · 0% lỗi", TEAL_700),
        ("p95 = 120,0 ms", "API tổng thể (Mục tiêu < 200 ms)", GREEN_700),
        ("76 ms / 531 ms", "Barcode p95 / OCR 2-khung (< 1.000 ms)", BLUE_700),
        ("64,05 MB · 239–284 ms", "Release R8 (-24,7%) · 0 crash", AMBER_700),
    ]
    px = 0.55
    for v, d, c in perf_kpis:
        add_rect(slide, px, 1.34, 2.91, 0.72, fill_color=WHITE, line_color=SLATE_200, rounded=True)
        add_rect(slide, px, 1.34, 0.08, 0.72, fill_color=c)
        add_text(slide, px + 0.16, 1.39, 2.66, 0.30, v, size=12.8, bold=True, color=c)
        add_text(slide, px + 0.16, 1.70, 2.66, 0.30, d, size=9.5, color=SLATE_600)
        px += 3.105

    # Trai: Locust Charts (cat dung 3 bieu do RPS / Response Times / Users cuc net!)
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_3_3_locust_charts.png",
        0.55,
        2.22,
        5.90,
        4.66,
        crop_rel=(0.04, 0.048, 0.96, 0.59),
        caption="Hình 4.16: Locust 50 người dùng đồng thời (15 API · 0 lỗi · p50 = 31 ms · p95 = 120 ms)",
    )

    # Phai: Android real-device metrics
    add_image_card(
        slide,
        EVIDENCE_W9 / "fig_4_3_3_android_scan_offline_metrics.png",
        6.68,
        2.22,
        6.10,
        4.66,
        caption="Hình 4.17: Đo phần cứng Xiaomi Android 16 — 20/20 ca Barcode/OCR < 1s & sống sót force-stop",
    )

    set_notes(
        slide,
        """Về hiệu năng chịu tải, chúng em sử dụng Locust mô phỏng 50 người dùng đồng thời gồm 4 nhóm hành vi: khách quét QR, nhân viên bán hàng, kỹ thuật viên và quản trị viên trên 15 endpoint thực. Kết quả đạt 5.897 yêu cầu với thông lượng 132,78 req/s, 0% lỗi và độ trễ phân vị p95 chỉ 120 mili-giây, vượt xa ngưỡng yêu cầu 200 mili-giây.
Trên phần cứng Android thật Xiaomi Android 16, 10/10 mẫu Barcode đạt p95 76 ms, 10/10 bối cảnh OCR đạt p95 286 ms cho 1 khung và 531 ms khi đồng thuận 2 khung, đều dưới 1 giây. Bản Release R8 giảm 24,7% dung lượng xuống 64 MB, khởi động lạnh chỉ 239 ms và không ghi nhận bất kỳ lỗi crash nào.""",
    )


def build_slide_12_prod_security(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        12,
        "11 · Triển khai Cloud AWS EC2, Bảo mật & Đóng gói Release",
        "AWS EC2 HTTPS (refurbcheck.store), Backup/CI & APK 4G ký số v2/v3",
        "Vận hành trực tuyến bằng chứng chỉ Let's Encrypt hợp lệ, tự động hóa kiểm thử CI và sao lưu hằng đêm",
    )

    cols = [
        (
            "1. AWS EC2 & Docker Production",
            "Máy chủ Cloud thực tế + Backup/CI",
            TEAL_600,
            [
                ("EC2 Ubuntu 24.04 + Elastic IP: ", "t3.micro (1 GiB RAM + 2 GiB Swap); Security Group chỉ mở 80/443 công khai, khóa tuyệt đối 5432 & 8000."),
                ("3 Container cô lập & Fail-fast: ", "PostgreSQL 15, FastAPI 2 workers (tắt /docs trả 404, chặn secret yếu/localhost khi khởi động) và Nginx."),
                ("Sao lưu tự động 02:00 hằng đêm: ", "Script backup_prod.sh nén pg_dump (.sql.gz) + ảnh uploads (.tar.gz), kiểm chứng SHA-256 & xoay vòng 7 bản."),
                ("GitHub Actions CI (3/3 Xanh): ", "Tự động chạy 176 Pytest, Web ESLint/Build (0 mã mock) và kiểm tra OpenAPI/Specs trên mỗi PR."),
            ],
        ),
        (
            "2. Nginx Let's Encrypt & Bảo mật",
            "https://refurbcheck.store (TLS 1.3)",
            BLUE_700,
            [
                ("SSL Let's Encrypt & Tự gia hạn: ", "Chứng chỉ CA hợp lệ (0 cảnh báo trình duyệt), symlink nhận cert mới qua nginx -s reload (cron 03:30)."),
                ("6 Security Headers chuẩn: ", "HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer & Permissions-Policy; ẩn phiên bản Nginx."),
                ("3 Vùng Rate Limiting (429): ", "Đăng nhập 10r/m (burst 5), tra cứu QR 5r/s (burst 10), API chung 60r/s — đã xác minh bắn burst trả HTTP 429."),
                ("Kỷ luật Zero-Secret: ", "Mọi .env.prod (chmod 600), khóa SSH .pem, keystore Android và API key LLM nằm hoàn toàn ngoài Git."),
            ],
        ),
        (
            "3. Android Release R8 & APK 4G",
            "Ký số v2/v3 trỏ trực tiếp EC2 HTTPS",
            AMBER_600,
            [
                ("R8 Full-Mode & Shrink (-24,7%): ", "Thu gọn 84,96 → 64,05 MB, làm rối 286 lớp UI, bảo toàn DTO, Room, WorkManager & ML Kit ComponentRegistrar."),
                ("Khóa cứng HTTPS Release: ", "Pipeline Gradle chặn URL http:// hoặc 10.0.2.2 ở bản phát hành; trỏ trực tiếp https://refurbcheck.store/."),
                ("Keystore PKCS12 RSA-2048: ", "Xác thực apksigner v2/v3, zipalign -p 4, minSdk 26 / targetSdk 37, debuggable=false, 0 quyền Storage."),
                ("Nghiệm thu máy thật Xiaomi: ", "Đạt apkSigningVersion=3, khởi động lạnh 239–284 ms, hoạt động trực tiếp qua 4G/5G với 0 crash Logcat."),
            ],
        ),
    ]

    cx = 0.55
    for title_col, sub_col, accent_col, items in cols:
        add_rect(slide, cx, 1.42, 3.88, 5.42, fill_color=WHITE, line_color=SLATE_200, rounded=False)
        add_rect(slide, cx, 1.42, 3.88, 0.72, fill_color=SLATE_900)
        add_rect(slide, cx, 1.42, 3.88, 0.08, fill_color=accent_col)
        add_text(slide, cx + 0.18, 1.54, 3.52, 0.28, title_col, size=12.5, bold=True, color=WHITE)
        add_text(slide, cx + 0.18, 1.82, 3.52, 0.26, sub_col, size=9.8, color=TEAL_300)
        add_bullets(
            slide,
            cx + 0.18,
            2.30,
            3.52,
            4.38,
            items,
            size=10.8,
            space_after=11,
            line_spacing=1.2,
        )
        cx += 4.175

    set_notes(
        slide,
        """Về triển khai và bảo mật, hệ thống đã được đưa lên máy chủ thực tế AWS EC2 Ubuntu gắn tên miền Namecheap refurbcheck.store với chứng chỉ SSL Let's Encrypt hợp lệ tự động gia hạn hằng ngày.
Ba container PostgreSQL, FastAPI và Nginx chạy cô lập trong mạng riêng, tắt hoàn toàn cổng 5432/8000 khỏi Internet, tắt Swagger công khai, gắn 6 Security Headers cùng 3 vùng Rate Limit chính xác (10 yêu cầu/phút cho đăng nhập, 5 yêu cầu/giây cho tra cứu QR và 60 yêu cầu/giây cho API chung), kèm cron sao lưu tự động hằng đêm và pipeline GitHub Actions CI xanh 3/3 luồng.
Phía di động, bản Android Release R8 dung lượng 64,05 MB được ký số v2/v3, khóa cứng trỏ thẳng HTTPS tới refurbcheck.store và chạy trực tiếp qua mạng 4G/5G với thời gian khởi động lạnh 239–284 mili-giây.""",
    )


def build_slide_13_conclusion(prs: Presentation) -> None:
    slide = add_blank_slide(prs)
    add_header_footer(
        slide,
        13,
        "12 · Kết luận, Hạn chế & Hướng Phát triển",
        "Đối chiếu Chuẩn Đầu ra (H01 CLO 1–4) & Lộ trình Mở rộng",
        "Đáp ứng trọn vẹn 4 Chuẩn đầu ra (CLO 1–4) & 12 Chỉ số hiệu năng (PI 1.1–4.2) theo Đề cương H01 đã duyệt",
    )

    # Trai: Bang doi chieu CLO 1-4 khop nguyen van H01
    add_text(slide, 0.55, 1.38, 6.40, 0.34, "ĐỐI CHIẾU CHUẨN ĐẦU RA HƯỚNG H01 (4 CLO · 12 PI)", size=11.5, bold=True, color=SLATE_900)
    headers = ["CLO", "Nội dung H01 & Minh chứng đạt được thực tế", "Mức đạt"]
    rows = [
        ["CLO 1\n(20%)", "Phân tích yêu cầu (PI 1.1–1.3): khảo sát n=54, BPMN 5 làn, 14 FR / 8 NFR, 5 UC chính & 6 BR / 10 TR", "ĐẠT 100%"],
        ["CLO 2\n(30%)", "Thiết kế giải pháp (PI 2.1–2.3): Class Diagram, ERD 14 bảng 3NF, 39 OpenAPI paths & Mockup Web/Android", "ĐẠT 100%"],
        ["CLO 3\n(40%)", "Thi công phần mềm (PI 3.1–3.4): DB + API + Web + Android (có In tem 7a, Offline) + AI Chatbot 0% bịa mã", "ĐẠT 100%"],
        ["CLO 4\n(10%)", "Triển khai thử nghiệm (PI 4.1–4.2): AWS EC2 HTTPS refurbcheck.store, APK 4G v2/v3, 120–169 máy mẫu & 6/6 E2E", "ĐẠT 100%"],
    ]
    add_styled_table(
        slide,
        0.55,
        1.78,
        6.42,
        3.55,
        headers,
        rows,
        col_widths=[0.88, 4.44, 1.10],
        font_size=9.8,
    )

    # Hop thong ke tong hop ben duoi bang trai
    add_rect(slide, 0.55, 5.50, 6.42, 1.34, fill_color=SLATE_900, rounded=True)
    add_text(slide, 0.76, 5.62, 6.0, 0.28, "TỔNG KẾT CHỈ SỐ NGHIỆM THU HỆ THỐNG", size=10.5, bold=True, color=TEAL_300)
    add_text(
        slide,
        0.76,
        5.94,
        6.0,
        0.78,
        "12/12 PI chuẩn H01  ·  176 Pytest  ·  62 JUnit Android  ·  49 Web QA  ·  3/3 CI Xanh\nAWS EC2 https://refurbcheck.store  ·  6/6 E2E Cloud  ·  Locust p95 120 ms  ·  AI 0% bịa mã",
        size=10.1,
        color=WHITE,
        line_spacing=1.28,
    )

    # Phai: 2 the Han che & Huong phat trien
    add_rect(slide, 7.20, 1.38, 5.58, 2.58, fill_color=WHITE, line_color=SLATE_200, rounded=True)
    add_rect(slide, 7.20, 1.38, 0.08, 2.58, fill_color=AMBER_600)
    add_text(slide, 7.42, 1.50, 5.20, 0.30, "Hạn chế tồn tại (Đánh giá trung thực)", size=12.5, bold=True, color=SLATE_900)
    add_bullets(
        slide,
        7.42,
        1.86,
        5.20,
        1.98,
        [
            ("Chẩn đoán phần cứng bán tự động: ", "KTV vẫn thao tác thủ công chấm 25 tiêu chí, chưa đọc chu kỳ pin tự động qua USB/ADB."),
            ("Phụ thuộc mạng & hạn mức LLM: ", "Suy luận Gemini cần Internet và bị giới hạn gói miễn phí (đã an toàn nhờ Fallback DB 5s)."),
            ("Phạm vi 1 cửa hàng & giá tham chiếu tĩnh: ", "Tập trung Smartphone/Tablet SIM tại 1 chi nhánh; giá tham chiếu cấu hình thủ công."),
        ],
        size=10.2,
        space_after=6,
        line_spacing=1.15,
    )

    add_rect(slide, 7.20, 4.14, 5.58, 2.70, fill_color=WHITE, line_color=SLATE_200, rounded=True)
    add_rect(slide, 7.20, 4.14, 0.08, 2.70, fill_color=TEAL_600)
    add_text(slide, 7.42, 4.26, 5.20, 0.30, "Hướng phát triển tiếp theo", size=12.5, bold=True, color=SLATE_900)
    add_bullets(
        slide,
        7.42,
        4.62,
        5.20,
        2.12,
        [
            ("Tích hợp ADB / libimobiledevice: ", "Tự động đọc IMEI, dung lượng pin, chu kỳ sạc và mở rộng sang Laptop/Smartwatch."),
            ("Mô hình ML định giá động: ", "Huấn luyện dự báo giá thu mua–bán lẻ tối ưu từ lịch sử giao dịch và tỷ lệ bảo hành."),
            ("Đa chi nhánh & Thanh toán số: ", "Phân tách kho nhiều cơ sở, tích hợp VietQR/VNPay, hóa đơn điện tử và Zalo OA/SMS."),
            ("AI cục bộ & Thị giác máy tính: ", "Bổ sung mô hình SLM nội bộ chống đứt mạng và Computer Vision hỗ trợ chấm ngoại quan."),
        ],
        size=10.2,
        space_after=6,
        line_spacing=1.15,
    )

    set_notes(
        slide,
        """Tổng kết lại, đề tài đã hoàn thành 100% cả 4 chuẩn đầu ra và 12 chỉ số hiệu năng của đề cương H01: từ phân tích yêu cầu (20%), thiết kế giải pháp (30%), thi công đồng bộ 3 phân hệ kèm AI Chatbot và in tem trên Android (40%), đến triển khai thực tế lên AWS EC2 HTTPS refurbcheck.store và đóng gói APK 4G (10%).
Bên cạnh kết quả đạt được, em thẳng thắn nhìn nhận 3 hạn chế còn tồn tại gồm: chấm điểm phần cứng còn bán tự động, suy luận LLM miễn phí phụ thuộc Internet và hạn mức gọi, và phạm vi mới dừng ở mô hình 1 cửa hàng với giá tham chiếu tĩnh.
Trong giai đoạn tiếp theo, hệ thống có thể mở rộng tích hợp đọc chỉ số phần cứng qua USB/ADB, học máy định giá động và mô hình chuỗi đa chi nhánh.""",
    )


def build_slide_14_demo_closing(prs: Presentation) -> None:
    slide = add_blank_slide(prs, bg_color=SLATE_900)

    add_text(
        slide,
        0.55,
        0.34,
        9.6,
        0.28,
        "13 · CHUYỂN TIẾP TRÌNH DIỄN TRỰC TIẾP (LIVE DEMO E2E — 10 PHÚT)",
        size=10.5,
        bold=True,
        color=TEAL_300,
    )
    add_text(
        slide,
        0.55,
        0.64,
        9.95,
        0.44,
        "Kịch bản Demo 6 Chặng trên AWS EC2 (refurbcheck.store) & APK 4G",
        size=19.5,
        bold=True,
        color=WHITE,
    )
    if BRAND_LOGO_DARK.exists():
        slide.shapes.add_picture(str(BRAND_LOGO_DARK), Inches(10.62), Inches(0.46), width=Inches(2.16))

    stages = [
        ("01 · 1,5 phút", "Tiếp nhận BM-01 (Web HTTPS)", "Đăng nhập https://refurbcheck.store, nhập IMEI 15 số, tải đủ 4 ảnh góc (TR-01) & chặn trùng BR-01.", TEAL_600),
        ("02 · 2,5 phút", "Kiểm định & Offline (APK 4G)", "Quét Barcode/OCR < 1s qua 4G, chấm 25 mục BM-02, bật Chế độ máy bay → force-stop → đồng bộ Room DB.", BLUE_700),
        ("03 · 1,5 phút", "AI Chatbot & Fallback 5s", "Hỏi lỗi linh kiện nhận mã thật từ kho & cảnh báo stock = 0 (< 3s trên EC2); minh chứng Fallback 5s.", AMBER_600),
        ("04 · 1,5 phút", "Cổng 3 & Khóa bất biến", "Duyệt xuất kho nguyên tử (BR-05), khóa hồ sơ và chứng minh 3 Trigger chặn sửa/xóa (403/409).", ROSE_700),
        ("05 · 1,5 phút", "In tem Android & Quét QR 4G", "Mở Xem/In tem kiểm định trên Android (H01 7a); Hội đồng dùng điện thoại 4G quét trực tiếp (0 cảnh báo SSL).", GREEN_700),
        ("06 · 1,5 phút", "Bán lẻ, Bảo hành & Thu mua lại", "Xuất hóa đơn BM-04, mở phiếu bảo hành theo IMEI, xem KPI Dashboard & thu mua lại IMEI đã bán.", TEAL_600),
    ]

    # Luoi 2 hang x 3 cot
    for idx, (badge, stitle, sdesc, scol) in enumerate(stages):
        row = idx // 3
        col = idx % 3
        sx = 0.55 + col * 4.175
        sy = 1.32 + row * 1.90
        add_rect(slide, sx, sy, 3.88, 1.68, fill_color=SLATE_800, line_color=SLATE_700, line_pt=1.0, rounded=True)
        add_pill(slide, sx + 0.16, sy + 0.16, 1.38, 0.30, badge, bg_color=scol, text_color=WHITE, size=9.2)
        add_text(slide, sx + 0.16, sy + 0.54, 3.56, 0.32, stitle, size=12.5, bold=True, color=WHITE)
        add_text(slide, sx + 0.16, sy + 0.88, 3.56, 0.72, sdesc, size=10.2, color=SLATE_300, line_spacing=1.2)

    # Khung Cam on cuoi slide
    add_rect(slide, 0.55, 5.26, 12.23, 1.58, fill_color=TEAL_800, line_color=TEAL_600, line_pt=1.4, rounded=True)
    add_text(
        slide,
        0.85,
        5.42,
        7.6,
        0.48,
        "TRÂN TRỌNG CẢM ƠN QUÝ THẦY CÔ TRONG HỘI ĐỒNG!",
        size=19,
        bold=True,
        color=WHITE,
    )
    add_text(
        slide,
        0.85,
        5.94,
        7.6,
        0.70,
        "Em xin phép chuyển sang phần trình diễn trực tiếp trên hệ thống thực tế\nvà kính mong nhận được câu hỏi, góp ý phản biện từ Quý thầy cô.",
        size=12,
        color=TEAL_100,
        line_spacing=1.25,
    )

    add_rect(slide, 8.65, 5.44, 0.02, 1.22, fill_color=TEAL_300)
    add_text(
        slide,
        8.92,
        5.48,
        3.62,
        1.16,
        "SV: La Văn Hiến\nMSSV: DTC235210019 · KTPM K22B\nGVHD: ThS. Trần Hải Thanh\nTrường ĐH CNTT & TT (ICTU)",
        size=11,
        bold=True,
        color=WHITE,
        line_spacing=1.28,
    )

    add_header_footer(slide, 14, "", "", dark=True)
    set_notes(
        slide,
        """Phần trình bày slide của em đến đây xin kết thúc.
Tiếp theo, em xin phép chuyển sang phần Demo trực tiếp 10 phút theo Phương án A trên máy chủ AWS EC2 https://refurbcheck.store và điện thoại Android thật chạy 4G (đã sẵn sàng Phương án B dự phòng cục bộ nếu mất mạng hội trường). Đặc biệt ở chặng 5, kính mời Quý thầy cô dùng trực tiếp camera điện thoại quét tem QR để kiểm chứng Hộ chiếu Sản phẩm Số Zero-PII!
Em xin trân trọng cảm ơn Quý thầy cô đã lắng nghe và rất mong nhận được câu hỏi phản biện từ Hội đồng!""",
    )


def main() -> int:
    configure_stdio()
    prs = new_presentation()
    build_slide_01_cover(prs)
    build_slide_02_problem(prs)
    build_slide_03_architecture(prs)
    build_slide_04_db_and_rules(prs)
    build_slide_05_backend_api(prs)
    build_slide_06_web_dashboard(prs)
    build_slide_07_android_app(prs)
    build_slide_08_public_qr(prs)
    build_slide_09_ai_chatbot(prs)
    build_slide_10_fallback_and_e2e(prs)
    build_slide_11_performance(prs)
    build_slide_12_prod_security(prs)
    build_slide_13_conclusion(prs)
    build_slide_14_demo_closing(prs)

    OUTPUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUTPUT_PPTX))
    size_mb = OUTPUT_PPTX.stat().st_size / (1024 * 1024)
    print(f"OK: Da tao {OUTPUT_PPTX} ({len(prs.slides)} slides, {size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
