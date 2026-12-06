"""Tamper-evident hash-chained audit ledger."""

from __future__ import annotations

import hashlib
import json
import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ids import now_iso
from app.models.tables import AuditEntryRow
from app.schemas import AuditEntry, AuditListResponse, Role

GENESIS_PREV_HASH = "0" * 64
audit_write_lock = threading.Lock()


def compute_audit_hash(entry_without_hash: dict[str, Any], prev_hash: str) -> str:
    """Compute SHA-256(prev_hash + canonical JSON of entry without hash)."""
    canonical = json.dumps(
        entry_without_hash,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()


def _entry_dict_for_hash(
    *,
    seq: int,
    ts: str,
    actor_name: str,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
    prev_hash: str,
) -> dict[str, Any]:
    return {
        "seq": seq,
        "ts": ts,
        "actor_name": actor_name,
        "actor_role": actor_role,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "payload": payload,
        "prev_hash": prev_hash,
    }


def append_audit_entry_locked(
    session: Session,
    *,
    actor_name: str,
    actor_role: Role,
    action: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
) -> AuditEntryRow:
    """Append a hash-chained audit entry; caller must hold audit_write_lock."""
    last = session.execute(
        select(AuditEntryRow).order_by(AuditEntryRow.seq.desc()).limit(1)
    ).scalar_one_or_none()

    seq = (last.seq + 1) if last is not None else 1
    prev_hash = last.hash if last is not None else GENESIS_PREV_HASH
    ts = now_iso()
    role_str = actor_role.value

    body = _entry_dict_for_hash(
        seq=seq,
        ts=ts,
        actor_name=actor_name,
        actor_role=role_str,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=payload,
        prev_hash=prev_hash,
    )
    entry_hash = compute_audit_hash(body, prev_hash)

    row = AuditEntryRow(
        seq=seq,
        ts=ts,
        actor_name=actor_name,
        actor_role=role_str,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=payload,
        prev_hash=prev_hash,
        hash=entry_hash,
    )
    session.add(row)
    return row


def verify_audit_chain(session: Session) -> AuditListResponse:
    """Read all audit entries and verify sequential hash chain integrity."""
    rows = session.execute(
        select(AuditEntryRow).order_by(AuditEntryRow.seq.asc())
    ).scalars().all()

    entries: list[AuditEntry] = []
    chain_valid = True
    first_broken_seq: int | None = None
    expected_seq = 1
    expected_prev_hash = GENESIS_PREV_HASH

    for row in rows:
        entries.append(
            AuditEntry(
                seq=row.seq,
                ts=row.ts,
                actor_name=row.actor_name,
                actor_role=Role(row.actor_role),
                action=row.action,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                payload=row.payload,
                prev_hash=row.prev_hash,
                hash=row.hash,
            )
        )
        if chain_valid:
            body = _entry_dict_for_hash(
                seq=row.seq,
                ts=row.ts,
                actor_name=row.actor_name,
                actor_role=row.actor_role,
                action=row.action,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                payload=row.payload,
                prev_hash=row.prev_hash,
            )
            expected_hash = compute_audit_hash(body, row.prev_hash)
            if (
                row.seq != expected_seq
                or row.prev_hash != expected_prev_hash
                or row.hash != expected_hash
            ):
                chain_valid = False
                first_broken_seq = row.seq
            else:
                expected_prev_hash = row.hash
                expected_seq += 1

    return AuditListResponse(
        entries=entries,
        chain_valid=chain_valid,
        first_broken_seq=first_broken_seq,
    )
