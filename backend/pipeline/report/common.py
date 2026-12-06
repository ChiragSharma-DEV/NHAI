"""Shared formatting, sorting, and disclaimer helpers for annexure generation."""

from __future__ import annotations

import re

from app.schemas import (
    ClauseRef,
    Evidence,
    Observation,
    ObsStatus,
    Run,
    Severity,
    Value,
)

SEVERITY_ORDER: tuple[Severity, ...] = (
    Severity.critical,
    Severity.major,
    Severity.minor,
    Severity.advisory,
)

SEVERITY_RANK: dict[Severity, int] = {sev: idx for idx, sev in enumerate(SEVERITY_ORDER)}

SEVERITY_LABELS: dict[Severity, str] = {
    Severity.critical: "Critical",
    Severity.major: "Major",
    Severity.minor: "Minor",
    Severity.advisory: "Advisory",
}

SEVERITY_DESCRIPTIONS: dict[Severity, str] = {
    Severity.critical: "Would change an approval decision; requires approver role to alter.",
    Severity.major: "Likely to cause quantity or cost variation at execution.",
    Severity.minor: "Consistency issue that does not change project scope.",
    Severity.advisory: "Advisory note for the reviewing officer.",
}

AI_DISCLAIMER = (
    "AI-Generated Decision-Support Disclaimer: All observations in this annexure are "
    "AI-generated (ai_generated=true) for officer decision-support and do not constitute "
    "final engineering or administrative sign-off. Every finding requires independent "
    "verification against the source DPR documents and a formal officer decision "
    "(accept, reject, or override) in the review workbench."
)

COVERAGE_DISCLAIMER = (
    "Coverage & Clause Verification Disclaimer: Automated rules verify only extracted "
    "engineering units where applicable rules exist in the active rule pack. Unchecked "
    "units (unreadable_scan, no_applicable_rule, parse_failed, out_of_scope) require "
    "manual engineering inspection. Any standard citation marked 'clause to be verified' "
    "(verified=false) could not be matched to a verified reference edition in the uploaded "
    "pack and must be manually verified against the current IRC, MoRTH, or NHAI standard."
)

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def sanitize_pdf_text(text: str) -> str:
    """Normalize characters that ReportLab standard Type1 fonts cannot render cleanly."""
    cleaned = _CTRL_CHARS_RE.sub(" ", text)
    return cleaned.replace("₹", "Rs. ")


def sanitize_xlsx_text(text: str) -> str:
    """Remove illegal XML control characters rejected by openpyxl."""
    return _CTRL_CHARS_RE.sub(" ", text)


def compute_effective_counts(run: Run, observations: list[Observation]) -> dict[Severity, int]:
    """Return severity counts derived from observations when present, else run.counts."""
    if observations:
        counts = {sev: 0 for sev in SEVERITY_ORDER}
        for obs in observations:
            counts[obs.severity] = counts.get(obs.severity, 0) + 1
        return counts
    return {
        Severity.critical: run.counts.critical,
        Severity.major: run.counts.major,
        Severity.minor: run.counts.minor,
        Severity.advisory: run.counts.advisory,
    }


def compute_status_counts(observations: list[Observation]) -> dict[ObsStatus, int]:
    """Return observation counts grouped by review status."""
    counts = {st: 0 for st in ObsStatus}
    for obs in observations:
        counts[obs.status] = counts.get(obs.status, 0) + 1
    return counts


def sort_observations(observations: list[Observation]) -> list[Observation]:
    """Sort observations deterministically by severity rank, then observation ID."""
    return sorted(observations, key=lambda o: (SEVERITY_RANK.get(o.severity, 99), o.id))


def format_value(val: Value | None) -> str:
    """Format an expected/found Value object for tabular or prose display."""
    if val is None:
        return "N/A"
    if val.value is None:
        return "Missing / None"
    if val.unit:
        return f"{val.value} {val.unit}".strip()
    return str(val.value)


def format_clause_ref(clause: ClauseRef) -> str:
    """Format a single ClauseRef, marking unverified clauses explicitly."""
    edition_part = f" (Ed. {clause.edition})" if clause.edition else ""
    status_part = "verified" if clause.verified else "clause to be verified"
    return f"{clause.code} {clause.clause}{edition_part} [{status_part}]"


def format_clause_refs(clause_refs: list[ClauseRef]) -> str:
    """Format all ClauseRef items on an observation."""
    if not clause_refs:
        return "None cited (clause to be verified)"
    return "; ".join(format_clause_ref(c) for c in clause_refs)


def format_context(obs: Observation) -> str:
    """Format structured observation context fields into a compact readable string."""
    ctx_data = obs.context.model_dump(exclude_none=True)
    if not ctx_data:
        return "—"
    parts = [f"{key}={val}" for key, val in ctx_data.items() if val not in (None, "")]
    return ", ".join(parts) if parts else "—"


def format_decision(obs: Observation) -> str:
    """Format officer decision status for reports."""
    if obs.decision is None:
        return "Pending officer review"
    d = obs.decision
    parts = [f"{d.action.value.upper()} by {d.actor_name} ({d.actor_role.value})"]
    if d.new_severity is not None:
        parts.append(f"new_severity={d.new_severity.value}")
    if d.reason:
        parts.append(f"reason: {d.reason}")
    parts.append(f"at {d.decided_at}")
    return " | ".join(parts)


def collect_obs_evidence_ids(obs: Observation) -> list[str]:
    """Return deduplicated evidence IDs referenced directly or via expected/found values."""
    ordered: list[str] = []
    seen: set[str] = set()
    sources = [list(obs.evidence_ids)]
    if obs.expected is not None:
        sources.append(list(obs.expected.evidence_ids))
    if obs.found is not None:
        sources.append(list(obs.found.evidence_ids))
    for group in sources:
        for eid in group:
            if eid not in seen:
                seen.add(eid)
                ordered.append(eid)
    return ordered


def format_evidence_citation(eid: str, evidence_by_id: dict[str, Evidence], max_chars: int = 160) -> str:
    """Format a human-readable evidence reference with document, page, source, and snippet."""
    ev = evidence_by_id.get(eid)
    if ev is None:
        return f"{eid} (evidence record unavailable)"

    loc_parts = [f"Doc {ev.document_id}", f"Page {ev.page}", f"source={ev.source}"]
    if ev.table_id:
        loc_parts.append(f"table={ev.table_id}")
    if ev.row is not None:
        loc_parts.append(f"row={ev.row}")

    snippet = " ".join((ev.raw_text or "").split())
    if len(snippet) > max_chars:
        snippet = snippet[: max_chars - 3].rstrip() + "..."
    loc_str = ", ".join(loc_parts)
    return f"{eid} ({loc_str}) — \"{snippet}\"" if snippet else f"{eid} ({loc_str})"
