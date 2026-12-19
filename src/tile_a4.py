import math
from reportlab.lib.pagesizes import A4

MM_TO_PT = 72.0 / 25.4


def mm(val: float) -> float:
    return val * MM_TO_PT


def compute_a4_grid(
    width_mm: float,
    height_mm: float,
    overlap_mm: float = 15.0,
    margin_mm: float = 10.0,
) -> dict:
    page_w_mm, page_h_mm = A4[0] / MM_TO_PT, A4[1] / MM_TO_PT
    usable_w = max(page_w_mm - 2 * margin_mm, 10.0)
    usable_h = max(page_h_mm - 2 * margin_mm, 10.0)

    step_x = max(usable_w - overlap_mm, 10.0)
    step_y = max(usable_h - overlap_mm, 10.0)

    cols = max(1, math.ceil((width_mm - overlap_mm) / step_x)) if width_mm > usable_w else 1
    rows = max(1, math.ceil((height_mm - overlap_mm) / step_y)) if height_mm > usable_h else 1

    tiles = []
    for r in range(rows):
        for c in range(cols):
            x0 = c * step_x
            y0 = r * step_y
            tiles.append(
                {
                    "row": r + 1,
                    "col": c + 1,
                    "label": f"R{r + 1}C{c + 1}",
                    "x0_mm": round(x0, 2),
                    "y0_mm": round(y0, 2),
                    "x1_mm": round(min(x0 + usable_w, width_mm), 2),
                    "y1_mm": round(min(y0 + usable_h, height_mm), 2),
                }
            )

    return {
        "page_size": "A4",
        "overlap_mm": overlap_mm,
        "margin_mm": margin_mm,
        "cols": cols,
        "rows": rows,
        "total_pages": cols * rows,
        "tiles": tiles,
    }
