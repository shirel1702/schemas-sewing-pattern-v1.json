import math


def build_balloon_skirt_panel(
    waist_cm: float,
    hip_cm: float,
    length_cm: float,
    seam_allowance_cm: float = 1.5,
    panel_count: int = 4,
    puff_factor: float = 1.35,
) -> dict:
    panels = max(int(panel_count), 1)
    panel_waist = float(waist_cm) / panels
    panel_hip = (float(hip_cm) * float(puff_factor)) / panels
    r_in_mm = max((panel_waist * 10.0) / (math.pi / 2.0), 20.0)
    r_out_mm = r_in_mm + float(length_cm) * 10.0

    return {
        "panel_id": "BS1",
        "name": "Balloon Skirt Panel (Gathered Hem)",
        "garment_type": "balloon_skirt",
        "cut_quantities": {"self_fabric": panels, "lining": panels},
        "seam_allowance": {"default_value": float(seam_allowance_cm)},
        "geometry": {
            "stitch_line_svg_path": (
                f"M 0 0 A {r_in_mm:.1f} {r_in_mm:.1f} 0 0 1 {r_in_mm:.1f} 0 "
                f"M 0 0 A {r_out_mm:.1f} {r_out_mm:.1f} 0 0 1 {r_out_mm:.1f} 0"
            ),
            "hip_puff_width_cm": round(panel_hip, 1),
            "hem_gather_ratio": float(puff_factor),
        },
    }


def build_corset_panel(
    waist_cm: float,
    hip_cm: float,
    length_cm: float,
    seam_allowance_cm: float = 1.5,
    panel_count: int = 6,
    bust_cm: float = 75.0,
) -> dict:
    panels = max(int(panel_count), 4)
    w_seg = float(waist_cm) / panels
    h_seg = float(hip_cm) / panels
    b_seg = float(bust_cm) / panels
    height_mm = max(float(length_cm), 18.0) * 10.0

    return {
        "panel_id": "CP1",
        "name": f"Corset Princess Panel ({panels}-panel block)",
        "garment_type": "corset_panel",
        "cut_quantities": {"self_fabric": panels, "lining_buckram": panels},
        "seam_allowance": {"default_value": float(seam_allowance_cm)},
        "geometry": {
            "stitch_line_svg_path": (
                f"M 0 0 L {(w_seg * 10):.1f} 0 "
                f"L {(h_seg * 10):.1f} {(height_mm * 0.5):.1f} "
                f"L {(b_seg * 10):.1f} {height_mm:.1f}"
            ),
            "bust_segment_cm": round(b_seg, 1),
            "waist_segment_cm": round(w_seg, 1),
            "hip_segment_cm": round(h_seg, 1),
        },
    }


def build_fitted_blazer_panel(
    bust_cm: float,
    waist_cm: float,
    hip_cm: float,
    length_cm: float,
    seam_allowance_cm: float = 1.5,
    panel_count: int = 6,
    ease_cm: float = 4.0,
) -> dict:
    panels = max(int(panel_count), 4)
    b_seg = (float(bust_cm) + float(ease_cm)) / panels
    w_seg = (float(waist_cm) + float(ease_cm) * 0.5) / panels
    h_seg = (float(hip_cm) + float(ease_cm)) / panels
    height_mm = max(float(length_cm), 50.0) * 10.0

    return {
        "panel_id": "FB1",
        "name": f"Fitted Blazer Waist-Shaped Panel ({panels}-panel block)",
        "garment_type": "fitted_blazer",
        "cut_quantities": {"self_fabric": panels, "lining": panels, "interfacing": max(panels // 2, 2)},
        "seam_allowance": {"default_value": float(seam_allowance_cm)},
        "geometry": {
            "stitch_line_svg_path": (
                f"M 0 0 L {(h_seg * 10):.1f} 0 "
                f"L {(w_seg * 10):.1f} {(height_mm * 0.45):.1f} "
                f"L {(b_seg * 10):.1f} {height_mm:.1f}"
            ),
            "bust_segment_cm": round(b_seg, 1),
            "waist_segment_cm": round(w_seg, 1),
            "hip_segment_cm": round(h_seg, 1),
            "waist_suppression_cm": round(max(b_seg - w_seg, 0.0), 1),
        },
    }
