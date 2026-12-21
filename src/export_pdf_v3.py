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
from shapely.geometry import LineString, Polygon

INPUT_JSON = Path("output/pattern.json")
FALLBACK_CONFIG_JSON = Path("config/measurements.json")
OUTPUT_PDF = Path("output/pattern_A4.pdf")
OUTPUT_SVG = Path("output/pattern_master.svg")

PT_PER_CM = 28.3464567

HEBREW_PART_LABELS = {
    "bomber_front": "חזית בומבר (עם רוכסן)",
    "bomber_back": "גב בומבר",
    "fitted_blazer": "גוף ג'קט / בומבר (חזית + גב)",
    "bomber_collar": "צווארון בומבר",
    "collar": "צווארון",
    "sleeve": "שרוול (עם ראש שרוול)",
    "rib_cuff_band": "ריב / מנג'ט",
    "front_facing": "עיבוד קדמי (פייסינג)",
    "waistband": "חגורה",
    "corset_panel": "פאנל מחוך",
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
    "front_facing": {
        "fabric_qty": "x2",
        "lining_qty": "ללא",
        "interfacing_flag": "כן (חובה)",
        "interfacing_detail": "פליזלין מלא (חובה)",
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
    if not text or font_name == "Helvetica":
        return text.encode("ascii", "replace").decode("ascii") if text else ""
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
    cfg = (
        json.loads(FALLBACK_CONFIG_JSON.read_text(encoding="utf-8"))
        if FALLBACK_CONFIG_JSON.exists()
        else {}
    )
    return {
        "title": cfg.get("title") or cfg.get("prompt") or "גזרה מותאמת",
        "garment_type": cfg.get("garment_type") or "custom_garment",
        "blocks": cfg.get("blocks") or ["fitted_blazer"],
        "extras": cfg.get("extras") or ["bomber_collar", "sleeve", "front_facing"],
        "measurements": cfg.get("measurements")
        or {"bust_cm": 81, "waist_cm": 70, "hip_cm": 90, "length_cm": 58, "ease_cm": 6.0},
        "construction": cfg.get("construction")
        or {"seam_allowance_cm": 1.5, "has_lining": True, "has_waist_dart": False},
    }


def _cubic_sample(p0, p1, p2, p3, steps: int = 24) -> list[tuple[float, float]]:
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


def build_part_blueprint_from_json(part: dict, default_sa_cm: float, c_cfg: dict) -> tuple[str, dict]:
    pid = str(part.get("id") or "part")
    label_he = part.get("label_he") or HEBREW_PART_LABELS.get(pid, pid)
    outline = [(float(p[0]), float(p[1])) for p in (part.get("outline") or [])]

    fold_edge = part.get("fold_edge")
    interfacing = part.get("interfacing") or "לפי בד"
    spec = {
        "label_he": label_he,
        "fabric_qty": part.get("fabric_qty") or "x2",
        "lining_qty": part.get("lining_qty")
        or ("x2" if c_cfg.get("has_lining", True) else "ללא"),
        "interfacing_flag": interfacing,
        "interfacing_detail": interfacing,
        "fold": "כפל בד" if fold_edge else None,
        "fold_side": fold_edge,
        "grain_axis": part.get("grain_axis")
        or ("horizontal" if fold_edge == "bottom" else "vertical"),
        "seam_allowance_cm": float(part.get("seam_allowance_cm", default_sa_cm)),
    }

    notches = []
    for n in part.get("notches") or []:
        pt = n.get("pt") or [0.0, 0.0]
        notches.append(
            (
                (float(pt[0]), float(pt[1])),
                str(n.get("label") or "פיק"),
                int(n.get("count") or 1),
                str(n.get("side") or "left"),
            )
        )

    dart_lines = []
    dart_apex = None
    for d in part.get("darts") or []:
        bl = d.get("base_left")
        br = d.get("base_right")
        ap = d.get("apex")
        if bl and br and ap:
            p_bl = (float(bl[0]), float(bl[1]))
            p_br = (float(br[0]), float(br[1]))
            p_ap = (float(ap[0]), float(ap[1]))
            mid_base = ((p_bl[0] + p_br[0]) * 0.5, (p_bl[1] + p_br[1]) * 0.5)
            dart_lines.extend([[p_bl, p_ap], [p_br, p_ap], [mid_base, p_ap]])
            dart_apex = p_ap

    grain = part.get("grainline") or {}
    min_x = min((p[0] for p in outline), default=0.0)
    max_x = max((p[0] for p in outline), default=10.0)
    min_y = min((p[1] for p in outline), default=0.0)
    max_y = max((p[1] for p in outline), default=10.0)

    geom = {
        "outline": outline,
        "dart_lines": dart_lines,
        "dart_apex": dart_apex,
        "grain_x": float(grain.get("x", (min_x + max_x) * 0.5)),
        "grain_y_start": grain.get("y_start"),
        "grain_y_end": grain.get("y_end"),
        "notches": notches,
        "spec": spec,
    }
    if fold_edge == "bottom":
        bottom_y = min_y
        geom["fold_curve"] = [(p[0], p[1]) for p in outline if abs(p[1] - bottom_y) < 0.05] or [
            (min_x, bottom_y),
            (max_x, bottom_y),
        ]
    return pid, geom


def build_part_blueprint(part_key: str, m: dict, c: dict) -> dict:
    bust = float(m.get("bust_cm", 81))
    waist = float(m.get("waist_cm", 70))
    hip = float(m.get("hip_cm", 90))
    length = float(m.get("length_cm", 58))
    ease = float(m.get("ease_cm", 6.0))

    quarter_bust = (bust + ease) / 4.0
    quarter_waist = (waist + ease * 0.6) / 4.0
    quarter_hip = (hip + ease * 0.6) / 4.0
    spec = _get_spec(part_key, c)

    if part_key in ("fitted_blazer", "bomber_front"):
        w = max(quarter_bust + 2.5, 23.5)
        h = max(length, 54.0)
        neck_w, neck_drop = 7.2, 8.2
        shoulder_y = h - 3.6
        armhole_y = h * 0.63
        waist_y = h * 0.45

        outline = []
        outline.extend(
            _cubic_sample(
                (0.0, h - neck_drop), (0.0, h - 1.2), (neck_w * 0.55, h), (neck_w, h), 14
            )
        )
        outline.append((w * 0.86, shoulder_y))
        outline.extend(
            _cubic_sample(
                (w * 0.86, shoulder_y),
                (w * 1.04, shoulder_y - 7.0),
                (w * 0.76, armhole_y + 3.0),
                (w * 0.78, armhole_y),
                18,
            )
        )
        outline.extend(
            _cubic_sample(
                (w * 0.78, armhole_y),
                (w * 0.73, waist_y + 3.0),
                (quarter_waist + 1.4, waist_y),
                (quarter_hip + 1.8, 0.0),
                16,
            )
        )
        outline.extend([(0.0, 0.0), (0.0, h - neck_drop)])

        dart_lines = []
        dart_apex = None
        if bool(c.get("has_waist_dart", False)):
            dart_x = w * 0.34
            dart_apex_y = h * 0.43
            dart_lines = [
                [(dart_x - 1.1, 0.0), (dart_x, dart_apex_y)],
                [(dart_x + 1.1, 0.0), (dart_x, dart_apex_y)],
                [(dart_x, 0.0), (dart_x, dart_apex_y)],
            ]
            dart_apex = (dart_x, dart_apex_y)

        notches = [
            ((w * 0.85, armhole_y + 5.5), "פיק שרוול", 1, "right"),
            ((quarter_waist + 1.4, waist_y), "פיק מותן", 1, "right"),
            ((0.0, h * 0.50), "פיק רוכסן", 1, "left"),
        ]
        return {
            "outline": outline,
            "dart_lines": dart_lines,
            "dart_apex": dart_apex,
            "grain_x": w * 0.55,
            "notches": notches,
            "spec": spec,
        }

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
                16,
            )
        )
        outline.extend(
            _cubic_sample(
                (w * 0.84, armhole_y),
                (w * 0.80, waist_y),
                (quarter_hip + 2.0, 6.0),
                (quarter_hip + 2.2, 0.0),
                16,
            )
        )
        outline.extend([(0.0, 0.0), (0.0, h - 2.2)])
        notches = [
            ((w * 0.90, armhole_y + 5.0), "פיק כפול גב", 2, "right"),
            ((quarter_hip * 0.92, waist_y), "מותן", 1, "right"),
        ]
        return {
            "outline": outline,
            "dart_lines": [],
            "grain_x": w * 0.50,
            "notches": notches,
            "spec": spec,
        }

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
                28,
            )
        )
        outline.extend([(bicep_w - dx, 0.0), (dx, 0.0), (0.0, len_s - cap_h)])
        notches = [
            ((bicep_w * 0.5, len_s + 1.5), "שיא ראש", 1, "top"),
            ((bicep_w * 0.16, len_s - cap_h + 0.8), "פיק 1 (חזית)", 1, "left"),
            ((bicep_w * 0.94, len_s - cap_h + 1.2), "פיק 2 (גב)", 2, "right"),
        ]
        return {
            "outline": outline,
            "dart_lines": [],
            "grain_x": bicep_w * 0.50,
            "notches": notches,
            "spec": spec,
        }

    if "collar" in part_key:
        w = max(waist * 0.68, 44.0)
        h = 9.0
        bottom_curve = _cubic_sample((0.0, 0.0), (w * 0.33, -1.6), (w * 0.67, -1.6), (w, 0.0), 18)
        outline = list(bottom_curve)
        outline.append((w * 1.03, h))
        outline.extend(
            _cubic_sample(
                (w * 1.03, h), (w * 0.67, h + 2.2), (w * 0.33, h + 2.2), (-w * 0.03, h), 18
            )
        )
        outline.append((0.0, 0.0))
        mid_bottom = bottom_curve[len(bottom_curve) // 2]
        notches = [(mid_bottom, "פיק אמצע", 1, "bottom")]
        return {
            "outline": outline,
            "dart_lines": [],
            "notches": notches,
            "fold_curve": bottom_curve,
            "grain_x": w * 0.50,
            "spec": spec,
        }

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
        notches = [((0.0, h * 0.50), "פיק רוכסן", 1, "left")]
        return {
            "outline": outline,
            "dart_lines": [],
            "grain_x": w * 0.50,
            "notches": notches,
            "spec": spec,
        }

    w = max(quarter_bust * 0.65, 16.0)
    h = max(length * 0.55, 24.0)
    return {
        "outline": [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h), (0.0, 0.0)],
        "dart_lines": [],
        "grain_x": w * 0.50,
        "notches": [],
        "spec": spec,
    }


def compute_sa_polylines(
    outline: list[tuple[float, float]], sa_cm: float, fold_side: str | None
) -> list[list[tuple[float, float]]]:
    if sa_cm <= 0 or len(outline) < 4:
        return []
    poly = Polygon(outline)
    if not poly.is_valid:
        poly = poly.buffer(0)

    outer = poly.buffer(sa_cm, join_style=1, resolution=20)
    if outer.is_empty:
        return []

    minx, miny, maxx, maxy = poly.bounds
    eps = max(sa_cm * 0.12, 0.08)

    fold_zone = None
    if fold_side == "left":
        fold_zone = Polygon(
            [
                (minx - sa_cm - 1.0, miny - sa_cm - 1.0),
                (minx + eps, miny - sa_cm - 1.0),
                (minx + eps, maxy + sa_cm + 1.0),
                (minx - sa_cm - 1.0, maxy + sa_cm + 1.0),
            ]
        )
    elif fold_side == "right":
        fold_zone = Polygon(
            [
                (maxx - eps, miny - sa_cm - 1.0),
                (maxx + sa_cm + 1.0, miny - sa_cm - 1.0),
                (maxx + sa_cm + 1.0, maxy + sa_cm + 1.0),
                (maxx - eps, maxy + sa_cm + 1.0),
            ]
        )
    elif fold_side == "bottom":
        fold_zone = Polygon(
            [
                (minx - sa_cm - 1.0, miny - sa_cm - 1.0),
                (maxx + sa_cm + 1.0, miny - sa_cm - 1.0),
                (maxx + sa_cm + 1.0, miny + eps),
                (minx - sa_cm - 1.0, miny + eps),
            ]
        )

    geom = LineString(list(outer.exterior.coords))
    if fold_zone is not None:
        geom = geom.difference(fold_zone)

    polylines: list[list[tuple[float, float]]] = []
    if geom.is_empty:
        return polylines

    geoms = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
    for g in geoms:
        if g.geom_type == "LineString":
            coords = [(float(x), float(y)) for x, y in g.coords]
            if len(coords) >= 2:
                polylines.append(coords)

    merged = True
    while merged and len(polylines) > 1:
        merged = False
        for i in range(len(polylines)):
            for j in range(i + 1, len(polylines)):
                a, b = polylines[i], polylines[j]
                if math.hypot(a[-1][0] - b[0][0], a[-1][1] - b[0][1]) < 0.05:
                    polylines[i] = a + b[1:]
                    polylines.pop(j)
                    merged = True
                    break
            if merged:
                break

    return polylines


def export_master_svg(prepared: list, default_sa_cm: float) -> None:
    cursor_x = 4.0
    parts_svg = []
    max_h = 30.0
    for part_key, geom, _, _, _ in prepared:
        sa_cm = float(geom["spec"].get("seam_allowance_cm", default_sa_cm))
        outline = geom["outline"]
        minx = min(p[0] for p in outline)
        maxx = max(p[0] for p in outline)
        miny = min(p[1] for p in outline)
        maxy = max(p[1] for p in outline)
        w_cm = maxx - minx
        h_cm = maxy - miny
        max_h = max(max_h, h_cm + 8.0)

        pts_str = " ".join(
            f"{cursor_x + (x - minx) * 10:.1f},{(maxy - y + 4.0) * 10:.1f}" for x, y in outline
        )
        parts_svg.append(
            f'<polygon points="{pts_str}" fill="none" stroke="#0f172a" stroke-width="1.5"/>'
        )

        for pl in compute_sa_polylines(outline, sa_cm, geom["spec"].get("fold_side")):
            d_str = " ".join(
                f"{'M' if i == 0 else 'L'} {cursor_x + (x - minx) * 10:.1f},{(maxy - y + 4.0) * 10:.1f}"
                for i, (x, y) in enumerate(pl)
            )
            parts_svg.append(
                f'<path d="{d_str}" fill="none" stroke="#2563eb" stroke-width="1.1" stroke-dasharray="4,3"/>'
            )

        for seg in geom.get("dart_lines") or []:
            x1, y1 = cursor_x + (seg[0][0] - minx) * 10, (maxy - seg[0][1] + 4.0) * 10
            x2, y2 = cursor_x + (seg[1][0] - minx) * 10, (maxy - seg[1][1] + 4.0) * 10
            parts_svg.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#dc2626" stroke-width="1.2" stroke-dasharray="3,2"/>'
            )

        cursor_x += (w_cm + sa_cm * 2 + 5.0) * 10

    OUTPUT_SVG.parent.mkdir(parents=True, exist_ok=True)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cursor_x:.1f} {max_h * 10:.1f}">'
        + "".join(parts_svg)
        + "</svg>"
    )
    OUTPUT_SVG.write_text(svg, encoding="utf-8")


def draw_calibration_page(c: canvas.Canvas, data: dict, font_name: str, total_pages: int) -> None:
    w, h = A4
    m = data.get("measurements", {})
    c_cfg = data.get("construction", {})
    c.setFont(font_name, 14)
    c.drawRightString(
        w - 22 * mm, h - 20 * mm, heb_text(f"עמוד כיול 1/{total_pages} — הדפסה ב-100%", font_name)
    )
    c.setFont(font_name, 10)
    c.drawRightString(
        w - 22 * mm, h - 28 * mm, heb_text(f"גזרה: {data.get('title', 'גזרה')}", font_name)
    )
    c.setFont(font_name, 9)
    c.drawRightString(
        w - 22 * mm,
        h - 35 * mm,
        f"Bust: {m.get('bust_cm', 81)} | Waist: {m.get('waist_cm', 70)} | Hip: {m.get('hip_cm', 90)} | SA: {c_cfg.get('seam_allowance_cm', 1.5)} cm",
    )
    c.setLineWidth(1.5)
    c.rect(22 * mm, h - 146 * mm, 100 * mm, 100 * mm)
    c.setFont(font_name, 11)
    c.drawString(28 * mm, h - 96 * mm, "10cm x 10cm")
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
    part_he = spec.get("label_he") or HEBREW_PART_LABELS.get(part_key, part_key)
    c.saveState()
    c.setStrokeColor(HexColor("#334155"))
    c.setFillColor(HexColor("#F8FAFC"))
    c.rect(12 * mm, h - 32 * mm, w - 24 * mm, 24 * mm, fill=1, stroke=1)
    c.setFillColor(black)
    c.setFont(font_name, 9.8)
    header_lbl = heb_text(
        f"דף {page_num}/{total_pages} | {part_he} | R{row_idx}-C{col_idx}", font_name
    )
    header_lbl = re.sub(r"C(\d+)-R(\d+)", r"R\2-C\1", header_lbl)
    c.drawRightString(w - 34 * mm, h - 16.5 * mm, header_lbl)
    c.setFont(font_name, 8.0)
    c.drawRightString(
        w - 34 * mm,
        h - 23.0 * mm,
        heb_text(
            f"בד: {spec['fabric_qty']} | בטנה: {spec['lining_qty']} | {spec['interfacing_detail']}",
            font_name,
        ),
    )

    map_x, map_y, cell = 16 * mm, h - 29.0 * mm, 6.5 * mm
    for rr in range(rows):
        for cc in range(cols):
            is_cur = (rr + 1 == row_idx) and (cc + 1 == col_idx)
            c.setFillColor(HexColor("#2563EB") if is_cur else HexColor("#E2E8F0"))
            c.rect(
                map_x + cc * cell,
                map_y + (rows - 1 - rr) * cell,
                cell - 1 * mm,
                cell - 1 * mm,
                fill=1,
                stroke=1,
            )

    c.setDash([3, 3], 0)
    c.setStrokeColor(HexColor("#94A3B8"))
    c.rect(work_x, work_y, work_w, work_h, stroke=1, fill=0)
    c.setDash()

    c.setStrokeColor(black)
    for x, y in [
        (work_x + overlap_pt * 0.4, work_y + work_h - overlap_pt * 0.4),
        (work_x + work_w - overlap_pt * 0.4, work_y + work_h - overlap_pt * 0.4),
        (work_x + overlap_pt * 0.4, work_y + overlap_pt * 0.4),
        (work_x + work_w - overlap_pt * 0.4, work_y + overlap_pt * 0.4),
    ]:
        c.line(x - 3 * mm, y, x + 3 * mm, y)
        c.line(x, y - 3 * mm, x, y + 3 * mm)
    c.restoreState()


def _in_work_area(
    x: float, y: float, work_x: float, work_y: float, work_w: float, work_h: float, pad: float = 4.0
) -> bool:
    return (work_x + pad <= x <= work_x + work_w - pad) and (
        work_y + pad <= y <= work_y + work_h - pad
    )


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
    spec = geom.get("spec") or {}
    fold_side = spec.get("fold_side")
    min_x, max_x = min(p[0] for p in outline), max(p[0] for p in outline)
    min_y, max_y = min(p[1] for p in outline), max(p[1] for p in outline)

    pad_cm = max(sa_cm, 1.5) + 1.5
    total_w_pt = (max_x - min_x + 2 * pad_cm) * scale_pt_per_cm
    total_h_pt = (max_y - min_y + 2 * pad_cm) * scale_pt_per_cm
    step_x, step_y = max(work_w - overlap_pt, 1.0), max(work_h - overlap_pt, 1.0)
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
    path.moveTo(*to_pt(*outline[0]))
    for pt in outline[1:]:
        path.lineTo(*to_pt(*pt))
    c.setStrokeColor(HexColor("#0F172A"))
    c.setLineWidth(1.8)
    c.drawPath(path, stroke=1, fill=0)

    c.saveState()
    c.setDash([5, 3], 0)
    c.setStrokeColor(HexColor("#2563EB"))
    c.setLineWidth(1.15)
    for pl in compute_sa_polylines(outline, sa_cm, fold_side):
        spath = c.beginPath()
        spath.moveTo(*to_pt(*pl[0]))
        for pt in pl[1:]:
            spath.lineTo(*to_pt(*pt))
        c.drawPath(spath, stroke=1, fill=0)
    c.restoreState()

    if spec.get("fold") and fold_side:
        c.saveState()
        c.setStrokeColor(HexColor("#0D9488"))
        c.setFillColor(HexColor("#0F766E"))
        c.setFont(font_name, 7.0)
        fold_curve = geom.get("fold_curve")
        if fold_side == "bottom" and fold_curve and len(fold_curve) >= 2:
            pts_pt = [to_pt(x, y) for x, y in fold_curve]
            fpath = c.beginPath()
            fpath.moveTo(*pts_pt[0])
            for pt in pts_pt[1:]:
                fpath.lineTo(*pt)
            c.setLineWidth(1.6)
            c.drawPath(fpath, stroke=1, fill=0)
            step_idx = max(len(pts_pt) // 6, 1)
            for idx in range(1, len(pts_pt) - 1, step_idx):
                tx, ty = pts_pt[idx]
                if _in_work_area(tx, ty - 12.0, work_x, work_y, work_w, work_h, 14.0):
                    c.drawCentredString(tx, ty - 12.0, "XXX")
            mid_pt = pts_pt[len(pts_pt) // 2]
            if _in_work_area(mid_pt[0], mid_pt[1] - 22.0, work_x, work_y, work_w, work_h, 18.0):
                c.drawCentredString(mid_pt[0], mid_pt[1] - 22.0, heb_text("כפל בד", font_name))
        else:
            p_a = to_pt(min_x, min_y) if fold_side != "right" else to_pt(max_x, min_y)
            p_b = (
                to_pt(min_x, max_y)
                if fold_side == "left"
                else (to_pt(max_x, max_y) if fold_side == "right" else to_pt(max_x, min_y))
            )
            c.setLineWidth(1.6)
            c.line(p_a[0], p_a[1], p_b[0], p_b[1])
            y_cur = p_a[1] + 26.0
            while y_cur < p_b[1] - 20.0:
                if _in_work_area(p_a[0] + 6.0, y_cur, work_x, work_y, work_w, work_h, 10.0):
                    c.drawString(p_a[0] + 6.0, y_cur, "XXX")
                y_cur += 36.0
            mid_y = (p_a[1] + p_b[1]) * 0.5
            if _in_work_area(p_a[0] + 6.0, mid_y, work_x, work_y, work_w, work_h, 12.0):
                c.drawString(p_a[0] + 6.0, mid_y, heb_text("כפל בד", font_name))
        c.restoreState()

    dart_lines = geom.get("dart_lines") or []
    if len(dart_lines) >= 2:
        c.saveState()
        c.setStrokeColor(HexColor("#DC2626"))
        c.setLineWidth(1.25)
        leg_a1, leg_a2 = to_pt(*dart_lines[0][0]), to_pt(*dart_lines[0][1])
        leg_b1, leg_b2 = to_pt(*dart_lines[1][0]), to_pt(*dart_lines[1][1])
        c.line(leg_a1[0], leg_a1[1], leg_a2[0], leg_a2[1])
        c.line(leg_b1[0], leg_b1[1], leg_b2[0], leg_b2[1])
        if len(dart_lines) >= 3:
            c.setDash([3, 2], 0)
            c.setLineWidth(0.9)
            m1, m2 = to_pt(*dart_lines[2][0]), to_pt(*dart_lines[2][1])
            c.line(m1[0], m1[1], m2[0], m2[1])
            c.setDash()
        apex = geom.get("dart_apex")
        if apex:
            ap_x, ap_y = to_pt(*apex)
            c.setFillColor(HexColor("#DC2626"))
            c.circle(ap_x, ap_y, 2.0, stroke=0, fill=1)
        c.restoreState()

    c.setStrokeColor(HexColor("#0F172A"))
    c.setFillColor(HexColor("#0F172A"))
    c.setFont(font_name, 7.0)
    for item in geom.get("notches") or []:
        (nx, ny), note_lbl, count, side = item
        pe = to_pt(nx, ny)
        if not _in_work_area(pe[0], pe[1], work_x, work_y, work_w, work_h, 2.0):
            continue
        tick = 7.0
        if side == "left":
            dx, dy = tick, 0.0
        elif side == "right":
            dx, dy = -tick, 0.0
        elif side == "bottom":
            dx, dy = 0.0, tick
        else:
            dx, dy = 0.0, -tick

        for off in ([-3.0, 3.0] if count >= 2 else [0.0]):
            if side in ("left", "right"):
                c.line(pe[0], pe[1] + off, pe[0] + dx, pe[1] + off + dy)
            else:
                c.line(pe[0] + off, pe[1], pe[0] + off + dx, pe[1] + dy)

        lbl = heb_text(note_lbl, font_name)
        if side == "left" and _in_work_area(
            pe[0] + tick + 34, pe[1], work_x, work_y, work_w, work_h, 6
        ):
            c.drawString(pe[0] + tick + 4.0, pe[1] - 2.0, lbl)
        elif side == "right" and _in_work_area(
            pe[0] - tick - 34, pe[1], work_x, work_y, work_w, work_h, 6
        ):
            c.drawRightString(pe[0] - tick - 4.0, pe[1] - 2.0, lbl)
        elif side == "bottom" and _in_work_area(
            pe[0], pe[1] + tick + 14, work_x, work_y, work_w, work_h, 8
        ):
            c.drawCentredString(pe[0], pe[1] + tick + 12.0, lbl)
        elif side == "top" and _in_work_area(
            pe[0], pe[1] - tick - 12, work_x, work_y, work_w, work_h, 8
        ):
            c.drawCentredString(pe[0], pe[1] - tick - 11.0, lbl)

    grain_x_cm = geom.get("grain_x", (min_x + max_x) * 0.5)
    g_x = to_pt(grain_x_cm, 0.0)[0]
    y_start_cm = geom.get("grain_y_start")
    y_end_cm = geom.get("grain_y_end")
    if y_start_cm is not None and y_end_cm is not None:
        g_y1 = to_pt(0.0, float(y_start_cm))[1]
        g_y2 = to_pt(0.0, float(y_end_cm))[1]
    else:
        g_y1 = to_pt(0.0, min_y + (max_y - min_y) * 0.38)[1]
        g_y2 = to_pt(0.0, min_y + (max_y - min_y) * 0.62)[1]
    if g_y2 - g_y1 > 24 and _in_work_area(
        g_x, (g_y1 + g_y2) * 0.5, work_x, work_y, work_w, work_h, 22
    ):
        c.saveState()
        c.setStrokeColor(HexColor("#475569"))
        c.setFillColor(HexColor("#475569"))
        c.setLineWidth(1.0)
        c.line(g_x, g_y1, g_x, g_y2)
        c.line(g_x, g_y2, g_x - 3.5, g_y2 - 6.0)
        c.line(g_x, g_y2, g_x + 3.5, g_y2 - 6.0)
        c.setFont(font_name, 6.8)
        c.drawCentredString(g_x, (g_y1 + g_y2) * 0.5 + 4.0, heb_text("כיוון בד", font_name))
        c.restoreState()

    if row_idx == 1 and col_idx == 1:
        bx, by, bw, bh = work_x + 8, work_y + work_h - 48, 108, 38
        c.setFillColor(HexColor("#FFFFFF"))
        c.setStrokeColor(HexColor("#334155"))
        c.rect(bx, by, bw, bh, fill=1, stroke=1)
        c.setFillColor(HexColor("#0F172A"))
        c.setFont(font_name, 7.2)
        c.drawRightString(
            bx + bw - 5, by + 26, heb_text(f"בד: {spec.get('fabric_qty', 'x2')}", font_name)
        )
        c.drawRightString(
            bx + bw - 5, by + 15, heb_text(f"בטנה: {spec.get('lining_qty', 'x2')}", font_name)
        )
        c.drawRightString(
            bx + bw - 5,
            by + 4,
            heb_text(f"פליזלין: {spec.get('interfacing_flag', 'לא')}", font_name),
        )

    c.restoreState()


def main() -> None:
    print("EXPORT_V3_GENERIC_PARTS")
    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    data = load_pattern_data()
    font_name = register_hebrew_font()
    m, c_cfg = data.get("measurements", {}), data.get("construction", {})
    default_sa_cm = float(c_cfg.get("seam_allowance_cm", 1.5))

    part_entries: list[tuple[str, dict]] = []
    if isinstance(data.get("parts"), list) and data["parts"]:
        for part in data["parts"]:
            pid, geom = build_part_blueprint_from_json(part, default_sa_cm, c_cfg)
            if len(geom["outline"]) >= 4:
                part_entries.append((pid, geom))

    if not part_entries:
        raw_parts = list(
            dict.fromkeys([*(data.get("blocks") or []), *(data.get("extras") or [])])
        )
        parts = []
        for p in raw_parts:
            parts.extend(["bomber_front", "bomber_back"] if p == "fitted_blazer" else [p])
        parts = parts or ["bomber_front", "bomber_back", "sleeve", "bomber_collar", "front_facing"]
        for part_key in parts:
            geom = build_part_blueprint(part_key, m, c_cfg)
            part_entries.append((part_key, geom))

    w, h = A4
    overlap_pt = 15 * mm
    work_x, work_y = 16 * mm, 19 * mm
    work_w, work_h = w - 32 * mm, (h - 36 * mm) - work_y

    prepared = []
    for part_key, geom in part_entries:
        sa_cm = float(geom["spec"].get("seam_allowance_cm", default_sa_cm))
        outline = geom["outline"]
        span_w = max(
            max(p[0] for p in outline)
            - min(p[0] for p in outline)
            + 2 * (max(sa_cm, 1.5) + 1.5),
            1.0,
        )
        span_h = max(
            max(p[1] for p in outline)
            - min(p[1] for p in outline)
            + 2 * (max(sa_cm, 1.5) + 1.5),
            1.0,
        )
        scale_1to1 = PT_PER_CM * 0.72
        if span_w * scale_1to1 <= work_w and span_h * scale_1to1 <= work_h:
            rows, cols, scale = 1, 1, scale_1to1
        elif "collar" in part_key:
            rows, cols = 1, 2
            scale = min(
                (work_w * cols - overlap_pt) / span_w,
                (work_h - overlap_pt) / span_h,
                scale_1to1,
            )
        else:
            rows, cols = 2, 2
            scale = min(
                (work_w * cols - overlap_pt) / span_w,
                (work_h * rows - overlap_pt) / span_h,
                scale_1to1,
            )
        prepared.append((part_key, geom, rows, cols, scale))

    export_master_svg(prepared, default_sa_cm)

    total_pages = 1 + sum(r * col for _, _, r, col, _ in prepared) + 1
    c = canvas.Canvas(str(OUTPUT_PDF), pagesize=A4)
    draw_calibration_page(c, data, font_name, total_pages)

    page_num = 2
    for part_key, geom, rows, cols, scale in prepared:
        spec = geom["spec"]
        sa_cm = float(spec.get("seam_allowance_cm", default_sa_cm))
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
                    scale,
                    sa_cm,
                    font_name,
                    part_key,
                )
                c.showPage()
                page_num += 1

    c.setFont(font_name, 14)
    c.drawRightString(w - 20 * mm, h - 24 * mm, heb_text("מפרט גזרה", font_name))
    y_pos = h - 40 * mm
    for part_key, geom, _, _, _ in prepared:
        spec = geom["spec"]
        lbl = spec.get("label_he") or HEBREW_PART_LABELS.get(part_key, part_key)
        c.setFont(font_name, 10)
        c.drawRightString(
            w - 20 * mm,
            y_pos,
            heb_text(
                f"• {lbl} — בד: {spec['fabric_qty']}, בטנה: {spec['lining_qty']}, {spec['interfacing_detail']}",
                font_name,
            ),
        )
        y_pos -= 9 * mm
    c.save()
    print(f"SAVED: {OUTPUT_PDF} and {OUTPUT_SVG}")


if __name__ == "__main__":
    main()
