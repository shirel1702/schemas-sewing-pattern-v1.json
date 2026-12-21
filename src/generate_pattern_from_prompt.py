import base64
import json
import mimetypes
import os
import re
import sys
import urllib.request
from pathlib import Path

MEASUREMENTS_JSON = Path("config/measurements.json")
OUTPUT_JSON = Path("output/pattern.json")
IMAGE_CANDIDATES = [
    Path("input/reference.jpg"),
    Path("input/reference.jpeg"),
    Path("input/reference.png"),
    Path("input/reference.webp"),
]

SYSTEM_INSTRUCTION = """You are a garment pattern drafting planner.
Return ONLY valid JSON (no markdown fences, no commentary) matching this exact schema:
{
  "title": "Hebrew or short garment title",
  "measurements": {
    "bust_cm": 81,
    "waist_cm": 70,
    "hip_cm": 90,
    "length_cm": 58,
    "ease_cm": 6.0
  },
  "construction": {
    "seam_allowance_cm": 1.5,
    "has_lining": true,
    "has_waist_dart": false
  },
  "parts": [
    {
      "id": "snake_case_id",
      "label_he": "שם חלק בעברית",
      "fabric_qty": "x2",
      "lining_qty": "x2",
      "interfacing": "תיאור פליזלין/הקשחה",
      "seam_allowance_cm": 1.5,
      "fold_edge": null,
      "grain_axis": "vertical",
      "outline": [[0.0, 0.0], [24.0, 0.0], [24.0, 56.0], [0.0, 56.0], [0.0, 0.0]],
      "notches": [
        {"pt": [0.0, 28.0], "label": "פיק אמצע", "count": 1, "side": "left"}
      ],
      "darts": [],
      "grainline": {"x": 12.0, "y_start": 16.0, "y_end": 42.0}
    }
  ]
}
Rules:
- Every part outline MUST be closed (first point == last point), >= 4 points, positive area in cm.
- Every notch pt MUST lie on or within 0.5 cm of the outline.
- fold_edge must be null, "left", "right", "bottom", or "top".
- grainline y_end must be > y_start.
- Scale proportions realistically to the provided measurements.
"""


def load_measurements() -> dict:
    if MEASUREMENTS_JSON.exists():
        cfg = json.loads(MEASUREMENTS_JSON.read_text(encoding="utf-8"))
        return {
            "title": cfg.get("title") or cfg.get("prompt") or "גזרה מותאמת",
            "prompt": cfg.get("prompt") or cfg.get("title") or "גזרה נקייה עם שרוולים",
            "measurements": cfg.get("measurements")
            or {"bust_cm": 81, "waist_cm": 70, "hip_cm": 90, "length_cm": 58, "ease_cm": 6.0},
            "construction": cfg.get("construction")
            or {"seam_allowance_cm": 1.5, "has_lining": True, "has_waist_dart": False},
        }
    return {
        "title": "גזרה מותאמת",
        "prompt": os.environ.get("PATTERN_PROMPT", "גזרה נקייה עם שרוולים"),
        "measurements": {"bust_cm": 81, "waist_cm": 70, "hip_cm": 90, "length_cm": 58, "ease_cm": 6.0},
        "construction": {"seam_allowance_cm": 1.5, "has_lining": True, "has_waist_dart": False},
    }


def find_image_path() -> Path | None:
    env_path = os.environ.get("PATTERN_IMAGE_PATH", "").strip()
    if env_path:
        p = Path(env_path)
        if p.exists():
            return p
    for cand in IMAGE_CANDIDATES:
        if cand.exists():
            return cand
    return None


def extract_json_object(text: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if not match:
            raise
        return json.loads(match.group(0))


def call_gemini(
    api_key: str,
    prompt_text: str,
    measurements: dict,
    construction: dict,
    image_path: Path | None,
) -> dict:
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        f":generateContent?key={api_key}"
    )

    user_parts: list[dict] = []
    if image_path is not None:
        mime_type, _ = mimetypes.guess_type(str(image_path))
        mime_type = mime_type or "image/jpeg"
        b64_data = base64.b64encode(image_path.read_bytes()).decode("ascii")
        user_parts.append({"inline_data": {"mime_type": mime_type, "data": b64_data}})

    user_parts.append(
        {
            "text": (
                f"Garment description: {prompt_text}\n"
                f"Measurements (cm): {json.dumps(measurements, ensure_ascii=False)}\n"
                f"Construction defaults: {json.dumps(construction, ensure_ascii=False)}"
            )
        }
    )

    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": user_parts}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    candidates = body.get("candidates") or []
    parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
    text = "".join(p.get("text", "") for p in parts if "text" in p)
    if not text:
        raise RuntimeError("Gemini returned empty response")
    return extract_json_object(text)


def main() -> int:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY is not set", file=sys.stderr)
        return 1

    base = load_measurements()
    prompt_text = os.environ.get("PATTERN_PROMPT", "").strip() or base["prompt"]
    image_path = find_image_path()

    data = call_gemini(
        api_key=api_key,
        prompt_text=prompt_text,
        measurements=base["measurements"],
        construction=base["construction"],
        image_path=image_path,
    )

    data.setdefault("measurements", base["measurements"])
    data.setdefault("construction", base["construction"])
    if not data.get("parts"):
        raise RuntimeError("Gemini JSON did not include non-empty 'parts'")

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"GENERATED: {OUTPUT_JSON} ({len(data['parts'])} parts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
