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
    "bomber_front": "חזית בומבר (עם פנס ורוכסן)",
    "bomber_back": "גב בומבר",
    "fitted_blazer": "גוף ג'קט / בומבר (חזית + גב)",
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

PART_SPECS = {
    "bomber_front": {
        "fabric_qty": "x2",
        "lining_qty": "x2",
        "interfacing_flag": "כן (מלא / רוכסן)",
        "interfacing_detail": "פליזלין מלא / באקרם לפס רוכסן",
        "fold": None,
        "fold_side": None,
        "grain_axis": "vertical",
    },
    "bomber_back": {
        "fabric_qty": "x1",
        "lining_qty": "x1",
        "interfacing_flag": "חלקי (כתפיים/צוואר)",
        "interfacing_detail": "פליזלין עליון (כתפיים/צוואר)",
        "fold": "כפל בד",
        "fold_side": "left",
        "grain_axis": "vertical",
    },
    "sleeve": {
        "fabric_qty": "x2",
        "lining_qty": "x2",
        "interfacing_flag": "חלקי (מכפלת)",
        "interfacing_detail": 'פליזלין מכפלת שרוול (3 ס"מ)',
        "fold": None,
        "fold_side": None,
        "grain_axis": "vertical",
    },
    "bomber_collar": {
        "fabric_qty": "x1",
        "lining_qty": "x1",
        "interfacing_flag": "כן (2 צדדים)",
        "interfacing_detail": "פליזלין אריג בינוני (2 צדדים)",
        "fold": "כפל בד",
        "fold_side": "bottom",
        "grain_axis": "horizontal",
    },
    "collar": {
        "fabric_qty": "x1",
        "lining_qty": "x1",
        "interfacing_flag": "כן",
        "interfacing_detail": "פליזלין / באקרם",
        "fold": "כפל בד",
        "fold_side": "bottom",
        "grain_axis": "horizontal",
    },
    "rib_cuff_band": {
        "fabric_qty": "x2",
        "lining_qty": "ללא",
        "interfacing_flag": "לא",
        "interfacing_detail": "ללא פליזלין (אלסטיק)",
        "fold": "כפל בד",
        "fold_side": "bottom",
        "grain_axis": "horizontal",
    },
    "waistband": {
        "fabric_qty": "x1",
        "lining_qty": "ללא",
        "interfacing_flag": "כן (קשיח)",
        "interfacing_detail": "פליזלין קשיח",
        "fold": "כפל בד",
        "fold_side": "bottom",
        "grain_axis": "horizontal",
    },
    "front_facing": {
        "fabric_qty": "x2",
        "lining_qty": "ללא",
        "interfacing_flag": "כן (חובה)",
        "interfacing_detail": "פליזלין מלא (חובה)",
        "fold": None,
        "fold_side": None,
        "grain_axis": "vertical",
    },
    "corset_panel": {
        "fabric_qty": "x4",
        "lining_qty": "x4",
        "interfacing_flag": "כן",
        "interfacing_detail": "פליזלין אריג + תעלות עצמות",
        "fold": None,
        "fold_side": None,
        "grain_axis": "vertical",
    },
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
        "title": cfg.get("title") or cfg.get("prompt") or "בומבר מזמש שוקולד",
        "garment_type": cfg.get("garment_type") or "bomber_jacket",
        "blocks": cfg.get("blocks") or ["fitted_blazer"],
        "extras": cfg.get("extras") or ["bomber_collar", "sleeve", "front_facing"],
        "fabrics": cfg.get("fabrics") or ["suede"],
        "measurements": measurements,
        "construction": construction,
    }


def _cubic_sample(p0, p1, p2, p3, steps: int = 16) -> list[tuple[float, float]]:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (
            (mt**3) * p0[0]
            + 3 * (mt**2) * t * p1[0]
            + 3 * mt * (t**2) * p2[0]
            + (t**3) * p3[0]
        )
        y = (
            (mt**3) * p0[1]
            + 3 * (mt**2) * t * p1[1]
            + 3 * mt * (t**2) * p2[1]
            + (t**3) * p3[1]
        )
        pts.append((x, y))
    return pts


def build_sa_outline(
    pts: list[tuple[float, float]],
    sa_cm: float,
    fold_side: str | None = None,
    min_x: float = 0.0,
    max_x: float = 0.0,
    min_y: float = 0.0,
    max_y: float = 0.0,
) -> list[tuple[float, float]]:
    if sa_cm <= 0 or len(pts) < 3:
        return list(pts)

    ring = (
        pts[:-1]
        if math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6
        else list(pts)
    )
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)

    n = len(ring)
    edge_lines: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            edge_lines.append(((x1, y1), (x2, y2)))
            continue
        nx, ny = dy / ln, -dx / ln
        mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
        if (mx + nx - cx) ** 2 + (my + ny - cy) ** 2 < (mx - nx - cx) ** 2 + (my - ny - cy) ** 2:
            nx, ny = -nx, -ny

        if fold_side == "left" and abs(x1 - min_x) < 0.2 and abs(x2 - min_x) < 0.2:
            offset = 0.0
        elif fold_side == "right" and abs(x1 - max_x) < 0.2 and abs(x2 - max_x) < 0.2:
            offset = 0.0
        elif fold_side == "bottom" and abs(y1 - min_y) < 0.2 and abs(y2 - min_y) < 0.2:
            offset = 0.0
        else:
            offset = sa_cm

        edge_lines.append(
            ((x1 + nx * offset, y1 + ny * offset), (x2 + nx * offset, y2 + ny * offset))
        )

    def intersect(l1, l2):
        (x1, y1), (x2, y2) = l1
        (x3, y3), (x4, y4) = l2
        denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(denom) < 1e-7:
            return (x2, y2)
        px = (
            (x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)
        ) / denom
        py = (
            (x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)
        ) / denom
        vx, vy = px - x2, py - y2
        max_miter = sa_cm * 2.2
        dist = math.hypot(vx, vy)
        if dist > max_miter and dist > 1e-6:
            px = x2 + (vx / dist) * max_miter
            py = y2 + (vy / dist) * max_miter
        return (px, py)

    sa_pts = [intersect(edge_lines[(i - 1) % n], edge_lines[i]) for i in range(n)]
    sa_pts.append(sa_pts[0])
    return sa_pts


def _is_on_fold_edge(
    x: float,
    y: float,
    fold_side: str | None,
    min_x: float,
    max_x: float,
    min_y: float,
    tol: float = 0.6,
) -> bool:
    if fold_side == "left":
        return abs(x - min_x) <= tol
    if fold_side == "right":
        return abs(x - max_x) <= tol
    if fold_side == "bottom":
        return abs(y - min_y) <= tol
    return False


def _closest_on_polyline(
    pts: list[tuple[float, float]], px: float, py: float
) -> tuple[tuple[float, float], tuple[float, float]]:
    best_pt = pts[0]
    best_tang = (1.0, 0.0)
    best_d2 = float("inf")
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        vx, vy = bx - ax, by - ay
        seg_len2 = vx * vx + vy * vy
        if seg_len2 < 1e-9:
            continue
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / seg_len2))
        cx, cy = ax + t * vx, ay + t * vy
        d2 = (px - cx) ** 2 + (py - cy) ** 2
        if d2 < best_d2:
            best_d2 = d2
            best_pt = (cx, cy)
            ln = math.sqrt(seg_len2)
            best_tang = (vx / ln, vy / ln)
    return best_pt, best_tang


def _get_spec(part_key: str, c_cfg: dict) -> dict:
    base = dict(
        PART_SPECS.get(
            part_key,
            {
                "fabric_qty": "x2",
                "lining_qty": "x2",
                "interfacing_flag": "לפי בד",
                "interfacing_detail": "פליזלין קל לפי בד",
                "fold": None,
                "fold_side": None,
                "grain_axis": "vertical",
            },
        )
    )
    if not c_cfg.get("has_lining", True):
        base["lining_qty"] = "ללא"
    return base


def build_part_blueprint(part_key: str, m: dict, c: dict) -> dict:
    bust = float(m.get("bust_cm", 81))
    waist = float(m.get("waist_cm", 70))
    hip = float(m.get("hip_cm", 90))
    length = float(m.get("length_cm", 58))
    ease = float(m.get("ease_cm", 6.0))

    quarter_bust = (bust + ease) / 4.0
    quarter_waist = (waist + ease * 0.6) / 4.0
    quarter_hip = (hip + ease * 0.6) / 4.0
    dart_half = max(min((bust - waist) * 0.045, 1.2), 0.7)
    spec = _get_spec(part_key, c)

    if part_key in ("fitted_blazer", "bomber_front"):
        w = max(quarter_bust + 2.5, 23.5)
        h = max(length, 54.0)
        neck_w = 7.2
        neck_drop = 8.2
        shoulder_y = h - 3.6
        armhole_y = h * 0.63
        waist_y = h * 0.45

        outline = []
        outline.extend(
            _cubic_sample(
                (0.0, h - neck_drop), (0.0, h - 1.2), (neck_w * 0.55, h), (neck_w, h), 10
            )
        )
        outline.append((w * 0.86, shoulder_y))
        outline.extend(
            _cubic_sample(
                (w * 0.86, shoulder_y),
                (w * 1.04, shoulder_y - 7.0),
                (w * 0.76, armhole_y + 3.0),
                (w * 0.78, armhole_y),
                14,
            )
        )
        outline.extend(
            _cubic_sample(
                (w * 0.78, armhole_y),
                (w * 0.73, waist_y + 3.0),
                (quarter_waist + 1.4, waist_y),
                (quarter_hip + 1.8, 0.0),
                12,
            )
        )
        outline.extend([(0.0, 0.0), (0.0, h - neck_drop)])

        apex_x = w * 0.46
        apex_y = h * 0.55
        base_y = h * 0.34
        dart_lines = [
            [(apex_x, apex_y), (apex_x - dart_half, base_y)],
            [(apex_x, apex_y), (apex_x + dart_half, base_y)],
        ]
        notches = [
            ((w * 0.85, armhole_y + 5.5), "פיק שרוול", 1),
            ((quarter_waist + 1.5, waist_y), "פיק מותן", 1),
            ((0.0, h * 0.50), "פיק רוכסן", 1),
        ]
        return {"outline": outline, "dart_lines": dart_lines, "notches": notches, "spec": spec}

    if part_key == "bomber_back":
        w = max(quarter_bust + 3.0, 24.5)
        h = max(length, 54.0)
        neck_w = 7.6
        shoulder_y = h - 2.4
        armhole_y = h * 0.65
        waist_y = h * 0.45

        outline = [(0.0, h - 2.2), (neck_w, h), (w * 0.88, shoulder_y)]
        outline.extend(
            _cubic_sample(
                (w * 0.88, shoulder_y),
                (w * 1.05, shoulder_y - 6.0),
                (w * 0.82, armhole_y + 2.0),
                (w * 0.84, armhole_y),
                12,
            )
        )
        outline.extend(
            _cubic_sample(
                (w * 0.84, armhole_y),
                (w * 0.80, waist_y),
                (quarter_hip + 2.0, 6.0),
                (quarter_hip + 2.2, 0.0),
                12,
            )
        )
        outline.extend([(0.0, 0.0), (0.0, h - 2.2)])
        notches = [
            ((w * 0.90, armhole_y + 5.0), "פיק כפול גב", 2),
            ((quarter_hip * 0.92, waist_y), "מותן", 1),
        ]
        return {"outline": outline, "dart_lines": [], "notches": notches, "spec": spec}

    if part_key == "sleeve":
        cap_h = max(bust * 0.175, 13.5)
        bicep_w = max(bust * 0.43, 34.0)
        cuff_w = max(waist * 0.34, 23.0)
        len_s = max(length * 0.96, 54.0)
        dx = (bicep_w - cuff_w) / 2.0

        outline = [(0.0, len_s - cap_h)]
        outline.extend(
            _cubic_sample(
                (0.0, len_s - cap_h),
                (bicep_w * 0.24, len_s + 1.5),
                (bicep_w * 0.76, len_s + 1.5),
                (bicep_w, len_s - cap_h),
                20,
            )
        )
        outline.extend([(bicep_w - dx, 0.0), (dx, 0.0), (0.0, len_s - cap_h)])

        notches = [
            ((bicep_w * 0.5, len_s + 1.5), "שיא ראש", 1),
            ((bicep_w * 0.16, len_s - cap_h + 0.8), "פיק 1 (חזית)", 1),
            ((bicep_w * 0.94, len_s - cap_h + 1.2), "פיק 2 (גב)", 2),
        ]
        return {"outline": outline, "dart_lines": [], "notches": notches, "spec": spec}

    if "collar" in part_key:
        w = max(waist * 0.68, 44.0)
        h = 9.0
        outline = []
        outline.extend(
            _cubic_sample((0.0, 0.0), (w * 0.33, -1.6), (w * 0.67, -1.6), (w, 0.0), 12)
        )
        outline.append((w * 1.03, h))
        outline.extend(
            _cubic_sample(
                (w * 1.03, h), (w * 0.67, h + 2.2), (w * 0.33, h + 2.2), (-w * 0.03, h), 12
            )
        )
        outline.append((0.0, 0.0))
        notches = [((w * 0.5, -1.0), "פיק אמצע", 1)]
        return {"outline": outline, "dart_lines": [], "notches": notches, "spec": spec}

    if part_key in ("rib_cuff_band", "waistband"):
        w = max(waist * 0.44, 28.0)
        h = 9.5
        outline = [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h), (0.0, 0.0)]
        notches = [((w * 0.5, 0.0), "אמצע", 1)]
        return {"outline": outline, "dart_lines": [], "notches": notches, "spec": spec}

    if part_key == "front_facing":
        w = 8.5
        h = max(length - 2.0, 52.0)
        outline = [
            (0.0, 0.0),
            (w, 0.0),
            (w - 1.2, h * 0.78),
            (w * 0.65, h),
            (0.0, h - 7.5),
            (0.0, 0.0),
        ]
        notches = [((0.0, h * 0.50), "פיק רוכסן", 1)]
        return {"outline": outline, "dart_lines": [], "notches": notches, "spec": spec}

    w = max(quarter_bust * 0.65, 16.0)
    h = max(length * 0.55, 24.0)
    outline = [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h), (0.0, 0.0)]
    return {"outline": outline, "dart_lines": [], "notches": [], "spec": spec}


def draw_calibration_page(
    c: canvas.Canvas, data: dict, font_name: str, total_pages: int
) -> None:
    w, h = A4
    m = data.get("measurements", {})
    c_cfg = data.get("construction", {})

    c.setFont(font_name, 14)
    c.drawRightString(
        w - 22 * mm,
        h - 20 * mm,
        heb_text(f"עמוד כיול 1/{total_pages} — הדפסה ב-100% (Actual Size)", font_name),
    )

    title = str(data.get("title") or "בומבר מזמש שוקולד")
    gtype = str(data.get("garment_type") or "bomber_jacket")
    c.setFont(font_name, 10)
    c.drawRightString(
        w - 22 * mm, h - 28 * mm, heb_text(f"גזרה: {title} ({gtype})", font_name)
    )

    meta = (
        f"Bust: {m.get('bust_cm', 81)} | Waist: {m.get('waist_cm', 70)} | "
        f"Hip: {m.get('hip_cm', 90)} | Length: {m.get('length_cm', 58)} cm | "
        f"SA: {c_cfg.get('seam_allowance_cm', 1.5)} cm"
    )
    c.setFont(font_name, 9)
    c.drawRightString(w - 22 * mm, h - 35 * mm, meta)

    box_size = 100 * mm
    box_x = 22 * mm
    box_y = h - 46 * mm - box_size
    c.setStrokeColor(black)
    c.setLineWidth(1.5)
    c.rect(box_x, box_y, box_size, box_size, stroke=1, fill=0)
    c.setFont(font_name, 11)
    c.drawString(box_x + 6 * mm, box_y + box_size / 2, "10cm x 10cm")

    c.setFont(font_name, 9.5)
    c.drawRightString(
        w - 22 * mm,
        box_y - 10 * mm,
        heb_text(
            'הוראות הדבקה: חפפו את פסי ההדבקה (15 מ"מ) והתאימו את הצלבים (+) בין הדפים.',
            font_name,
        ),
    )
    c.showPage()


def draw_header_and_overlap(
    c: canvas.Canvas,
    page_num: int,
    total_pages: int,
    row_idx: int,
    col_idx: int,
    rows: int,
    cols: int,
    part_key: str,
    spec: dict,
    font_name: str,
    work_x: float,
    work_y: float,
    work_w: float,
    work_h: float,
    overlap_pt: float,
) -> None:
    w, h = A4
    part_he = HEBREW_PART_LABELS.get(part_key, part_key)

    up_txt = f"R{row_idx - 1}-C{col_idx}" if row_idx > 1 else "קצה עליון"
    dn_txt = f"R{row_idx + 1}-C{col_idx}" if row_idx < rows else "קצה תחתון"
    rt_txt = f"R{row_idx}-C{col_idx - 1}" if col_idx > 1 else "שול ימין"
    lt_txt = f"R{row_idx}-C{col_idx + 1}" if col_idx < cols else "שול שמאל"

    c.saveState()
    c.setStrokeColor(HexColor("#334155"))
    c.setFillColor(HexColor("#F8FAFC"))
    c.rect(12 * mm, h - 32 * mm, w - 24 * mm, 24 * mm, fill=1, stroke=1)

    c.setFillColor(black)
    c.setFont(font_name, 9.8)
    c.drawRightString(
        w - 34 * mm,
        h - 16.5 * mm,
        heb_text(
            f"דף {page_num}/{total_pages} | {part_he} | בד: {spec['fabric_qty']} | בטנה: {spec['lining_qty']}",
            font_name,
        ),
    )
    c.setFont(font_name, 8.0)
    c.drawRightString(
        w - 34 * mm,
        h - 22.5 * mm,
        heb_text(f"פליזלין: {spec['interfacing_detail']}", font_name),
    )
    c.setFont(font_name, 7.8)
    c.drawRightString(
        w - 34 * mm,
        h - 28.0 * mm,
        heb_text(
            f"חיבור: למעלה {up_txt} | למטה {dn_txt} | ימין {rt_txt} | שמאל {lt_txt}",
            font_name,
        ),
    )

    map_x = 16 * mm
    map_y = h - 29.0 * mm
    cell = 6.5 * mm
    for rr in range(rows):
        for cc in range(cols):
            rx = map_x + cc * cell
            ry = map_y + (rows - 1 - rr) * cell
            is_cur = (rr + 1 == row_idx) and (cc + 1 == col_idx)
            c.setFillColor(HexColor("#2563EB") if is_cur else HexColor("#E2E8F0"))
            c.rect(rx, ry, cell - 1 * mm, cell - 1 * mm, fill=1, stroke=1)

    c.setDash([3, 3], 0)
    c.setStrokeColor(HexColor("#94A3B8"))
    c.setLineWidth(0.7)
    c.rect(work_x, work_y, work_w, work_h, stroke=1, fill=0)
    c.setDash()

    c.setStrokeColor(black)
    c.setLineWidth(0.9)
    for x, y in [
        (work_x + overlap_pt * 0.4, work_y + work_h - overlap_pt * 0.4),
        (work_x + work_w - overlap_pt * 0.4, work_y + work_h - overlap_pt * 0.4),
        (work_x + overlap_pt * 0.4, work_y + overlap_pt * 0.4),
        (work_x + work_w - overlap_pt * 0.4, work_y + overlap_pt * 0.4),
    ]:
        c.line(x - 3 * mm, y, x + 3 * mm, y)
        c.line(x, y - 3 * mm, x, y + 3 * mm)

    c.setFillColor(HexColor("#64748B"))
    c.setFont(font_name, 7.5)
    c.drawRightString(
        w - 16 * mm,
        4.5 * mm,
        heb_text(
            "גזרי שוליים רק לפי הצורך | כפל בד = XXX | אדום = פנס | פיקים = חריץ",
            font_name,
        ),
    )
    c.restoreState()


def _draw_fold_xxx_line(
    c: canvas.Canvas,
    p_a: tuple[float, float],
    p_b: tuple[float, float],
    font_name: str,
    offset_pt: tuple[float, float] = (0.0, 0.0),
) -> None:
    ax, ay = p_a[0] + offset_pt[0], p_a[1] + offset_pt[1]
    bx, by = p_b[0] + offset_pt[0], p_b[1] + offset_pt[1]
    dist = math.hypot(bx - ax, by - ay)
    if dist < 14:
        return
    c.saveState()
    c.setStrokeColor(HexColor("#0D9488"))
    c.setFillColor(HexColor("#0F766E"))
    c.setLineWidth(1.2)
    c.line(ax, ay, bx, by)

    step = 22.0
    count = max(int(dist // step), 1)
    angle_deg = math.degrees(math.atan2(by - ay, bx - ax))
    c.setFont(font_name, 7.2)
    for i in range(1, count):
        t = i / count
        x = ax + (bx - ax) * t
        y = ay + (by - ay) * t
        c.saveState()
        c.translate(x, y)
        c.rotate(angle_deg)
        c.drawCentredString(0, 2.2, "XXX")
        c.restoreState()
    c.restoreState()


def draw_blueprint_tile(
    c: canvas.Canvas,
    geom: dict,
    work_x: float,
    work_y: float,
    work_w: float,
    work_h: float,
    overlap_pt: float,
    row_idx: int,
    col_idx: int,
    rows: int,
    cols: int,
    scale_pt_per_cm: float,
    sa_cm: float,
    font_name: str,
    part_key: str = "",
) -> None:
    outline = geom["outline"]
    dart_lines = geom.get("dart_lines") or []
    notches = geom.get("notches") or []
    spec = geom.get("spec") or {}
    fold_label = spec.get("fold")
    fold_side = spec.get("fold_side")
    grain_axis = spec.get("grain_axis", "vertical")

    min_x = min(p[0] for p in outline)
    max_x = max(p[0] for p in outline)
    min_y = min(p[1] for p in outline)
    max_y = max(p[1] for p in outline)

    pad_cm = max(sa_cm, 1.5) + 1.5
    total_w_pt = (max_x - min_x + 2 * pad_cm) * scale_pt_per_cm
    total_h_pt = (max_y - min_y + 2 * pad_cm) * scale_pt_per_cm

    step_x = max(work_w - overlap_pt, 1.0)
    step_y = max(work_h - overlap_pt, 1.0)

    origin_x = (
        (work_w * cols - total_w_pt) / 2.0 if cols > 1 else (work_w - total_w_pt) / 2.0
    )
    origin_y = (
        (work_h * rows - total_h_pt) / 2.0 if rows > 1 else (work_h - total_h_pt) / 2.0
    )

    tile_ox = work_x + origin_x - (col_idx - 1) * step_x
    tile_oy = work_y + origin_y - (rows - row_idx) * step_y

    def to_pt(x_cm: float, y_cm: float) -> tuple[float, float]:
        return (
            tile_ox + (x_cm - min_x + pad_cm) * scale_pt_per_cm,
            tile_oy + (y_cm - min_y + pad_cm) * scale_pt_per_cm,
        )

    c.saveState()
    clip = c.beginPath()
    clip.rect(work_x, work_y, work_w, work_h)
    c.clipPath(clip, stroke=0)

    path = c.beginPath()
    x0, y0 = to_pt(*outline[0])
    path.moveTo(x0, y0)
    for pt in outline[1:]:
        px, py = to_pt(*pt)
        path.lineTo(px, py)
    c.setStrokeColor(HexColor("#0F172A"))
    c.setLineWidth(1.8)
    c.drawPath(path, stroke=1, fill=0)

    if sa_cm > 0:
        sa_pts = build_sa_outline(
            outline,
            sa_cm,
            fold_side=fold_side,
            min_x=min_x,
            max_x=max_x,
            min_y=min_y,
            max_y=max_y,
        )
        c.saveState()
        c.setDash([5, 3], 0)
        c.setStrokeColor(HexColor("#2563EB"))
        c.setLineWidth(1.0)
        for i in range(len(sa_pts) - 1):
            x1, y1 = sa_pts[i]
            x2, y2 = sa_pts[i + 1]
            if (
                fold_side
                and _is_on_fold_edge(x1, y1, fold_side, min_x, max_x, min_y)
                and _is_on_fold_edge(x2, y2, fold_side, min_x, max_x, min_y)
            ):
                continue
            p1 = to_pt(x1, y1)
            p2 = to_pt(x2, y2)
            c.line(p1[0], p1[1], p2[0], p2[1])
        c.restoreState()

    if fold_label and fold_side:
        if fold_side == "left":
            _draw_fold_xxx_line(
                c, to_pt(min_x, min_y), to_pt(min_x, max_y), font_name, (4.0, 0.0)
            )
        elif fold_side == "right":
            _draw_fold_xxx_line(
                c, to_pt(max_x, min_y), to_pt(max_x, max_y), font_name, (-4.0, 0.0)
            )
        elif fold_side == "bottom":
            _draw_fold_xxx_line(
                c, to_pt(min_x, min_y), to_pt(max_x, min_y), font_name, (0.0, 5.0)
            )

    for seg in dart_lines:
        if len(seg) >= 2:
            dpath = c.beginPath()
            dx0, dy0 = to_pt(*seg[0])
            dpath.moveTo(dx0, dy0)
            for pt in seg[1:]:
                px, py = to_pt(*pt)
                dpath.lineTo(px, py)
            c.setDash([4, 2], 0)
            c.setStrokeColor(HexColor("#DC2626"))
            c.setLineWidth(1.2)
            c.drawPath(dpath, stroke=1, fill=0)
            c.setDash()

    c.setStrokeColor(HexColor("#0F172A"))
    c.setFillColor(HexColor("#0F172A"))
    c.setLineWidth(1.35)
    c.setFont(font_name, 7.2)
    notch_len_pt = max(sa_cm * scale_pt_per_cm * 0.5, 4.0)
    mid_x, mid_y = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5
    for (nx, ny), note_lbl, count in notches:
        (cx, cy), (tx, ty) = _closest_on_polyline(outline, nx, ny)
        nx_in, ny_in = -ty, tx
        if (cx + nx_in - mid_x) ** 2 + (cy + ny_in - mid_y) ** 2 > (
            cx - nx_in - mid_x
        ) ** 2 + (cy - ny_in - mid_y) ** 2:
            nx_in, ny_in = -nx_in, -ny_in

        offsets = [-3.0, 3.0] if count >= 2 else [0.0]
        p_edge = to_pt(cx, cy)
        for off in offsets:
            ex = p_edge[0] + tx * off
            ey = p_edge[1] + ty * off
            c.line(ex, ey, ex + nx_in * notch_len_pt, ey - ny_in * notch_len_pt)

        lx = p_edge[0] + nx_in * (notch_len_pt + 10)
        ly = p_edge[1] - ny_in * (notch_len_pt + 10)
        if part_key == "front_facing" and "רוכסן" in note_lbl:
            lx = max(lx, p_edge[0] + 28)
        if (
            note_lbl
            and (work_x + 10 <= lx <= work_x + work_w - 10)
            and (work_y + 14 <= ly <= work_y + work_h - 12)
        ):
            c.drawCentredString(lx, ly, heb_text(note_lbl, font_name))

    piece_left_pt, _ = to_pt(min_x, min_y)
    piece_right_pt, _ = to_pt(max_x, min_y)
    piece_w_pt = max(piece_right_pt - piece_left_pt, 20.0)

    is_narrow = part_key == "front_facing" or piece_w_pt < 95
    box_w = 96 if is_narrow else max(min(piece_w_pt * 0.86, 112), 84)
    box_h = 31

    safe_min_x = work_x + overlap_pt * 0.65
    safe_max_x = work_x + work_w - overlap_pt * 0.65
    safe_min_y = work_y + overlap_pt * 0.65
    safe_max_y = work_y + work_h - overlap_pt * 0.65

    if is_narrow:
        gcx = min(
            max(piece_right_pt + box_w * 0.5 + 10, safe_min_x + box_w * 0.5 + 4),
            safe_max_x - box_w * 0.5 - 4,
        )
        _, gcy = to_pt((min_x + max_x) * 0.5, (min_y + max_y) * 0.28)
        gcy = max(min(gcy, safe_max_y - 46), safe_min_y + box_h + 16)
    else:
        gcx, gcy = to_pt((min_x + max_x) * 0.5, (min_y + max_y) * 0.56)
        gcx = max(min(gcx, safe_max_x - box_w / 2 - 4), safe_min_x + box_w / 2 + 4)
        gcy = max(min(gcy, safe_max_y - 46), safe_min_y + box_h + 14)

    c.setStrokeColor(HexColor("#475569"))
    c.setFillColor(HexColor("#0F172A"))
    c.setLineWidth(1.1)
    if grain_axis == "horizontal":
        half_len = min(piece_w_pt * 0.18, 36)
        c.line(gcx - half_len, gcy, gcx + half_len, gcy)
        c.line(gcx + half_len - 5, gcy + 2.5, gcx + half_len, gcy)
        c.line(gcx + half_len - 5, gcy - 2.5, gcx + half_len, gcy)
        c.setFont(font_name, 7.8)
        c.drawCentredString(gcx, gcy + 6, heb_text("כיוון חוט", font_name))
        box_y = gcy - 34
    else:
        half_len = min((max_y - min_y) * scale_pt_per_cm * 0.12, 26)
        c.line(gcx, gcy - half_len, gcx, gcy + half_len)
        c.line(gcx - 2.5, gcy + half_len - 5, gcx, gcy + half_len)
        c.line(gcx + 2.5, gcy + half_len - 5, gcx, gcy + half_len)
        c.setFont(font_name, 7.8)
        c.drawCentredString(gcx, gcy + half_len + 5, heb_text("כיוון חוט", font_name))
        box_y = gcy - half_len - 38

    box_y = max(min(box_y, safe_max_y - box_h - 4), safe_min_y + 4)

    if is_narrow:
        anchor_x = min(max(piece_right_pt, safe_min_x + 4), safe_max_x - 4)
        c.saveState()
        c.setDash([2, 2], 0)
        c.setStrokeColor(HexColor("#64748B"))
        c.setLineWidth(0.8)
        c.line(anchor_x, box_y + box_h / 2, gcx - box_w / 2, box_y + box_h / 2)
        c.restoreState()

    c.setFillColor(HexColor("#FFFFFF"))
    c.setStrokeColor(HexColor("#334155"))
    c.setLineWidth(0.8)
    c.rect(gcx - box_w / 2, box_y, box_w, box_h, fill=1, stroke=1)

    c.setFillColor(HexColor("#0F172A"))
    c.setFont(font_name, 7.2)
    c.drawRightString(
        gcx + box_w / 2 - 4, box_y + 21, heb_text(f"בד: {spec.get('fabric_qty', 'x2')}", font_name)
    )
    c.drawRightString(
        gcx + box_w / 2 - 4, box_y + 11.5, heb_text(f"בטנה: {spec.get('lining_qty', 'x2')}", font_name)
    )
    c.drawRightString(
        gcx + box_w / 2 - 4,
        box_y + 2.5,
        heb_text(f"פליזלין: {spec.get('interfacing_flag', 'לא')}", font_name),
    )

    c.restoreState()


def main() -> None:
    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    data = load_pattern_data()
    font_name = register_hebrew_font()

    m = data.get("measurements", {})
    c_cfg = data.get("construction", {})
    sa_cm = float(c_cfg.get("seam_allowance_cm", 1.5))

    raw_parts = list(
        dict.fromkeys([*(data.get("blocks") or []), *(data.get("extras") or [])])
    )
    parts = []
    for p in raw_parts:
        if p == "fitted_blazer":
            parts.extend(["bomber_front", "bomber_back"])
        else:
            parts.append(p)
    if not parts:
        parts = [
            "bomber_front",
            "bomber_back",
            "sleeve",
            "bomber_collar",
            "front_facing",
        ]

    w, h = A4
    overlap_pt = 15 * mm
    work_x = 16 * mm
    work_y = 19 * mm
    work_w = w - 32 * mm
    work_h = (h - 36 * mm) - work_y

    prepared = []
    for part_key in parts:
        geom = build_part_blueprint(part_key, m, c_cfg)
        outline = geom["outline"]
        min_x = min(p[0] for p in outline)
        max_x = max(p[0] for p in outline)
        min_y = min(p[1] for p in outline)
        max_y = max(p[1] for p in outline)

        pad_cm = max(sa_cm, 1.5) + 1.5
        span_w_cm = max(max_x - min_x + 2 * pad_cm, 1.0)
        span_h_cm = max(max_y - min_y + 2 * pad_cm, 1.0)

        scale_1to1 = PT_PER_CM * 0.72
        if span_w_cm * scale_1to1 <= work_w and span_h_cm * scale_1to1 <= work_h:
            rows, cols = 1, 1
            scale_pt_per_cm = scale_1to1
        elif "collar" in part_key or part_key in ("rib_cuff_band", "waistband"):
            rows, cols = 1, 2
            scale_w = (work_w * cols - overlap_pt) / span_w_cm
            scale_h = (work_h - overlap_pt) / span_h_cm
            scale_pt_per_cm = min(scale_w, scale_h, scale_1to1)
        else:
            rows, cols = 2, 2
            scale_w = (work_w * cols - overlap_pt) / span_w_cm
            scale_h = (work_h * rows - overlap_pt) / span_h_cm
            scale_pt_per_cm = min(scale_w, scale_h, scale_1to1)

        prepared.append((part_key, geom, rows, cols, scale_pt_per_cm))

    total_pages = 1 + sum(r * col for _, _, r, col, _ in prepared) + 1

    c = canvas.Canvas(str(OUTPUT_PDF), pagesize=A4)
    draw_calibration_page(c, data, font_name, total_pages)

    page_num = 2
    for part_key, geom, rows, cols, scale_pt_per_cm in prepared:
        spec = geom["spec"]
        for r in range(1, rows + 1):
            for col in range(1, cols + 1):
                draw_header_and_overlap(
                    c,
                    page_num,
                    total_pages,
                    r,
                    col,
                    rows,
                    cols,
                    part_key,
                    spec,
                    font_name,
                    work_x,
                    work_y,
                    work_w,
                    work_h,
                    overlap_pt,
                )
                draw_blueprint_tile(
                    c,
                    geom,
                    work_x,
                    work_y,
                    work_w,
                    work_h,
                    overlap_pt,
                    r,
                    col,
                    rows,
                    cols,
                    scale_pt_per_cm,
                    sa_cm,
                    font_name,
                    part_key=part_key,
                )
                c.showPage()
                page_num += 1

    c.setFont(font_name, 14)
    c.drawRightString(
        w - 20 * mm, h - 24 * mm, heb_text("מפרט גזרה, חיתוך, פיקים ובטנות", font_name)
    )
    y_pos = h - 40 * mm
    for part_key in parts:
        label = HEBREW_PART_LABELS.get(part_key, part_key)
        spec = _get_spec(part_key, c_cfg)
        c.setFont(font_name, 10.5)
        c.drawRightString(w - 20 * mm, y_pos, heb_text(f"• {label} ({part_key})", font_name))
        y_pos -= 5.2 * mm
        c.setFont(font_name, 9)
        c.drawRightString(
            w - 24 * mm,
            y_pos,
            heb_text(
                f"בד: {spec['fabric_qty']} | בטנה: {spec['lining_qty']} | פליזלין: {spec['interfacing_detail']}",
                font_name,
            ),
        )
        y_pos -= 9.5 * mm
        if y_pos < 28 * mm:
            c.showPage()
            y_pos = h - 26 * mm
    c.save()


if __name__ == "__main__":
    main()
