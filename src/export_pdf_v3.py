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
    if pid in ("BF", "BS", "BB"):
        return {"top": "Shoulder/Armscye", "bottom": "Jacket Hem", "left": "Notch A (Match)", "right": "Notch B (Match)"}
    if pid in ("SL", "SLV"):
        return {"top": "Crown Notch (x2)", "bottom": "Cuff Hem", "left": "Front Seam (x1)", "right": "Back Seam (x2)"}
    if "COL" in pid:
        return {"top": "Outer Edge", "bottom": "Neckline Join", "left": "Center Back", "right": "Center Front"}
    if "FAC" in pid:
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
    usable_w =
