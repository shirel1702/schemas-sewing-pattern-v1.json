import json
from pathlib import Path
from block_skirt import build_circle_skirt_panel

def main():
    panel = build_circle_skirt_panel(waist_cm=64.0, length_cm=45.0, sa_cm=1.5, fraction=0.25)
    out = {
        "schema_version": "1.0.0",
        "pattern_id": "skirt-qtr-001",
        "title": "חצאית פעמון - בדיקה ראשונה",
        "panels": [panel],
    }
    Path("output").mkdir(exist_ok=True)
    Path("output/pattern.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("נוצר output/pattern.json בהצלחה!")

if __name__ == "__main__":
    main()