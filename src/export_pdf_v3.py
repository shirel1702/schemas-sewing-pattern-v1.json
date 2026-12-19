import json
import math
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from tile_a4 import compute_a4_grid

MM_TO_PT = 72.0 / 25.4


def mm(val: float) -> float:
    return val * MM_TO_PT


def _default_skirt_steps(data: dict) -> list[dict]:
    panels = data.get("panels", [])
    sa = 1.5
    qty = 4
    if panels:
        sa = panels[0].get("seam_allowance", {}).get("default_value", 1.5)
        qty = panels[0].get("cut_quantities", {}).get("self_fabric", 4)

    return [
        {
            "step": 1,
            "title": "Preparation & Cutting",
            "detail": (
                f"Cut {qty} pieces of self fabric (and lining if used) with {sa} cm seam allowance. "
                "Transfer grainline, center marks, and notches to both sides."
            ),
            "press": "Steam-press flat to remove folds before cutting (no heavy pressure).",
            "pitfall": "Cutting without checking directional nap or mirror pairs.",
        },
        {
            "step": 2,
            "title": "Staystitch Waistline",
            "detail": "Run a staystitch just inside the waist seam allowance to prevent stretching on the bias.",
            "press": "None.",
            "pitfall": "Pulling the curved edge while feeding under the presser foot.",
        },
        {
            "step": 3,
            "title": "Join Panels & Closure",
            "detail": (
                "Pin right sides together matching notches. Sew seams at the specified seam allowance, "
                "leaving the closure opening (invisible zipper or placket) free."
            ),
            "press": "Press seams open or to one side over a tailor's ham / steam iron.",
            "pitfall": "Twisting bias panels so the hem sits unevenly.",
        },
        {
            "step": 4,
            "title": "Lining / Waistband Finish",
            "detail": (
                "Assemble lining identically if included. Join right sides together at the waist/top edge, "
                "turn right side out, and understitch close to the lining."
            ),
            "press": "Light steam press along the upper edge.",
            "pitfall": "Lining peeking out past the waist edge.",
        },
        {
            "step": 5,
            "title": "Hemming & Final Press",
            "detail": (
                "Let the garment hang for several hours so bias hem drops naturally. "
                "Level the hem, then finish with narrow turn-and-stitch, blind hem, or overlock."
            ),
            "press": "Final steam press according to fabric fiber.",
            "pitfall": "Hemming immediately off the machine on a circle skirt.",
        },
    ]


def _draw_arc_panel(c: canvas.Canvas, panel: dict, page_w: float, page_h: float) -> None:
    margin = mm(15)
    usable_w = page_w - 2 * margin
    usable_h = page_h - mm(75)

    stitch_path = panel.get("geometry", {}).get("stitch_line_svg_path", "")
    sa_cm = panel.get("seam_allowance", {}).get("default_value", 1.5)

    r_in_mm = 35.0
    r_out_mm = 115.0
    angle_deg = 90.0

    tokens = stitch_path.replace(",", " ").split()
    radii = []
    for i, t in enumerate(tokens):
        if t == "A" and i + 2 < len(tokens):
            try:
                radii.append((float(tokens[i + 1]), float(tokens[i + 2])))
            except ValueError:
                pass
    if len(radii) >= 2:
        r_in_mm = radii[0][0]
        r_out_mm = radii[1][0]

    sa_mm = sa_cm * 10.0
    max_r_mm = max(r_out_mm + sa_mm, 1.0)
    scale = min(usable_w / mm(max_r_mm), usable_h / mm(max_r_mm), 1.0)

    origin_x = margin
    origin_y = page_h - mm(55) - usable_h

    c.setStrokeColorRGB(0.7, 0.7, 0.7)
    c.setLineWidth(0.75)
    c.rect(margin, origin_y, usable_w, usable_h)

    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, page_h - mm(20), f"Pattern Diagram: {panel.get('name', 'Panel')}")
    c.setFont("Helvetica", 9.5)
    c.drawString(
        margin,
        page_h - mm(29),
        f"Scale factor: {scale*100:.1f}% (overview fit) | SA: {sa_cm} cm",
    )

    def draw_sector(radius_mm: float, deg: float, dash=None, rgb=(0, 0, 0), width=1.2):
        c.saveState()
        c.setStrokeColorRGB(*rgb)
        c.setLineWidth(width)
        if dash:
            c.setDash(*dash)
        r_pt = mm(radius_mm) * scale
        c.arc(origin_x - r_pt, origin_y - r_pt, origin_x + r_pt, origin_y + r_pt, 0, deg)
        rad = math.radians(deg)
        c.line(origin_x, origin_y, origin_x + r_pt, origin_y)
        c.line(origin_x, origin_y, origin_x + r_pt * math.cos(rad), origin_y + r_pt * math.sin(rad))
        c.restoreState()

    draw_sector(r_out_mm + sa_mm, angle_deg, dash=([4, 3], 0), rgb=(0.8, 0.2, 0.2), width=1.1)
    draw_sector(r_out_mm, angle_deg, dash=None, rgb=(0.1, 0.2, 0.6), width=1.3)
    draw_sector(r_in_mm, angle_deg, dash=([2, 2], 0), rgb=(0.1, 0.5, 0.2), width=1.0)

    c.saveState()
    c.setStrokeColorRGB(0.2, 0.2, 0.2)
    c.setLineWidth(1.0)
    gl_x = margin + usable_w * 0.65
    gl_y0 = origin_y + mm(18)
    gl_y1 = origin_y + mm(58)
    c.line(gl_x, gl_y0, gl_x, gl_y1)
    c.line(gl_x - mm(2), gl_y1 - mm(4), gl_x, gl_y1)
    c.line(gl_x + mm(2), gl_y1 - mm(4), gl_x, gl_y1)
    c.setFont("Helvetica", 8.5)
    c.drawString(gl_x + mm(3), (gl_y0 + gl_y1) / 2, "Grainline")

    notch_rad = math.radians(45.0)
    for r_mm in (r_in_mm, r_out_mm):
        r_pt = mm(r_mm) * scale
        nx = origin_x + r_pt * math.cos(notch_rad)
        ny = origin_y + r_pt * math.sin(notch_rad)
        c.line(nx - mm(2.5), ny - mm(2.5), nx + mm(2.5), ny + mm(2.5))
    c.restoreState()

    leg_y = margin + mm(4)
    c.setFont("Helvetica", 9)
    c.drawString(margin, leg_y + mm(10), "Red dashed: Cut line (with SA) | Blue: Hem stitch line | Green: Waist line")
    c.drawString(margin, leg_y, f"Radii from data: waist ~{r_in_mm/10:.1f} cm, hem ~{r_out_mm/10:.1f} cm")


def export_pattern_pdf(
    json_path: str = "output/pattern.json",
    out_path: str = "output/pattern_A4.pdf",
) -> None:
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    page_w, page_h = A4
    c = canvas.Canvas(out_path, pagesize=A4)

    # עמוד 1: כיול 10x10 ס"מ + מידות הגזרה
    c.setFont("Helvetica-Bold", 14)
    c.drawString(mm(20), page_h - mm(25), "Calibration Page - Print at 100% / Actual Size")
    c.setFont("Helvetica", 11)
    c.drawString(mm(20), page_h - mm(33), f"Pattern: {data.get('title', 'Pattern')}")
    m = data.get("measurements", {})
    sa_val = data.get("construction", {}).get("seam_allowance_cm", "-")
    c.setFont("Helvetica", 10)
    c.drawString(
        mm(20),
        page_h - mm(41),
        f"Waist: {m.get('waist_cm', '-')} cm | Hip: {m.get('hip_cm', '-')} cm | Length: {m.get('skirt_length_cm', '-')} cm | SA: {sa_val} cm",
    )
    c.setLineWidth(1.5)
    c.rect(mm(20), page_h - mm(140), mm(100), mm(100))
    c.setFont("Helvetica", 10)
    c.drawString(mm(22), page_h - mm(95), "10cm x 10cm")
    c.showPage()

    # עמוד 2: תרשים גזרה לכל פאנל
    panels = data.get("panels", [])
    if not panels:
        panels = [{"panel_id": "P1", "name": "Panel 1", "geometry": {}}]

    for panel in panels:
        _draw_arc_panel(c, panel, page_w, page_h)
        c.showPage()

    # עמוד 3: מפת הדבקה A4
    grid = compute_a4_grid(width_mm=600.0, height_mm=600.0, overlap_mm=15.0, margin_mm=10.0)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(mm(16), page_h - mm(22), "A4 Tiling Map (1.5 cm overlap)")
    c.setFont("Helvetica", 10.5)
    c.drawString(
        mm(16),
        page_h - mm(31),
        f"Grid: {grid['rows']} rows x {grid['cols']} cols = {grid['total_pages']} pages (margin {grid['margin_mm']} mm)",
    )

    cell_w = mm(26)
    cell_h = mm(34)
    start_x = mm(16)
    start_y = page_h - mm(52)

    for tile in grid["tiles"]:
        x = start_x + (tile["col"] - 1) * cell_w
        y = start_y - tile["row"] * cell_h
        c.setStrokeColorRGB(0.2, 0.2, 0.2)
        c.setLineWidth(0.9)
        c.rect(x, y, cell_w, cell_h)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(x + mm(2), y + cell_h - mm(8), tile["label"])
        c.setFont("Helvetica", 7.5)
        c.drawString(x + mm(2), y + mm(4), f"{int(tile['x0_mm'])}-{int(tile['x1_mm'])}mm")

    c.showPage()

    # עמוד 4: שלבי תפירה מפורטים
    steps = data.get("sewing_steps") or _default_skirt_steps(data)
    margin = mm(16)
    y = page_h - mm(22)

    c.setFont("Helvetica-Bold", 15)
    c.drawString(margin, y, f"Sewing Instructions - {data.get('title', 'Pattern')}")
    y -= mm(10)

    for s in steps:
        if y < mm(45):
            c.showPage()
            y = page_h - mm(22)

        step_num = s.get("step", s.get("step_number", ""))
        title = s.get("title", "")
        detail = s.get("detail", s.get("instruction", ""))
        press = s.get("press", "")
        pitfall = s.get("pitfall", "")

        c.setFont("Helvetica-Bold", 11.5)
        c.drawString(margin, y, f"{step_num}. {title}")
        y -= mm(5.5)

        c.setFont("Helvetica", 10)
        for line in _wrap_text(detail, 92):
            c.drawString(margin + mm(3), y, line)
            y -= mm(4.8)

        if press:
            c.setFont("Helvetica-Oblique", 9.5)
            c.drawString(margin + mm(3), y, f"Pressing: {press}")
            y -= mm(4.8)

        if pitfall:
            c.setFont("Helvetica", 9.5)
            c.drawString(margin + mm(3), y, f"Common pitfall: {pitfall}")
            y -= mm(6.5)

        y -= mm(2)

    c.save()


def _wrap_text(text: str, max_chars: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur: list[str] = []
    for w in words:
        if sum(len(x) + 1 for x in cur) + len(w) <= max_chars:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


if __name__ == "__main__":
    export_pattern_pdf()
