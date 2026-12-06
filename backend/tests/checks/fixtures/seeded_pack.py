from __future__ import annotations

from app.schemas import Evidence, Fact, Severity

SEEDED_RUN_ID = "RUN-SEED0001"

# Ground truth expected observations on build_seeded_fixture():
# Each entry: (rule_id, severity, key_substring_in_title_or_summary)
SEEDED_GROUND_TRUTH: list[tuple[str, Severity, str]] = [
    ("P1-STRUCT-MISSING-IN-DRAWING", Severity.critical, "BOX-02"),
    ("P1-STRUCT-MISSING-IN-TEXT", Severity.critical, "MNB-02"),
    ("P1-STRUCT-MISSING-IN-SCHEDULE", Severity.critical, "VUP-99"),
    ("P1-COUNT-MISMATCH", Severity.major, "12+450"),
    ("P1-SPAN-DIM-MISMATCH", Severity.major, "MNB-01"),
    ("P1-CHAINAGE-MISMATCH", Severity.minor, "BOX-01"),
    ("P2-BOQ-LINE-ARITHMETIC", Severity.major, "4.02"),
    ("P2-BOQ-TOTAL-MISMATCH", Severity.major, "900000"),
    ("P2-BOQ-DUPLICATE-CODE", Severity.major, "5.01"),
    ("P2-SCHEDULE-TOTAL-MISMATCH", Severity.major, "culvert"),
    ("P3-TECH-CARRIAGEWAY-WIDTH", Severity.critical, "carriageway width"),
    ("P4-MISSING-REQUIRED-SECTION", Severity.major, "Traffic Survey"),
    ("P5-CODE-EDITION-DRIFT", Severity.advisory, "IRC:73"),
]


def _ev(
    eid: str,
    doc_id: str,
    page: int,
    raw_text: str,
    source: str,
    *,
    table_id: str | None = None,
    row: int | None = None,
    attrs: dict | None = None,
) -> Evidence:
    return Evidence(
        id=eid,
        document_id=doc_id,
        page=page,
        bbox=[0.1, 0.1, 0.9, 0.2],
        table_id=table_id,
        row=row,
        raw_text=raw_text,
        source=source,  # type: ignore[arg-type]
        attrs=attrs or {},
    )


def build_seeded_fixture() -> tuple[list[Fact], dict[str, Evidence]]:
    """
    Small synthetic DPR pack containing:
    - Clean matching items (BOX-01 span, MNB-01 chainage within 10 m, BOQ 4.01, IRC:SP:84-2019, etc.)
    - Exactly 13 seeded defects across P1..P5
    - Unchecked units (unreadable_scan, standalone chainage with no_applicable_rule)
    """
    evidences = [
        # Schedule doc: DOC-SCH-01
        _ev("EV-DOC-SCH-01-00001", "DOC-SCH-01", 12, "Schedule of Structures", "table", table_id="T-STR", row=0, attrs={"doc_kind": "schedule"}),
        _ev("EV-DOC-SCH-01-00002", "DOC-SCH-01", 12, "BOX-01 | Box Culvert | 10+100 | 1x4.0 m", "table", table_id="T-STR", row=1, attrs={"doc_kind": "schedule"}),
        _ev("EV-DOC-SCH-01-00003", "DOC-SCH-01", 12, "BOX-02 | Box Culvert | 11+200 | 1x3.0 m", "table", table_id="T-STR", row=2, attrs={"doc_kind": "schedule"}),
        _ev("EV-DOC-SCH-01-00004", "DOC-SCH-01", 13, "MNB-01 | Minor Bridge | 14+000 | 2x12.0 m", "table", table_id="T-STR", row=3, attrs={"doc_kind": "schedule"}),
        _ev("EV-DOC-SCH-01-00005", "DOC-SCH-01", 13, "MNB-02 | Minor Bridge | 16+500 | 1x15.0 m", "table", table_id="T-STR", row=4, attrs={"doc_kind": "schedule"}),
        _ev("EV-DOC-SCH-01-00006", "DOC-SCH-01", 14, "Culverts at 12+450: 4 nos", "table", table_id="T-CNT", row=0, attrs={"doc_kind": "schedule"}),
        _ev("EV-DOC-SCH-01-00007", "DOC-SCH-01", 14, "Total Culverts: 5 nos", "table", table_id="T-CNT", row=1, attrs={"doc_kind": "schedule"}),

        # DPR narrative text doc: DOC-TXT-01
        _ev("EV-DOC-TXT-01-00001", "DOC-TXT-01", 2, "TOC: 1. Executive Summary", "text", attrs={"doc_kind": "dpr_report", "chapter": "TOC"}),
        _ev("EV-DOC-TXT-01-00002", "DOC-TXT-01", 2, "TOC: 2. Traffic Survey", "text", attrs={"doc_kind": "dpr_report", "chapter": "TOC"}),
        _ev("EV-DOC-TXT-01-00003", "DOC-TXT-01", 5, "1. Executive Summary ...", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 1"}),
        _ev("EV-DOC-TXT-01-00004", "DOC-TXT-01", 18, "BOX-01 at 10+100 (1x4.0 m)", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 2"}),
        _ev("EV-DOC-TXT-01-00005", "DOC-TXT-01", 19, "BOX-02 at 11+200 (1x3.0 m)", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 2"}),
        _ev("EV-DOC-TXT-01-00006", "DOC-TXT-01", 22, "MNB-01 at 14+005 (2x12.0 m)", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 2"}),
        _ev("EV-DOC-TXT-01-00007", "DOC-TXT-01", 41, "5 culverts proposed for chainage 12+450", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 3"}),
        _ev("EV-DOC-TXT-01-00008", "DOC-TXT-01", 25, "Carriageway width = 6.5 m (NH, plain)", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 2"}),
        _ev("EV-DOC-TXT-01-00009", "DOC-TXT-01", 25, "Design speed = 100 kmph (NH, plain)", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 2"}),
        _ev("EV-DOC-TXT-01-00010", "DOC-TXT-01", 26, "Geometric design follows IRC:73-2015 Clause 4.1", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 2"}),
        _ev("EV-DOC-TXT-01-00011", "DOC-TXT-01", 30, "Milestone marker at KM 5+000", "text", attrs={"doc_kind": "dpr_report", "chapter": "Chapter 2"}),
        _ev("EV-DOC-TXT-01-00012", "DOC-TXT-01", 44, "[unreadable scanned annexure]", "ocr", attrs={"doc_kind": "dpr_report", "unreadable_scan": True}),

        # Drawing doc: DOC-DRW-01
        _ev("EV-DOC-DRW-01-00001", "DOC-DRW-01", 1, "BOX-01 CH 10+125 SPAN 1x4.0m", "dxf", attrs={"doc_kind": "drawing"}),
        _ev("EV-DOC-DRW-01-00002", "DOC-DRW-01", 2, "MNB-01 CH 14+000 SPAN 2x15.0m", "dxf", attrs={"doc_kind": "drawing"}),
        _ev("EV-DOC-DRW-01-00003", "DOC-DRW-01", 3, "MNB-02 CH 16+500 SPAN 1x15.0m", "dxf", attrs={"doc_kind": "drawing"}),
        _ev("EV-DOC-DRW-01-00004", "DOC-DRW-01", 4, "VUP-99 CH 18+100 SPAN 1x12.0m", "dxf", attrs={"doc_kind": "drawing"}),

        # BOQ doc: DOC-BOQ-01
        _ev("EV-DOC-BOQ-01-00001", "DOC-BOQ-01", 1, "4.01 | Granular Sub-base | 100 cum | 2000 | 200000", "xlsx", row=1, attrs={"doc_kind": "boq"}),
        _ev("EV-DOC-BOQ-01-00002", "DOC-BOQ-01", 1, "4.02 | WMM | 100 cum | 2500 | 300000", "xlsx", row=2, attrs={"doc_kind": "boq"}),
        _ev("EV-DOC-BOQ-01-00003", "DOC-BOQ-01", 1, "5.01 | Bituminous Macadam | 200 cum | 1000 | 200000", "xlsx", row=3, attrs={"doc_kind": "boq"}),
        _ev("EV-DOC-BOQ-01-00004", "DOC-BOQ-01", 2, "5.01 | Bituminous Macadam | 250 cum | 1000 | 250000", "xlsx", row=4, attrs={"doc_kind": "boq"}),
        _ev("EV-DOC-BOQ-01-00005", "DOC-BOQ-01", 2, "TOTAL BOQ AMOUNT: 900000", "xlsx", row=5, attrs={"doc_kind": "boq"}),

        # Reference pack: DOC-REF-01
        _ev("EV-DOC-REF-01-00001", "DOC-REF-01", 14, "IRC:73-2023 Clause 4.2: min carriageway width 7.0 m (NH, plain)", "text", attrs={"doc_kind": "reference"}),
        _ev("EV-DOC-REF-01-00002", "DOC-REF-01", 15, "IRC:73-2023 Clause 4.5: min design speed 100 kmph (NH, plain)", "text", attrs={"doc_kind": "reference"}),
    ]
    evidence_by_id = {e.id: e for e in evidences}

    facts = [
        # Schedule header + structures
        Fact(id="FT-DOC-SCH-01-00001", document_id="DOC-SCH-01", kind="section", key="schedule_header", value="Schedule of Structures", attrs={"doc_kind": "schedule", "schedule_header": True}, evidence_ids=["EV-DOC-SCH-01-00001"]),
        Fact(id="FT-DOC-SCH-01-00002", document_id="DOC-SCH-01", kind="structure", key="BOX-01", value="Box Culvert", attrs={"doc_kind": "schedule", "structure_id": "BOX-01", "structure_type": "culvert", "chainage": "10+100", "chainage_m": 10100}, evidence_ids=["EV-DOC-SCH-01-00002"]),
        Fact(id="FT-DOC-SCH-01-00003", document_id="DOC-SCH-01", kind="span", key="BOX-01:span", value="1x4.0", unit="m", attrs={"doc_kind": "schedule", "structure_id": "BOX-01", "structure_type": "culvert"}, evidence_ids=["EV-DOC-SCH-01-00002"]),
        Fact(id="FT-DOC-SCH-01-00004", document_id="DOC-SCH-01", kind="structure", key="BOX-02", value="Box Culvert", attrs={"doc_kind": "schedule", "structure_id": "BOX-02", "structure_type": "culvert", "chainage": "11+200", "chainage_m": 11200}, evidence_ids=["EV-DOC-SCH-01-00003"]),
        Fact(id="FT-DOC-SCH-01-00005", document_id="DOC-SCH-01", kind="structure", key="MNB-01", value="Minor Bridge", attrs={"doc_kind": "schedule", "structure_id": "MNB-01", "structure_type": "minor_bridge", "chainage": "14+000", "chainage_m": 14000}, evidence_ids=["EV-DOC-SCH-01-00004"]),
        Fact(id="FT-DOC-SCH-01-00006", document_id="DOC-SCH-01", kind="span", key="MNB-01:span", value="2x12.0", unit="m", attrs={"doc_kind": "schedule", "structure_id": "MNB-01", "structure_type": "minor_bridge"}, evidence_ids=["EV-DOC-SCH-01-00004"]),
        Fact(id="FT-DOC-SCH-01-00007", document_id="DOC-SCH-01", kind="structure", key="MNB-02", value="Minor Bridge", attrs={"doc_kind": "schedule", "structure_id": "MNB-02", "structure_type": "minor_bridge", "chainage": "16+500", "chainage_m": 16500}, evidence_ids=["EV-DOC-SCH-01-00005"]),
        # Schedule count & total (4 culverts vs stated total 5 culverts)
        Fact(id="FT-DOC-SCH-01-00008", document_id="DOC-SCH-01", kind="quantity", key="culverts", value=4, unit="nos", attrs={"doc_kind": "schedule", "structure_type": "culvert", "chainage": "12+450", "chainage_m": 12450}, evidence_ids=["EV-DOC-SCH-01-00006"]),
        Fact(id="FT-DOC-SCH-01-00009", document_id="DOC-SCH-01", kind="total", key="culverts_total", value=5, unit="nos", attrs={"doc_kind": "schedule", "structure_type": "culvert"}, evidence_ids=["EV-DOC-SCH-01-00007"]),

        # DPR narrative text
        Fact(id="FT-DOC-TXT-01-00001", document_id="DOC-TXT-01", kind="section", key="toc:exec_summary", value="Executive Summary", attrs={"doc_kind": "dpr_report", "in_toc": True, "section_name": "Executive Summary"}, evidence_ids=["EV-DOC-TXT-01-00001"]),
        Fact(id="FT-DOC-TXT-01-00002", document_id="DOC-TXT-01", kind="section", key="toc:traffic_survey", value="Traffic Survey", attrs={"doc_kind": "dpr_report", "in_toc": True, "section_name": "Traffic Survey"}, evidence_ids=["EV-DOC-TXT-01-00002"]),
        Fact(id="FT-DOC-TXT-01-00003", document_id="DOC-TXT-01", kind="section", key="exec_summary", value="Executive Summary", attrs={"doc_kind": "dpr_report", "in_toc": False, "section_name": "Executive Summary"}, evidence_ids=["EV-DOC-TXT-01-00003"]),
        Fact(id="FT-DOC-TXT-01-00004", document_id="DOC-TXT-01", kind="structure", key="BOX-01", value="Box Culvert", attrs={"doc_kind": "dpr_report", "structure_id": "BOX-01", "structure_type": "culvert", "chainage": "10+100", "chainage_m": 10100}, evidence_ids=["EV-DOC-TXT-01-00004"]),
        Fact(id="FT-DOC-TXT-01-00005", document_id="DOC-TXT-01", kind="structure", key="BOX-02", value="Box Culvert", attrs={"doc_kind": "dpr_report", "structure_id": "BOX-02", "structure_type": "culvert", "chainage": "11+200", "chainage_m": 11200}, evidence_ids=["EV-DOC-TXT-01-00005"]),
        # MNB-01 chainage 14+005 (5 m diff <= 10 m tolerance -> NO chainage observation)
        Fact(id="FT-DOC-TXT-01-00006", document_id="DOC-TXT-01", kind="structure", key="MNB-01", value="Minor Bridge", attrs={"doc_kind": "dpr_report", "structure_id": "MNB-01", "structure_type": "minor_bridge", "chainage": "14+005", "chainage_m": 14005}, evidence_ids=["EV-DOC-TXT-01-00006"]),
        # Count mismatch: 5 culverts at 12+450 vs 4 in schedule
        Fact(id="FT-DOC-TXT-01-00007", document_id="DOC-TXT-01", kind="quantity", key="culverts", value=5, unit="nos", attrs={"doc_kind": "dpr_report", "structure_type": "culvert", "chainage": "12+450", "chainage_m": 12450}, evidence_ids=["EV-DOC-TXT-01-00007"]),
        # Design params: carriageway_width fails (6.5 < 7.0), design_speed passes (100 >= 100)
        Fact(id="FT-DOC-TXT-01-00008", document_id="DOC-TXT-01", kind="design_param", key="carriageway_width", value=6.5, unit="m", attrs={"doc_kind": "dpr_report", "road_category": "NH", "terrain": "plain"}, evidence_ids=["EV-DOC-TXT-01-00008"]),
        Fact(id="FT-DOC-TXT-01-00009", document_id="DOC-TXT-01", kind="design_param", key="design_speed", value=100, unit="kmph", attrs={"doc_kind": "dpr_report", "road_category": "NH", "terrain": "plain"}, evidence_ids=["EV-DOC-TXT-01-00009"]),
        # Code edition drift: IRC:73-2015 vs reference IRC:73-2023
        Fact(id="FT-DOC-TXT-01-00010", document_id="DOC-TXT-01", kind="clause_ref", key="IRC:73", value="2015", attrs={"doc_kind": "dpr_report", "code": "IRC:73", "clause": "4.1", "edition": "2015"}, evidence_ids=["EV-DOC-TXT-01-00010"]),
        # Standalone chainage -> CoverageUnit unchecked (no_applicable_rule)
        Fact(id="FT-DOC-TXT-01-00011", document_id="DOC-TXT-01", kind="chainage", key="milestone_5km", value="5+000", attrs={"doc_kind": "dpr_report"}, evidence_ids=["EV-DOC-TXT-01-00011"]),

        # Drawing facts
        # BOX-01: chainage 10+125 vs 10+100 (25 m > 10 m tolerance -> P1-CHAINAGE-MISMATCH)
        # BOX-01: span 4000 mm == 1x4.0 m -> NO span mismatch!
        Fact(id="FT-DOC-DRW-01-00001", document_id="DOC-DRW-01", kind="structure", key="BOX-01", value="Box Culvert", attrs={"doc_kind": "drawing", "structure_id": "BOX-01", "structure_type": "culvert", "chainage": "10+125", "chainage_m": 10125}, evidence_ids=["EV-DOC-DRW-01-00001"]),
        Fact(id="FT-DOC-DRW-01-00002", document_id="DOC-DRW-01", kind="span", key="BOX-01:span", value=4000, unit="mm", attrs={"doc_kind": "drawing", "structure_id": "BOX-01", "structure_type": "culvert"}, evidence_ids=["EV-DOC-DRW-01-00001"]),
        # MNB-01: span 2x15.0 m vs 2x12.0 m -> P1-SPAN-DIM-MISMATCH
        Fact(id="FT-DOC-DRW-01-00003", document_id="DOC-DRW-01", kind="structure", key="MNB-01", value="Minor Bridge", attrs={"doc_kind": "drawing", "structure_id": "MNB-01", "structure_type": "minor_bridge", "chainage": "14+000", "chainage_m": 14000}, evidence_ids=["EV-DOC-DRW-01-00002"]),
        Fact(id="FT-DOC-DRW-01-00004", document_id="DOC-DRW-01", kind="span", key="MNB-01:span", value="2x15.0", unit="m", attrs={"doc_kind": "drawing", "structure_id": "MNB-01", "structure_type": "minor_bridge"}, evidence_ids=["EV-DOC-DRW-01-00002"]),
        # MNB-02: present in drawing & schedule, missing in text -> P1-STRUCT-MISSING-IN-TEXT
        Fact(id="FT-DOC-DRW-01-00005", document_id="DOC-DRW-01", kind="structure", key="MNB-02", value="Minor Bridge", attrs={"doc_kind": "drawing", "structure_id": "MNB-02", "structure_type": "minor_bridge", "chainage": "16+500", "chainage_m": 16500}, evidence_ids=["EV-DOC-DRW-01-00003"]),
        # VUP-99: present in drawing, missing in schedule -> P1-STRUCT-MISSING-IN-SCHEDULE
        Fact(id="FT-DOC-DRW-01-00006", document_id="DOC-DRW-01", kind="structure", key="VUP-99", value="VUP", attrs={"doc_kind": "drawing", "structure_id": "VUP-99", "structure_type": "vup", "chainage": "18+100", "chainage_m": 18100}, evidence_ids=["EV-DOC-DRW-01-00004"]),

        # BOQ facts (4.01 clean, 4.02 arithmetic error, 5.01 duplicate code with different qty, total mismatch 950000 vs 900000)
        Fact(id="FT-DOC-BOQ-01-00001", document_id="DOC-BOQ-01", kind="boq_line", key="4.01", value=200000.0, unit="INR", attrs={"doc_kind": "boq", "item_code": "4.01", "quantity": 100.0, "rate": 2000.0, "unit": "cum"}, evidence_ids=["EV-DOC-BOQ-01-00001"]),
        Fact(id="FT-DOC-BOQ-01-00002", document_id="DOC-BOQ-01", kind="boq_line", key="4.02", value=300000.0, unit="INR", attrs={"doc_kind": "boq", "item_code": "4.02", "quantity": 100.0, "rate": 2500.0, "unit": "cum"}, evidence_ids=["EV-DOC-BOQ-01-00002"]),
        Fact(id="FT-DOC-BOQ-01-00003", document_id="DOC-BOQ-01", kind="boq_line", key="5.01", value=200000.0, unit="INR", attrs={"doc_kind": "boq", "item_code": "5.01", "quantity": 200.0, "rate": 1000.0, "unit": "cum"}, evidence_ids=["EV-DOC-BOQ-01-00003"]),
        Fact(id="FT-DOC-BOQ-01-00004", document_id="DOC-BOQ-01", kind="boq_line", key="5.01", value=250000.0, unit="INR", attrs={"doc_kind": "boq", "item_code": "5.01", "quantity": 250.0, "rate": 1000.0, "unit": "cum"}, evidence_ids=["EV-DOC-BOQ-01-00004"]),
        Fact(id="FT-DOC-BOQ-01-00005", document_id="DOC-BOQ-01", kind="total", key="boq_grand_total", value=900000.0, unit="INR", attrs={"doc_kind": "boq", "total_type": "boq"}, evidence_ids=["EV-DOC-BOQ-01-00005"]),

        # Reference pack facts
        Fact(id="FT-DOC-REF-01-00001", document_id="DOC-REF-01", kind="clause_ref", key="carriageway_width", value=7.0, unit="m", attrs={"doc_kind": "reference", "code": "IRC:73", "clause": "4.2", "edition": "2023", "param_key": "carriageway_width", "min_value": 7.0, "road_category": "NH", "terrain": "plain"}, evidence_ids=["EV-DOC-REF-01-00001"]),
        Fact(id="FT-DOC-REF-01-00002", document_id="DOC-REF-01", kind="clause_ref", key="design_speed", value=100, unit="kmph", attrs={"doc_kind": "reference", "code": "IRC:73", "clause": "4.5", "edition": "2023", "param_key": "design_speed", "min_value": 100, "road_category": "NH", "terrain": "plain"}, evidence_ids=["EV-DOC-REF-01-00002"]),
    ]

    return facts, evidence_by_id
