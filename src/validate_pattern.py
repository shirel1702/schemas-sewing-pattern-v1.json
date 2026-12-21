import json
import math
import sys
from pathlib import Path

from shapely.geometry import LineString, Polygon

PATTERN_PATH = Path("output/pattern.json")


def _dist_point_to_segment(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    if denom == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _min_dist_to_outline(pt: tuple[float, float], outline: list[list[float]]) -> float:
    px, py = pt
    best = float("inf")
    for i in range(len(outline) - 1):
        ax, ay = outline[i]
        bx, by = outline[i + 1]
        best = min(best, _dist_point_to_segment(px, py, ax, ay, bx, by))
    return best


def validate_part(part: dict, errors: list[str], warnings: list[str]) -> None:
    pid = part.get("id", "<unknown>")
    outline = part.get("outline") or []
    if len(outline) < 4:
        errors.append(f"{pid}: outline חייב להכיל לפחות 4 נקודות")
        return

    poly = Polygon(outline)
    if not poly.is_valid or poly.area <= 1.0:
        errors.append(f"{pid}: פוליגון לא תקין או שטח אפסי ({poly.area:.2f} cm²)")
        return

    sa_cm = float(part.get("seam_allowance_cm", 1.5))
    if sa_cm < 0 or sa_cm > 5.0:
        errors.append(f"{pid}: seam_allowance_cm חריג ({sa_cm})")

    fold_edge = part.get("fold_edge")
    if fold_edge not in (None, "left", "right", "bottom", "top"):
        errors.append(f"{pid}: fold_edge לא נתמך ({fold_edge})")

    for notch in part.get("notches") or []:
        pt = notch.get("pt")
        if not pt or len(pt) != 2:
            errors.append(f"{pid}: פיק ללא קואורדינטות תקינות")
            continue
        d = _min_dist_to_outline((float(pt[0]), float(pt[1])), outline)
        if d > 0.6:
            errors.append(f"{pid}: פיק '{notch.get('label', '')}' רחוק מהמתאר ({d:.2f} cm)")

    poly_line = LineString(outline)
    for dart in part.get("darts") or []:
        base_l = dart.get("base_left")
        base_r = dart.get("base_right")
        apex = dart.get("apex")
        if not (base_l and base_r and apex):
            errors.append(f"{pid}: מתפר חסר קואורדינטות בסיס/שיא")
            continue
