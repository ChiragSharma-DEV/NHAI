"""Regression tests for .pptx/.kmz out_of_scope handling and sparse XLSX max_row guard."""

from __future__ import annotations

import time
from pathlib import Path

import openpyxl
from fastapi.testclient import TestClient

from app.core.config import MAX_UPLOAD_BYTES
from app.main import app
from app.models.db import init_db, reset_engine
from app.schemas import DocKind
from pipeline.extract import extract_document


def test_upload_limit_and_out_of_scope_coverage(tmp_path: Path, monkeypatch) -> None:
    assert MAX_UPLOAD_BYTES >= 500 * 1024 * 1024

    storage = tmp_path / "storage"
    monkeypatch.setenv("DPR_STORAGE", str(storage))
    reset_engine()
    init_db()
    try:
        with TestClient(app) as client:
            run_id = client.post("/api/runs", json={"name": "OOS Test"}).json()["id"]
            up = client.post(
                f"/api/runs/{run_id}/documents",
                files=[
                    ("files", ("deck.pptx", b"PK\x03\x04pptx", "application/octet-stream")),
                    ("files", ("align.kmz", b"PK\x03\x04kmz", "application/octet-stream")),
                ],
            )
            assert up.status_code == 201, up.text
            assert len(up.json()) == 2

            proc = client.post(f"/api/runs/{run_id}/process")
            assert proc.status_code == 202
            deadline = time.monotonic() + 10.0
            state = proc.json()
            while state["status"] == "processing" and time.monotonic() < deadline:
                time.sleep(0.05)
                state = client.get(f"/api/runs/{run_id}").json()

            assert state["status"] == "ready"
            cov = client.get(f"/api/runs/{run_id}/coverage").json()
            reasons = [u["unchecked_reason"] for u in cov["unchecked"]]
            assert reasons.count("out_of_scope") == 2
    finally:
        reset_engine()


def test_xlsx_ignores_trailing_empty_styled_rows(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "sparse_boq.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOQ"
    ws.append(["Item Code", "Description", "Quantity", "Unit", "Rate", "Amount"])
    ws.append(["1.1", "Earthwork", 100, "cum", 200, 20000])
    # Simulate empty styled cell far down the sheet (inflates ws.max_row to 50000)
    ws.cell(50000, 1).value = None
    ws.cell(50000, 1).number_format = "0.00"
    wb.save(xlsx_path)
    wb.close()

    t0 = time.monotonic()
    facts, evidence = extract_document(xlsx_path, "DOC-TEST0001", DocKind.boq)
    elapsed = time.monotonic() - t0
    assert elapsed < 2.0
    assert len(evidence) == 2
    assert any(f.kind == "boq_line" for f in facts)
