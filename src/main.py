import inspect
import json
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


def build_panels(cfg: dict) -> list[dict]:
    garment_type = str(cfg.get("garment_type", "custom")).lower()
    m = cfg.get("measurements", {})
    c = cfg.get("construction", {})

    bust = _num(m, ["bust_cm", "chest_cm"], 0.0)
    waist = _num(m, ["waist_cm"], 0.0) + _num(m, ["ease_cm"], 0.0)
    hip = _num(m, ["hip_cm"], 0.0)
    length = _num(m, ["length_cm", "skirt_length_cm", "garment_length_cm"], 55.0)
    sa = _num(c, ["seam_allowance_cm"], 1.5)
    panel_count = max(int(_num(c, ["panel_count"], 4)), 1)

    if block_garments is not None:
        if "blazer" in garment_type or "jacket" in garment_type:
            fn = getattr(block_garments, "build_fitted_blazer_panels", None) or getattr(
                block_garments, "build_fitted_blazer_panel", None
            )
            if callable(fn):
                return _normalize_panels(
                    fn(
                        bust_cm=bust or waist,
                        waist_cm=waist,
                        hip_cm=hip or waist,
                        length_cm=length,
                        seam_allowance_cm=sa,
                        panel_count=panel_count,
                        ease_cm=_num(m, ["ease_cm"], 4.0),
                    )
                )
        if "corset" in garment_type or "bustier" in garment_type:
            fn = getattr(block_garments, "build_corset_panels", None) or getattr(
                block_garments, "build_corset_panel", None
            )
            if callable(fn):
                return _normalize_panels(
                    fn(
                        waist_cm=waist,
                        hip_cm=hip or waist,
                        length_cm=length,
                        seam_allowance_cm=sa,
                        panel_count=panel_count,
                        bust_cm=bust or waist,
                    )
                )
        if "balloon" in garment_type or "puff" in garment_type:
            fn = getattr(block_garments, "build_balloon_skirt_panels", None) or getattr(
                block_garments, "build_balloon_skirt_panel", None
            )
            if callable(fn):
                return _normalize_panels(
                    fn(
                        waist_cm=waist,
                        hip_cm=hip or waist,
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

    return [{"panel_id": "P1", "name": cfg.get("title", "Custom Panel"), "geometry": {}}]


def main() -> None:
    cfg = load_config()
    garment_type = cfg.get("garment_type", "custom")
    m = cfg.get("measurements", {})
    c = cfg.get("construction", {})
    panels = build_panels(cfg)

    shopping_list = build_shopping_list(garment_type, m, c) if build_shopping_list else []
    sewing_steps = build_sewing_steps(garment_type, m, c) if build_sewing_steps else []

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    payload = {
        "title": cfg.get("title", "Custom Pattern"),
        "garment_type": garment_type,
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
