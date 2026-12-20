import inspect
import json
import os
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import block_skirt

try:
    import block_garments
except Exception as exc:
    print(f"Warning: block_garments import failed: {exc}")
    block_garments = None

try:
    from pattern_interpreter import interpret_request
except Exception as exc:
    print(f"Warning: pattern_interpreter import failed: {exc}")
    interpret_request = None

try:
    from shopping_and_steps import build_shopping_list, build_sewing_steps
except Exception as exc:
    print(f"Warning: shopping_and_steps import failed: {exc}")
    build_shopping_list = None
    build_sewing_steps = None


def load_config(path: str = "config/measurements.json") -> dict:
    p = Path(path)
    if not p.exists():
        return {
            "title": "Custom Garment",
            "garment_type": "circle_skirt",
            "measurements": {},
            "construction": {"seam_allowance_cm": 1.5, "panel_count": 4, "has_lining": True},
        }
    loaded = json.loads(p.read_text(encoding="utf-8"))
    return {
        "title": loaded.get("title", "Custom Garment"),
        "garment_type": loaded.get("garment_type", "custom"),
        "prompt": loaded.get("prompt", ""),
        "measurements": loaded.get("measurements", {}),
        "construction": loaded.get("construction", {}),
    }


def _num(d: dict, keys: list[str], default: float = 0.0) -> float:
    for k in keys:
        if k in d and d[k] is not None:
            return float(d[k])
    return default


def _normalize_panels(res) -> list[dict]:
    if isinstance(res, list):
        return res
    if isinstance(res, dict):
        return [res]
    return []


def _build_block_panels(block_key: str, m: dict, c: dict, title: str) -> list[dict]:
    bust = _num(m, ["bust_cm", "chest_cm"], 0.0)
    ease = _num(m, ["ease_cm"], 0.0)
    waist = _num(m, ["waist_cm"], 0.0) + ease
    hip = _num(m, ["hip_cm"], 0.0)
    length = _num(m, ["length_cm", "skirt_length_cm", "garment_length_cm"], 55.0)
    sa = _num(c, ["seam_allowance_cm"], 1.5)
    panel_count = max(int(_num(c, ["panel_count"], 4)), 1)

    if block_garments is not None:
        if block_key in ("fitted_blazer", "bomber_jacket"):
            fn = getattr(block_garments, "build_fitted_blazer_panels", None) or getattr(
                block_garments, "build_fitted_blazer_panel", None
            )
            if callable(fn):
                return _normalize_panels(
                    fn(
                        bust_cm=bust or waist or hip,
                        waist_cm=waist or bust or hip,
                        hip_cm=hip or waist or bust,
                        length_cm=length,
                        seam_allowance_cm=sa,
                        panel_count=panel_count,
                        ease_cm=ease if ease else 4.0,
                    )
                )
        if block_key in ("corset_panel", "swimwear"):
            fn = getattr(block_garments, "build_corset_panels", None) or getattr(
                block_garments, "build_corset_panel", None
            )
            if callable(fn):
                return _normalize_panels(
                    fn(
                        waist_cm=waist or bust or hip,
                        hip_cm=hip or waist or bust,
                        length_cm=length,
                        seam_allowance_cm=sa,
                        panel_count=panel_count,
                        bust_cm=bust or waist or hip,
                    )
                )
        if block_key == "balloon_skirt":
            fn = getattr(block_garments, "build_balloon_skirt_panels", None) or getattr(
                block_garments, "build_balloon_skirt_panel", None
            )
            if callable(fn):
                return _normalize_panels(
                    fn(
                        waist_cm=waist or hip or bust,
                        hip_cm=hip or waist or bust,
                        length_cm=length,
                        seam_allowance_cm=sa,
                        panel_count=panel_count,
                        puff_factor=_num(m, ["puff_factor"], 1.35),
                    )
                )

    fn = getattr(block_skirt, "build_circle_skirt_panel", None) if block_skirt else None
    if callable(fn):
        sig = inspect.signature(fn)
        kwargs = {}
        mapping = {
            "waist_cm": waist,
            "hip_cm": hip,
            "length_cm": length,
            "skirt_length_cm": length,
            "seam_allowance_cm": sa,
            "panel_count": panel_count,
        }
        for k, v in mapping.items():
            if k in sig.parameters:
                kwargs[k] = v
        panel = fn(**kwargs) if kwargs else fn()
        return _normalize_panels(panel)

    return [{"panel_id": "P1", "name": title, "geometry": {}}]


def _build_extra_panels(extras: list[str], m: dict, c: dict) -> list[dict]:
    sa = max(_num(c, ["seam_allowance_cm"], 1.5), 0.0)
    bust = max(_num(m, ["bust_cm", "chest_cm"], 0.0), 0.0)
    waist = max(_num(m, ["waist_cm"], 0.0), 0.0)
    hip = max(_num(m, ["hip_cm"], 0.0), 0.0)
    ref_circ = max(bust, waist, hip, 45.0)
    length = max(_num(m, ["length_cm", "skirt_length_cm", "garment_length_cm"], 55.0), 15.0)
    panel_count = max(int(_num(c, ["panel_count"], 4)), 1)

    collar_w_mm = max(ref_circ * 0.56, 220.0) * 10.0
    sleeve_w_mm = max(ref_circ * 0.22, 110.0) * 10.0
    sleeve_h_mm = max(length * 0.95, 240.0) * 10.0
    facing_h_mm = max(length, 220.0) * 10.0
    waistband_w_mm = max((waist if waist > 0 else ref_circ * 0.85) + 3.0, 35.0) * 10.0

    specs = {
        "collar": ("COL", "Collar Block (x2)", collar_w_mm, 95.0, {"self_fabric": 2, "interfacing": 1}),
        "bomber_collar": ("BCOL", "Rib/Stand Bomber Collar (x2)", collar_w_mm * 1.03, 85.0, {"rib_knit": 1, "interfacing": 1}),
        "sleeve": ("SLV", "Sleeve Block (x2)", sleeve_w_mm, sleeve_h_mm, {"self_fabric": 2, "lining": 2}),
        "rib_cuff_band": ("CUFF", "Ribbed Cuff Band (x2)", max(ref_circ * 0.16, 120.0), 75.0, {"rib_knit": 2}),
        "front_facing": ("FFAC", "Front Facing / Lapel (x2)", max(ref_circ * 0.12, 85.0), facing_h_mm, {"self_fabric": 2, "interfacing": 2}),
        "bodice_facing": ("BFAC", "Bodice / Strapless Facing (x2)", max(ref_circ * 0.52, 220.0), 120.0, {"self_fabric": 2, "interfacing": 2}),
        "bust_facing": ("BUSTF", "Bust Facing / Cup Strip (x2)", max(ref_circ * 0.48, 200.0), 95.0, {"self_fabric": 2, "interfacing": 2}),
        "crinoline_facing": ("CRIN", "Crinoline / Horsehair Hem Guard", max((hip if hip > 0 else ref_circ) * 1.2, 360.0), 80.0, {"crinoline": 1}),
        "back_vent_facing": ("VENT", "Back Vent Facing", 110.0, 180.0, {"self_fabric": 1, "interfacing": 1}),
        "hem_facing": ("HFAC", "Hem Facing Strip", max((hip if hip > 0 else ref_circ) * 1.1, 350.0), 65.0, {"self_fabric": 1, "interfacing": 1}),
        "waistband": ("WB", "Contoured Waistband", waistband_w_mm, 80.0, {"self_fabric": 1, "interfacing": 1}),
        "placket_guard": ("PLK", "Zip / Placket Guard Strip", 65.0, facing_h_mm, {"self_fabric": 1, "interfacing": 1}),
        "bias_binding": ("BIAS", "Bias Binding Strip (45 deg)", max(ref_circ * 1.4, 500.0), 40.0, {"bias_tape": 1}),
        "interfacing": ("INT", "Fusible Interfacing / Buckram Map", max(ref_circ * 0.52, 240.0), max(length * 0.6, 180.0), {"interfacing": 1}),
        "lining": ("LIN", "Full Lining Block", max(ref_circ * 0.56, 260.0), max(length * 0.92, 220.0), {"lining": panel_count}),
        "swim_lining": ("SWLIN", "Swimwear Lining Set", max(ref_circ * 0.5, 220.0), max(length * 0.7, 180.0), {"swim_lining": 2}),
        "boning_channels": ("BON", "Boning Channel Guide", max(ref_circ * 0.5, 220.0), max(length * 0.5, 160.0), {"boning_tape": panel_count + 1}),
        "elastic_spec": ("ELAS", "Elastic / Edge Tension Guide", waistband_w_mm * 0.88, 35.0, {"elastic": 1}),
    }

    panels: list[dict] = []
    for extra in extras:
        spec = specs.get(extra)
        if not spec:
            continue
        pid, name, w_mm, h_mm, cuts = spec
        panels.append(
            {
                "panel_id": pid,
                "name": name,
                "garment_type": extra,
                "cut_quantities": cuts,
                "seam_allowance": {"default_value": sa},
                "geometry": {
                    "width_mm": round(float(w_mm), 1),
                    "height_mm": round(float(h_mm), 1),
                    "stitch_line_svg_path": f"M 0 0 L {w_mm:.1f} 0 L {w_mm:.1f} {h_mm:.1f} L 0 {h_mm:.1f} Z",
                },
            }
        )
    return panels


def build_panels(cfg: dict, interpreted: dict) -> list[dict]:
    garment_type = interpreted.get("garment_type", cfg.get("garment_type", "custom"))
    blocks = interpreted.get("blocks") or [garment_type]
    extras = interpreted.get("extras") or []
    m = interpreted.get("measurements", cfg.get("measurements", {}))
    c = interpreted.get("construction", cfg.get("construction", {}))
    title = cfg.get("title", "Custom Garment")

    panels: list[dict] = []
    seen_ids: set[str] = set()
    for blk in blocks:
        for p in _build_block_panels(blk, m, c, title):
            pid = p.get("panel_id", f"P{len(panels)+1}")
            if pid not in seen_ids:
                seen_ids.add(pid)
                panels.append(p)

    for p in _build_extra_panels(extras, m, c):
        pid = p.get("panel_id", f"E{len(panels)+1}")
        if pid not in seen_ids:
            seen_ids.add(pid)
            panels.append(p)

    return panels


def main() -> None:
    cfg = load_config()
    prompt = os.environ.get("GARMENT_PROMPT", "").strip() or str(cfg.get("prompt", "")).strip()

    if interpret_request:
        interpreted = interpret_request(
            prompt,
            fallback_type=str(cfg.get("garment_type", "circle_skirt")),
            current_cfg=cfg,
        )
    else:
        interpreted = {
            "title": cfg.get("title", "Custom Pattern"),
            "garment_type": cfg.get("garment_type", "custom"),
            "blocks": [cfg.get("garment_type", "custom")],
            "extras": [],
            "fabrics": [],
            "measurements": cfg.get("measurements", {}),
            "construction": cfg.get("construction", {}),
        }

    garment_type = interpreted["garment_type"]
    m = interpreted["measurements"]
    c = interpreted["construction"]
    panels = build_panels(cfg, interpreted)

    shopping_list = build_shopping_list(garment_type, m, c) if build_shopping_list else []
    sewing_steps = build_sewing_steps(garment_type, m, c) if build_sewing_steps else []

    ref_circ = max(
        _num(m, ["bust_cm", "chest_cm"], 0.0),
        _num(m, ["waist_cm"], 0.0),
        _num(m, ["hip_cm"], 0.0),
        1.0,
    )
    grading_meta = {
        "reference_circumference_cm": round(ref_circ, 1),
        "panel_count_resolved": len(panels),
        "blocks_used": interpreted.get("blocks", []),
        "extras_used": interpreted.get("extras", []),
        "fabrics_detected": interpreted.get("fabrics", []),
    }

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    payload = {
        "title": interpreted.get("title") or cfg.get("title", "Custom Pattern"),
        "prompt": prompt,
        "garment_type": garment_type,
        "blocks": interpreted.get("blocks", []),
        "extras": interpreted.get("extras", []),
        "fabrics": interpreted.get("fabrics", []),
        "grading_meta": grading_meta,
        "measurements": m,
        "construction": c,
        "shopping_list": shopping_list,
        "sewing_steps": sewing_steps,
        "panels": panels,
    }
    (output_dir / "pattern.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
