"""End-to-end smoke test against the seeded sample pack using FastAPI TestClient."""

from __future__ import annotations

import io
import sys
import time
from collections.abc import Generator
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402
from app.models.db import init_db, reset_engine  # noqa: E402
from eval.seeded.make_seeded import generate_seeded_pack  # noqa: E402

SAMPLE_DIR = REPO_ROOT / "data" / "sample"


def _sample_files() -> list[Path]:
    if not SAMPLE_DIR.exists():
        return []
    return sorted(
        [p for p in SAMPLE_DIR.iterdir() if p.is_file() and not p.name.startswith(".")],
        key=lambda p: p.name,
    )


@pytest.fixture()
def e2e_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    storage_target = tmp_path / "storage"
    monkeypatch.setenv("DPR_STORAGE", str(storage_target))
    reset_engine()
    init_db()
    with TestClient(app) as client:
        yield client
    reset_engine()


def test_e2e_seeded_pack_workflow(e2e_client: TestClient, tmp_path: Path) -> None:
    sample_files = _sample_files()
    if not sample_files:
        pytest.skip(
            f"Sample DPR pack absent: {SAMPLE_DIR} is missing or empty. "
            "Place organisers' sample pack in data/sample/ to run the E2E smoke test."
        )

    seeded_dir = tmp_path / "seeded_pack"
    ground_truth_path = tmp_path / "ground_truth.json"
    generate_seeded_pack(
        sample_dir=SAMPLE_DIR,
        output_dir=seeded_dir,
        ground_truth_path=ground_truth_path,
    )

    seeded_files = sorted(
        [p for p in seeded_dir.iterdir() if p.is_file() and not p.name.startswith(".")],
        key=lambda p: p.name,
    )
    assert seeded_files, "Seeded pack generation produced no files"

    # 1. Create run
    run_resp = e2e_client.post("/api/runs", json={"name": "E2E Smoke Seeded Run"})
    assert run_resp.status_code == 201, run_resp.text
    run_id = run_resp.json()["id"]

    # 2. Upload seeded pack
    multipart_files = [
        ("files", (p.name, p.read_bytes(), "application/octet-stream"))
        for p in seeded_files
    ]
    upload_resp = e2e_client.post(f"/api/runs/{run_id}/documents", files=multipart_files)
    assert upload_resp.status_code == 201, upload_resp.text
    uploaded_docs = upload_resp.json()
    assert len(uploaded_docs) == len(seeded_files)

    # 3. Process run and wait for completion
    proc_resp = e2e_client.post(f"/api/runs/{run_id}/process")
    assert proc_resp.status_code == 202, proc_resp.text

    deadline = time.monotonic() + 120.0
    run_state = proc_resp.json()
    while run_state["status"] == "processing" and time.monotonic() < deadline:
        time.sleep(0.1)
        poll_resp = e2e_client.get(f"/api/runs/{run_id}")
        assert poll_resp.status_code == 200
        run_state = poll_resp.json()

    assert run_state["status"] == "ready", (
        f"Run ended in status={run_state['status']!r}, error={run_state.get('error')!r}, "
        f"warnings={run_state.get('warnings')!r}"
    )

    # 4. List observations
    obs_resp = e2e_client.get(f"/api/runs/{run_id}/observations")
    assert obs_resp.status_code == 200, obs_resp.text
    observations = obs_resp.json()
    assert len(observations) >= 2, (
        f"Expected at least 2 observations for accept+reject smoke test, got {len(observations)}"
    )

    # Prefer non-critical observations for analyst role when available, else use approver
    non_critical = [o for o in observations if o["severity"] != "critical"]
    first_obs = non_critical[0] if non_critical else observations[0]
    remaining = [o for o in observations if o["id"] != first_obs["id"]]
    second_obs = remaining[0]

    # 5. Post accept and reject decisions
    accept_role = "approver" if first_obs["severity"] == "critical" else "analyst"
    accept_resp = e2e_client.post(
        f"/api/observations/{first_obs['id']}/decision",
        json={
            "action": "accept",
            "reason": "Verified during E2E smoke test.",
            "new_severity": None,
            "actor_name": "QA Smoke Officer",
            "actor_role": accept_role,
        },
    )
    assert accept_resp.status_code == 200, accept_resp.text
    assert accept_resp.json()["status"] == "accepted"

    reject_role = "approver" if second_obs["severity"] == "critical" else "analyst"
    reject_resp = e2e_client.post(
        f"/api/observations/{second_obs['id']}/decision",
        json={
            "action": "reject",
            "reason": "Rejected during E2E smoke verification with valid justification.",
            "new_severity": None,
            "actor_name": "QA Smoke Officer",
            "actor_role": reject_role,
        },
    )
    assert reject_resp.status_code == 200, reject_resp.text
    assert reject_resp.json()["status"] == "rejected"

    # 6. Verify tamper-evident audit chain
    audit_get = e2e_client.get("/api/audit")
    assert audit_get.status_code == 200, audit_get.text
    assert audit_get.json()["chain_valid"] is True
    assert audit_get.json()["first_broken_seq"] is None
    assert len(audit_get.json()["entries"]) >= 2

    audit_verify = e2e_client.post("/api/audit/verify")
    assert audit_verify.status_code == 200, audit_verify.text
    assert audit_verify.json()["chain_valid"] is True
    assert audit_verify.json()["first_broken_seq"] is None

    # 7. Request PDF and XLSX exports
    pdf_resp = e2e_client.get(f"/api/runs/{run_id}/export?format=pdf")
    assert pdf_resp.status_code == 200, pdf_resp.text
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert pdf_resp.content.startswith(b"%PDF")

    xlsx_resp = e2e_client.get(f"/api/runs/{run_id}/export?format=xlsx")
    assert xlsx_resp.status_code == 200, xlsx_resp.text
    assert xlsx_resp.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.content), read_only=True)
    try:
        assert len(wb.sheetnames) >= 1
    finally:
        wb.close()
