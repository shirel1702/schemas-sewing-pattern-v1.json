import json
import math
import os
import re
from pathlib import Path

from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

INPUT_JSON = Path("output/pattern.json")
FALLBACK_CONFIG_JSON = Path("config/measurements.json")
OUTPUT_PDF = Path("output/pattern_A4.pdf")

PT_PER_CM = 28.3464567

HEBREW_PART_LABELS = {
    "fitted_blazer": "גוף ג'קט / בומבר (עם פנס)",
    "corset_panel": "פאנל מחוך",
    "balloon_skirt": "חצאית בלון",
    "circle_skirt": "חצאית פעמון",
    "bomber_collar": "צווארון בומבר",
    "collar": "צווארון",
    "sleeve": "שרוול (עם ראש שרוול)",
    "rib_cuff_band": "ריב / מנג'ט",
    "front_facing": "עיבוד קדמי (פייסינג)",
    "bodice_facing": "עיבוד עליונית",
    "hem_facing": "עיבוד מכפלת",
    "waistband": "חגורה",
    "lining": "בטנה",
    "swim_lining": "בטנת בגד ים",
    "interfacing": "פליזלין / באקרם",
    "boning_channels": "תעלות עצמות",
    "placket_guard": "בטנת כפתורים / רוכסן",
    "bias_binding": "סרט אלכסון (בייאס)",
    "elastic_spec": "גומי / אלסטיק",
    "crinoline_facing": "עיבוד קרינולין",
}

FONT_CANDIDATES = [
    "assets/fonts/NotoSansHebrew-Regular.ttf",
    "assets/fonts/Rubik-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def register_hebrew_font() -> str:
    for candidate in FONT_CANDIDATES:
        if os.path.exists(candidate):
            try:
                pdfmetrics.registerFont(TTFont("HebFont", candidate))
                return "HebFont"
            except Exception:
                continue
    return "Helvetica"


def _swap_parens(text: str) -> str:
    return text.translate(str.maketrans({"(": ")", ")": "("}))


def _reverse_hebrew_runs(text: str) -> str:
    tokens = re.split(r"(\s+|[()|—\-]+)", text)
    out = []
    heb_buf = []

    def flush_heb() -> None:
        if heb_buf:
            out.append("".join(heb_buf)[::-1])
            heb_buf.clear()

    for tok in tokens:
        if not tok:
            continue
        if re.search(r"[\u0590-\u05FF]", tok):
            heb_buf.append(tok)
        elif tok.isspace() and heb_buf:
            heb_buf.append(tok)
        else:
            flush_heb()
            out.append(tok)
    flush_heb()
    return _swap_parens("".join(reversed(out)))


def heb_text(text: str, font_name: str) -> str:
    if not text:
        return ""
    if font_name == "Helvetica":
        return text.encode("ascii", "replace").decode("ascii")
    if not re.search(r"[\u0590-\u05FF]", text):
        return text
    try:
        from bidi.algorithm import get_display  # type: ignore

        return _swap_parens(get_display(text))
    except Exception:
        return _reverse_hebrew_runs(text)


def load_pattern_data() -> dict:
    if INPUT_JSON.exists():
        return json.loads(INPUT_JSON.read_text(encoding="utf-8"))
    if FALLBACK_CONFIG_JSON.exists():
        cfg = json.loads(FALLBACK_CONFIG_JSON.read_text(encoding="utf-8"))
    else:
        cfg = {}
    measurements = cfg.get("measurements") or {
        "bust_cm": 81,
        "waist_cm": 70,
        "hip_cm": 90,
        "length_cm": 58,
        "ease_cm": 6.0,
    }
    construction = cfg.get("construction") or {
        "seam_allowance_cm": 1.5,
        "panel_count": 6,
        "has_lining": True,
    }
    return {
        "title": cfg.get("title") or cfg.get("prompt") or "Custom Garment",
        "garment_type": cfg.get("garment_type") or "bomber_jacket",
        "blocks": cfg.get("blocks") or ["fitted_blazer"],
        "extras": cfg.get("extras") or ["bomber_collar", "sleeve", "front_facing"],
        "fabrics": cfg.get("fabrics") or [],
        "measurements": measurements,
        "construction": construction,
    }


def build_panel_points_cm(part_key: str, m: dict, c: dict) -> list[tuple[float, float]]:
    bust = float(m.get("bust_cm", 81))
    waist = float(m.get("waist_cm", 70))
    hip = float(m.get("hip_cm", 90))
    length = float(m.get("length_cm", 58))
    ease = float(m.get("ease_cm", 2.0))
    panels = max(int(c.get("panel_count", 6)), 2)

    ref = max(bust, waist, hip) + ease
    panel_w = max(ref / panels, 14.0)
    dart_in = max((bust - waist) * 0.08, 0.4)

    if part_key == "sleeve":
        w = max(bust * 0.36, 26.0)
        h = max(length * 0.90, 32.0)
        pts = [(0.0, h * 0.72)]
        for i in range(1, 9):
            t = i / 8.0
            pts.append((t * w, h * 0.72 + math.sin(t * math.pi) * (h * 0.28)))
        pts.append((w * 0.84, 0.0))
        pts.append((w * 0.16, 0.0))
        return pts

    if "collar" in part_key or part_key == "waistband":
        w = max(waist * 0.55, 34.0)
        h = 8.5
        return [(0.0, 0.0), (w, 0.0), (w * 1.04, h), (-w * 0.04, h)]

    if part_key == "rib_cuff_band":
        w = max(waist * 0.32, 20.0)
        h = 10.0
        return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]

    if "skirt" in part_key:
        top_w = max(panel_w * 0.7, 14.0)
        bot_w = max(panel_w * 1.45, 24.0)
        h = max(length, 30.0)
        offset = (bot_w - top_w) / 2.0
        pts = [(offset, h), (offset + top_w, h), (bot_w, 0.0)]
        for i in range(7, -1, -1):
            t = i / 7.0
            pts.append((t * bot_w, math.sin(t * math.pi) * 1.8))
        return pts

    if part_key in ("fitted_blazer", "corset_panel"):
        h = min(max(length, 34.0), 75.0)
        waist_y = h * 0.48
        return [
            (0.0, h),
            (panel_w, h),
            (panel_w - dart_in, waist_y),
            (panel_w * 1.04, 0.0),
            (-panel_w * 0.04, 0.0),
            (dart_in, waist_y),
        ]

    w = max(panel_w * 0.55, 10.0)
    h = min(max(length * 0.65, 16.0), 65.0)
    return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]


def draw_calibration_page(c: canvas.Canvas, data: dict, font_name: str, total_pages: int) -> None:
    w, h = A4
    m = data.get("measurements", {})
    c_cfg = data.get("construction", {})

    c.setFont(font_name, 14)
    c.drawRightString(
        w - 24 * mm,
        h - 22 * mm,
        heb_text(f"עמוד כיול 1/{total_pages} — הדפסה ב-100% (Actual Size)", font_name),
    )

    title = str(data.get("title") or "Custom Garment")
    gtype = str(data.get("garment_type") or "garment")
    c.setFont(font_name, 10)
    c.drawRightString(w - 24 * mm, h - 30 * mm, heb_text(f"גזרה: {title} ({gtype})", font_name))

    meta = (
        f"Bust: {m.get('bust_cm', 81)} | Waist: {m.get('waist_cm', 70)} | "
        f"Hip: {m.get('hip_cm', 90)} | Length: {m.get('length_cm', 58)} cm | "
        f"SA: {c_cfg.get('seam_allowance_cm', 1.5)} cm"
    )
    c.setFont(font_name, 9)
    c.drawRightString(w - 24 * mm, h - 37 * mm, meta)

    box_size = 100 * mm
    box_x = 24 * mm
    box_y = h - 46 * mm - box_size
    c.setStrokeColor(black)
    c.setLineWidth(1.5)
    c.rect(box_x, box_y, box_size, box_size, stroke=1, fill=0)
    c.setFont(font_name, 11)
    c.drawString(box_x + 6 * mm, box_y + box_size / 2, "10cm x 10cm")

    c.showPage()


def draw_stitch_guide_header(
    c: canvas.Canvas,
    page_num: int,
    total_pages: int,
    row_idx: int,
    col_idx: int,
    rows: int,
    cols: int,
    part_key: str,
    font_name: str,
) -> None:
    w, h = A4
    part_he = HEBREW_PART_LABELS.get(part_key, part_key)

    up_txt = f"שורה {row_idx - 1}, עמודה {col_idx}" if row_idx > 1 else "קצה עליון"
    dn_txt = f"שורה {row_idx + 1}, עמודה {col_idx}" if row_idx < rows else "קצה תחתון"
    lt_txt = f"עמודה {col_idx - 1}" if col_idx > 1 else "שול שמאל"
    rt_txt = f"עמודה {col_idx + 1}" if col_idx < cols else "שול ימין"

    c.saveState()
    c.setStrokeColor(HexColor("#334155"))
    c.setFillColor(HexColor("#F8FAFC"))
    c.rect(12 * mm, h - 32 * mm, w - 24 * mm, 24 * mm, fill=1, stroke=1)

    c.setFillColor(black)
    c.setFont(font_name, 10)
    c.drawRightString(
        w - 34 * mm,
        h - 18 * mm,
        heb_text(f"דף {page_num}/{total_pages} | משבצת R{row_idx}-C{col_idx} | חלק: {part_he}", font_name),
    )
    c.setFont(font_name, 8.5)
    c.drawRightString(
        w - 34 * mm,
        h - 24 * mm,
        heb_text(f"למעלה: {up_txt} | למטה: {dn_txt} | ימין: {rt_txt} | שמאל: {lt_txt}", font_name),
    )

    map_x = 16 * mm
    map_y = h - 29 * mm
    cell = 7 * mm
    for rr in range(rows):
        for cc in range(cols):
            rx = map_x + cc * cell
            ry = map_y + (rows - 1 - rr) * cell
            is_cur = (rr + 1 == row_idx) and (cc + 1 == col_idx)
            c.setFillColor(HexColor("#2563EB") if is_cur else HexColor("#E2E8F0"))
            c.rect(rx, ry, cell - 1 * mm, cell - 1 * mm, fill=1, stroke=1)

    c.setStrokeColor(black)
    for x, y in [
        (16 * mm, h - 38 * mm),
        (w - 16 * mm, h - 38 * mm),
        (16 * mm, 16 * mm),
        (w - 16 * mm, 16 * mm),
    ]:
        c.line(x - 3 * mm, y, x + 3 * mm, y)
        c.line(x, y - 3 * mm, x, y + 3 * mm)
    c.restoreState()


def draw_panel_tile(
    c: canvas.Canvas,
    points_cm: list[tuple[float, float]],
    work_x: float,
    work_y: float,
    work_w: float,
    work_h: float,
    row_idx: int,
    col_idx: int,
    rows: int,
    cols: int,
    scale_pt_per_cm: float,
    sa_cm: float,
    font_name: str,
) -> None:
    if len(points_cm) < 3:
        return

    min_x = min(p[0] for p in points_cm)
    max_x = max(p[0] for p in points_cm)
    min_y = min(p[1] for p in points_cm)
    max_y = max(p[1] for p in points_cm)

    pad_cm = max(sa_cm, 1.5) + 1.0
    span_w_pt = (max_x - min_x + 2 * pad_cm) * scale_pt_per_cm
    span_h_pt = (max_y - min_y + 2 * pad_cm) * scale_pt_per_cm

    overlap_pt = 12 * mm
    step_x = max(work_w - overlap_pt, work_w * 0.7)
    step_y = max(work_h - overlap_pt, work_h * 0.7)

    grid_ox = work_x + (work_w - min(span_w_pt, work_w)) / 2.0 - (col_idx - 1) * step_x
    grid_oy = work_y + (work_h - min(span_h_pt, work_h)) / 2.0 - (rows - row_idx) * step_y

    c.saveState()
    clip = c.beginPath()
    clip.rect(work_x, work_y, work_w, work_h)
    c.clipPath(clip, stroke=0)

    def to_pt(x_cm: float, y_cm: float) -> tuple[float, float]:
        return (
            grid_ox + (x_cm - min_x + pad_cm) * scale_pt_per_cm,
            grid_oy + (y_cm - min_y + pad_cm) * scale_pt_per_cm,
        )

    path = c.beginPath()
    x0, y0 = to_pt(*points_cm[0])
    path.moveTo(x0, y0)
    for pt in points_cm[1:]:
        px, py = to_pt(*pt)
        path.lineTo(px, py)
    path.close()
    c.setStrokeColor(HexColor("#0F172A"))
    c.setLineWidth(1.8)
    c.drawPath(path, stroke=1, fill=0)

    if sa_cm > 0:
        cx = sum(p[0] for p in points_cm) / len(points_cm)
        cy = sum(p[1] for p in points_cm) / len(points_cm)
        sa_path = c.beginPath()
        for i, (x, y) in enumerate(points_cm):
            dx, dy = x - cx, y - cy
            dist = math.hypot(dx, dy) or 1.0
            sx = x + (dx / dist) * sa_cm
            sy = y + (dy / dist) * sa_cm
            px, py = to_pt(sx, sy)
            if i == 0:
                sa_path.moveTo(px, py)
            else:
                sa_path.lineTo(px, py)
        sa_path.close()
        c.setDash(5, 3)
        c.setStrokeColor(HexColor("#2563EB"))
        c.setLineWidth(1.0)
        c.drawPath(sa_path, stroke=1, fill=0)
        c.setDash()

    gcx, gcy = to_pt((min_x + max_x) / 2.0, (min_y + max_y) / 2.0)
    arrow_len = min((max_y - min_y) * scale_pt_per_cm * 0.35, 65)
    c.setStrokeColor(HexColor("#475569"))
    c.setLineWidth(1.1)
    c.line(gcx, gcy - arrow_len / 2, gcx, gcy + arrow_len / 2)
    c.line(gcx - 4, gcy + arrow_len / 2 - 7, gcx, gcy + arrow_len / 2)
    c.line(gcx + 4, gcy + arrow_len / 2 - 7, gcx, gcy + arrow_len / 2)
    c.setFont(font_name, 8)
    c.drawRightString(gcx + 28, gcy - arrow_len / 2 - 12, heb_text("כיוון חוט", font_name))

    c.restoreState()


def main() -> None:
    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    data = load_pattern_data()
    font_name = register_hebrew_font()

    m = data.get("measurements", {})
    c_cfg = data.get("construction", {})
    sa_cm = float(c_cfg.get("seam_allowance_cm", 1.5))

    parts = list(dict.fromkeys([*(data.get("blocks") or []), *(data.get("extras") or [])]))
    if not parts:
        parts = ["fitted_blazer", "sleeve", "front_facing"]

    rows, cols = 2, 2
    total_pages = 1 + len(parts) * (rows * cols) + 1

    c = canvas.Canvas(str(OUTPUT_PDF), pagesize=A4)
    draw_calibration_page(c, data, font_name, total_pages)

    page_num = 2
    w, h = A4
    work_x = 18 * mm
    work_y = 18 * mm
    work_w = w - 36 * mm
    work_h = h - 58 * mm

    for part_key in parts:
        pts_cm = build_panel_points_cm(part_key, m, c_cfg)
        min_x = min(p[0] for p in pts_cm)
        max_x = max(p[0] for p in pts_cm)
        min_y = min(p[1] for p in pts_cm)
        max_y = max(p[1] for p in pts_cm)

        pad_cm = max(sa_cm, 1.5) + 1.0
        span_w_cm = max(max_x - min_x + 2 * pad_cm, 1.0)
        span_h_cm = max(max_y - min_y + 2 * pad_cm, 1.0)

        # התאמה לרשת 2x2 עם שמירה על יחס קנה-מידה עקבי לכל חלק
        scale_w = (work_w * cols * 0.96) / span_w_cm
        scale_h = (work_h * rows * 0.96) / span_h_cm
        scale_pt_per_cm = min(scale_w, scale_h, PT_PER_CM)

        for r in range(1, rows + 1):
            for col in range(1, cols + 1):
                draw_stitch_guide_header(c, page_num, total_pages, r, col, rows, cols, part_key, font_name)
                draw_panel_tile(
                    c,
                    pts_cm,
                    work_x,
                    work_y,
                    work_w,
                    work_h,
                    r,
                    col,
                    rows,
                    cols,
                    scale_pt_per_cm,
                    sa_cm,
                    font_name,
                )
                c.showPage()
                page_num += 1

    c.setFont(font_name, 13)
    c.drawRightString(w - 20 * mm, h - 25 * mm, heb_text("מפרט גזרה וחלקים", font_name))
    y_pos = h - 42 * mm
    c.setFont(font_name, 10)
    for part_key in parts:
        label = HEBREW_PART_LABELS.get(part_key, part_key)
        c.drawRightString(w - 20 * mm, y_pos, heb_text(f"- {label} ({part_key})", font_name))
        y_pos -= 7 * mm
        if y_pos < 25 * mm:
            c.showPage()
            y_pos = h - 25 * mm
    c.save()


if __name__ == "__main__":
    main()
