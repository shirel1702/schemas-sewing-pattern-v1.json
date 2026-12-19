import inspect
import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

try:
    import block_skirt
except ImportError:
    block_skirt = None

try:
    import block_garments
except ImportError:
    block_garments = None

DEFAULT_CONFIG = {
    "title": "Custom Circle Skirt",
    "garment_type": "circle_skirt",
    "measurements": {
        "bust_cm": 75.0,
        "waist_cm": 70.0,
        "hip_cm": 90.0,
        "skirt_length_cm": 55.0,
        "ease_cm": 0.0,
        "puff_factor": 1.35,
    },
    "construction": {
        "seam_allowance_cm": 1.5,
        "panel_count": 4,
        "has_lining": True,
    },
}


def load_config(path: str = "config/measurements.json") -> dict:
    p = Path(path)
    if not p.exists():
        return DEFAULT_CONFIG
    loaded = json.loads(p.read_text(encoding="utf-8"))
    merged_m = {**DEFAULT_CONFIG["measurements"], **loaded.get("measurements", {})}
    merged_c = {**DEFAULT_CONFIG["construction"], **loaded.get("construction", {})}
    return {
        "title": loaded.get("title", DEFAULT_CONFIG["title"]),
        "garment_type": loaded.get("garment_type", "circle_skirt"),
        "measurements": merged_m,
        "construction": merged_c,
    }


def build_panels(cfg: dict) -> list[dict]:
    garment_type = cfg.get("garment_type", "circle_skirt")
    m = cfg["measurements"]
    c = cfg["construction"]
    waist = float(m["waist_cm"]) + float(m.get("ease_cm", 0.0))
    hip = float(m["hip_cm"])
    length = float(m["skirt_length_cm"])
    sa = float(c["seam_allowance_cm"])
    panel_count = int(c["panel_count"])

    if garment_type == "balloon_skirt" and block_garments is not None:
        panel = block_garments.build_balloon_skirt_panel(
            waist_cm=waist,
            hip_cm=hip,
            length_cm=length,
            seam_allowance_cm=sa,
            panel_count=panel_count,
            puff_factor=float(m.get("puff_factor", 1.35)),
        )
        return [panel]

    if garment_type == "corset_panel" and block_garments is not None:
        panel = block_garments.build_corset_panel(
            waist_cm=waist,
            hip_cm=hip,
            length_cm=length,
            seam_allowance_cm=sa,
            panel_count=panel_count,
            bust_cm=float(m.get("bust_cm", 75.0)),
        )
        return [panel]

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
    else:
        panel = {"panel_id": "P1", "name": "Circle Skirt", "geometry": {}}

    return [panel] if isinstance(panel, dict) else panel


def main() -> None:
    cfg = load_config()
    m = cfg["measurements"]
    c = cfg["construction"]
    panels = build_panels(cfg)

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    payload = {
        "title": cfg.get("title", "Custom Pattern"),
        "garment_type": cfg.get("garment_type", "circle_skirt"),
        "measurements": m,
        "construction": c,
        "panels": panels,
    }
    (output_dir / "pattern.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
