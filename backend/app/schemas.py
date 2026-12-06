"""Canonical Pydantic v2 schemas and enums shared across all backend modules."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DocKind(str, Enum):
    """Document classification kinds."""

    dpr_report = "dpr_report"
    schedule = "schedule"
    drawing = "drawing"
    boq = "boq"
    reference = "reference"
    other = "other"


class Severity(str, Enum):
    """Observation severity levels assigned by rules."""

    critical = "critical"
    major = "major"
    minor = "minor"
    advisory = "advisory"


class ObsStatus(str, Enum):
    """Lifecycle statuses for an observation."""

    open = "open"
    accepted = "accepted"
    rejected = "rejected"
    overridden = "overridden"
    closed = "closed"


class Action(str, Enum):
    """Officer review actions."""

    accept = "accept"
    reject = "reject"
    override = "override"


class Role(str, Enum):
    """Reviewer roles."""

    analyst = "analyst"
    principal_expert = "principal_expert"
    approver = "approver"


class RunStatus(str, Enum):
    """Processing run statuses."""

    created = "created"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class DocStatus(str, Enum):
    """Document processing statuses."""

    uploaded = "uploaded"
    parsing = "parsing"
    ready = "ready"
    failed = "failed"


class Category(str, Enum):
    """Rule and observation categories."""

    cross_document = "cross_document"
    arithmetic = "arithmetic"
    technical = "technical"
    completeness = "completeness"
    code_reference = "code_reference"


class ErrorCode(str, Enum):
    """Stable API error codes."""

    NOT_FOUND = "NOT_FOUND"
    VALIDATION = "VALIDATION"
    FORBIDDEN = "FORBIDDEN"
    CONFLICT = "CONFLICT"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    PIPELINE_FAILED = "PIPELINE_FAILED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class Progress(BaseModel):
    """Current stage and completion percentage of a run."""

    stage: str = "created"
    percent: int = 0


class SeverityCounts(BaseModel):
    """Observation counts grouped by severity."""

    critical: int = 0
    major: int = 0
    minor: int = 0
    advisory: int = 0


class Run(BaseModel):
    """A DPR review run."""

    id: str
    name: str
    status: RunStatus
    progress: Progress = Field(default_factory=Progress)
    document_count: int = 0
    counts: SeverityCounts = Field(default_factory=SeverityCounts)
    coverage_percent: float | None = None
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    created_at: str
    finished_at: str | None = None


class PageInfo(BaseModel):
    """Rendered page metadata."""

    no: int
    width_px: int
    height_px: int


class Document(BaseModel):
    """An uploaded document belonging to a run."""

    id: str
    run_id: str
    filename: str
    kind: DocKind
    sha256: str
    size_bytes: int
    page_count: int = 0
    status: DocStatus
    pages: list[PageInfo] = Field(default_factory=list)
    error: str | None = None


class Evidence(BaseModel):
    """Source location and raw text supporting extracted facts."""

    id: str
    document_id: str
    page: int
    bbox: list[float] | None = None
    table_id: str | None = None
    row: int | None = None
    raw_text: str
    source: Literal["text", "table", "ocr", "dxf", "xlsx"]
    attrs: dict[str, Any] = Field(default_factory=dict)


class Fact(BaseModel):
    """Normalized extracted technical or commercial fact."""

    id: str
    document_id: str
    kind: Literal[
        "chainage",
        "structure",
        "span",
        "dimension",
        "quantity",
        "unit",
        "boq_line",
        "total",
        "design_param",
        "section",
        "clause_ref",
    ]
    key: str
    value: float | int | str | None = None
    unit: str | None = None
    attrs: dict[str, Any] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)


class Value(BaseModel):
    """Expected or found value with optional unit and supporting evidence IDs."""

    value: float | int | str | None = None
    unit: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class ClauseRef(BaseModel):
    """Reference to an IRC / MoRTH / NHAI standard clause."""

    code: str
    clause: str
    edition: str = ""
    verified: bool = False


class Decision(BaseModel):
    """Officer decision recorded on an observation."""

    action: Action
    reason: str | None = None
    new_severity: Severity | None = None
    actor_name: str
    actor_role: Role
    decided_at: str


class ObservationContext(BaseModel):
    """Structured context used for grouping and precedent matching."""

    model_config = ConfigDict(extra="allow")

    structure_id: str | None = None
    structure_type: str | None = None
    road_category: str | None = None
    terrain: str | None = None


class Observation(BaseModel):
    """Review observation generated by technical/consistency checks."""

    id: str
    run_id: str
    rule_id: str
    category: Category
    severity: Severity
    title: str
    summary: str
    expected: Value | None = None
    found: Value | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    clause_refs: list[ClauseRef] = Field(default_factory=list)
    suggested_action: str
    confidence: Literal["high", "medium", "low"]
    context: ObservationContext = Field(default_factory=ObservationContext)
    status: ObsStatus = ObsStatus.open
    ai_generated: bool = True
    decision: Decision | None = None
    precedent_count: int = 0
    created_at: str


class Rule(BaseModel):
    """Declarative rule definition."""

    id: str
    category: Category
    severity: Severity
    description: str
    clause_ref: ClauseRef
    inputs: list[str] = Field(default_factory=list)
    evaluator: str
    params: dict[str, Any] = Field(default_factory=dict)


class CoverageUnit(BaseModel):
    """Individual extractable unit tracked for coverage certification."""

    id: str
    run_id: str
    document_id: str
    kind: Literal["schedule_row", "chainage", "boq_line", "drawing_label", "section"]
    ref: str
    checked: bool
    rules_applied: list[str] = Field(default_factory=list)
    unchecked_reason: (
        Literal["unreadable_scan", "no_applicable_rule", "parse_failed", "out_of_scope"] | None
    ) = None


class DocumentCoverage(BaseModel):
    """Per-document coverage aggregate."""

    document_id: str
    filename: str
    total: int
    checked: int
    percent: float


class CoverageSummary(BaseModel):
    """Run-level coverage certificate summary."""

    total: int
    checked: int
    percent: float
    by_document: list[DocumentCoverage] = Field(default_factory=list)
    unchecked: list[CoverageUnit] = Field(default_factory=list)


class ReconValue(BaseModel):
    """Single source entry inside a reconciliation row."""

    document_id: str
    value: float | int | str | None = None
    evidence_id: str | None = None


class ReconRow(BaseModel):
    """Cross-document reconciliation comparison row."""

    key: str
    kind: str
    status: Literal["match", "mismatch", "missing_in_source"]
    values: list[ReconValue] = Field(default_factory=list)


class PrecedentItem(BaseModel):
    """Historical officer decision matching an observation."""

    observation_id: str
    action: Action
    reason: str | None = None
    actor_role: Role
    decided_at: str
    match_basis: Literal["rule_and_structure_type", "rule_only"]


class AuditEntry(BaseModel):
    """Tamper-evident hash-chained audit ledger record."""

    seq: int
    ts: str
    actor_name: str
    actor_role: Role
    action: str
    entity_type: str
    entity_id: str
    payload: dict[str, Any] = Field(default_factory=dict)
    prev_hash: str
    hash: str


class ChecksResult(BaseModel):
    """Output returned by pipeline.checks.run_all."""

    observations: list[Observation] = Field(default_factory=list)
    coverage_units: list[CoverageUnit] = Field(default_factory=list)


class ErrorDetail(BaseModel):
    """Structured error payload."""

    code: ErrorCode
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    """Standard error envelope."""

    error: ErrorDetail


class CreateRunRequest(BaseModel):
    """Request body for POST /api/runs."""

    name: str


class DecisionRequest(BaseModel):
    """Request body for POST /api/observations/{obs_id}/decision."""

    action: Action
    reason: str | None = None
    new_severity: Severity | None = None
    actor_name: str
    actor_role: Role


class AuditListResponse(BaseModel):
    """Response shape for GET /api/audit and POST /api/audit/verify."""

    entries: list[AuditEntry] = Field(default_factory=list)
    chain_valid: bool
    first_broken_seq: int | None = None


class HealthResponse(BaseModel):
    """Response shape for GET /health and GET /api/health."""

    status: Literal["ok"] = "ok"
    version: str
