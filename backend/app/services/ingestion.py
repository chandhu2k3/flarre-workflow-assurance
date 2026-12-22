"""Workflow registration, event ingestion, and process-state maintenance."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import append_audit
from ..errors import ApiError
from ..models import Agent, AssurancePolicy, Workflow, WorkflowEvent, WorkflowTemplate
from ..schemas import EventBatchIngest, EventIngest


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def get_active_template(db: Session, tenant_id, template_code: str | None = None) -> WorkflowTemplate:
    query = select(WorkflowTemplate).where(WorkflowTemplate.tenant_id == tenant_id, WorkflowTemplate.active.is_(True))
    if template_code:
        query = query.where(WorkflowTemplate.code == template_code)
    template = db.scalar(query.order_by(WorkflowTemplate.created_at.desc()).limit(1))
    if template is None:
        raise ApiError(
            409,
            "active_template_not_found",
            "No active workflow template is configured for this tenant." + (f" Requested: {template_code}." if template_code else ""),
        )
    return template


def get_active_policy(db: Session, tenant_id) -> AssurancePolicy:
    policy = db.scalar(
        select(AssurancePolicy)
        .where(AssurancePolicy.tenant_id == tenant_id, AssurancePolicy.status == "active")
        .order_by(AssurancePolicy.effective_at.desc(), AssurancePolicy.created_at.desc())
        .limit(1)
    )
    if policy is None:
        raise ApiError(409, "active_policy_not_found", "No active assurance policy is configured for this tenant.")
    return policy


def find_workflow_by_ref(db: Session, tenant_id, workflow_ref: str) -> Workflow | None:
    return db.scalar(select(Workflow).where(Workflow.tenant_id == tenant_id, Workflow.workflow_ref == workflow_ref))


def get_workflow(db: Session, tenant_id, workflow_id) -> Workflow:
    workflow = db.scalar(select(Workflow).where(Workflow.tenant_id == tenant_id, Workflow.id == workflow_id))
    if workflow is None:
        raise ApiError(404, "workflow_not_found", "Workflow not found for this tenant.")
    return workflow


def create_workflow(
    db: Session,
    *,
    tenant,
    workflow_ref: str,
    title: str,
    claim: dict[str, Any],
    synthetic: bool,
    actor: dict[str, str],
    template_code: str | None = None,
    scenario_code: str | None = None,
    scenario_name: str | None = None,
    commit: bool = True,
) -> Workflow:
    workflow_ref = workflow_ref.strip()
    if find_workflow_by_ref(db, tenant.id, workflow_ref) is not None:
        raise ApiError(409, "workflow_already_exists", f"Workflow '{workflow_ref}' already exists for this tenant.")
    template = get_active_template(db, tenant.id, template_code)
    workflow = Workflow(
        tenant_id=tenant.id,
        workflow_ref=workflow_ref,
        template_id=template.id,
        title=title.strip(),
        scenario_code=scenario_code,
        scenario_name=scenario_name,
        claim=claim,
        synthetic=synthetic,
        process_status="in_progress",
        assurance_status="not_evaluated",
    )
    db.add(workflow)
    db.flush()
    append_audit(
        db,
        tenant_id=tenant.id,
        actor_id=actor["id"],
        actor_name=actor["name"],
        actor_role=actor.get("role", ""),
        action="workflow.created",
        target_type="workflow",
        target_id=workflow_ref,
        workflow_id=workflow.id,
        policy_version=None,
        details={
            "workflow_ref": workflow_ref,
            "title": workflow.title,
            "template": f"{template.code}@{template.version}",
            "synthetic": synthetic,
            "scenario_code": scenario_code,
        },
    )
    if commit:
        db.commit()
        db.refresh(workflow)
    return workflow


def _check_event_semantics(data: EventIngest, template: WorkflowTemplate, tenant_slug: str) -> str:
    if data.tenant_id != tenant_slug:
        raise ApiError(
            403,
            "tenant_mismatch",
            f"Event tenant_id '{data.tenant_id}' does not match the authenticated tenant '{tenant_slug}'.",
        )
    stage = data.resolved_stage
    allowed_stages = {str(item["key"]) for item in template.stages}
    if stage not in allowed_stages:
        raise ApiError(
            422,
            "unknown_stage",
            f"Stage '{stage}' is not part of workflow template '{template.code}@{template.version}'.",
            {"allowed_stages": sorted(allowed_stages)},
        )
    if data.event_type.startswith("approval.") and stage != "human_authorization":
        raise ApiError(422, "invalid_event_stage", f"Event type '{data.event_type}' must use stage 'human_authorization'.")
    if data.event_type == "system.reconciled" and stage != "reconciliation":
        raise ApiError(422, "invalid_event_stage", "Event type 'system.reconciled' must use stage 'reconciliation'.")
    return stage


def ingest_event_in_session(
    db: Session,
    *,
    tenant,
    workflow: Workflow,
    template: WorkflowTemplate,
    data: EventIngest,
    actor: dict[str, str],
    persist_audit: bool = True,
) -> tuple[WorkflowEvent, str]:
    """Insert one event idempotently by (tenant, event_id). First accepted version wins."""
    stage = _check_event_semantics(data, template, tenant.slug)
    existing = db.scalar(
        select(WorkflowEvent).where(WorkflowEvent.tenant_id == tenant.id, WorkflowEvent.event_id == data.event_id)
    )
    if existing is not None:
        if existing.workflow_id != workflow.id:
            raise ApiError(
                409,
                "event_id_conflict",
                f"Event ID '{data.event_id}' is already attached to a different workflow in this tenant.",
            )
        return existing, "duplicate"

    agent = db.scalar(select(Agent).where(Agent.tenant_id == tenant.id, Agent.code == data.actor_id))
    actor_name = data.actor_name or (agent.name if agent else data.actor_id)
    payload = dict(data.payload or {})
    payload["stage"] = stage
    normalized = {
        "stage": stage,
        "execution_status": data.execution_status,
        "summary": str(payload.get("summary") or ""),
        "result": {key: value for key, value in payload.items() if key not in {"stage", "summary"}},
    }
    event = WorkflowEvent(
        tenant_id=tenant.id,
        workflow_id=workflow.id,
        event_id=data.event_id,
        event_type=data.event_type,
        stage=stage,
        event_time=data.event_time,
        source_system=data.source_system,
        actor_id=data.actor_id,
        actor_name=actor_name,
        actor_type=data.actor_type,
        agent_id=agent.id if agent else None,
        schema_version=data.schema_version,
        execution_status=data.execution_status,
        input_refs=list(data.input_refs),
        output_refs=list(data.output_refs),
        evidence=[item.model_dump() for item in data.evidence],
        error_details=data.error_details,
        payload=payload,
        normalized=normalized,
        ingestion_status="accepted",
    )
    db.add(event)
    db.flush()
    if persist_audit:
        append_audit(
            db,
            tenant_id=tenant.id,
            actor_id=actor["id"],
            actor_name=actor["name"],
            actor_role=actor.get("role", ""),
            action="event.accepted",
            target_type="workflow_event",
            target_id=data.event_id,
            workflow_id=workflow.id,
            details={
                "workflow_ref": workflow.workflow_ref,
                "event_type": data.event_type,
                "stage": stage,
                "execution_status": data.execution_status,
                "event_time": data.event_time.astimezone(timezone.utc).isoformat(),
            },
        )
    return event, "accepted"


def recompute_process_state(db: Session, workflow: Workflow, template: WorkflowTemplate | None = None) -> None:
    """Derive process status from event presence, not from assurance verdicts."""
    template = template or workflow.template
    events = list(db.scalars(select(WorkflowEvent).where(WorkflowEvent.workflow_id == workflow.id).order_by(WorkflowEvent.event_time)))
    if not events:
        workflow.process_status = "in_progress"
        workflow.started_at = None
        workflow.completed_at = None
        return
    workflow.started_at = min(event.event_time for event in events)
    stage_keys = [str(stage["key"]) for stage in template.stages]
    succeeded_stages = {event.stage for event in events if event.execution_status == "succeeded"}
    all_stages_succeeded = all(key in succeeded_stages for key in stage_keys)
    reconciliation_succeeded = False
    terminal_events = [event for event in events if event.stage == "reconciliation" and event.execution_status == "succeeded"]
    if terminal_events:
        reconciliation_succeeded = True
    if all_stages_succeeded or reconciliation_succeeded:
        workflow.process_status = "completed"
        if terminal_events:
            workflow.completed_at = max(event.event_time for event in terminal_events)
        else:
            workflow.completed_at = max(event.event_time for event in events)
    else:
        workflow.process_status = "in_progress"
        workflow.completed_at = None


def register_workflow(
    db: Session,
    *,
    tenant,
    workflow_ref: str,
    title: str,
    claim: dict[str, Any],
    synthetic: bool,
    actor: dict[str, str],
    template_code: str | None = None,
) -> Workflow:
    workflow = create_workflow(
        db,
        tenant=tenant,
        workflow_ref=workflow_ref,
        title=title,
        claim=claim,
        synthetic=synthetic,
        actor=actor,
        template_code=template_code,
        commit=False,
    )
    db.commit()
    db.refresh(workflow)
    return workflow


def ingest_single_event(
    db: Session, *, tenant, data: EventIngest, actor: dict[str, str]
) -> tuple[WorkflowEvent, str, Workflow]:
    workflow = find_workflow_by_ref(db, tenant.id, data.workflow_id)
    if workflow is None:
        raise ApiError(
            404,
            "workflow_not_found",
            f"No workflow '{data.workflow_id}' exists for this tenant. Register the workflow before ingesting events.",
        )
    template = workflow.template
    event, status = ingest_event_in_session(db, tenant=tenant, workflow=workflow, template=template, data=data, actor=actor)
    if status == "accepted":
        recompute_process_state(db, workflow, template)
        db.commit()
        db.refresh(event)
        db.refresh(workflow)
    else:
        db.rollback()
    return event, status, workflow


def ingest_event_batch(
    db: Session, *, tenant, batch: EventBatchIngest, actor: dict[str, str]
) -> list[dict[str, Any]]:
    """Ingest a batch atomically. Validation errors roll back the whole batch."""
    results: list[dict[str, Any]] = []
    touched: dict[Any, Workflow] = {}
    event_refs = {item.workflow_id for item in batch.events}
    workflows = {
        wf.workflow_ref: wf
        for wf in db.scalars(select(Workflow).where(Workflow.tenant_id == tenant.id, Workflow.workflow_ref.in_(event_refs)))
    }
    missing = sorted(ref for ref in event_refs if ref not in workflows)
    if missing:
        raise ApiError(404, "workflow_not_found", f"Unknown workflow reference(s): {', '.join(missing)}")
    for data in batch.events:
        workflow = workflows[data.workflow_id]
        event, status = ingest_event_in_session(
            db, tenant=tenant, workflow=workflow, template=workflow.template, data=data, actor=actor
        )
        if status == "accepted":
            touched[workflow.id] = workflow
        results.append({"event_id": data.event_id, "workflow_id": data.workflow_id, "status": status, "db_id": event.id})
    for workflow in touched.values():
        recompute_process_state(db, workflow, workflow.template)
    db.commit()
    return results
