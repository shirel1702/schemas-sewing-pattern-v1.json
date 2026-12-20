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
    ]


def _notch_labels_for_panel(panel: dict) -> dict[str, str]:
    pid = str(panel.get("panel_id", "")).upper()
    g_type = str(panel.get("garment_type", "")).lower()

    if pid == "CF":
        return {"top": "Center Front / Neck", "bottom": "Hem", "left": "CF Fold/Zip", "right": "Notch 1 -> CP"}
    if pid == "CP":
        return {"top": "Bust/Princess Top", "bottom": "Hem", "left": "Notch 1 <- CF", "right": "Notch 2 -> CB"}
    if pid == "CB":
        return {"top": "Back Top", "bottom": "Hem", "left": "Notch 2 <- CP", "right": "CB Seam/Zip"}
    if pid in ("BF", "BS", "BS2", "BB"):
        return {"top": "Shoulder/Armscye", "bottom": "Jacket Hem", "left": "Notch A (Match)", "right": "Notch B (Match)"}
    if pid in ("SL", "SLV"):
        return {"top": "Crown Notch (x2)", "bottom": "Cuff Hem", "left": "Front Seam (x1)", "right": "Back Seam (x2)"}
    if "COL" in pid:
        return {"top": "Outer Edge", "bottom": "Neckline Join", "left": "Center Back", "right": "Center Front"}
    if "FAC" in pid or "BUSTF" in pid:
        return {"top": "Edge Join", "bottom": "Turn-back Line", "left": "Inner Edge", "right": "Outer Seam"}
    if "WB" in pid:
        return {"top": "Top Waist", "bottom": "Skirt Join", "left": "Center Front", "right": "Center Back"}
    if "balloon" in g_type:
        return {"top": "Waist Gather", "bottom": "Balloon Puff Hem", "left": "Side Seam 1", "right": "Side Seam 2"}
    return {"top": "Waist / Join", "bottom": "Hem", "left": "Seam A", "right": "Seam B"}


def _draw_grainline_arrow(c: canvas.Canvas, x: float, y0: float, y1: float, label: str = "Grainline") -> None:
    c.saveState()
    c.setStrokeColorRGB(0.15, 0.15, 0.15)
    c.setFillColorRGB(0.15, 0.15, 0.15)
    c.setLineWidth(1.1)
    c.line(x, y0, x, y1)
    c.line(x - mm(2.5), y1 - mm(5), x, y1)
    c.line(x + mm(2.5), y1 - mm(5), x, y1)
    c.line(x - mm(2.5), y0 + mm(5), x, y0)
    c.line(x + mm(2.5), y0 + mm(5), x, y0)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(x - mm(17), (y0 + y1) / 2, label)
    c.restoreState()


def _draw_panel_spec_page(c: canvas.Canvas, panel: dict, page_w: float, page_h: float) -> None:
    margin = mm(16)
    geom = panel.get("geometry", {})
    sa_cm = panel.get("seam_allowance", {}).get("default_value", 1.5)
    cuts = panel.get("cut_quantities", {})
    labels = _notch_labels_for_panel(panel)

    c.setFont("Helvetica-Bold", 14)
    c.drawString(margin, page_h - mm(22), f"Panel Spec: {panel.get('name', 'Panel')} ({panel.get('panel_id', 'P1')})")
    c.setFont("Helvetica", 10)
    c.drawString(margin, page_h - mm(31), f"Garment type: {panel.get('garment_type', 'custom')} | Seam allowance: {sa_cm} cm")

    y = page_h - mm(44)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(margin, y, "Cut Quantities")
    y -= mm(6)
    c.setFont("Helvetica", 10)
    for k, v in cuts.items():
        c.drawString(margin + mm(3), y, f"- {k}: {v}")
        y -= mm(5)

    y -= mm(4)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(margin, y, "Computed Block Dimensions")
    y -= mm(6)
    c.setFont("Helvetica", 10)
    for k, v in geom.items():
        if k == "stitch_line_svg_path":
            continue
        c.drawString(margin + mm(3), y, f"- {k}: {v}")
        y -= mm(5)

    box_x = margin
    box_y = margin + mm(24)
    box_w = page_w - 2 * margin
    box_h = max(y - box_y - mm(12), mm(85))

    c.setStrokeColorRGB(0.25, 0.25, 0.25)
    c.setLineWidth(1.0)
    c.rect(box_x, box_y, box_w, box_h)

    gl_x = box_x + box_w * 0.86
    _draw_grainline_arrow(c, gl_x, box_y + mm(18), box_y + box_h - mm(18), "Grainline")

    w_mm = float(geom.get("width_mm", 200.0))
    h_mm = float(geom.get("height_mm", 500.0))
    fit_scale = min((box_w * 0.56) / max(mm(w_mm), 1.0), (box_h * 0.72) / max(mm(h_mm), 1.0), 1.0)
    panel_w_pt = max(mm(w_mm) * fit_scale, mm(32))
    panel_h_pt = max(mm(h_mm) * fit_scale, mm(52))
    px = box_x + mm(22)
    py = box_y + (box_h - panel_h_pt) / 2

    c.saveState()
    c.setStrokeColorRGB(0.1, 0.2, 0.6)
    c.setLineWidth(1.4)
    c.rect(px, py, panel_w_pt, panel_h_pt)

    sa_pt = mm(float(sa_cm) * 10.0) * fit_scale
    c.setDash(4, 3)
    c.setStrokeColorRGB(0.8, 0.2, 0.2)
    c.rect(px - sa_pt, py - sa_pt, panel_w_pt + 2 * sa_pt, panel_h_pt + 2 * sa_pt)
    c.restoreState()

    c.saveState()
    c.setStrokeColorRGB(0.05, 0.05, 0.05)
    c.setLineWidth(1.6)
    n_len = mm(4.0)
    mid_y = py + panel_h_pt * 0.5
    c.line(px - sa_pt - n_len, mid_y, px + n_len, mid_y)
    c.line(px + panel_w_pt - n_len, mid_y - mm(2.2), px + panel_w_pt + sa_pt + n_len, mid_y - mm(2.2))
    c.line(px + panel_w_pt - n_len, mid_y + mm(2.2), px + panel_w_pt + sa_pt + n_len, mid_y + mm(2.2))
    mid_x = px + panel_w_pt * 0.5
    c.line(mid_x, py + panel_h_pt - n_len, mid_x, py + panel_h_pt + sa_pt + n_len)
    c.line(mid_x, py - sa_pt - n_len, mid_x, py + n_len)
    c.restoreState()

    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(px, py + panel_h_pt + sa_pt + mm(4), f"TOP: {labels['top']}")
    c.drawString(px, py - sa_pt - mm(10), f"BOT: {labels['bottom']}")
    c.setFont("Helvetica", 8)
    c.drawString(box_x + mm(4), mid_y + mm(10), labels["left"])
    c.drawString(px + panel_w_pt + sa_pt + mm(4), mid_y + mm(10), labels["right"])

    c.setFont("Helvetica", 9)
    c.drawString(
        margin,
        margin + mm(8),
        f"BBox: {w_mm:.0f}x{h_mm:.0f} mm (preview {fit_scale*100:.0f}%) | Blue: Stitch | Red dashed: Cut w/ SA | Ticks: Notches",
    )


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

    _draw_grainline_arrow(c, margin + usable_w * 0.68, origin_y + mm(18), origin_y + mm(66), "Grainline")

    c.saveState()
    c.setStrokeColorRGB(0.05, 0.05, 0.05)
    c.setLineWidth(1.5)
    for notch_deg in (0.0, 45.0, 90.0):
        notch_rad = math.radians(notch_deg)
        for r_mm in (r_in_mm, r_out_mm):
            r_pt = mm(r_mm) * scale
            nx = origin_x + r_pt * math.cos(notch_rad)
            ny = origin_y + r_pt * math.sin(notch_rad)
            c.line(nx - mm(3.0), ny - mm(3.0), nx + mm(3.0), ny + mm(3.0))
    c.restoreState()

    leg_y = margin + mm(4)
    c.setFont("Helvetica", 9)
    c.drawString(margin, leg_y + mm(10), "Red dashed: Cut line (with SA) | Blue: Hem stitch line | Green: Waist line | Ticks: 0/45/90 notches")
    c.drawString(margin, leg_y, f"Radii from data: waist ~{r_in_mm/10:.1f} cm, hem ~{r_out_mm/10:.1f} cm")


def _draw_panel_tile_sheets(c: canvas.Canvas, panel: dict, default_sa_cm: float, page_w: float, page_h: float, max_sheets_per_panel: int = 12) -> None:
    geom = panel.get("geometry", {})
    w_mm = float(geom.get("width_mm", 200.0))
    h_mm = float(geom.get("height_mm", 300.0))
    sa_cm = float(panel.get("seam_allowance", {}).get("default_value", default_sa_cm))
    sa_mm = sa_cm * 10.0

    total_w_mm = w_mm + sa_mm * 2.0
    total_h_mm = h_mm + sa_mm * 2.0
    grid = compute_a4_grid(width_mm=total_w_mm, height_mm=total_h_mm, overlap_mm=15.0, margin_mm=10.0)
    tiles = grid.get("tiles", [])[:max_sheets_per_panel]
    if not tiles:
        return

    margin = mm(12)
    frame_x = margin
    frame_y = mm(24)
    frame_w = page_w - 2 * margin
    frame_h = page_h - mm(54)

    for tile in tiles:
        tx0, tx1 = float(tile["x0_mm"]), float(tile["x1_mm"])
        ty0, ty1 = float(tile["y0_mm"]), float(tile["y1_mm"])
        tw = max(tx1 - tx0, 1.0)
        th = max(ty1 - ty0, 1.0)

        c.setFont("Helvetica-Bold", 11)
        c.drawString(margin, page_h - mm(18), f"1:1 Tile {panel.get('panel_id', 'P')} - {tile['label']} ({panel.get('name', '')})")
        c.setFont("Helvetica", 8.5)
        c.drawString(
            margin,
            page_h - mm(27),
            f"Overlap: 1.5 cm | X: {tx0:.0f}-{tx1:.0f} mm | Y: {ty0:.0f}-{ty1:.0f} mm | Grid: {grid['rows']}x{grid['cols']}",
        )

        # מסגרת דף ההדבקה + סימני יישור בפינות
        c.saveState()
        c.setStrokeColorRGB(0.65, 0.65, 0.65)
        c.setLineWidth(0.8)
        c.rect(frame_x, frame_y, frame_w, frame_h)
        c.setDash(3, 3)
        c.setStrokeColorRGB(0.8, 0.2, 0.2)

        ix0 = max(tx0, sa_mm)
        ix1 = min(tx1, sa_mm + w_mm)
        iy0 = max(ty0, sa_mm)
        iy1 = min(ty1, sa_mm + h_mm)
        if ix1 > ix0 and iy1 > iy0:
            rx = frame_x + ((ix0 - tx0) / tw) * frame_w
            ry = frame_y + ((iy0 - ty0) / th) * frame_h
            rw = ((ix1 - ix0) / tw) * frame_w
            rh = ((iy1 - iy0) / th) * frame_h
            c.setDash()
            c.setStrokeColorRGB(0.1, 0.2, 0.6)
            c.setLineWidth(1.4)
            c.rect(rx, ry, rw, rh)
        c.restoreState()

        # סימני חפיפה (15 מ"מ) בצידי הדף
        c.setFont("Helvetica", 7.5)
        c.drawString(frame_x + mm(2), frame_y + frame_h - mm(6), "Glue/Overlap margin 15mm")
        c.drawString(frame_x + mm(2), frame_y + mm(3), f"SA: {sa_cm} cm | Matches adjacent R/C sheet")
        c.showPage()


def _compute_dynamic_bbox_mm(panels: list[dict], default_sa_cm: float) -> tuple[float, float]:
    max_w = 600.0
    max_h = 600.0
    found = False
    for p in panels:
        geom = p.get("geometry", {})
        sa_mm = float(p.get("seam_allowance", {}).get("default_value", default_sa_cm)) * 10.0
        w = geom.get("width_mm")
        h = geom.get("height_mm")
        if w is not None and h is not None:
            found = True
            max_w = max(max_w, float(w) + sa_mm * 2.0)
            max_h = max(max_h, float(h) + sa_mm * 2.0)
    if not found:
        return 600.0, 600.0
    return max_w, max_h


def export_pattern_pdf(
    json_path: str = "output/pattern.json",
    out_path: str = "output/pattern_A4.pdf",
) -> None:
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    page_w, page_h = A4
    c = canvas.Canvas(out_path, pagesize=A4)

    c.setFont("Helvetica-Bold", 14)
    c.drawString(mm(20), page_h - mm(25), "Calibration Page - Print at 100% / Actual Size")
    c.setFont("Helvetica", 11)
    c.drawString(mm(20), page_h - mm(33), f"Pattern: {data.get('title', 'Pattern')} ({data.get('garment_type', 'circle_skirt')})")
    m = data.get("measurements", {})
    sa_val = float(data.get("construction", {}).get("seam_allowance_cm", 1.5))
    c.setFont("Helvetica", 10)
    c.drawString(
        mm(20),
        page_h - mm(41),
        f"Bust: {m.get('bust_cm', '-')} | Waist: {m.get('waist_cm', '-')} | Hip: {m.get('hip_cm', '-')} | Length: {m.get('skirt_length_cm', m.get('length_cm', '-'))} cm | SA: {sa_val} cm",
    )
    c.setLineWidth(1.5)
    c.rect(mm(20), page_h - mm(140), mm(100), mm(100))
    c.setFont("Helvetica", 10)
    c.drawString(mm(22), page_h - mm(95), "10cm x 10cm")
    c.showPage()

    panels = data.get("panels", [])
    if not panels:
        panels = [{"panel_id": "P1", "name": "Panel 1", "geometry": {}}]
    for panel in panels:
        g_type = str(panel.get("garment_type", data.get("garment_type", ""))).lower()
        stitch_path = panel.get("geometry", {}).get("stitch_line_svg_path", "")
        if "A " in stitch_path and ("corset" not in g_type and "blazer" not in g_type):
            _draw_arc_panel(c, panel, page_w, page_h)
        else:
            _draw_panel_spec_page(c, panel, page_w, page_h)
        c.showPage()

    bbox_w, bbox_h = _compute_dynamic_bbox_mm(panels, sa_val)
    grid = compute_a4_grid(width_mm=bbox_w, height_mm=bbox_h, overlap_mm=15.0, margin_mm=10.0)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(mm(16), page_h - mm(22), "A4 Tiling Map (1.5 cm overlap)")
    c.setFont("Helvetica", 10)
    c.drawString(
        mm(16),
        page_h - mm(30),
        f"Max Panel BBox: {bbox_w:.0f}x{bbox_h:.0f} mm | Grid: {grid['rows']}x{grid['cols']} = {grid['total_pages']} pages",
    )

    cols = max(int(grid["cols"]), 1)
    rows = max(int(grid["rows"]), 1)
    cell_w = min(mm(28), (page_w - mm(32)) / cols)
    cell_h = min(mm(34), mm(115) / rows)
    start_x = mm(16)
    start_y = page_h - mm(44) - rows * cell_h

    for tile in grid["tiles"]:
        x = start_x + (tile["col"] - 1) * cell_w
        y = start_y + (rows - tile["row"]) * cell_h
        c.setStrokeColorRGB(0.2, 0.2, 0.2)
        c.setLineWidth(0.9)
        c.rect(x, y, cell_w, cell_h)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(x + mm(1.5), y + cell_h - mm(7), tile["label"])
        c.setFont("Helvetica", 6.5)
        c.drawString(x + mm(1.5), y + mm(3), f"{int(tile['x0_mm'])}-{int(tile['x1_mm'])}")

    ty = start_y - mm(12)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(mm(16), ty, "Panels Summary")
    ty -= mm(6)
    c.setFont("Helvetica", 9.5)
    for p in panels:
        if ty < mm(22):
            break
        g = p.get("geometry", {})
        pw = float(g.get("width_mm", bbox_w))
        ph = float(g.get("height_mm", bbox_h))
        p_grid = compute_a4_grid(width_mm=pw, height_mm=ph, overlap_mm=15.0, margin_mm=10.0)
        cuts_str = ", ".join(f"{k}:{v}" for k, v in p.get("cut_quantities", {}).items())
        c.drawString(
            mm(16),
            ty,
            f"- {p.get('panel_id', 'P')} ({p.get('name', '')}): {pw:.0f}x{ph:.0f} mm -> {p_grid['total_pages']} A4 sheets | {cuts_str}",
        )
        ty -= mm(5)
    c.showPage()

    # דפי הדבקה ממוספרים (R1C1, R1C2...) לכל פאנל
    for panel in panels:
        _draw_panel_tile_sheets(c, panel, sa_val, page_w, page_h, max_sheets_per_panel=8)

    margin = mm(16)
    y = page_h - mm(22)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(margin, y, f"Shopping List & Sewing Steps - {data.get('title', 'Pattern')}")
    y -= mm(9)

    shopping = data.get("shopping_list", [])
    if shopping:
        c.setFont("Helvetica-Bold", 12)
        c.drawString(margin, y, "What to Buy")
        y -= mm(5.5)
        c.setFont("Helvetica", 9.5)
        for row in shopping:
            line = f"- {row.get('item', '')}: {row.get('qty', '')} ({row.get('notes', '')})"
            for wrapped in _wrap_text(line, 96):
                c.drawString(margin + mm(2), y, wrapped)
                y -= mm(4.6)
        y -= mm(4)

    steps = data.get("sewing_steps") or _default_skirt_steps(data)
    for s in steps:
        if y < mm(45):
            c.showPage()
            y = page_h - mm(22)
        step_num = s.get("step", s.get("step_number", ""))
        title = s.get("title", "")
        detail = s.get("detail", s.get("instruction", ""))
        press = s.get("press", "")
        pitfall = s.get("pitfall", "")

        c.setFont("Helvetica-Bold", 11)
        c.drawString(margin, y, f"{step_num}. {title}")
        y -= mm(5)
        c.setFont("Helvetica", 9.5)
        for line in _wrap_text(detail, 94):
            c.drawString(margin + mm(3), y, line)
            y -= mm(4.5)
        if press:
            c.setFont("Helvetica-Oblique", 9)
            c.drawString(margin + mm(3), y, f"Pressing: {press}")
            y -= mm(4.5)
        if pitfall:
            c.setFont("Helvetica", 9)
            c.drawString(margin + mm(3), y, f"Common pitfall: {pitfall}")
            y -= mm(6)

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
