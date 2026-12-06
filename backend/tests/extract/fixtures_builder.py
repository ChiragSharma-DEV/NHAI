from __future__ import annotations

from pathlib import Path

import ezdxf
import openpyxl
from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image as RLImage
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def ensure_fixtures(base_dir: Path = FIXTURES_DIR) -> dict[str, Path]:
    """Generate deterministic synthetic fixtures for extraction tests."""
    base_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    styles = getSampleStyleSheet()

    # 1. DPR Report PDF
    dpr_path = base_dir / "dpr_main_report.pdf"
    doc = SimpleDocTemplate(str(dpr_path), pagesize=A4)
    story = [
        Paragraph("CHAPTER 1: INTRODUCTION", styles["Heading1"]),
        Paragraph(
            "This Detailed Project Report covers upgradation from Ch. 0+000 to KM 12+450 "
            "and ends at Km 25.500. Design Speed: 100 kmph. Carriageway Width: 7.0 m.",
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph("2.1 Cross Drainage Structures", styles["Heading2"]),
        Paragraph(
            "A Major Bridge MJB-1 is proposed at KM 12+450 with 3 x 25 m span arrangement.",
            styles["Normal"],
        ),
    ]
    doc.build(story)
    paths["dpr"] = dpr_path

    # 2. Schedule PDF with merged cell
    sched_path = base_dir / "technical_schedule.pdf"
    sdoc = SimpleDocTemplate(str(sched_path), pagesize=A4)
    sched_data = [
        ["Structure ID", "Type", "Chainage", "Span", "Dimensions", "Qty", "Unit"],
        ["MJB-01", "Major Bridge", "KM 12+450", "3 x 25 m", "12.0 x 5.5 m", "1200", "cu.m"],
        [None, None, None, None, "12.0 x 5.5 m", "45", "MT"],
        ["HPC-02", "Hume Pipe Culvert", "14+200", "1 x 1.2 m", "1200 mm dia", "24", "rmt"],
    ]
    tbl = Table(sched_data, colWidths=[65, 85, 70, 65, 85, 45, 45])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.75, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("SPAN", (0, 1), (0, 2)),
                ("SPAN", (1, 1), (1, 2)),
                ("SPAN", (2, 1), (2, 2)),
                ("SPAN", (3, 1), (3, 2)),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    sdoc.build([Paragraph("Schedule of Structures", styles["Heading2"]), Spacer(1, 8), tbl])
    paths["schedule_merged"] = sched_path

    # 3. BOQ PDF
    boq_pdf_path = base_dir / "boq_abstract.pdf"
    bdoc = SimpleDocTemplate(str(boq_pdf_path), pagesize=A4)
    boq_data = [
        ["Item Code", "Description", "Unit", "Qty", "Rate", "Amount"],
        ["3.01", "Earthwork in excavation at Km 5+200", "cu.m", "2,000", "150", "3,00,000"],
        ["4.02", "Bituminous Macadam", "sq.m", "1,500", "400", "6,00,000"],
        ["", "Grand Total", "", "", "", "9,00,000"],
    ]
    btbl = Table(boq_data, colWidths=[55, 175, 45, 55, 55, 75])
    btbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.75, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    bdoc.build([Paragraph("BILL OF QUANTITIES", styles["Heading2"]), Spacer(1, 8), btbl])
    paths["boq_pdf"] = boq_pdf_path

    # 4. BOQ XLSX
    boq_xlsx_path = base_dir / "boq_estimate.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOQ"
    ws.append(["Item Code", "Description", "Unit", "Qty", "Rate", "Amount"])
    ws.append(["1.01", "Clearing and grubbing from KM 0+000", "ha", 10, 50000, 500000])
    ws.append(["2.01", "PCC M15 in foundations", "cu.m", "250", "4,800", "12,00,000"])
    ws.append(["", "Total Amount", "", "", "", "17,00,000"])
    wb.save(boq_xlsx_path)
    wb.close()
    paths["boq_xlsx"] = boq_xlsx_path

    # 5. Reference IRC PDF
    ref_path = base_dir / "IRC_SP_84_2019.pdf"
    rdoc = SimpleDocTemplate(str(ref_path), pagesize=A4)
    rstory = [
        Paragraph("INDIAN ROADS CONGRESS", styles["Title"]),
        Paragraph("IRC:SP:84-2019", styles["Heading1"]),
        Paragraph("Manual of Specifications and Standards (2019 Edition)", styles["Normal"]),
        PageBreak(),
        Paragraph("4.2.1 Design Speed", styles["Heading2"]),
        Paragraph("Table 4.1: Minimum Design Speed for Plain Terrain", styles["Heading3"]),
        Paragraph("The ruling design speed shall be 100 kmph.", styles["Normal"]),
    ]
    rdoc.build(rstory)
    paths["reference"] = ref_path

    # 6. Scanned PDF (image only, no text layer)
    scan_img_path = base_dir / "_scan_tmp.png"
    img = Image.new("RGB", (600, 200), color="white")
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 580, 180], outline="black", width=2)
    draw.text((40, 80), "SCANNED PAGE KM 10+500 VUP-01", fill="black")
    img.save(scan_img_path)

    scan_pdf_path = base_dir / "scanned_annexure.pdf"
    scdoc = SimpleDocTemplate(str(scan_pdf_path), pagesize=A4)
    scdoc.build([RLImage(str(scan_img_path), width=400, height=133)])
    scan_img_path.unlink(missing_ok=True)
    paths["scanned"] = scan_pdf_path

    # 7. DXF Drawing
    dxf_path = base_dir / "alignment_plan.dxf"
    dxf_doc = ezdxf.new("R2010")
    msp = dxf_doc.modelspace()
    msp.add_text("VUP-01 AT KM 12+450", dxfattribs={"height": 2.5, "layer": "STRUCTURES"}).set_placement((100, 200))
    msp.add_mtext("MJB-02 (3 x 25 m) CH 18+750", dxfattribs={"char_height": 2.5, "layer": "BRIDGES"}).set_location((300, 200))
    msp.add_text("NORTH ARROW", dxfattribs={"height": 1.5, "layer": "ANNOT"}).set_placement((10, 10))
    dxf_doc.saveas(dxf_path)
    paths["dxf"] = dxf_path

    # 8. Dummy DWG file
    dwg_path = base_dir / "gad_bridge.dwg"
    dwg_path.write_bytes(b"AC1027\x00\x00\x00\x00DUMMY_DWG")
    paths["dwg"] = dwg_path

    return paths
