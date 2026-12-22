"""Append-only, hash-chained audit records."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditRecord

GENESIS_HASH = "0" * 64


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def canonical_payload(
    *,
    tenant_id: str,
    actor_id: str,
    actor_name: str,
    actor_role: str,
    action: str,
    target_type: str,
    target_id: str,
    workflow_id: str | None,
    finding_id: str | None,
    policy_version: str | None,
    details: dict[str, Any],
    created_at: datetime,
) -> dict[str, Any]:
    return {
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "actor_name": actor_name,
        "actor_role": actor_role,
        "action": action,
        "target_type": target_type,
        "target_id": target_id,
        "workflow_id": workflow_id,
        "finding_id": finding_id,
        "policy_version": policy_version,
        "details": details,
        "created_at": _timestamp(created_at),
    }


def compute_record_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{prev_hash}|{canonical}".encode("utf-8")).hexdigest()


def append_audit(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    actor_id: str,
    actor_name: str,
    actor_role: str = "",
    action: str,
    target_type: str,
    target_id: str,
    workflow_id: uuid.UUID | None = None,
    finding_id: uuid.UUID | None = None,
    policy_version: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditRecord:
    """Append a record to the tenant's hash chain.

    The latest row for the tenant is locked to serialize concurrent appends.
    Callers flush or commit the surrounding transaction.
    """
    details = details or {}
    previous = db.scalar(
        select(AuditRecord)
        .where(AuditRecord.tenant_id == tenant_id)
        .order_by(AuditRecord.id.desc())
        .limit(1)
        .with_for_update()
    )
    prev_hash = previous.record_hash if previous else GENESIS_HASH
    now = _now()
    payload = canonical_payload(
        tenant_id=str(tenant_id),
        actor_id=actor_id,
        actor_name=actor_name,
        actor_role=actor_role,
        action=action,
        target_type=target_type,
        target_id=target_id,
        workflow_id=str(workflow_id) if workflow_id else None,
        finding_id=str(finding_id) if finding_id else None,
        policy_version=policy_version,
        details=details,
        created_at=now,
    )
    record = AuditRecord(
        tenant_id=tenant_id,
        actor_id=actor_id,
        actor_name=actor_name,
        actor_role=actor_role,
        action=action,
        target_type=target_type,
        target_id=target_id,
        workflow_id=workflow_id,
        finding_id=finding_id,
        policy_version=policy_version,
        details=details,
        prev_hash=prev_hash,
        record_hash=compute_record_hash(prev_hash, payload),
        created_at=now,
    )
    db.add(record)
    db.flush()
    return record


def verify_audit_chain(db: Session, tenant_id: uuid.UUID) -> dict[str, Any]:
    """Recompute the full tenant hash chain and report the first broken record."""
    records = list(
        db.scalars(select(AuditRecord).where(AuditRecord.tenant_id == tenant_id).order_by(AuditRecord.id.asc()))
    )
    prev_hash = GENESIS_HASH
    for record in records:
        payload = canonical_payload(
            tenant_id=str(record.tenant_id),
            actor_id=record.actor_id,
            actor_name=record.actor_name,
            actor_role=record.actor_role,
            action=record.action,
            target_type=record.target_type,
            target_id=record.target_id,
            workflow_id=str(record.workflow_id) if record.workflow_id else None,
            finding_id=str(record.finding_id) if record.finding_id else None,
            policy_version=record.policy_version,
            details=record.details,
            created_at=record.created_at,
        )
        expected_hash = compute_record_hash(prev_hash, payload)
        if record.prev_hash != prev_hash or record.record_hash != expected_hash:
            return {
                "valid": False,
                "records_checked": len(records),
                "broken_at_record_id": record.id,
                "message": "Audit chain verification failed. Treat records from this point as untrusted.",
            }
        prev_hash = record.record_hash
    return {
        "valid": True,
        "records_checked": len(records),
        "broken_at_record_id": None,
        "last_hash": prev_hash if records else None,
        "message": "Hash chain intact." if records else "No audit records yet.",
    }
