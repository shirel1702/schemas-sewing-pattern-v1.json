import inspect
import json
from pathlib import Path
import block_skirt

DEFAULT_CONFIG = {
    "title": "Custom Circle Skirt",
    "measurements": {
        "waist_cm": 70.0,
        "hip_cm": 90.0,
        "skirt_length_cm": 55.0,
        "ease_cm": 0.0,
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
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> None:
    cfg = load_config()
    m = cfg["measurements"]
    c = cfg["construction"]

    fn = getattr(block_skirt, "build_circle_skirt_panel", None)
    if callable(fn):
        sig = inspect.signature(fn)
        kwargs = {}
        mapping = {
            "waist_cm": m["waist_cm"] + m.get("ease_cm", 0.0),
            "hip_cm": m["hip_cm"],
            "length_cm": m["skirt_length_cm"],
            "skirt_length_cm": m["skirt_length_cm"],
            "seam_allowance_cm": c["seam_allowance_cm"],
            "panel_count": c["panel_count"],
        }
        for k, v in mapping.items():
            if k in sig.parameters:
                kwargs[k] = v
        panel = fn(**kwargs) if kwargs else fn()
    else:
        panel = {"panel_id": "P1", "name": "Circle Skirt", "geometry": {}}

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    payload = {
        "title": cfg.get("title", "Circle Skirt"),
        "measurements": m,
        "construction": c,
        "panels": [panel] if isinstance(panel, dict) else panel,
    }
    (output_dir / "pattern.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
