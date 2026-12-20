from __future__ import annotations

import re


BLOCK_LIBRARY: dict[str, dict] = {
    "fitted_blazer": {
        "blocks": ["fitted_blazer"],
        "extras": ["collar", "sleeve", "front_facing", "lining", "interfacing"],
        "ease_cm": 4.0,
        "seam_allowance_cm": 1.5,
        "panel_count": 6,
        "has_lining": True,
    },
    "bomber_jacket": {
        "blocks": ["fitted_blazer"],
        "extras": ["bomber_collar", "sleeve", "rib_cuff_band", "front_facing", "lining", "interfacing"],
        "ease_cm": 6.0,
        "seam_allowance_cm": 1.5,
        "panel_count": 6,
        "has_lining": True,
    },
    "corset_panel": {
        "blocks": ["corset_panel"],
        "extras": ["boning_channels", "bust_facing", "lining", "interfacing"],
        "ease_cm": -2.0,
        "seam_allowance_cm": 1.2,
        "panel_count": 6,
        "has_lining": True,
    },
    "evening_gown": {
        "blocks": ["corset_panel", "circle_skirt"],
        "extras": ["bodice_facing", "lining", "interfacing"],
        "ease_cm": 1.0,
        "seam_allowance_cm": 1.5,
        "panel_count": 6,
        "has_lining": True,
    },
    "bridal_gown": {
        "blocks": ["corset_panel", "balloon_skirt"],
        "extras": ["bodice_facing", "crinoline_facing", "lining", "interfacing"],
        "ease_cm": 0.0,
        "seam_allowance_cm": 1.5,
        "panel_count": 8,
        "has_lining": True,
    },
    "balloon_skirt": {
        "blocks": ["balloon_skirt"],
        "extras": ["waistband", "lining"],
        "ease_cm": 1.0,
        "seam_allowance_cm": 1.5,
        "panel_count": 4,
        "has_lining": True,
    },
    "circle_skirt": {
        "blocks": ["circle_skirt"],
        "extras": ["waistband", "hem_facing"],
        "ease_cm": 1.0,
        "seam_allowance_cm": 1.5,
        "panel_count": 4,
        "has_lining": False,
    },
    "pencil_skirt": {
        "blocks": ["circle_skirt"],
        "extras": ["waistband", "back_vent_facing", "lining", "interfacing"],
        "ease_cm": 2.0,
        "seam_allowance_cm": 1.5,
        "panel_count": 4,
        "has_lining": True,
    },
    "swimwear": {
        "blocks": ["corset_panel"],
        "extras": ["swim_lining", "elastic_spec"],
        "ease_cm": -4.0,
        "seam_allowance_cm": 0.7,
        "panel_count": 4,
        "has_lining": True,
    },
}

KEYWORD_RULES: list[tuple[list[str], str]] = [
    (["כלה", "שמלת כלה", "bridal", "wedding"], "bridal_gown"),
    (["ערב", "שמלת ערב", "evening", "gown", "strapless", "סטרפלס"], "evening_gown"),
    (["בומבר", "bomber", "blouson"], "bomber_jacket"),
    (["בלייזר", "ז'קט", "ג'קט", "blazer", "jacket"], "fitted_blazer"),
    (["מחוך", "corset", "bustier"], "corset_panel"),
    (["בלון", "balloon", "puff"], "balloon_skirt"),
    (["בגד ים", "swim", "bikini"], "swimwear"),
    (["עפרון", "pencil"], "pencil_skirt"),
    (["פעמון", "circle", "חצאית"], "circle_skirt"),
]


def _add_extra(extras: list[str], item: str) -> None:
    if item not in extras:
        extras.append(item)


def interpret_request(prompt: str, fallback_type: str = "circle_skirt", current_cfg: dict | None = None) -> dict:
    text = (prompt or "").lower().strip()
    matched_key = fallback_type if fallback_type in BLOCK_LIBRARY else "circle_skirt"

    for keywords, key in KEYWORD_RULES:
        if any(k in text for k in keywords):
            matched_key = key
            break

    preset = BLOCK_LIBRARY[matched_key]
    extras = list(preset["extras"])
    seam_allowance_cm = float(preset["seam_allowance_cm"])

    # התאמות שרוולים, צווארונים, עיבודים וסגירות מתוך הטקסט החופשי
    if any(w in text for w in ["שרוול", "sleeve", "תפוח", "puff sleeve", "פעמון", "bell sleeve"]):
        _add_extra(extras, "sleeve")
        if any(w in text for w in ["חפת", "cuff", "גומי בשרוול"]):
            _add_extra(extras, "rib_cuff_band")
    if any(w in text for w in ["צווארון", "collar", "דש", "lapel", "עומד", "stand collar"]):
        if "bomber" in text or matched_key == "bomber_jacket":
            _add_extra(extras, "bomber_collar")
        else:
            _add_extra(extras, "collar")
    if any(w in text for w in ["עיבוד", "facing", "פייסינג", "בטנה פנימית"]):
        _add_extra(extras, "front_facing" if matched_key in ("fitted_blazer", "bomber_jacket") else "bodice_facing")
    if any(w in text for w in ["פליזלין", "interfacing", "בטנה דביקה", "באקרם", "מבנה"]):
        _add_extra(extras, "interfacing")
    if any(w in text for w in ["עצמות", "boning", "מחוך"]):
        _add_extra(extras, "boning_channels")
    if any(w in text for w in ["רוכסן", "zip", "כפתורים", "placket", "סגירה"]):
        _add_extra(extras, "placket_guard")
    if any(w in text for w in ["סרט אלכסון", "bias", "בייאס", "גימור אלכסוני"]):
        _add_extra(extras, "bias_binding")

    # התאמות מרקם בד (ללא הגבלת מידות)
    detected_fabrics: list[str] = []
    fabric_map = {
        "קורדרוי": "corduroy",
        "corduroy": "corduroy",
        "זמש": "suede",
        "suede": "suede",
        "סאטן": "satin",
        "satin": "satin",
        "טול": "tulle",
        "לייקרה": "lycra",
        "שיפון": "chiffon",
    }
    for token, norm in fabric_map.items():
        if token in text and norm not in detected_fabrics:
            detected_fabrics.append(norm)

    if any(f in detected_fabrics for f in ("lycra", "chiffon")):
        seam_allowance_cm = min(seam_allowance_cm, 1.0)
    elif any(f in detected_fabrics for f in ("suede", "corduroy")):
        seam_allowance_cm = max(seam_allowance_cm, 1.5)
        _add_extra(extras, "interfacing")

    if any(w in text for w in ["ללא בטנה", "no lining"]):
        extras = [e for e in extras if "lining" not in e and "swim_lining" not in e]

    # חילוץ מידות אם נכתבו בטקסט (למשל "מותן 70" או "אורך 85")
    extracted_measurements: dict[str, float] = {}
    patterns = {
        "bust_cm": r"(?:חזה|bust)\s*[:=]?\s*(\d+(?:\.\d+)?)",
        "waist_cm": r"(?:מותן|waist)\s*[:=]?\s*(\d+(?:\.\d+)?)",
        "hip_cm": r"(?:ירכיים|hips?|hip)\s*[:=]?\s*(\d+(?:\.\d+)?)",
        "skirt_length_cm": r"(?:אורך|length)\s*[:=]?\s*(\d+(?:\.\d+)?)",
    }
    for field, rx in patterns.items():
        m = re.search(rx, text)
        if m:
            extracted_measurements[field] = float(m.group(1))

    base = current_cfg or {}
    merged_m = dict(base.get("measurements", {}))
    merged_m.update(extracted_measurements)
    if "ease_cm" not in merged_m:
        merged_m["ease_cm"] = preset["ease_cm"]

    merged_c = dict(base.get("construction", {}))
    merged_c.setdefault("seam_allowance_cm", seam_allowance_cm)
    merged_c["panel_count"] = preset["panel_count"]
    if any(w in text for w in ["ללא בטנה", "no lining"]):
        merged_c["has_lining"] = False
    else:
        merged_c["has_lining"] = preset["has_lining"]

    return {
        "title": prompt.strip() or base.get("title", "Custom Garment"),
        "garment_type": matched_key,
        "blocks": preset["blocks"],
        "extras": extras,
        "fabrics": detected_fabrics,
        "measurements": merged_m,
        "construction": merged_c,
    }
