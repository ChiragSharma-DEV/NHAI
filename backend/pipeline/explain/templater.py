"""Template-first explanation enricher with strict number/ID grounding and optional Ollama support."""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from typing import Any

from app.schemas import Category, Evidence, Fact, Observation, Severity

logger = logging.getLogger(__name__)

_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_ID_TOKEN_RE = re.compile(r"\b(?:RUN|DOC|EV|FT|CU|OBS|AUD)-[A-Za-z0-9-]+\b")

_DEFAULT_ACTIONS: dict[Category, str] = {
    Category.cross_document: "Reconcile the discrepancy across the DPR text, technical schedules, and drawings.",
    Category.arithmetic: "Recalculate the affected quantity, rate, and total fields and update the schedule or BOQ.",
    Category.technical: "Review the proposed design parameter against the governing standard and revise or document a formal design exception.",
    Category.completeness: "Supply the missing section or supporting documentation in the DPR submission.",
    Category.code_reference: "Update the DPR citation to the current applicable IRC/MoRTH/NHAI standard edition.",
}


def _collect_numbers_from_text(text: str, out: set[str]) -> None:
    for match in _NUM_RE.findall(text):
        out.add(match)
        if match.endswith(".0"):
            out.add(match[:-2])


def _collect_ids_from_text(text: str, out: set[str]) -> None:
    for match in _ID_TOKEN_RE.findall(text):
        out.add(match)


def _linked_evidence(
    obs: Observation,
    evidence_by_id: dict[str, Evidence],
) -> list[Evidence]:
    ordered_ids: list[str] = []
    seen: set[str] = set()
    groups = [list(obs.evidence_ids)]
    if obs.expected is not None:
        groups.append(list(obs.expected.evidence_ids))
    if obs.found is not None:
        groups.append(list(obs.found.evidence_ids))
    for group in groups:
        for eid in group:
            if eid not in seen:
                seen.add(eid)
                ordered_ids.append(eid)
    return [evidence_by_id[eid] for eid in ordered_ids if eid in evidence_by_id]


def _linked_facts(
    obs: Observation,
    facts_by_id: dict[str, Fact],
) -> list[Fact]:
    obs_eids = set(obs.evidence_ids)
    if obs.expected is not None:
        obs_eids.update(obs.expected.evidence_ids)
    if obs.found is not None:
        obs_eids.update(obs.found.evidence_ids)

    struct_id = (obs.context.structure_id or "").strip().lower()
    linked: list[Fact] = []
    for fact in facts_by_id.values():
        if (obs_eids and any(eid in obs_eids for eid in fact.evidence_ids)) or (
            struct_id
            and (
                fact.key.strip().lower() == struct_id
                or str(fact.attrs.get("structure_id", "")).strip().lower() == struct_id
            )
        ):
            linked.append(fact)
    return linked


def _allowed_tokens(
    obs: Observation,
    linked_facts: list[Fact],
    linked_evs: list[Evidence],
) -> tuple[set[str], set[str]]:
    allowed_nums: set[str] = set()
    allowed_ids: set[str] = set()

    def _scan(val: Any) -> None:
        if val is None:
            return
        s = str(val)
        _collect_numbers_from_text(s, allowed_nums)
        _collect_ids_from_text(s, allowed_ids)

    for text in (obs.title, obs.summary, obs.suggested_action):
        _scan(text)
    for id_val in (obs.id, obs.run_id, obs.rule_id):
        _collect_ids_from_text(id_val, allowed_ids)
    if obs.expected is not None:
        _scan(obs.expected.value)
        _scan(obs.expected.unit)
        for eid in obs.expected.evidence_ids:
            _collect_ids_from_text(eid, allowed_ids)
    if obs.found is not None:
        _scan(obs.found.value)
        _scan(obs.found.unit)
        for eid in obs.found.evidence_ids:
            _collect_ids_from_text(eid, allowed_ids)
    for eid in obs.evidence_ids:
        _collect_ids_from_text(eid, allowed_ids)
    for cr in obs.clause_refs:
        _scan(cr.code)
        _scan(cr.clause)
        _scan(cr.edition)
    for val in obs.context.model_dump(exclude_none=True).values():
        _scan(val)

    for ev in linked_evs:
        _collect_ids_from_text(ev.id, allowed_ids)
        _collect_ids_from_text(ev.document_id, allowed_ids)
        _scan(ev.page)
        _scan(ev.raw_text)
        for v in ev.attrs.values():
            _scan(v)

    for fact in linked_facts:
        _collect_ids_from_text(fact.id, allowed_ids)
        _collect_ids_from_text(fact.document_id, allowed_ids)
        _scan(fact.key)
        _scan(fact.value)
        _scan(fact.unit)
        for v in fact.attrs.values():
            _scan(v)

    return allowed_nums, allowed_ids


def _grounding_ok(
    orig_obs: Observation,
    new_summary: str,
    new_action: str,
    allowed_nums: set[str],
    allowed_ids: set[str],
) -> bool:
    orig_summary_nums: set[str] = set()
    _collect_numbers_from_text(orig_obs.summary, orig_summary_nums)

    new_summary_nums: set[str] = set()
    _collect_numbers_from_text(new_summary, new_summary_nums)
    if not orig_summary_nums.issubset(new_summary_nums):
        return False

    combined_nums: set[str] = set()
    _collect_numbers_from_text(new_summary, combined_nums)
    _collect_numbers_from_text(new_action, combined_nums)
    for num in combined_nums:
        norm = num.removesuffix(".0")
        if num not in allowed_nums and norm not in allowed_nums:
            return False

    combined_ids: set[str] = set()
    _collect_ids_from_text(new_summary, combined_ids)
    _collect_ids_from_text(new_action, combined_ids)
    return combined_ids.issubset(allowed_ids)


def _format_val_phrase(val: Any) -> str:
    if val is None or val.value is None:
        return "absent"
    if val.unit:
        return f"{val.value} {val.unit}".strip()
    return str(val.value)


def _page_cited(summary: str, page: int) -> bool:
    low = summary.lower()
    return (
        f"p. {page}" in low
        or f"p.{page}" in low
        or f"page {page}" in low
    )


def _template_enrich(
    obs: Observation,
    linked_evs: list[Evidence],
) -> tuple[str, str]:
    summary = obs.summary.strip()
    if not summary:
        parts = [obs.title.strip() or f"Observation for rule {obs.rule_id}."]
        if obs.expected is not None or obs.found is not None:
            parts.append(
                f"Expected {_format_val_phrase(obs.expected)}; "
                f"found {_format_val_phrase(obs.found)}."
            )
        if linked_evs:
            seen_pages: list[str] = []
            for ev in linked_evs[:3]:
                lbl = f"p. {ev.page} ({ev.source})"
                if lbl not in seen_pages:
                    seen_pages.append(lbl)
            parts.append(f"Evidence: {', '.join(seen_pages)}.")
        if obs.clause_refs:
            clause_strs = [
                f"{c.code} {c.clause}" + (f" ({c.edition})" if c.edition else "")
                for c in obs.clause_refs
            ]
            parts.append(f"Reference: {'; '.join(clause_strs)}.")
        summary = " ".join(parts)
    else:
        if linked_evs and "source reference:" not in summary.lower():
            missing_refs: list[str] = []
            for ev in linked_evs[:3]:
                if not _page_cited(summary, ev.page):
                    lbl = f"p. {ev.page} ({ev.source})"
                    if lbl not in missing_refs:
                        missing_refs.append(lbl)
            if missing_refs:
                summary = f"{summary.rstrip()} Source reference: {', '.join(missing_refs)}."

    has_unverified = any(not c.verified for c in obs.clause_refs)
    if has_unverified and "clause to be verified" not in summary.lower():
        summary = f"{summary.rstrip()} Note: cited clause to be verified against the current standard edition."

    action = obs.suggested_action.strip()
    if not action:
        action = _DEFAULT_ACTIONS.get(
            obs.category,
            "Review the linked evidence and resolve the discrepancy before DPR sign-off.",
        )
    if obs.severity == Severity.critical and "approver" not in action.lower():
        action = f"{action.rstrip()} Approver sign-off is required for this critical observation."

    return summary, action


def _try_ollama_enrich(
    obs: Observation,
    linked_evs: list[Evidence],
    template_summary: str,
    template_action: str,
) -> tuple[str, str] | None:
    model = os.getenv("OLLAMA_MODEL", "").strip()
    if not model:
        return None
    base_url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    ev_snippets = [
        {
            "evidence_id": ev.id,
            "document_id": ev.document_id,
            "page": ev.page,
            "source": ev.source,
            "raw_text": ev.raw_text[:240],
        }
        for ev in linked_evs[:4]
    ]
    prompt = (
        "Rewrite the following NHAI DPR review observation into concise engineering prose. "
        "CRITICAL: Do NOT alter any numbers, chainages, or IDs, and do NOT invent any new "
        "numbers, chainages, IDs, or clause references. Return JSON with keys "
        '"summary" and "suggested_action".\n'
        f"Input: {json.dumps({'title': obs.title, 'summary': template_summary, 'suggested_action': template_action, 'evidence': ev_snippets})}"
    )
    payload = json.dumps(
        {"model": model, "prompt": prompt, "stream": False, "format": "json"}
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(raw.get("response", "{}"))
        summary = str(parsed.get("summary", "")).strip()
        action = str(parsed.get("suggested_action", "")).strip()
        if summary and action:
            return summary, action
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        logger.debug("Ollama enrich unavailable (%s); using template mode.", exc)
    return None


def enrich(
    obs: Observation,
    facts_by_id: dict[str, Fact],
    evidence_by_id: dict[str, Evidence],
) -> Observation:
    """Enrich an Observation using grounded templates (or optional local Ollama)."""
    linked_evs = _linked_evidence(obs, evidence_by_id)
    summary, action = _template_enrich(obs, linked_evs)

    # Only scan facts_by_id when Ollama is configured to avoid O(N_obs * N_facts) overhead.
    use_ollama = bool(os.getenv("OLLAMA_MODEL", "").strip())
    linked_facts = _linked_facts(obs, facts_by_id) if use_ollama else []
    allowed_nums, allowed_ids = _allowed_tokens(obs, linked_facts, linked_evs)

    if use_ollama:
        llm_result = _try_ollama_enrich(obs, linked_evs, summary, action)
        if llm_result is not None:
            llm_summary, llm_action = llm_result
            if _grounding_ok(obs, llm_summary, llm_action, allowed_nums, allowed_ids):
                summary, action = llm_summary, llm_action

    if not _grounding_ok(obs, summary, action, allowed_nums, allowed_ids):
        summary = obs.summary
        action = obs.suggested_action

    return obs.model_copy(
        update={
            "summary": summary,
            "suggested_action": action,
            "ai_generated": True,
        }
    )
