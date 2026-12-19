import math

def build_circle_skirt_panel(waist_cm: float, length_cm: float, sa_cm: float = 1.5, fraction: float = 0.25):
    w_mm = waist_cm * 10
    l_mm = length_cm * 10
    sa_mm = sa_cm * 10

    r_in = w_mm / (2 * math.pi * fraction)
    r_out = r_in + l_mm
    angle = 2 * math.pi * fraction

    x1, y1 = r_in, 0
    x2, y2 = r_in * math.cos(angle), r_in * math.sin(angle)
    x3, y3 = r_out * math.cos(angle), r_out * math.sin(angle)
    x4, y4 = r_out, 0

    stitch_path = (
        f"M {x1:.2f} {y1:.2f} "
        f"A {r_in:.2f} {r_in:.2f} 0 0 1 {x2:.2f} {y2:.2f} "
        f"L {x3:.2f} {y3:.2f} "
        f"A {r_out:.2f} {r_out:.2f} 0 0 0 {x4:.2f} {y4:.2f} Z"
    )

    r_in_cut = max(1.0, r_in - sa_mm)
    r_out_cut = r_out + sa_mm
    cut_path = (
        f"M {r_in_cut:.2f} {-sa_mm:.2f} "
        f"A {r_in_cut:.2f} {r_in_cut:.2f} 0 0 1 {r_in_cut*math.cos(angle):.2f} {r_in_cut*math.sin(angle):.2f} "
        f"L {r_out_cut*math.cos(angle):.2f} {r_out_cut*math.sin(angle):.2f} "
        f"A {r_out_cut:.2f} {r_out_cut:.2f} 0 0 0 {r_out_cut:.2f} {sa_mm:.2f} Z"
    )

    return {
        "panel_id": "SKIRT_QTR",
        "name": "רבע חצאית פעמון",
        "role": "center_front",
        "cut_quantities": {"self_fabric": 4, "lining": 4, "interfacing": 0},
        "seam_allowance": {"default_value": sa_cm},
        "geometry": {
            "cut_line_svg_path": cut_path,
            "stitch_line_svg_path": stitch_path,
            "grainline": {"start": {"x": 20, "y": 20}, "end": {"x": 20, "y": 120}, "angle_deg": 90},
            "notches": []
        }
    }