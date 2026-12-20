import base64
import json
import os
import urllib.request
from pathlib import Path

ALLOWED_GARMENTS = ["circle_skirt", "balloon_skirt", "corset_panel", "fitted_blazer"]


def _encode_image(image_path: str | None) -> dict | None:
    if not image_path:
        return None
    p = Path(image_path)
    if not p.exists():
        return None
    suffix = p.suffix.lower()
    mime = "image/jpeg" if suffix in {".jpg", ".jpeg"} else "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return {"inline_data": {"mime_type": mime, "data": b64}}


def generate_config_from_prompt(
    prompt_text: str,
    base_config_path: str = "config/measurements.json",
    image_path: str | None = None,
    model: str = "gemini-2.5-flash",
) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    base_cfg = json.loads(Path(base_config_path).read_text(encoding="utf-8"))

    system_instruction = (
        "You are a pattern-making intake parser. Map the user's garment description "
        "and optional image into a valid config JSON matching the existing schema. "
        "Keep existing measurements unless the user explicitly specifies new numbers. "
        f"garment_type must be one of: {', '.join(ALLOWED_GARMENTS)}."
    )

    parts: list[dict] = [
        {"text": f"{system_instruction}\n\nBase config:\n{json.dumps(base_cfg)}\n\nRequest:\n{prompt_text}"}
    ]
    img_part = _encode_image(image_path)
    if img_part:
        parts.append(img_part)

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "garment_type": {"type": "STRING", "enum": ALLOWED_GARMENTS},
                    "measurements": {
                        "type": "OBJECT",
                        "properties": {
                            "bust_cm": {"type": "NUMBER"},
                            "waist_cm": {"type": "NUMBER"},
                            "hip_cm": {"type": "NUMBER"},
                            "skirt_length_cm": {"type": "NUMBER"},
                            "ease_cm": {"type": "NUMBER"},
                            "puff_factor": {"type": "NUMBER"},
                        },
                        "required": ["bust_cm", "waist_cm", "hip_cm", "skirt_length_cm"],
                    },
                    "construction": {
                        "type": "OBJECT",
                        "properties": {
                            "seam_allowance_cm": {"type": "NUMBER"},
                            "panel_count": {"type": "INTEGER"},
                            "has_lining": {"type": "BOOLEAN"},
                        },
                        "required": ["seam_allowance_cm", "panel_count", "has_lining"],
                    },
                },
                "required": ["title", "garment_type", "measurements", "construction"],
            },
        },
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    text = raw["candidates"][0]["content"]["parts"][0]["text"]
    parsed = json.loads(text)
    merged = {
        "title": parsed.get("title", base_cfg.get("title", "Custom Pattern")),
        "garment_type": parsed.get("garment_type", base_cfg.get("garment_type", "circle_skirt")),
        "measurements": {**base_cfg.get("measurements", {}), **parsed.get("measurements", {})},
        "construction": {**base_cfg.get("construction", {}), **parsed.get("construction", {})},
    }
    return merged


if __name__ == "__main__":
    prompt = os.environ.get("GARMENT_PROMPT", "").strip()
    img = os.environ.get("GARMENT_IMAGE", "").strip() or None
    if not prompt:
        raise SystemExit("Set GARMENT_PROMPT to generate config from description.")
    updated = generate_config_from_prompt(prompt, image_path=img)
    Path("config/measurements.json").write_text(
        json.dumps(updated, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
