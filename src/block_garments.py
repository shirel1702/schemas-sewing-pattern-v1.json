import math


def _panel_record(
    panel_id: str,
    name: str,
    garment_type: str,
    width_mm: float,
    height_mm: float,
    seam_allowance_cm: float,
    cuts: dict,
    svg_path: str,
    extra_geom: dict | None = None,
) -> dict:
    geom = {
        "stitch_line_svg_path": svg_path,
        "width_mm": round(max(float(width_mm), 10.0), 1),
        "height_mm": round(max(float(height_mm), 10.0), 1),
    }
    if extra_geom:
        geom.update(extra_geom)
    return {
        "panel_id": panel_id,
        "name": name,
        "garment_type": garment_type,
        "cut_quantities": cuts,
        "seam_allowance": {"default_value": max(float(seam_allowance_cm), 0.0)},
        "geometry": geom,
    }


def _resolve_panel_count(requested_count: int, circumference_cm: float, min_panels: int = 4) -> int:
    circ = max(float(circumference_cm), 30.0)
    # שומרים על רוחב פאנל נוח לעבודה (סביב 16–24 ס"מ) לכל היקף
    recommended = max(min_panels, int(round(circ / 20.0)))
    if recommended % 2 == 1:
        recommended += 1
    if requested_count and requested_count > 0:
        # מאפשרים למשתמש להכתיב, אבל מונעים פאנלים זעירים בהיקפים גדולים
        return max(int(requested_count), min(recommended, 12))
    return min(recommended, 12)


def _panel_weights(panel_count: int) -> list[tuple[str, str, int, float, float]]:
    """
    מחזיר (panel_id, label, qty, circumference_weight, dart_weight)
    לכל היקף — מותאם לסימטריה של חצי/מלא גוף.
    """
    n = max(int(panel_count), 4)
    if n <= 4:
        return [
            ("CF", "Center Front", 2, 0.26, 0.35),
            ("CB", "Center Back", 2, 0.24, 0.65),
        ]
    side_qty = max(n - 4, 2)
    cf_w = 0.14
    cb_w = 0.17
    side_total = max(1.0 - 2.0 * (cf_w + cb_w), 0.16)
    side_each = side_total / side_qty
    return [
        ("CF", "Center Front", 2, cf_w, 0.22),
        ("CP", "Princess / Side Panel", side_qty, side_each, 0.46),
        ("CB", "Center Back", 2, cb_w, 0.32),
    ]


def build_balloon_skirt_panels(
    waist_cm: float,
    hip_cm: float,
    length_cm: float,
    seam_allowance_cm: float = 1.5,
    panel_count: int = 4,
    puff_factor: float = 1.35,
) -> list[dict]:
    waist_c = max(float(waist_cm), 25.0)
    hip_c = max(float(hip_cm), waist_c)
    panels = _resolve_panel_count(panel_count, max(waist_c, hip_c), min_panels=2)

    w_seg_mm = (waist_c / panels) * 10.0
    hip_seg_mm = (hip_c / panels) * 10.0
    puff_f = max(float(puff_factor), 1.0)
    h_puff_mm = hip_seg_mm * puff_f
    len_mm = max(float(length_cm), 12.0) * 10.0

    r_in = max(w_seg_mm / (math.pi / 2.0), 15.0)
    r_out = r_in + len_mm

    puff_bulge_mm = max((h_puff_mm - hip_seg_mm) * 0.65, len_mm * 0.03)
    outer_svg = (
        f"M 0 0 L {w_seg_mm:.1f} 0 "
        f"C {w_seg_mm + puff_bulge_mm:.1f} {len_mm * 0.35:.1f}, "
        f"{h_puff_mm + puff_bulge_mm:.1f} {len_mm * 0.78:.1f}, "
        f"{w_seg_mm * 0.82:.1f} {len_mm:.1f} "
        f"A {r_out:.1f} {r_out:.1f} 0 0 1 0 {len_mm:.1f} Z"
    )
    lining_len_mm = len_mm * 0.90
    lining_svg = (
        f"M 0 0 L {w_seg_mm:.1f} 0 "
        f"L {hip_seg_mm:.1f} {lining_len_mm:.1f} L 0 {lining_len_mm:.1f} Z"
    )

    return [
        _panel_record(
            "BS_OUT",
            f"Balloon Outer Panel (x{panels})",
            "balloon_skirt",
            max(w_seg_mm, h_puff_mm + puff_bulge_mm * 0.4),
            len_mm,
            seam_allowance_cm,
            {"self_fabric": panels},
            outer_svg,
            {
                "puff_factor": round(puff_f, 2),
                "puff_depth_mm": round(puff_bulge_mm, 1),
                "waist_seg_cm": round(w_seg_mm / 10, 1),
                "hem_puff_cm": round(h_puff_mm / 10, 1),
            },
        ),
        _panel_record(
            "BS_LIN",
            f"Balloon Lining Panel (x{panels})",
            "balloon_skirt",
            max(w_seg_mm, hip_seg_mm),
            lining_len_mm,
            seam_allowance_cm,
            {"lining": panels},
            lining_svg,
            {"gather_pull_cm": round((len_mm - lining_len_mm) / 10, 1)},
        ),
    ]


def build_corset_panels(
    waist_cm: float,
    hip_cm: float,
    length_cm: float,
    seam_allowance_cm: float = 1.5,
    panel_count: int = 6,
    bust_cm: float = 0.0,
) -> list[dict]:
    waist_c = max(float(waist_cm), 25.0)
    bust_c = max(float(bust_cm), waist_c) if float(bust_cm) > 0 else waist_c
    hip_c = max(float(hip_cm), waist_c) if float(hip_cm) > 0 else waist_c

    panels = _resolve_panel_count(panel_count, max(bust_c, waist_c, hip_c), min_panels=4)
    h_mm = max(float(length_cm), 15.0) * 10.0
    waist_line_y = h_mm * 0.54
    bust_waist_diff_mm = max((bust_c - waist_c) * 10.0, 0.0)

    out = []
    for pid, label, qty, w_ratio, dart_share in _panel_weights(panels):
        b_mm = bust_c * w_ratio * 10.0
        w_mm = waist_c * w_ratio * 10.0
        h_seg_mm = hip_c * w_ratio * 10.0

        dart_intake_mm = bust_waist_diff_mm * dart_share * 0.35
        ctrl_x = max(w_mm - dart_intake_mm * 0.5, 8.0)
        peak_x = max(b_mm + dart_intake_mm * 0.25, w_mm)
        max_w = max(b_mm, w_mm, h_seg_mm, peak_x)

        svg = (
            f"M 0 0 L {b_mm:.1f} 0 "
            f"C {peak_x:.1f} {waist_line_y * 0.45:.1f}, {ctrl_x:.1f} {waist_line_y * 0.85:.1f}, {w_mm:.1f} {waist_line_y:.1f} "
            f"Q {h_seg_mm * 1.05:.1f} {waist_line_y + (h_mm - waist_line_y) * 0.5:.1f}, {h_seg_mm:.1f} {h_mm:.1f} "
            f"L 0 {h_mm:.1f} Z"
        )
        out.append(
            _panel_record(
                pid,
                f"Corset {label} (x{qty})",
                "corset_panel",
                max_w,
                h_mm,
                seam_allowance_cm,
                {"self_fabric": qty, "lining_buckram": qty, "boning_channels": qty + 1},
                svg,
                {
                    "bust_cm": round(b_mm / 10, 1),
                    "waist_cm": round(w_mm / 10, 1),
                    "hip_cm": round(h_seg_mm / 10, 1),
                    "dart_intake_mm": round(dart_intake_mm, 1),
                    "waist_line_mm": round(waist_line_y, 1),
                },
            )
        )
    return out


def build_fitted_blazer_panels(
    bust_cm: float,
    waist_cm: float,
    hip_cm: float,
    length_cm: float,
    seam_allowance_cm: float = 1.5,
    panel_count: int = 6,
    ease_cm: float = 4.0,
) -> list[dict]:
    bust_c = max(float(bust_cm), 25.0)
    waist_c = max(float(waist_cm), 25.0)
    hip_c = max(float(hip_cm), waist_c)
    ease = float(ease_cm)

    panels = _resolve_panel_count(panel_count, max(bust_c, hip_c), min_panels=4)
    h_mm = max(float(length_cm), 25.0) * 10.0
    waist_y = h_mm * 0.46

    bust_e = max((bust_c + ease) * 10.0, 200.0)
    waist_e = max((waist_c + ease * 0.5) * 10.0, 200.0)
    hip_e = max((hip_c + ease) * 10.0, 200.0)

    front_w = bust_e * 0.28
    side_w = max(waist_e * 0.22, hip_e * 0.22)
    back_w = bust_e * 0.24

    waist_supp_mm = max((bust_e - waist_e) * 0.28, bust_e * 0.015)
    front_dart_depth_mm = max(waist_supp_mm * 0.65, 6.0)
    back_dart_depth_mm = max(waist_supp_mm * 0.45, 5.0)

    front_waist_x = max(front_w - waist_supp_mm, 18.0)
    front_hip_x = hip_e * 0.27
    front_svg = (
        f"M 0 0 L {front_w:.1f} 0 "
        f"Q {front_waist_x:.1f} {waist_y:.1f}, {front_hip_x:.1f} {h_mm:.1f} "
        f"L {front_w * 0.55:.1f} {h_mm:.1f} "
        f"L {front_w * 0.55 - front_dart_depth_mm * 0.5:.1f} {waist_y:.1f} "
        f"L {front_w * 0.55 + front_dart_depth_mm * 0.5:.1f} {waist_y:.1f} "
        f"L {front_w * 0.55:.1f} {h_mm:.1f} L 0 {h_mm:.1f} Z"
    )
    side_svg = (
        f"M 0 0 L {side_w:.1f} 0 "
        f"Q {side_w * 0.82:.1f} {waist_y:.1f}, {side_w:.1f} {h_mm:.1f} "
        f"L 0 {h_mm:.1f} Z"
    )
    back_svg = (
        f"M 0 0 L {back_w:.1f} 0 "
        f"Q {back_w * 0.88:.1f} {waist_y:.1f}, {back_w:.1f} {h_mm:.1f} "
        f"L {back_w * 0.5:.1f} {h_mm:.1f} "
        f"L {back_w * 0.5 - back_dart_depth_mm * 0.4:.1f} {waist_y:.1f} "
        f"L 0 {h_mm:.1f} Z"
    )

    sleeve_len_mm = max(h_mm * 0.95, 220.0)
    sleeve_w_mm = max(bust_e * 0.21, 90.0)
    elbow_y = sleeve_len_mm * 0.56
    sleeve_svg = (
        f"M 0 0 Q {sleeve_w_mm * 0.5:.1f} {-30:.1f}, {sleeve_w_mm:.1f} 0 "
        f"Q {sleeve_w_mm * 0.92:.1f} {elbow_y:.1f}, {sleeve_w_mm * 0.72:.1f} {sleeve_len_mm:.1f} "
        f"L {sleeve_w_mm * 0.28:.1f} {sleeve_len_mm:.1f} "
        f"Q {sleeve_w_mm * 0.14:.1f} {elbow_y:.1f}, 0 0 Z"
    )

    out = [
        _panel_record(
            "BF",
            "Blazer Front + Waist Dart (x2)",
            "fitted_blazer",
            max(front_w, front_hip_x),
            h_mm,
            seam_allowance_cm,
            {"self_fabric": 2, "lining": 2, "interfacing": 2},
            front_svg,
            {
                "waist_suppression_cm": round(waist_supp_mm / 10, 1),
                "front_dart_depth_mm": round(front_dart_depth_mm, 1),
                "waist_line_mm": round(waist_y, 1),
            },
        ),
        _panel_record(
            "BS",
            "Blazer Side Panel (x2)",
            "fitted_blazer",
            side_w,
            h_mm,
            seam_allowance_cm,
            {"self_fabric": 2, "lining": 2},
            side_svg,
            {"waist_line_mm": round(waist_y, 1)},
        ),
        _panel_record(
            "BB",
            "Blazer Center Back + Dart (x2)",
            "fitted_blazer",
            back_w,
            h_mm,
            seam_allowance_cm,
            {"self_fabric": 2, "lining": 2},
            back_svg,
            {
                "back_dart_depth_mm": round(back_dart_depth_mm, 1),
                "waist_line_mm": round(waist_y, 1),
            },
        ),
        _panel_record(
            "SL",
            "Two-Piece Sleeve Block (x2)",
            "fitted_blazer",
            sleeve_w_mm,
            sleeve_len_mm,
            seam_allowance_cm,
            {"self_fabric": 2, "lining": 2},
            sleeve_svg,
            {"elbow_line_mm": round(elbow_y, 1)},
        ),
    ]
    if panels >= 8:
        extra_side_w = max(hip_e * 0.12, 60.0)
        out.insert(
            2,
            _panel_record(
                "BS2",
                "Blazer Extra Side Gusset (x2)",
                "fitted_blazer",
                extra_side_w,
                h_mm,
                seam_allowance_cm,
                {"self_fabric": 2, "lining": 2},
                f"M 0 0 L {extra_side_w:.1f} 0 L {extra_side_w:.1f} {h_mm:.1f} L 0 {h_mm:.1f} Z",
                {"grading_note": "Added automatically for wide circumference"},
            ),
        )
    return out


def build_balloon_skirt_panel(**kwargs) -> dict:
    return build_balloon_skirt_panels(**kwargs)[0]


def build_corset_panel(**kwargs) -> dict:
    return build_corset_panels(**kwargs)[0]


def build_fitted_blazer_panel(**kwargs) -> dict:
    return build_fitted_blazer_panels(**kwargs)[0]
