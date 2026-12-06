from __future__ import annotations

from typing import Any

import networkx as nx

from app.schemas import Evidence, Fact

EDGE_IN_SCHEDULE = "in_schedule"
EDGE_IN_TEXT = "in_text"
EDGE_IN_DRAWING = "in_drawing"
EDGE_IN_BOQ = "in_boq"

ROLE_TO_EDGE = {
    "schedule": EDGE_IN_SCHEDULE,
    "text": EDGE_IN_TEXT,
    "drawing": EDGE_IN_DRAWING,
    "boq": EDGE_IN_BOQ,
}


def normalize_id(raw: str) -> str:
    return " ".join(raw.strip().upper().split())


def infer_doc_role_for_fact(fact: Fact, evidence_by_id: dict[str, Evidence]) -> str:
    """Infer document role ('schedule', 'text', 'drawing', 'boq', 'reference', 'other')."""
    src_role = fact.attrs.get("source_role")
    if isinstance(src_role, str) and src_role:
        norm = src_role.strip().lower()
        if norm in {"dpr_report", "narrative", "toc"}:
            return "text"
        if norm in {"schedule", "text", "drawing", "boq", "reference"}:
            return norm

    doc_kind = fact.attrs.get("doc_kind")
    if not doc_kind:
        for eid in fact.evidence_ids:
            ev = evidence_by_id.get(eid)
            if ev is not None:
                ev_role = ev.attrs.get("source_role")
                if isinstance(ev_role, str) and ev_role:
                    norm = ev_role.strip().lower()
                    if norm in {"dpr_report", "narrative", "toc"}:
                        return "text"
                    if norm in {"schedule", "text", "drawing", "boq", "reference"}:
                        return norm
                if ev.attrs.get("doc_kind"):
                    doc_kind = ev.attrs.get("doc_kind")
                    break

    if isinstance(doc_kind, str) and doc_kind:
        dk = doc_kind.strip().lower()
        if dk == "schedule":
            return "schedule"
        if dk == "drawing":
            return "drawing"
        if dk == "boq":
            return "boq"
        if dk == "reference":
            return "reference"
        if dk == "dpr_report":
            if fact.attrs.get("in_schedule"):
                return "schedule"
            for eid in fact.evidence_ids:
                ev = evidence_by_id.get(eid)
                if ev is not None and (
                    ev.attrs.get("in_schedule")
                    or (ev.table_id and "sched" in ev.table_id.lower())
                ):
                    return "schedule"
            return "text"

    if fact.kind == "boq_line":
        return "boq"

    for eid in fact.evidence_ids:
        ev = evidence_by_id.get(eid)
        if ev is None:
            continue
        if ev.source == "dxf":
            return "drawing"
        if ev.source == "xlsx":
            if fact.attrs.get("total_type") == "boq" or "boq" in fact.key.lower():
                return "boq"
            return "schedule"
        if ev.source == "table":
            return "schedule"
        if ev.source in {"text", "ocr"}:
            return "text"

    if fact.kind == "section":
        return "text"
    return "other"


def extract_structure_id(fact: Fact) -> str | None:
    sid = fact.attrs.get("structure_id")
    if isinstance(sid, str) and sid.strip():
        return sid.strip()
    if fact.kind == "structure":
        if fact.key.strip():
            return fact.key.strip()
        if isinstance(fact.value, str) and fact.value.strip():
            return fact.value.strip()
    if fact.kind in {"span", "dimension"} and ":" in fact.key:
        prefix = fact.key.split(":", 1)[0].strip()
        if prefix:
            return prefix
    return None


def build_reconciliation_graph(
    facts: list[Fact],
    evidence_by_id: dict[str, Evidence],
) -> nx.MultiDiGraph:
    """
    Build the networkx reconciliation graph.

    Nodes:
    - structure nodes (`struct:<NORM_ID>`) with `node_type='structure'`, `structure_id`, `display_id`
    - BOQ item nodes (`boq:<NORM_CODE>`) with `node_type='boq_item'`, `item_code`, `display_code`
    - document nodes (`doc:<document_id>`) with `node_type='document'`, `document_id`, `roles`

    Edges:
    - `in_schedule`, `in_text`, `in_drawing`, `in_boq` connecting entity nodes to document nodes.
    """
    G = nx.MultiDiGraph()
    G.graph["present_roles"] = set()
    G.graph["role_docs"] = {}

    for fact in facts:
        role = infer_doc_role_for_fact(fact, evidence_by_id)
        doc_node = f"doc:{fact.document_id}"
        if not G.has_node(doc_node):
            G.add_node(
                doc_node,
                node_type="document",
                document_id=fact.document_id,
                roles=set(),
            )
        G.nodes[doc_node]["roles"].add(role)
        if role != "other":
            G.graph["present_roles"].add(role)
            G.graph["role_docs"].setdefault(role, set()).add(fact.document_id)

        edge_kind = ROLE_TO_EDGE.get(role)

        if fact.kind == "boq_line":
            raw_code = str(fact.attrs.get("item_code") or fact.key).strip()
            if not raw_code:
                continue
            norm_code = normalize_id(raw_code)
            b_node = f"boq:{norm_code}"
            if not G.has_node(b_node):
                G.add_node(
                    b_node,
                    node_type="boq_item",
                    item_code=norm_code,
                    display_code=raw_code,
                )
            G.add_edge(
                b_node,
                doc_node,
                key=EDGE_IN_BOQ,
                relation=EDGE_IN_BOQ,
                document_id=fact.document_id,
                fact_id=fact.id,
                evidence_ids=list(fact.evidence_ids),
            )
            continue

        if edge_kind is None or edge_kind == EDGE_IN_BOQ:
            continue

        sid = extract_structure_id(fact)
        if sid is None:
            continue
        # Only register structure nodes from structure, span, dimension, or linked chainage facts
        if fact.kind not in {"structure", "span", "dimension", "chainage"}:
            continue

        norm_sid = normalize_id(sid)
        s_node = f"struct:{norm_sid}"
        if not G.has_node(s_node):
            G.add_node(
                s_node,
                node_type="structure",
                structure_id=norm_sid,
                display_id=sid,
                structure_type=fact.attrs.get("structure_type"),
            )
        elif role == "schedule" and fact.kind == "structure":
            # Prefer schedule display ID and structure_type
            G.nodes[s_node]["display_id"] = sid
            if fact.attrs.get("structure_type"):
                G.nodes[s_node]["structure_type"] = fact.attrs.get("structure_type")
        elif not G.nodes[s_node].get("structure_type") and fact.attrs.get("structure_type"):
            G.nodes[s_node]["structure_type"] = fact.attrs.get("structure_type")

        G.add_edge(
            s_node,
            doc_node,
            key=edge_kind,
            relation=edge_kind,
            document_id=fact.document_id,
            fact_id=fact.id,
            fact_kind=fact.kind,
            evidence_ids=list(fact.evidence_ids),
            structure_type=fact.attrs.get("structure_type"),
        )

    # Also register document roles from evidence_by_id in case a document yielded no facts
    for ev in evidence_by_id.values():
        dk = ev.attrs.get("doc_kind") or ev.attrs.get("source_role")
        if isinstance(dk, str) and dk:
            norm_dk = "text" if dk.lower() in {"dpr_report", "narrative", "toc"} else dk.lower()
            if norm_dk in {"schedule", "text", "drawing", "boq", "reference"}:
                G.graph["present_roles"].add(norm_dk)
                G.graph["role_docs"].setdefault(norm_dk, set()).add(ev.document_id)

    return G


def get_structure_nodes(G: nx.MultiDiGraph) -> list[str]:
    nodes = [n for n, data in G.nodes(data=True) if data.get("node_type") == "structure"]
    return sorted(nodes, key=lambda n: G.nodes[n].get("structure_id", n))


def get_boq_nodes(G: nx.MultiDiGraph) -> list[str]:
    nodes = [n for n, data in G.nodes(data=True) if data.get("node_type") == "boq_item"]
    return sorted(nodes, key=lambda n: G.nodes[n].get("item_code", n))


def get_edges_by_relation(G: nx.MultiDiGraph, node: str) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {
        EDGE_IN_SCHEDULE: [],
        EDGE_IN_TEXT: [],
        EDGE_IN_DRAWING: [],
        EDGE_IN_BOQ: [],
    }
    for _, _, _, data in G.out_edges(node, keys=True, data=True):
        rel = data.get("relation")
        if rel in grouped:
            grouped[rel].append(data)
    return grouped


def has_relation(G: nx.MultiDiGraph, node: str, relation: str) -> bool:
    for _, _, _, data in G.out_edges(node, keys=True, data=True):
        if data.get("relation") == relation:
            return True
    return False
