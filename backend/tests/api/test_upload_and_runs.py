"""Tests for health, OpenAPI contract coverage, runs, uploads, pages, and export."""

from __future__ import annotations

import hashlib
import sys
import types

import pytest
from fastapi.testclient import TestClient

import app.api.runs as runs_api
import app.core.config as app_config
from app.core.config import MAX_UPLOAD_BYTES, get_settings
from app.schemas import DocKind, Document, Evidence, Observation, Run


def test_health_and_openapi_routes(client: TestClient) -> None:
    resp_root = client.get("/health")
    assert resp_root.status_code == 200
    assert resp_root.json()["status"] == "ok"

    resp_api = client.get("/api/health")
    assert resp_api.status_code == 200
    assert resp_api.json()["status"] == "ok"

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]

    expected_routes = {
        "/api/runs": {"post", "get"},
        "/api/runs/{run_id}": {"get"},
        "/api/runs/{run_id}/documents": {"post", "get"},
        "/api/runs/{run_id}/process": {"post"},
        "/api/runs/{run_id}/observations": {"get"},
        "/api/runs/{run_id}/facts": {"get"},
        "/api/runs/{run_id}/reconciliation": {"get"},
        "/api/runs/{run_id}/coverage": {"get"},
        "/api/runs/{run_id}/export": {"get"},
        "/api/documents/{doc_id}": {"get"},
        "/api/documents/{doc_id}/pages/{page_no}.png": {"get"},
        "/api/evidence/{evidence_id}": {"get"},
        "/api/observations/{obs_id}": {"get"},
        "/api/observations/{obs_id}/decision": {"post"},
        "/api/observations/{obs_id}/precedents": {"get"},
        "/api/audit": {"get"},
        "/api/audit/verify": {"post"},
        "/api/health": {"get"},
    }
    for route, methods in expected_routes.items():
        assert route in paths, f"Missing route {route} in OpenAPI"
        for method in methods:
            assert method in paths[route], f"Missing {method.upper()} {route}"


def test_upload_stores_file_and_hash_matches(client: TestClient) -> None:
    run_resp = client.post("/api/runs", json={"name": "NH-44 DPR Package"})
    assert run_resp.status_code == 201
    run_id = run_resp.json()["id"]
    assert run_id.startswith("RUN-")

    payload = b"%PDF-1.4\nSample DPR content for SHA-256 verification\n"
    expected_hash = hashlib.sha256(payload).hexdigest()

    upload_resp = client.post(
        f"/api/runs/{run_id}/documents",
        files=[("files", ("dpr_vol1.pdf", payload, "application/pdf"))],
        data={"kind": DocKind.dpr_report.value},
    )
    assert upload_resp.status_code == 201
    docs = upload_resp.json()
    assert len(docs) == 1
    doc = docs[0]
    assert doc["id"].startswith("DOC-")
    assert doc["sha256"] == expected_hash
    assert doc["size_bytes"] == len(payload)
    assert doc["kind"] == DocKind.dpr_report.value

    stored_files = list((get_settings().uploads_dir / run_id).iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].read_bytes() == payload

    run_check = client.get(f"/api/runs/{run_id}")
    assert run_check.status_code == 200
    assert run_check.json()["document_count"] == 1


def test_upload_validation_and_payload_too_large(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert MAX_UPLOAD_BYTES == 524288000

    run_id = client.post("/api/runs", json={"name": "Upload Guard Run"}).json()["id"]

    for bad_name in ("malware.exe", "archive.zip"):
        bad_ext = client.post(
            f"/api/runs/{run_id}/documents",
            files=[("files", (bad_name, b"PK\x03\x04", "application/octet-stream"))],
        )
        assert bad_ext.status_code == 400
        assert bad_ext.json()["error"]["code"] == "VALIDATION"

    monkeypatch.setattr(runs_api, "UPLOAD_CHUNK_SIZE", 4)
    monkeypatch.setattr(runs_api, "MAX_UPLOAD_BYTES", 10)
    too_big = client.post(
        f"/api/runs/{run_id}/documents",
        files=[("files", ("big.txt", b"0123456789ABCDEF", "text/plain"))],
    )
    assert too_big.status_code == 413
    assert too_big.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
    assert list((get_settings().uploads_dir / run_id).iterdir()) == []

    # Also verify patching app.core.config.MAX_UPLOAD_BYTES is respected
    monkeypatch.setattr(runs_api, "MAX_UPLOAD_BYTES", MAX_UPLOAD_BYTES)
    monkeypatch.setattr(app_config, "MAX_UPLOAD_BYTES", 8)
    too_big_cfg = client.post(
        f"/api/runs/{run_id}/documents",
        files=[("files", ("big2.txt", b"0123456789", "text/plain"))],
    )
    assert too_big_cfg.status_code == 413
    assert too_big_cfg.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_out_of_scope_pptx_and_kmz_recorded_and_in_coverage(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_id = client.post("/api/runs", json={"name": "OOS Upload Run"}).json()["id"]

    classify_calls: list[str] = []
    ingest_stub = types.ModuleType("pipeline.ingest")

    def fail_if_called(path: object) -> DocKind:
        classify_calls.append(str(path))
        raise AssertionError("out-of-scope files must not be parsed")

    ingest_stub.classify = fail_if_called  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pipeline.ingest", ingest_stub)

    resp = client.post(
        f"/api/runs/{run_id}/documents",
        files=[
            ("files", ("briefing.pptx", b"PK\x03\x04pptx-data", "application/octet-stream")),
            ("files", ("alignment.kmz", b"PK\x03\x04kmz-data", "application/octet-stream")),
        ],
    )
    assert resp.status_code == 201
    docs = resp.json()
    assert len(docs) == 2
    assert classify_calls == []
    for doc in docs:
        assert doc["kind"] == DocKind.other.value
        assert doc["error"] == "out_of_scope"

    cov = client.get(f"/api/runs/{run_id}/coverage")
    assert cov.status_code == 200
    cov_body = cov.json()
    assert cov_body["total"] == 2
    assert cov_body["checked"] == 0
    assert cov_body["percent"] == 0.0
    assert [u["unchecked_reason"] for u in cov_body["unchecked"]] == [
        "out_of_scope",
        "out_of_scope",
    ]
    assert {u["ref"] for u in cov_body["unchecked"]} == {"briefing.pptx", "alignment.kmz"}


def test_page_image_serving_and_404(client: TestClient) -> None:
    run_id = client.post("/api/runs", json={"name": "Page Test"}).json()["id"]
    doc_id = client.post(
        f"/api/runs/{run_id}/documents",
        files=[("files", ("plan.pdf", b"%PDF-1.4", "application/pdf"))],
    ).json()[0]["id"]

    missing_resp = client.get(f"/api/documents/{doc_id}/pages/1.png")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "NOT_FOUND"

    page_dir = get_settings().pages_dir / doc_id
    page_dir.mkdir(parents=True, exist_ok=True)
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    (page_dir / "1.png").write_bytes(png_bytes)

    ok_resp = client.get(f"/api/documents/{doc_id}/pages/1.png")
    assert ok_resp.status_code == 200
    assert ok_resp.headers["content-type"] == "image/png"
    assert ok_resp.content == png_bytes


def test_export_annexure_headers_and_not_implemented(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_id = client.post("/api/runs", json={"name": "Export Run"}).json()["id"]

    stub_mod = types.ModuleType("pipeline.report")

    def fake_build_annexure(
        run: Run,
        observations: list[Observation],
        coverage: object,
        evidence_by_id: dict[str, Evidence],
        fmt: str,
    ) -> bytes:
        assert run.id == run_id
        assert fmt == "pdf"
        return b"%PDF-1.4 annexure"

    stub_mod.build_annexure = fake_build_annexure  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pipeline.report", stub_mod)

    resp = client.get(f"/api/runs/{run_id}/export?format=pdf")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    short_id = run_id.removeprefix("RUN-")
    assert f'filename="DPR_review_{short_id}.pdf"' in resp.headers["content-disposition"]
    assert resp.content == b"%PDF-1.4 annexure"

    # Also ensure Document model validates round-trip
    doc_resp = client.get(f"/api/runs/{run_id}/documents")
    assert doc_resp.status_code == 200
    assert [Document.model_validate(d) for d in doc_resp.json()] == []
