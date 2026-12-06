from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import networkx as nx

from app.schemas import ClauseRef, Evidence, Fact, ObservationContext, Value
from pipeline.coverage.tracker import CoverageTracker


@dataclass
class RawObservation:
    rule_id: str
    category: str
    severity: str
    title: str
    summary: str
    expected: Value | None
    found: Value | None
    evidence_ids: list[str]
    clause_refs: list[ClauseRef]
    suggested_action: str
    confidence: Literal["high", "medium", "low"]
    context: ObservationContext = field(default_factory=ObservationContext)


@dataclass
class EvalContext:
    run_id: str
    facts: list[Fact]
    facts_by_id: dict[str, Fact]
    evidence_by_id: dict[str, Evidence]
    graph: nx.MultiDiGraph
    tracker: CoverageTracker
    fact_roles: dict[str, str]
