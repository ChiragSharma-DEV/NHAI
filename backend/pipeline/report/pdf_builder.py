"""ReportLab PDF annexure generator for DPR review runs."""

from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas import CoverageSummary, Evidence, Observation, ObsStatus, Run, Severity
from pipeline.report.common import (
    AI_DISCLAIMER,
    COVERAGE_DISCLAIMER,
    SEVERITY_DESCRIPTIONS,
    SEVERITY_LABELS,
    SEVERITY_ORDER,
    collect_obs_evidence_ids,
    compute_effective_counts,
    compute_status_counts,
    format_clause_refs,
    format_context,
    format_decision,
    format_evidence_citation,
    format_value,
    sanitize_pdf_text,
    sort_observations,
)

_NAVY = colors.HexColor("#1E3A5F")
_SLATE = colors.HexColor("#475569")
_LIGHT_BG = colors.HexColor("#F8FAFC")
_BORDER = colors.HexColor("#CBD5E1")
_WARN_BG = colors.HexColor("#FEF3C7")
_WARN_BORDER = colors.HexColor("#D97706")

_SEVERITY_COLORS: dict[Severity, colors.Color] = {
    Severity.critical: colors.HexColor("#B91C1C"),
    Severity.major: colors.HexColor("#B45309"),
    Severity.minor: colors.HexColor("#1D4ED8"),
    Severity.advisory: colors.HexColor("#475569"),
}


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    """Create a ReportLab Paragraph with XML escaping and safe PDF character normalization."""
    return Paragraph(escape(sanitize_pdf_text(text)), style)


def _p_rich(markup_text: str, style: ParagraphStyle) -> Paragraph:
    """Create a ReportLab Paragraph from already-escaped markup text."""
    return Paragraph(sanitize_pdf_text(markup_text), style)


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "AnnexTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=_NAVY,
            spaceAfter=4,
            alignment=0,
        ),
        "subtitle": ParagraphStyle(
            "AnnexSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=14,
            textColor=_SLATE,
            spaceAfter=14,
        ),
        "h1": ParagraphStyle(
            "AnnexH1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            textColor=_NAVY,
            spaceBefore=10,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "AnnexH2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=15,
            textColor=_NAVY,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "obs_header": ParagraphStyle(
            "AnnexObsHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=13,
            textColor=colors.white,
        ),
        "body": ParagraphStyle(
            "AnnexBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=3,
        ),
        "small": ParagraphStyle(
            "AnnexSmall",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#1E293B"),
        ),
        "table_hdr": ParagraphStyle(
            "AnnexTableHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
        ),
        "disclaimer": ParagraphStyle(
            "AnnexDisclaimer",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#78350F"),
        ),
    }


def _standard_table_style(header_bg: colors.Color = _NAVY) -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), header_bg),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _LIGHT_BG]),
            ("GRID", (0, 0), (-1, -1), 0.5, _BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
    )


def _disclaimer_box(title: str, paragraphs: list[str], styles: dict[str, ParagraphStyle]) -> Table:
    content = [_p_rich(f"<b>{escape(title)}</b>", styles["disclaimer"])]
    for text in paragraphs:
        content.append(Spacer(1, 3))
        content.append(_p(text, styles["disclaimer"]))
    box = Table([[content]], colWidths=[176 * mm])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _WARN_BG),
                ("BOX", (0, 0), (-1, -1), 0.9, _WARN_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return box


def _build_cover_section(
    run: Run,
    observations: list[Observation],
    coverage: CoverageSummary,
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    flow: list[object] = []
    flow.append(_p("NHAI DPR Review Assistant", styles["title"]))
    flow.append(_p("Technical Appraisal & Reconciliation Annexure Report", styles["subtitle"]))

    cov_pct = (
        f"{run.coverage_percent:.2f}%"
        if run.coverage_percent is not None
        else f"{coverage.percent:.2f}%"
    )
    meta_rows = [
        [_p("Run Metadata", styles["table_hdr"]), _p("Value", styles["table_hdr"])],
        [_p("Run ID", styles["small"]), _p(run.id, styles["small"])],
        [_p("Run Name", styles["small"]), _p(run.name, styles["small"])],
        [_p("Run Status", styles["small"]), _p(run.status.value, styles["small"])],
        [_p("Documents Uploaded", styles["small"]), _p(str(run.document_count), styles["small"])],
        [_p("Total Observations", styles["small"]), _p(str(len(observations)), styles["small"])],
        [_p("Coverage Percent", styles["small"]), _p(cov_pct, styles["small"])],
        [_p("Created At", styles["small"]), _p(run.created_at, styles["small"])],
        [_p("Finished At", styles["small"]), _p(run.finished_at or "In progress", styles["small"])],
    ]
    meta_tbl = Table(meta_rows, colWidths=[52 * mm, 124 * mm])
    meta_tbl.setStyle(_standard_table_style())
    flow.append(meta_tbl)
    flow.append(Spacer(1, 10))

    flow.append(_p("Severity Counts Summary", styles["h2"]))
    sev_counts = compute_effective_counts(run, observations)
    total_obs = sum(sev_counts.values())
    sev_rows = [
        [
            _p("Severity", styles["table_hdr"]),
            _p("Count", styles["table_hdr"]),
            _p("Review Policy / Meaning", styles["table_hdr"]),
        ]
    ]
    for sev in SEVERITY_ORDER:
        sev_rows.append(
            [
                _p(SEVERITY_LABELS[sev], styles["small"]),
                _p(str(sev_counts[sev]), styles["small"]),
                _p(SEVERITY_DESCRIPTIONS[sev], styles["small"]),
            ]
        )
    sev_rows.append(
        [
            _p_rich("<b>Total</b>", styles["small"]),
            _p_rich(f"<b>{total_obs}</b>", styles["small"]),
            _p("All observations generated for this run", styles["small"]),
        ]
    )
    sev_tbl = Table(sev_rows, colWidths=[30 * mm, 20 * mm, 126 * mm])
    sev_tbl.setStyle(_standard_table_style())
    flow.append(sev_tbl)
    flow.append(Spacer(1, 10))

    flow.append(_p("Officer Decision Status Summary", styles["h2"]))
    status_counts = compute_status_counts(observations)
    st_rows = [[_p("Status", styles["table_hdr"]), _p("Count", styles["table_hdr"])]]
    for st in ObsStatus:
        st_rows.append([_p(st.value, styles["small"]), _p(str(status_counts[st]), styles["small"])])
    st_tbl = Table(st_rows, colWidths=[52 * mm, 124 * mm])
    st_tbl.setStyle(_standard_table_style())
    flow.append(st_tbl)
    flow.append(Spacer(1, 10))

    warnings_text = "; ".join(run.warnings) if run.warnings else "None"
    flow.append(_p_rich(f"<b>Pipeline Warnings:</b> {escape(warnings_text)}", styles["body"]))
    flow.append(Spacer(1, 8))
    flow.append(_disclaimer_box("Important Notice & Disclaimer", [AI_DISCLAIMER], styles))
    return flow


def _build_coverage_section(
    coverage: CoverageSummary,
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    flow: list[object] = []
    flow.append(_p("Verification Coverage Certificate", styles["h1"]))
    flow.append(
        _disclaimer_box(
            "Coverage Certificate Disclaimer",
            [COVERAGE_DISCLAIMER, AI_DISCLAIMER],
            styles,
        )
    )
    flow.append(Spacer(1, 8))

    unchecked_count = max(coverage.total - coverage.checked, len(coverage.unchecked))
    summary_rows = [
        [_p("Coverage Metric", styles["table_hdr"]), _p("Value", styles["table_hdr"])],
        [_p("Total Extractable Units", styles["small"]), _p(str(coverage.total), styles["small"])],
        [_p("Checked Units", styles["small"]), _p(str(coverage.checked), styles["small"])],
        [_p("Unchecked Units", styles["small"]), _p(str(unchecked_count), styles["small"])],
        [_p("Overall Coverage", styles["small"]), _p(f"{coverage.percent:.2f}%", styles["small"])],
    ]
    sum_tbl = Table(summary_rows, colWidths=[60 * mm, 116 * mm])
    sum_tbl.setStyle(_standard_table_style())
    flow.append(sum_tbl)
    flow.append(Spacer(1, 10))

    flow.append(_p("Per-Document Coverage Breakdown", styles["h2"]))
    doc_rows = [
        [
            _p("Document ID", styles["table_hdr"]),
            _p("Filename", styles["table_hdr"]),
            _p("Checked", styles["table_hdr"]),
            _p("Total", styles["table_hdr"]),
            _p("Coverage %", styles["table_hdr"]),
        ]
    ]
    if coverage.by_document:
        for dc in coverage.by_document:
            doc_rows.append(
                [
                    _p(dc.document_id, styles["small"]),
                    _p(dc.filename, styles["small"]),
                    _p(str(dc.checked), styles["small"]),
                    _p(str(dc.total), styles["small"]),
                    _p(f"{dc.percent:.2f}%", styles["small"]),
                ]
            )
    else:
        doc_rows.append(
            [
                _p("—", styles["small"]),
                _p("No document coverage records available.", styles["small"]),
                _p("0", styles["small"]),
                _p("0", styles["small"]),
                _p("0.00%", styles["small"]),
            ]
        )
    doc_tbl = Table(doc_rows, colWidths=[34 * mm, 76 * mm, 22 * mm, 20 * mm, 24 * mm], repeatRows=1)
    doc_tbl.setStyle(_standard_table_style())
    flow.append(doc_tbl)
    flow.append(Spacer(1, 10))

    flow.append(_p("Unchecked Units Requiring Manual Inspection", styles["h2"]))
    unc_rows = [
        [
            _p("Unit ID", styles["table_hdr"]),
            _p("Document ID", styles["table_hdr"]),
            _p("Kind", styles["table_hdr"]),
            _p("Reference", styles["table_hdr"]),
            _p("Reason", styles["table_hdr"]),
        ]
    ]
    if coverage.unchecked:
        for cu in coverage.unchecked:
            unc_rows.append(
                [
                    _p(cu.id, styles["small"]),
                    _p(cu.document_id, styles["small"]),
                    _p(cu.kind, styles["small"]),
                    _p(cu.ref, styles["small"]),
                    _p(cu.unchecked_reason or "unspecified", styles["small"]),
                ]
            )
    else:
        unc_rows.append(
            [
                _p("—", styles["small"]),
                _p("—", styles["small"]),
                _p("—", styles["small"]),
                _p("All extracted units were checked (0 unchecked units).", styles["small"]),
                _p("None", styles["small"]),
            ]
        )
    unc_tbl = Table(unc_rows, colWidths=[38 * mm, 30 * mm, 26 * mm, 52 * mm, 30 * mm], repeatRows=1)
    unc_tbl.setStyle(_standard_table_style())
    flow.append(unc_tbl)
    return flow


def _build_observations_section(
    observations: list[Observation],
    evidence_by_id: dict[str, Evidence],
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    flow: list[object] = []
    flow.append(_p("Review Observations by Severity", styles["h1"]))

    ordered = sort_observations(observations)
    by_sev: dict[Severity, list[Observation]] = {sev: [] for sev in SEVERITY_ORDER}
    for obs in ordered:
        by_sev[obs.severity].append(obs)

    for sev in SEVERITY_ORDER:
        bucket = by_sev[sev]
        flow.append(_p(f"{SEVERITY_LABELS[sev]} Observations ({len(bucket)})", styles["h2"]))
        if not bucket:
            flow.append(_p(f"No {sev.value} observations recorded for this run.", styles["body"]))
            continue

        sev_color = _SEVERITY_COLORS[sev]
        for obs in bucket:
            header_text = (
                f"{obs.id}  |  Rule: {obs.rule_id}  |  Category: {obs.category.value}  |  "
                f"Status: {obs.status.value}  |  Confidence: {obs.confidence}  |  "
                f"AI Generated: {'Yes' if obs.ai_generated else 'No'}"
            )
            meta_tbl = Table(
                [
                    [_p(header_text, styles["obs_header"]), ""],
                    [
                        _p_rich(f"<b>Expected:</b> {escape(format_value(obs.expected))}", styles["small"]),
                        _p_rich(f"<b>Found:</b> {escape(format_value(obs.found))}", styles["small"]),
                    ],
                    [
                        _p_rich(f"<b>Context:</b> {escape(format_context(obs))}", styles["small"]),
                        _p_rich(
                            f"<b>Clause Refs:</b> {escape(format_clause_refs(obs.clause_refs))}",
                            styles["small"],
                        ),
                    ],
                    [
                        _p_rich(f"<b>Officer Decision:</b> {escape(format_decision(obs))}", styles["small"]),
                        "",
                    ],
                ],
                colWidths=[88 * mm, 88 * mm],
            )
            meta_tbl.setStyle(
                TableStyle(
                    [
                        ("SPAN", (0, 0), (1, 0)),
                        ("SPAN", (0, 3), (1, 3)),
                        ("BACKGROUND", (0, 0), (1, 0), sev_color),
                        ("BACKGROUND", (0, 1), (1, 3), _LIGHT_BG),
                        ("GRID", (0, 0), (-1, -1), 0.5, _BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            flow.append(meta_tbl)
            flow.append(Spacer(1, 4))

            flow.append(_p_rich(f"<b>Title:</b> {escape(obs.title)}", styles["body"]))
            flow.append(_p_rich(f"<b>Summary:</b> {escape(obs.summary)}", styles["body"]))
            flow.append(
                _p_rich(f"<b>Suggested Action:</b> {escape(obs.suggested_action)}", styles["body"])
            )

            ev_ids = collect_obs_evidence_ids(obs)
            if ev_ids:
                flow.append(_p_rich("<b>Evidence References:</b>", styles["small"]))
                for eid in ev_ids:
                    citation = format_evidence_citation(eid, evidence_by_id)
                    flow.append(_p_rich(f"- {escape(citation)}", styles["small"]))
            else:
                flow.append(
                    _p_rich("<b>Evidence References:</b> No evidence IDs linked.", styles["small"])
                )
            flow.append(Spacer(1, 8))

    return flow


def build_pdf_annexure(
    run: Run,
    observations: list[Observation],
    coverage: CoverageSummary,
    evidence_by_id: dict[str, Evidence],
) -> bytes:
    """Render the complete DPR review annexure as PDF bytes via ReportLab."""
    buf = io.BytesIO()
    styles = _build_styles()

    def _draw_chrome(canvas: object, doc: object) -> None:
        c = canvas
        c.saveState()  # type: ignore[attr-defined]
        c.setFont("Helvetica", 8)  # type: ignore[attr-defined]
        c.setFillColor(_SLATE)  # type: ignore[attr-defined]
        c.drawString(  # type: ignore[attr-defined]
            17 * mm,
            A4[1] - 11 * mm,
            sanitize_pdf_text(f"NHAI DPR Review Assistant | Annexure | {run.id}"),
        )
        c.drawString(  # type: ignore[attr-defined]
            17 * mm,
            10 * mm,
            "AI-generated decision support (ai_generated=true) — requires officer review.",
        )
        c.drawRightString(  # type: ignore[attr-defined]
            A4[0] - 17 * mm,
            10 * mm,
            f"Page {c.getPageNumber()}",  # type: ignore[attr-defined]
        )
        c.restoreState()  # type: ignore[attr-defined]

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=sanitize_pdf_text(f"DPR Review Annexure - {run.id}"),
        author="NHAI DPR Review Assistant",
    )

    story: list[object] = []
    story.extend(_build_cover_section(run, observations, coverage, styles))
    story.append(PageBreak())
    story.extend(_build_coverage_section(coverage, styles))
    story.append(PageBreak())
    story.extend(_build_observations_section(observations, evidence_by_id, styles))

    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
    return buf.getvalue()
