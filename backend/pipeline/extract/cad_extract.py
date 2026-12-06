from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract.ids import IdGenerator
from pipeline.extract.patterns import (
    extract_chainages_from_text,
    extract_structure_ids,
    format_chainage,
    parse_dimensions,
    parse_span,
)
from pipeline.extract.tables import _infer_structure_type

logger = logging.getLogger(__name__)


def _extract_entity_text(entity: Any) -> str:
    etype = entity.dxftype()
    if etype == "TEXT":
        return str(entity.dxf.text or "").strip()
    if etype == "MTEXT":
        try:
            return str(entity.plain_text() or "").strip()
        except Exception:
            return str(entity.text or "").strip()
    return ""


def _entity_insert_xy(entity: Any) -> list[float] | None:
    try:
        pt = entity.dxf.insert
        return [round(float(pt.x), 3), round(float(pt.y), 3)]
    except Exception:
        return None


def extract_dxf(
    path: Path,
    document_id: str,
    id_gen: IdGenerator,
    kind: DocKind = DocKind.drawing,
) -> tuple[list[Fact], list[Evidence]]:
    """Extract TEXT and MTEXT entities from DXF into Evidence (source='dxf') and Facts."""
    import ezdxf

    facts: list[Fact] = []
    evidence: list[Evidence] = []

    doc = ezdxf.readfile(str(path))
    row_counter = 0

    # Iterate modelspace first, then other non-model layouts deterministically
    layouts = [doc.modelspace()]
    for name in sorted(doc.layouts.names()):
        if name.lower() != "model":
            layouts.append(doc.layouts.get(name))

    for layout in layouts:
        layout_name = getattr(layout, "name", "Model")
        entities = [e for e in layout if e.dxftype() in ("TEXT", "MTEXT")]
        # Deterministic ordering by handle/coordinates/text
        for entity in entities:
            text = _extract_entity_text(entity)
            if not text:
                continue

            layer = str(getattr(entity.dxf, "layer", "0"))
            xy = _entity_insert_xy(entity)
            ev = Evidence(
                id=id_gen.next_ev(),
                document_id=document_id,
                page=1,
                bbox=None,
                table_id=layer,
                row=row_counter,
                raw_text=text,
                source="dxf",
                attrs={
                    "entity_type": entity.dxftype(),
                    "layer": layer,
                    "layout": layout_name,
                    "insert": xy,
                    "doc_kind": kind.value,
                },
            )
            evidence.append(ev)
            row_counter += 1

            sids = extract_structure_ids(text, require_context=True)
            chs = extract_chainages_from_text(text)

            for sid in sids:
                stype = _infer_structure_type(sid)
                span_parsed = parse_span(text, allow_bare=False)
                dim_parsed = None if span_parsed else parse_dimensions(text)
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="structure",
                        key=sid,
                        value=stype or text,
                        unit=None,
                        attrs={
                            "source": "dxf",
                            "layer": layer,
                            "layout": layout_name,
                            "type": stype,
                            "structure_type": stype,
                            "structure_id": sid,
                            "span": span_parsed,
                            "dimensions": dim_parsed,
                            "label": text,
                            "doc_kind": kind.value,
                        },
                        evidence_ids=[ev.id],
                    )
                )
                if span_parsed:
                    facts.append(
                        Fact(
                            id=id_gen.next_ft(),
                            document_id=document_id,
                            kind="span",
                            key=sid,
                            value=span_parsed["total_span_m"],
                            unit="m",
                            attrs={
                                **span_parsed,
                                "source": "dxf",
                                "layer": layer,
                                "structure_id": sid,
                                "doc_kind": kind.value,
                            },
                            evidence_ids=[ev.id],
                        )
                    )
                if dim_parsed:
                    facts.append(
                        Fact(
                            id=id_gen.next_ft(),
                            document_id=document_id,
                            kind="dimension",
                            key=sid,
                            value=dim_parsed.get("raw"),
                            unit=dim_parsed.get("unit"),
                            attrs={
                                **dim_parsed,
                                "dimension_name": "dimension",
                                "source": "dxf",
                                "layer": layer,
                                "structure_id": sid,
                                "doc_kind": kind.value,
                            },
                            evidence_ids=[ev.id],
                        )
                    )

            for ch_m, ch_raw in chs:
                attrs: dict[str, Any] = {
                    "raw": ch_raw,
                    "source": "dxf",
                    "layer": layer,
                    "layout": layout_name,
                    "doc_kind": kind.value,
                }
                if sids:
                    attrs["structure_id"] = sids[0]
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="chainage",
                        key=format_chainage(ch_m),
                        value=ch_m,
                        unit="m",
                        attrs=attrs,
                        evidence_ids=[ev.id],
                    )
                )

    return facts, evidence


def extract_dwg(
    path: Path,
    document_id: str,
    id_gen: IdGenerator,
    kind: DocKind = DocKind.drawing,
) -> tuple[list[Fact], list[Evidence]]:
    """Convert DWG via ODAFileConverter if on PATH, else emit a conversion-needed Fact."""
    oda_exe = shutil.which("ODAFileConverter") or shutil.which("ODAFileConverter.exe")
    if oda_exe:
        try:
            with tempfile.TemporaryDirectory(prefix="dwg_conv_") as tmpdir:
                tmp_path = Path(tmpdir)
                in_dir = tmp_path / "in"
                out_dir = tmp_path / "out"
                in_dir.mkdir()
                out_dir.mkdir()
                copied = in_dir / path.name
                shutil.copy2(path, copied)

                cmd = [
                    oda_exe,
                    str(in_dir),
                    str(out_dir),
                    "ACAD2018",
                    "DXF",
                    "0",
                    "1",
                    path.name,
                ]
                subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60)
                dxf_path = out_dir / f"{path.stem}.dxf"
                if dxf_path.exists():
                    return extract_dxf(dxf_path, document_id=document_id, id_gen=id_gen, kind=kind)
                logger.warning("ODAFileConverter finished but did not produce %s", dxf_path)
        except Exception as exc:
            logger.warning("ODAFileConverter failed for %s: %s", path, exc)

    else:
        logger.warning("ODAFileConverter not found on PATH; cannot convert DWG %s", path.name)

    ev = Evidence(
        id=id_gen.next_ev(),
        document_id=document_id,
        page=1,
        bbox=None,
        table_id=None,
        row=None,
        raw_text=f"DWG conversion needed for {path.name}: ODAFileConverter not available on PATH",
        source="dxf",
        attrs={"format": "dwg", "conversion_needed": True, "filename": path.name, "doc_kind": kind.value},
    )
    ft = Fact(
        id=id_gen.next_ft(),
        document_id=document_id,
        kind="section",
        key="dwg_conversion_needed",
        value=f"Conversion needed for {path.name} (ODAFileConverter not available)",
        unit=None,
        attrs={"format": "dwg", "conversion_needed": True, "filename": path.name, "doc_kind": kind.value},
        evidence_ids=[ev.id],
    )
    return [ft], [ev]
