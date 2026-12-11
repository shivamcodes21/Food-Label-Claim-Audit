"""
Downloadable PDF of a scan report (ReportLab).
The PDF is always in English: the built-in PDF fonts can't draw Hindi/Marathi letters.
"""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.summary_service import rules_quick_take

STATUS_TEXT = {"verified": ("Checks out", "#15803D"), "misleading": ("Misleading", "#B91C1C"),
               "unverified": ("Can't confirm", "#B45309"), "marketing": ("Just marketing", "#6B7280")}
VERDICT_COLOUR = {"good": "#15803D", "okay": "#B45309", "poor": "#B91C1C", "avoid": "#B91C1C", "unknown": "#6B7280"}


def _is_latin(text: str) -> bool:
    return all(ord(ch) < 0x0900 for ch in text)


def build_pdf(report: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36,
                            title="Food Label Audit")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=18, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, spaceBefore=12, spaceAfter=4, textColor=colors.HexColor("#14532D"))
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=10, leading=14)
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor("#6B7280"))
    big = ParagraphStyle("big", parent=body, leading=30)
    P = lambda text, style=body: Paragraph(escape(str(text)), style)

    product, verdict = report["product"], report["verdict"]
    take = report.get("quickTake") or {}
    if not _is_latin(" ".join([take.get("headline", "")] + take.get("points", []) + [take.get("tip", "")])):
        take = rules_quick_take(report)

    story = [
        Paragraph("Food Label Audit", h1),
        P(f"{product.get('name') or 'Unknown product'} — {product.get('brand') or 'Unknown brand'}"
          f"{'  |  Barcode ' + product['barcode'] if product.get('barcode') else ''}", small),
        Spacer(1, 10),
        Paragraph(f"<font size=22 color='{VERDICT_COLOUR[verdict['level']]}'><b>{report['score'] if report['score'] is not None else '–'}</b></font>"
                  f"<font size=11>  /100 &nbsp; {escape(verdict['label'])}</font>", big),
        Spacer(1, 6),
        P(take.get("headline", "")),
    ]
    if not report["warnings"]:
        story += [P("• " + pt) for pt in take.get("points", [])]

    def table(rows, widths):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F3F4F6")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    if report["warnings"]:
        story.append(Paragraph("Watch out", h2))
        story += [P(f"• {w['title']} — {w['detail']}") for w in report["warnings"]]

    story.append(Paragraph("Claims on the pack (checked against FSSAI rules)", h2))
    if report["claims"]:
        rows = [[P("Claim"), P("Result"), P("Why")]]
        for c in report["claims"]:
            text, colour = STATUS_TEXT[c["status"]]
            rows.append([P(c["claim"]), Paragraph(f"<font color='{colour}'><b>{text}</b></font>", body),
                         Paragraph(escape(c["plain"]) + (f"<br/><font size=7 color='#6B7280'>{escape(c['reference'])}</font>" if c.get("reference") else ""), body)])
        story.append(table(rows, [120, 80, 315]))
    else:
        story.append(P("No claims were found on the label."))

    per = "100 ml" if product.get("isLiquid") else "100 g"
    story.append(Paragraph(f"Nutrition per {per}", h2))
    if report["nutrition"]:
        rows = [[P("Nutrient"), P("Amount"), P("Level")]]
        rows += [[P(n["label"]), P(f"{n['value']} {n['unit']}"), P((n["level"] or "").capitalize())] for n in report["nutrition"]]
        story.append(table(rows, [200, 150, 165]))
    else:
        story.append(P("Nutrition information was not available."))

    if report["additives"]:
        story.append(Paragraph("Additives", h2))
        story += [P(f"• {a['code']} — {a['name']} ({a['function']}), concern: {a['risk']}") for a in report["additives"]]
    if report["ingredients"]:
        story.append(Paragraph("Ingredients", h2))
        story.append(P(", ".join(report["ingredients"])))

    story += [Spacer(1, 16), P(f"Scanned on {report['createdAt'][:10]} by Food Label Claims Auditor (VIT Pune, TY CE Group M8). "
                               "For information only — not medical or legal advice. Claim checks use the label's own data "
                               "against FSSAI (Advertising & Claims) Regulations 2018.", small)]
    doc.build(story)
    return buf.getvalue()
