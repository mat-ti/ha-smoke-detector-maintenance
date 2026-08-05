"""Inspection report as PDF. Pure/sync -- no hass access, safe to call from
an executor job. Ported from the standalone add-on (app/pdf_report.py).

Text is German-only here (DIN 14676 is a German standard and this
integration targets a German-speaking user) -- unlike the old add-on there
is no gettext/Babel toolchain in a custom_component, so multi-language PDF
output was intentionally left out of scope for v1.
"""
import io
from datetime import date

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .const import CHECKLIST_ITEMS

CHECKLIST_LABELS = {
    "visual_housing": "Sichtprüfung Gehäuse: unbeschädigt, nicht überstrichen/beklebt",
    "visual_openings": "Rauchansaugöffnungen frei (nicht verstaubt/verdeckt)",
    "mounting_location": "Montageort/Umgebung weiterhin geeignet (Abstände eingehalten, keine neue Raumnutzung)",
    "alarm_function": "Funktionstest: Prüftaste ausgelöst, Alarm ausreichend laut",
    "battery_ok": "Stromversorgung: keine Störmeldung, Batterie/Zelle ausreichend",
}

RESULT_TEXT = {
    "passed": "bestanden – Melder funktionsfähig",
    "defect": "Mangel festgestellt (siehe Bemerkung)",
    "replaced": "Melder ausgetauscht",
}


def _d(v) -> str:
    if not v:
        return "—"
    try:
        return date.fromisoformat(str(v)[:10]).strftime("%d.%m.%Y")
    except ValueError:
        return str(v)


def build_pdf(detector: dict, inspection: dict, status, location: str) -> bytes:
    """detector: dict with model/serial_number/commissioned_date/purchase_date/
    battery_type. inspection: dict with date/inspector/the 5 checklist
    booleans/result/remark. status: logic.Status for this detector. location:
    resolved display label (the device's current HA Area, or its name) --
    not part of `detector` since it isn't stored config, see device.py."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=20 * mm, bottomMargin=18 * mm,
        leftMargin=20 * mm, rightMargin=20 * mm,
        title=f"Prüfbericht Rauchmelder {location}",
    )
    styles = getSampleStyleSheet()
    h = ParagraphStyle("H", parent=styles["Heading1"], fontSize=15, spaceAfter=2)
    sub = ParagraphStyle("Sub", parent=styles["Normal"], fontSize=9, textColor=colors.grey)
    sec = ParagraphStyle("Sec", parent=styles["Heading2"], fontSize=11, spaceBefore=10, spaceAfter=4)
    small = ParagraphStyle("Small", parent=styles["Normal"], fontSize=8, textColor=colors.grey)

    elems = []
    elems.append(Paragraph("Prüfbericht Rauchmelder", h))
    elems.append(Paragraph("Funktionsprüfung / Wartung nach DIN 14676", sub))
    elems.append(Spacer(1, 8 * mm))

    head = [
        ["Standort", location, "Prüfdatum", _d(inspection["date"])],
        ["Hersteller/Modell", detector.get("model") or "—", "Prüfer", inspection["inspector"]],
        ["Seriennummer", detector.get("serial_number") or "—", "Nächste Prüfung", _d(status.next_inspection.isoformat())],
        ["Inbetriebnahme", _d(detector["commissioned_date"]), "Austausch bis", _d(status.replacement_due.isoformat())],
        ["Kaufdatum", _d(detector.get("purchase_date")), "Batterie", detector.get("battery_type") or "—"],
    ]
    t = Table(head, colWidths=[32 * mm, 55 * mm, 33 * mm, 50 * mm])
    t.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
        ("TEXTCOLOR", (2, 0), (2, -1), colors.grey),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, -2), 0.25, colors.HexColor("#e0e0e0")),
    ]))
    elems.append(t)

    elems.append(Paragraph("Prüfpunkte", sec))
    rows = [["Prüfpunkt", "Ergebnis"]]
    for key in CHECKLIST_ITEMS:
        ok = bool(inspection[key])
        rows.append([CHECKLIST_LABELS[key], "OK" if ok else "Mangel"])
    pt = Table(rows, colWidths=[145 * mm, 25 * mm])
    style = [
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f2f2f2")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    for i, key in enumerate(CHECKLIST_ITEMS, start=1):
        col = colors.HexColor("#1a7d33") if inspection[key] else colors.HexColor("#c0392b")
        style.append(("TEXTCOLOR", (1, i), (1, i), col))
    pt.setStyle(TableStyle(style))
    elems.append(pt)

    elems.append(Paragraph("Gesamtergebnis", sec))
    result_text = RESULT_TEXT.get(inspection["result"], inspection["result"])
    result_col = colors.HexColor("#1a7d33") if inspection["result"] == "passed" else colors.HexColor("#c0392b")
    elems.append(Paragraph(f'<b><font color="{result_col.hexval()}">{result_text}</font></b>', styles["Normal"]))
    if inspection.get("remark"):
        elems.append(Spacer(1, 3 * mm))
        elems.append(Paragraph(f"<b>Bemerkung:</b> {inspection['remark']}", styles["Normal"]))

    elems.append(Spacer(1, 18 * mm))
    sig = Table(
        [["", ""], ["Ort, Datum", "Unterschrift Prüfer"]],
        colWidths=[85 * mm, 85 * mm],
    )
    sig.setStyle(TableStyle([
        ("LINEABOVE", (0, 1), (-1, 1), 0.5, colors.black),
        ("FONTSIZE", (0, 1), (-1, 1), 8),
        ("TEXTCOLOR", (0, 1), (-1, 1), colors.grey),
        ("TOPPADDING", (0, 1), (-1, 1), 2),
    ]))
    elems.append(sig)

    elems.append(Spacer(1, 8 * mm))
    elems.append(Paragraph(
        "Dieser Bericht dokumentiert die Sicht-, Umgebungs- und Funktionsprüfung des "
        "Rauchmelders. Aufbewahrung bis zur übernächsten Prüfung empfohlen. "
        f"Erstellt am {date.today().strftime('%d.%m.%Y')} mit der Smoke-Detector-Integration.",
        small,
    ))

    doc.build(elems)
    return buf.getvalue()
