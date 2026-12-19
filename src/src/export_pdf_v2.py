import json
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

MM_TO_PT = 72.0 / 25.4

def mm(val: float) -> float:
    return val * MM_TO_PT

def export_pattern_pdf(json_path: str = "output/pattern.json", out_path: str = "output/pattern_A4.pdf"):
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    _, page_h = A4
    c = canvas.Canvas(out_path, pagesize=A4)

    # עמוד 1: ריבוע כיול 10x10 ס"מ
    c.setFont("Helvetica-Bold", 14)
    c.drawString(mm(20), page_h - mm(25), "Calibration Page - Print at 100% / Actual Size")
    c.setFont("Helvetica", 11)
    c.drawString(mm(20), page_h - mm(33), f"Pattern: {data.get('title', 'Pattern')}")
    c.setLineWidth(1.5)
    c.rect(mm(20), page_h - mm(140), mm(100), mm(100))
    c.setFont("Helvetica", 10)
    c.drawString(mm(22), page_h - mm(95), "10cm x 10cm")
    c.showPage()

    # עמוד 2: רשימת חלקים ראשונית
    c.setFont("Helvetica-Bold", 12)
    c.drawString(mm(15), page_h - mm(15), "Panels Overview")
    y_cursor = page_h - mm(40)
    for panel in data.get("panels", []):
        c.setFont("Helvetica", 10)
        c.drawString(mm(15), y_cursor, f"{panel.get('panel_id')} - {panel.get('name')}")
        y_cursor -= mm(10)

    c.save()

if __name__ == "__main__":
    export_pattern_pdf()
