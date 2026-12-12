"""Rapport PDF de pré-analyse d'équivalence (SA-72).

Le rapport reprend le dossier, la comparaison matière par matière et la
synthèse ; il se termine par un cadre de décision réservé à la commission
(rempli si la décision est déjà enregistrée, vierge sinon) afin de préparer
la décision humaine.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

INK = colors.HexColor("#1f1b3a")
MUTED = colors.HexColor("#6b6880")
ACCENT = colors.HexColor("#5b3df5")
LINE = colors.HexColor("#dcd8ee")
SOFT = colors.HexColor("#f4f2fc")
STATUS_COLORS = {
    "equivalent": colors.HexColor("#1f8a4c"),
    "partiel": colors.HexColor("#b26a00"),
    "non_equivalent": colors.HexColor("#b42318"),
}

_styles = getSampleStyleSheet()
TITLE = ParagraphStyle("t", parent=_styles["Title"], textColor=INK, fontSize=17, spaceAfter=2)
SUBTITLE = ParagraphStyle("st", parent=_styles["Normal"], textColor=MUTED, fontSize=9, alignment=TA_CENTER)
H2 = ParagraphStyle("h2", parent=_styles["Heading2"], textColor=ACCENT, fontSize=12, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("b", parent=_styles["Normal"], textColor=INK, fontSize=9, leading=12)
SMALL = ParagraphStyle("s", parent=BODY, fontSize=7.5, leading=9.5, textColor=MUTED)
CELL = ParagraphStyle("c", parent=BODY, fontSize=8, leading=10)


def _p(text, style=BODY) -> Paragraph:
    return Paragraph(escape(str(text if text not in (None, "") else "—")), style)


def _num(value: Optional[float], suffix: str = "") -> str:
    if value is None:
        return "—"
    return f"{value:g}{suffix}"


def _pct(value: Optional[float]) -> str:
    return "—" if value is None else f"{value:.0%}"


def _date(value: Optional[str]) -> str:
    if not value:
        return "—"
    try:
        return datetime.fromisoformat(value).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return value


def _grid(data, widths, header=True, zebra=True) -> Table:
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), SOFT),
            ("TEXTCOLOR", (0, 0), (-1, 0), INK),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
        ]
    if zebra:
        for row in range(2 if header else 1, len(data), 2):
            style.append(("BACKGROUND", (0, row), (-1, row), colors.HexColor("#fbfaff")))
    table.setStyle(TableStyle(style))
    return table


def _status_cell(status: str, label: str) -> Paragraph:
    color = STATUS_COLORS.get(status, INK).hexval()[2:]
    return Paragraph(f'<font color="#{color}"><b>{escape(label)}</b></font>', CELL)


def build_report_pdf(data: dict, for_staff: bool) -> bytes:
    """Construit le PDF à partir de la sérialisation d'un dossier (equivalence_api._request_out)."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"Pré-analyse d'équivalence n°{data['id']}",
        author="SmartCampus AI",
    )
    width = doc.width
    analysis = data["analysis"]
    reviewed = analysis.get("reviewed_summary") is not None
    summary = analysis["reviewed_summary"] if reviewed else analysis["summary"]
    program = data.get("program") or {}
    story = []

    story.append(Paragraph("Rapport de pré-analyse d'équivalence académique", TITLE))
    story.append(Paragraph(
        escape(
            f"SmartCampus AI · Dossier n°{data['id']} · {data['status_label']} · "
            f"Analyse du {_date(analysis.get('analyzed_at'))}"
        ),
        SUBTITLE,
    ))
    story.append(Spacer(1, 6))

    # --- Dossier ------------------------------------------------------------
    story.append(Paragraph("1. Dossier", H2))
    candidate = data.get("candidate") or {}
    info = [
        [_p("Formation visée", CELL), _p(f"{program.get('institution', '')} · {program.get('name', '')}", CELL),
         _p("Niveau demandé", CELL), _p(data.get("requested_level"), CELL)],
        [_p("Établissement d'origine", CELL), _p(f"{data['origin_institution']} ({data.get('origin_country') or '—'})", CELL),
         _p("Formation d'origine", CELL), _p(data["origin_program"], CELL)],
        [_p("Niveau validé", CELL), _p(data.get("origin_level"), CELL),
         _p("Soumis le", CELL), _p(_date(data.get("submitted_at")), CELL)],
    ]
    if for_staff and candidate:
        info.insert(0, [
            _p("Candidat", CELL), _p(candidate.get("full_name"), CELL),
            _p("Email", CELL), _p(candidate.get("email"), CELL),
        ])
    label_w, value_w = width * 0.16, width * 0.34
    info_table = _grid(info, [label_w, value_w, label_w, value_w], header=False, zebra=False)
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), SOFT),
        ("BACKGROUND", (2, 0), (2, -1), SOFT),
    ]))
    story.append(info_table)

    # --- Synthèse -----------------------------------------------------------
    story.append(Paragraph(
        "2. Synthèse" + (" (après revue de l'évaluateur)" if reviewed else " (pré-analyse automatique)"),
        H2,
    ))
    counts = summary["counts"]
    unit = summary["unit"]
    totals = summary["totals"]
    story.append(_grid(
        [
            ["Taux de reconnaissance", "Équivalentes", "Partielles", "Non équivalentes", f"Total ({unit})"],
            [
                _pct(summary["recognition_rate"]),
                f"{counts['equivalent']} ({_num(totals['equivalent'])} {unit})",
                f"{counts['partiel']} ({_num(totals['partiel'])} {unit})",
                f"{counts['non_equivalent']} ({_num(totals['non_equivalent'])} {unit})",
                _num(summary["total"]),
            ],
        ],
        [width / 5] * 5,
    ))
    story.append(Spacer(1, 4))
    if summary["by_year"]:
        rows = [["Année du référentiel", "Matières", f"Total ({unit})", f"Équivalent ({unit})", f"Partiel ({unit})", "Couverture"]]
        for year in summary["by_year"]:
            rows.append([
                year["label"], str(year["subjects"]), _num(year["total"]),
                _num(year["equivalent"]), _num(year["partiel"]), _pct(year["rate"]),
            ])
        story.append(_grid(rows, [width / 6] * 6))
    story.append(Spacer(1, 4))
    story.append(_p(f"Proposition indicative : {summary['proposal']}"))

    # --- Détail -------------------------------------------------------------
    story.append(Paragraph("3. Comparaison matière par matière", H2))
    header = ["Matière du référentiel", "Sem.", "Crédits / h", "Matière(s) d'origine", "Note", "Simil.", "Volume", "Pré-analyse"]
    if reviewed:
        header.append("Avis retenu")
    header.append("Justification")
    rows = [header]
    for match in analysis["matches"]:
        target = match["target"]
        row = [
            _p(f"{target['code'] + ' · ' if target['code'] else ''}{target['name']}", CELL),
            _p(f"S{target['semester']}", CELL),
            _p(f"{_num(target['credits'])} / {_num(target['hours'])}", CELL),
            _p(", ".join(s["name"] for s in match["sources"]) or "—", CELL),
            _p(_num(match["grade"], "/20"), CELL),
            _p(_pct(match["similarity"]) if match["sources"] else "—", CELL),
            _p(_pct(match["coverage"]), CELL),
            _status_cell(match["auto_status"], match["auto_status_label"]),
        ]
        reasons = list(match["reasons"])
        if reviewed:
            row.append(_status_cell(match["final_status"], match["final_status_label"]))
            if match.get("reviewer_comment"):
                reasons.append(f"Évaluateur : {match['reviewer_comment']}")
        row.append(Paragraph("<br/>".join(escape(r) for r in reasons) or "—", SMALL))
        rows.append(row)
    if reviewed:
        widths = [0.17, 0.04, 0.07, 0.15, 0.05, 0.05, 0.06, 0.09, 0.09, 0.23]
    else:
        widths = [0.18, 0.04, 0.08, 0.17, 0.06, 0.06, 0.07, 0.10, 0.24]
    story.append(_grid(rows, [width * w for w in widths]))

    unmatched = summary.get("unmatched_sources") or []
    if unmatched:
        story.append(Spacer(1, 4))
        story.append(_p(
            "Matières suivies sans correspondance dans le référentiel : "
            + ", ".join(s["name"] for s in unmatched) + "."
        ))

    # --- Décision -----------------------------------------------------------
    decision = data.get("decision")
    block = [Paragraph("4. Décision de la commission pédagogique", H2)]
    if decision:
        rows = [
            [_p("Décision", CELL), _p(decision["label"], CELL)],
            [_p("Niveau d'admission accordé", CELL), _p(decision.get("admitted_level"), CELL)],
            [_p("Motivation", CELL), _p(decision.get("comment"), CELL)],
            [_p("Date", CELL), _p(_date(decision.get("decided_at")), CELL)],
        ]
        if for_staff:
            rows.append([_p("Décidé par", CELL), _p(decision.get("decided_by"), CELL)])
    else:
        rows = [
            [_p("Décision", CELL), _p("[  ] Favorable      [  ] Favorable partiel      [  ] Défavorable", CELL)],
            [_p("Niveau d'admission accordé", CELL), _p(" ", CELL)],
            [_p("Motivation", CELL), Spacer(1, 22)],
            [_p("Nom, date et signature", CELL), Spacer(1, 22)],
        ]
    decision_table = _grid(rows, [width * 0.22, width * 0.78], header=False, zebra=False)
    decision_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), SOFT)]))
    block.append(decision_table)
    block.append(Spacer(1, 6))
    block.append(Paragraph(escape(summary["disclaimer"]), SMALL))
    story.append(KeepTogether(block))

    doc.build(story)
    return buffer.getvalue()
