import os
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, black

HEBREW_PART_LABELS = {
    "fitted_blazer": "גוף ג'קט / בומבר (עם פנס)",
    "corset_panel": "פאנל מחוך",
    "bomber_collar": "צווארון בומבר",
    "collar": "צווארון",
    "sleeve": "שרוול (עם ראש שרוול)",
    "rib_cuff_band": "ריב / מנג'ט",
    "front_facing": "עיבוד קדמי (פייסינג)",
    "waistband": "חגורה",
    "hem_facing": "עיבוד מכפלת",
    "lining": "בטנה",
    "interfacing": "פליזלין / באקרם",
}

FONT_CANDIDATES = [
    "assets/fonts/NotoSansHebrew-Regular.ttf",
    "assets/fonts/Rubik-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

def register_hebrew_font() -> str:
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                pdfmetrics.registerFont(TTFont("HebFont", p))
                return "HebFont"
            except Exception:
                pass
    return "Helvetica"

def heb_text(text: str) -> str:
    if not text:
        return ""
    # אם יש תווים בעברית, הופכים סדר מילים לשורה פשוטה ב-ReportLab
    if any("\u0590" <= ch <= "\u05FF" for ch in text):
        parts = text.split(" ")
        return " ".join(reversed(parts))[::-1] if False else " ".join(parts[::-1])
    return text

def draw_stitch_guide_header(c, page_num: int, total_pages: int, row_idx: int, col_idx: int,
                           rows: int, cols: int, part_key: str, font_name: str):
    w, h = c._pagesize
    part_he = HEBREW_PART_LABELS.get(part_key, part_key)

    up_txt = f"שורה {row_idx - 1}, עמודה {col_idx}" if row_idx > 1 else "קצה עליון (ללא חיבור)"
    dn_txt = f"שורה {row_idx + 1}, עמודה {col_idx}" if row_idx < rows else "קצה תחתון (ללא חיבור)"
    lt_txt = f"עמודה {col_idx - 1}" if col_idx > 1 else "שול שמאל"
    rt_txt = f"עמודה {col_idx + 1}" if col_idx < cols else "שול ימין"

    # כרטיס מידע עליון (מספר דף + חיבורים)
    c.saveState()
    c.setStrokeColor(HexColor("#334155"))
    c.setFillColor(HexColor("#F8FAFC"))
    c.rect(24, h - 78, w - 48, 56, fill=1, stroke=1)

    c.setFillColor(black)
    c.setFont(font_name, 11)
    c.drawRightString(w - 34, h - 40, heb_text(f"דף {page_num}/{total_pages} | משבצת R{row_idx}-C{col_idx} | חלק: {part_he}"))

    c.setFont(font_name, 8.5)
    c.drawRightString(w - 34, h - 55, heb_text(f"למעלה: {up_txt}   |   למטה: {dn_txt}"))
    c.drawRightString(w - 34, h - 69, heb_text(f"ימין: {rt_txt}   |   שמאל: {lt_txt}"))

    # צלבי הדבקה/חפיפה בפינות אזור העבודה
    for x, y in [(36, h - 92), (w - 36, h - 92), (36, 48), (w - 36, 48)]:
        c.line(x - 6, y, x + 6, y)
        c.line(x, y - 6, x, y + 6)
    c.restoreState()

def draw_curved_panel_polygon(c, points_cm: list[tuple[float, float]], offset_x_pt: float,
                              offset_y_pt: float, scale_pt_per_cm: float, sa_cm: float = 1.5):
    """
    points_cm: רשימת נקודות (x, y) בס"מ של קו התפירה/הגזרה האמיתי (לא מלבן עוטף).
    """
    if len(points_cm) < 3:
        return
    c.saveState()
    path = c.beginPath()
    x0, y0 = points_cm[0]
    path.moveTo(offset_x_pt + x0 * scale_pt_per_cm, offset_y_pt + y0 * scale_pt_per_cm)
    for x, y in points_cm[1:]:
        path.lineTo(offset_x_pt + x * scale_pt_per_cm, offset_y_pt + y * scale_pt_per_cm)
    path.close()

    c.setStrokeColor(black)
    c.setLineWidth(1.4)
    c.drawPath(path, stroke=1, fill=0)

    # קו תוספת תפר (SA) מקווקו סביב המרכז
    if sa_cm > 0:
        cx = sum(p[0] for p in points_cm) / len(points_cm)
        cy = sum(p[1] for p in points_cm) / len(points_cm)
        sa_path = c.beginPath()
        for i, (x, y) in enumerate(points_cm):
            dx, dy = x - cx, y - cy
            dist = (dx * dx + dy * dy) ** 0.5 or 1.0
            sx = x + (dx / dist) * sa_cm
            sy = y + (dy / dist) * sa_cm
            px = offset_x_pt + sx * scale_pt_per_cm
            py = offset_y_pt + sy * scale_pt_per_cm
            if i == 0:
                sa_path.moveTo(px, py)
            else:
                sa_path.lineTo(px, py)
        sa_path.close()
        c.setDash(4, 3)
        c.setLineWidth(0.8)
        c.drawPath(sa_path, stroke=1, fill=0)
    c.restoreState()
