def compute_sa_geometry(outline: list[tuple[float, float]], sa_cm: float, fold_side: str | None):
    """מייצר קו תוספת תפר רציף ונקי בעזרת Shapely בלי חיתוך מסכה שיוצר זיגזגים."""
    if sa_cm <= 0 or len(outline) < 4:
        return []
    poly = Polygon(outline)
    if not poly.is_valid:
        poly = poly.buffer(0)

    outer = poly.buffer(sa_cm, join_style=1, mitre_limit=2.0, resolution=16)
    if not outer.is_valid or outer.is_empty:
        return []

    minx, miny, maxx, maxy = poly.bounds
    coords = list(outer.exterior.coords)

    # משאיר רק קטעים שאינם מעבר לצלע כפל הבד
    tol = 0.08
    lines = []
    for i in range(len(coords) - 1):
        a, b = coords[i], coords[i + 1]
        mid_x = (a[0] + b[0]) * 0.5
        mid_y = (a[1] + b[1]) * 0.5
        if fold_side == "left" and mid_x < minx + tol:
            continue
        if fold_side == "right" and mid_x > maxx - tol:
            continue
        if fold_side == "bottom" and mid_y < miny + tol:
            continue
        lines.append((a, b))
    return lines
