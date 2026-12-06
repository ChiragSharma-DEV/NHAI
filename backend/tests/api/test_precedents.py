"""Tests for precedent storage, fallback matching, and precedent_count population."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.ids import now_iso
from app.models.db import session_scope
from app.models.tables import ObservationRow
from app.schemas import Category, ObsStatus, Severity


def _insert_obs(
    obs_id: str,
    run_id: str,
    rule_id: str,
    structure_type: str | None,
) -> None:
    with session_scope() as session:
        session.add(
            ObservationRow(
                id=obs_id,
                run_id=run_id,
                rule_id=rule_id,
                category=Category.technical.value,
                severity=Severity.major.value,
                title=f"Check {rule_id}",
                summary="Technical mismatch",
                expected=None,
                found=None,
                evidence_ids=[],
                clause_refs=[],
                suggested_action="Review parameter.",
                confidence="medium",
                context={"structure_type": structure_type, "road_category": "NH"},
                status=ObsStatus.open.value,
                ai_generated=True,
                decision=None,
                created_at=now_iso(),
            )
        )


def test_precedent_matching_basis_and_counts(client: TestClient) -> None:
    run_id = client.post("/api/runs", json={"name": "Precedent Run"}).json()["id"]

    obs_hist_culvert = f"OBS-{run_id}-0001"
    obs_hist_bridge = f"OBS-{run_id}-0002"
    obs_query_culvert = f"OBS-{run_id}-0003"
    obs_query_underpass = f"OBS-{run_id}-0004"

    _insert_obs(obs_hist_culvert, run_id, "RULE-TECH-01", "Box Culvert")
    _insert_obs(obs_hist_bridge, run_id, "RULE-TECH-01", "Minor Bridge")
    _insert_obs(obs_query_culvert, run_id, "RULE-TECH-01", "Box Culvert")
    _insert_obs(obs_query_underpass, run_id, "RULE-TECH-01", "VUP")

    # Record historical decisions
    assert (
        client.post(
            f"/api/observations/{obs_hist_culvert}/decision",
            json={
                "action": "accept",
                "reason": None,
                "new_severity": None,
                "actor_name": "Analyst A",
                "actor_role": "analyst",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/observations/{obs_hist_bridge}/decision",
            json={
                "action": "reject",
                "reason": "Bridge design uses separate IRC-78 table.",
                "new_severity": None,
                "actor_name": "Expert B",
                "actor_role": "principal_expert",
            },
        ).status_code
        == 200
    )

    # Query observation with Box Culvert -> matches exact (rule_id + structure_type)
    prec_culvert = client.get(f"/api/observations/{obs_query_culvert}/precedents")
    assert prec_culvert.status_code == 200
    items_culvert = prec_culvert.json()
    assert len(items_culvert) == 1
    assert items_culvert[0]["observation_id"] == obs_hist_culvert
    assert items_culvert[0]["match_basis"] == "rule_and_structure_type"

    # Query observation with VUP -> falls back to rule_only
    prec_vup = client.get(f"/api/observations/{obs_query_underpass}/precedents")
    assert prec_vup.status_code == 200
    items_vup = prec_vup.json()
    assert len(items_vup) == 2
    assert {item["match_basis"] for item in items_vup} == {"rule_only"}

    # Listed observations include accurate precedent_count
    listed = client.get(f"/api/runs/{run_id}/observations")
    assert listed.status_code == 200
    by_id = {obs["id"]: obs for obs in listed.json()}
    assert by_id[obs_query_culvert]["precedent_count"] == 1
    assert by_id[obs_query_underpass]["precedent_count"] == 2
