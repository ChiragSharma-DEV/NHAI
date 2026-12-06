"""Tests for decision rules and tamper-evident audit ledger verification."""

from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.ids import now_iso
from app.models.db import session_scope
from app.models.tables import ObservationRow, RunRow
from app.schemas import Category, ObsStatus, RunStatus, Severity


def _seed_observations(client: TestClient) -> tuple[str, str, str]:
    run_id = client.post("/api/runs", json={"name": "Decision Audit Run"}).json()["id"]
    crit_id = f"OBS-{run_id}-0001"
    major_id = f"OBS-{run_id}-0002"

    with session_scope() as session:
        run = session.get(RunRow, run_id)
        assert run is not None
        run.status = RunStatus.ready.value

        session.add(
            ObservationRow(
                id=crit_id,
                run_id=run_id,
                rule_id="RULE-STR-001",
                category=Category.cross_document.value,
                severity=Severity.critical.value,
                title="Missing bridge in drawings",
                summary="Scheduled bridge MJB-01 missing from GAD drawing.",
                expected={"value": "MJB-01", "unit": None, "evidence_ids": []},
                found=None,
                evidence_ids=[],
                clause_refs=[],
                suggested_action="Add GAD drawing for MJB-01.",
                confidence="high",
                context={"structure_type": "Major Bridge", "road_category": "NH"},
                status=ObsStatus.open.value,
                ai_generated=True,
                decision=None,
                created_at=now_iso(),
            )
        )
        session.add(
            ObservationRow(
                id=major_id,
                run_id=run_id,
                rule_id="RULE-BOQ-002",
                category=Category.arithmetic.value,
                severity=Severity.major.value,
                title="BOQ line arithmetic mismatch",
                summary="Quantity x rate differs from amount.",
                expected={"value": 100000, "unit": "INR", "evidence_ids": []},
                found={"value": 120000, "unit": "INR", "evidence_ids": []},
                evidence_ids=[],
                clause_refs=[],
                suggested_action="Correct BOQ amount.",
                confidence="high",
                context={"structure_type": "Box Culvert", "road_category": "NH"},
                status=ObsStatus.open.value,
                ai_generated=True,
                decision=None,
                created_at=now_iso(),
            )
        )

    return run_id, crit_id, major_id


def test_decision_rules_400_403_409(client: TestClient) -> None:
    _run_id, crit_id, major_id = _seed_observations(client)

    # 400 on short reason (< 10 chars) for reject
    short_reject = client.post(
        f"/api/observations/{major_id}/decision",
        json={
            "action": "reject",
            "reason": "too short",
            "new_severity": None,
            "actor_name": "A. Sharma",
            "actor_role": "analyst",
        },
    )
    assert short_reject.status_code == 400
    assert short_reject.json()["error"]["code"] == "VALIDATION"

    # 400 on override without new_severity
    no_sev = client.post(
        f"/api/observations/{major_id}/decision",
        json={
            "action": "override",
            "reason": "Valid explanation exceeding ten characters.",
            "new_severity": None,
            "actor_name": "A. Sharma",
            "actor_role": "principal_expert",
        },
    )
    assert no_sev.status_code == 400
    assert no_sev.json()["error"]["code"] == "VALIDATION"

    # 403 on critical change by non-approver
    forbidden = client.post(
        f"/api/observations/{crit_id}/decision",
        json={
            "action": "override",
            "reason": "Trying to downgrade critical observation.",
            "new_severity": "minor",
            "actor_name": "A. Sharma",
            "actor_role": "principal_expert",
        },
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "FORBIDDEN"

    # Approver succeeds on critical observation
    ok_crit = client.post(
        f"/api/observations/{crit_id}/decision",
        json={
            "action": "override",
            "reason": "Drawing submitted in Addendum-2 verified.",
            "new_severity": "minor",
            "actor_name": "Chief Engineer",
            "actor_role": "approver",
        },
    )
    assert ok_crit.status_code == 200
    assert ok_crit.json()["status"] == "overridden"
    assert ok_crit.json()["decision"]["new_severity"] == "minor"

    # 409 on second decision
    second = client.post(
        f"/api/observations/{crit_id}/decision",
        json={
            "action": "accept",
            "reason": None,
            "new_severity": None,
            "actor_name": "Chief Engineer",
            "actor_role": "approver",
        },
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CONFLICT"


def test_audit_chain_valid_and_detects_tampering(client: TestClient) -> None:
    _run_id, crit_id, major_id = _seed_observations(client)

    r1 = client.post(
        f"/api/observations/{major_id}/decision",
        json={
            "action": "accept",
            "reason": "Confirmed arithmetic discrepancy.",
            "new_severity": None,
            "actor_name": "Analyst One",
            "actor_role": "analyst",
        },
    )
    assert r1.status_code == 200

    r2 = client.post(
        f"/api/observations/{crit_id}/decision",
        json={
            "action": "reject",
            "reason": "False positive due to revised GAD sheet.",
            "new_severity": None,
            "actor_name": "Approver One",
            "actor_role": "approver",
        },
    )
    assert r2.status_code == 200

    audit_get = client.get("/api/audit")
    assert audit_get.status_code == 200
    body = audit_get.json()
    assert len(body["entries"]) == 2
    assert body["chain_valid"] is True
    assert body["first_broken_seq"] is None

    verify_ok = client.post("/api/audit/verify")
    assert verify_ok.status_code == 200
    assert verify_ok.json()["chain_valid"] is True
    assert verify_ok.json()["first_broken_seq"] is None

    # Tamper directly in SQLite app.db on seq=2
    db_path = get_settings().db_path
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "UPDATE audit_entries SET actor_name = 'Tampered User' WHERE seq = 2"
        )
        conn.commit()
    finally:
        conn.close()

    verify_broken = client.post("/api/audit/verify")
    assert verify_broken.status_code == 200
    broken_body = verify_broken.json()
    assert broken_body["chain_valid"] is False
    assert broken_body["first_broken_seq"] == 2
