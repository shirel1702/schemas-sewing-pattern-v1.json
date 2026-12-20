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
        "width_mm": round(float(width_mm), 1),
        "height_mm": round(float(height_mm), 1),
    }
    if extra_geom:
        geom.update(extra_geom)
    return {
        "panel_id": panel_id,
        "name": name,
        "garment_type": garment_type,
        "cut_quantities": cuts,
        "seam_allowance": {"default_value": float(seam_allowance_cm)},
        "geometry": geom,
    }


def build_balloon_skirt_panels(
    waist_cm: float,
    hip_cm: float,
    length_cm: float,
    seam_allowance_cm: float = 1.5,
    panel_count: int = 4,
    puff_factor: float = 1.35,
) -> list[dict]:
    panels = max(int(panel_count), 1)
    w_seg_mm = (float(waist_cm) / panels) * 10.0
    h_puff_mm = ((float(hip_cm) * float(puff_factor)) / panels) * 10.0
    len_mm = max(float(length_cm), 20.0) * 10.0
    r_in = max(w_seg_mm / (math.pi / 2.0), 25.0)
    r_out = r_in + len_mm

    outer_svg = (
        f"M 0 0 L {w_seg_mm:.1f} 0 "
        f"C {h_puff_mm:.1f} {len_mm * 0.45:.1f}, {h_puff_mm:.1f} {len_mm * 0.85:.1f}, {w_seg_mm * 0.85:.1f} {len_mm:.1f} "
        f"A {r_out:.1f} {r_out:.1f} 0 0 1 0 {len_mm:.1f} Z"
    )
    lining_len_mm = len_mm * 0.92
    lining_svg = f"M 0 0 L {w_seg_mm:.1f} 0 L {(float(hip_cm)/panels)*10:.1f} {lining_len_mm:.1f} L 0 {lining_len_mm:.1f} Z"

    return [
        _panel_record(
            "BS_OUT",
            f"Balloon Outer Panel (x{panels})",
            "balloon_skirt",
            max(w_seg_mm, h_puff_mm),
            len_mm,
            seam_allowance_cm,
            {"self_fabric": panels},
            outer_svg,
            {"puff_factor": float(puff_factor), "waist_seg_cm": round(w_seg_mm / 10, 1), "hem_puff_cm": round(h_puff_mm / 10, 1)},
        ),
        _panel_record(
            "BS_LIN",
            f"Balloon Lining Panel (x{panels})",
            "balloon_skirt",
            max(w_seg_mm, (float(hip_cm) / panels) * 10.0),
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
    bust_cm: float = 75.0,
) -> list[dict]:
    panels = max(int(panel_count), 4)
    h_mm = max(float(length_cm), 20.0) * 10.0

    # חלוקה לא-אחידה ריאליסטית יותר בין חזית, צד וגב
    weights = [0.14, 0.19, 0.17] if panels == 6 else [1.0 / panels] * 3
    names = [
        ("CF", "Corset Center Front", 2),
        ("CP", "Corset Princess Side", max(panels - 4, 2)),
        ("CB", "Corset Back", 2),
    ]

    out = []
    for (pid, label, qty), w_ratio in zip(names, weights):
        b_mm = float(bust_cm) * w_ratio * 10.0
        w_mm = float(waist_cm) * w_ratio * 10.0
        h_seg_mm = float(hip_cm) * w_ratio * 10.0
        max_w = max(b_mm, w_mm, h_seg_mm)
        svg = (
            f"M 0 0 L {b_mm:.1f} 0 "
            f"Q {w_mm * 0.92:.1f} {h_mm * 0.48:.1f}, {w_mm:.1f} {h_mm * 0.55:.1f} "
            f"L {h_seg_mm:.1f} {h_mm:.1f} L 0 {h_mm:.1f} Z"
        )
        out.append(
            _panel_record(
                pid,
                f"{label} (x{qty})",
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
    panels = max(int(panel_count), 4)
    h_mm = max(float(length_cm), 52.0) * 10.0
    bust_e = (float(bust_cm) + float(ease_cm)) * 10.0
    waist_e = (float(waist_cm) + float(ease_cm) * 0.5) * 10.0
    hip_e = (float(hip_cm) + float(ease_cm)) * 10.0

    front_w = bust_e * 0.28
    side_w = max(waist_e * 0.22, hip_e * 0.22)
    back_w = bust_e * 0.24
    waist_supp_mm = max((bust_e - waist_e) * 0.25, 8.0)

    front_svg = (
        f"M 0 0 L {front_w:.1f} 0 L {front_w - waist_supp_mm:.1f} {h_mm * 0.45:.1f} "
        f"L {hip_e * 0.27:.1f} {h_mm:.1f} L 0 {h_mm:.1f} Z"
    )
    side_svg = f"M 0 0 L {side_w:.1f} 0 L {side_w * 0.88:.1f} {h_mm * 0.45:.1f} L {side_w:.1f} {h_mm:.1f} L 0 {h_mm:.1f} Z"
    back_svg = f"M 0 0 L {back_w:.1f} 0 L {back_w * 0.92:.1f} {h_mm * 0.45:.1f} L {back_w:.1f} {h_mm:.1f} L 0 {h_mm:.1f} Z"
    sleeve_len_mm = max(h_mm * 0.95, 560.0)
    sleeve_w_mm = max(bust_e * 0.21, 145.0)
    sleeve_svg = f"M 0 0 Q {sleeve_w_mm * 0.5:.1f} {-28:.1f}, {sleeve_w_mm:.1f} 0 L {sleeve_w_mm * 0.72:.1f} {sleeve_len_mm:.1f} L {sleeve_w_mm * 0.28:.1f} {sleeve_len_mm:.1f} Z"

    return [
        _panel_record("BF", "Blazer Front + Waist Shaping (x2)", "fitted_blazer", max(front_w, hip_e * 0.27), h_mm, seam_allowance_cm, {"self_fabric": 2, "lining": 2, "interfacing": 2}, front_svg, {"waist_suppression_cm": round(waist_supp_mm / 10, 1)}),
        _panel_record("BS", "Blazer Side Panel (x2)", "fitted_blazer", side_w, h_mm, seam_allowance_cm, {"self_fabric": 2, "lining": 2}, side_svg),
        _panel_record("BB", "Blazer Center Back (x2)", "fitted_blazer", back_w, h_mm, seam_allowance_cm, {"self_fabric": 2, "lining": 2}, back_svg),
        _panel_record("SL", "Two-Piece Sleeve Block (x2)", "fitted_blazer", sleeve_w_mm, sleeve_len_mm, seam_allowance_cm, {"self_fabric": 2, "lining": 2}, sleeve_svg),
    ]


# תאימות לאחור אם קוד חיצוני קורא לשמות הישנים
def build_balloon_skirt_panel(**kwargs) -> dict:
    return build_balloon_skirt_panels(**kwargs)[0]


def build_corset_panel(**kwargs) -> dict:
    return build_corset_panels(**kwargs)[0]


def build_fitted_blazer_panel(**kwargs) -> dict:
    return build_fitted_blazer_panels(**kwargs)[0]
