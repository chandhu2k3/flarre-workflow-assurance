"""Evaluation persistence, review workflow, audit-safe state changes, and simulation runner."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import append_audit
from ..auth import DemoReviewer, operator_actor, reviewer_actor
from ..errors import ApiError
from ..models import (
    CheckResult,
    Evaluation,
    Finding,
    FindingEvidence,
    ReviewAction,
    SemanticEvaluation,
    Workflow,
    WorkflowEvent,
)
from ..schemas import EventIngest, ReviewActionCreate
from ..simulator.scenarios import DEMO_SCENARIO_CODES, SCENARIOS, build_scenario
from ..assurance.engine import build_evidence_map, evaluate_events
from ..assurance.templates import (
    RECOMMENDED_ACTION_LABELS,
    STAGE_BY_KEY,
    check_spec_from_model,
)
from .ingestion import (
    create_workflow,
    get_active_policy,
    get_workflow,
    ingest_event_in_session,
    recompute_process_state,
)

ACTIVE_FINDING_STATUSES = {"open", "acknowledged", "escalated", "reopened"}
CLOSED_FINDING_STATUSES = {"resolved", "dismissed"}
SEVERITY_ORDER = {"critical": 5, "high": 4, "medium": 3, "low": 2, "info": 1}
FINDING_STATUS_LABELS = {
    "open": "Open",
    "acknowledged": "Acknowledged",
    "escalated": "Escalated",
    "resolved": "Resolved",
    "dismissed": "Dismissed",
    "reopened": "Reopened",
}
ASSURANCE_STATUS_LABELS = {
    "not_evaluated": "Not evaluated",
    "verified": "Verified",
    "action_required": "Action required",
    "closed_with_exceptions": "Closed with exceptions",
}
PROCESS_STATUS_LABELS = {"in_progress": "In progress", "completed": "Completed"}
VERDICT_LABELS = {
    "pass": "Pass",
    "fail": "Fail",
    "unable_to_evaluate": "Unable to evaluate",
    "not_applicable": "Not applicable",
}
SEVERITY_LABELS = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low", "info": "Info"}

# action -> (allowed previous statuses, next status)
REVIEW_TRANSITIONS: dict[str, tuple[set[str], str | None]] = {
    "acknowledge": ({"open", "reopened"}, "acknowledged"),
    "escalate": ({"open", "acknowledged", "reopened"}, "escalated"),
    "resolve": ({"open", "acknowledged", "escalated", "reopened"}, "resolved"),
    "dismiss": ({"open", "acknowledged", "escalated", "reopened"}, "dismissed"),
    "reopen": ({"resolved", "dismissed"}, "reopened"),
    "add_note": (set(FINDING_STATUS_LABELS), None),
}
AVAILABLE_ACTIONS: dict[str, list[str]] = {
    "open": ["acknowledge", "escalate", "resolve", "dismiss", "add_note"],
    "acknowledged": ["escalate", "resolve", "dismiss", "add_note"],
    "escalated": ["resolve", "dismiss", "add_note"],
    "reopened": ["acknowledge", "escalate", "resolve", "dismiss", "add_note"],
    "resolved": ["reopen", "add_note"],
    "dismissed": ["reopen", "add_note"],
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def stage_label(stage: str | None) -> str | None:
    if not stage:
        return None
    return str(STAGE_BY_KEY.get(stage, {}).get("label", stage))


def event_to_dict(event: WorkflowEvent) -> dict[str, Any]:
    """Convert an ORM event to the pure-domain event dictionary."""
    return {
        "db_id": event.id,
        "event_id": event.event_id,
        "event_type": event.event_type,
        "stage": event.stage,
        "event_time": event.event_time,
        "ingested_at": event.ingested_at,
        "source_system": event.source_system,
        "actor_id": event.actor_id,
        "actor_name": event.actor_name,
        "actor_type": event.actor_type,
        "execution_status": event.execution_status,
        "input_refs": list(event.input_refs or []),
        "output_refs": list(event.output_refs or []),
        "evidence": list(event.evidence or []),
        "error_details": event.error_details,
        "payload": dict(event.payload or {}),
        "normalized": dict(event.normalized or {}),
    }


def latest_evaluation(db: Session, workflow_id) -> Evaluation | None:
    return db.scalar(
        select(Evaluation)
        .where(Evaluation.workflow_id == workflow_id)
        .order_by(Evaluation.created_at.desc(), Evaluation.id.desc())
        .limit(1)
    )


def recompute_workflow_assurance(db: Session, workflow: Workflow) -> str:
    """Set the workflow's assurance status from the findings of its latest evaluation.

    Resolving a finding never turns a failed workflow into 'verified'. It becomes
    'closed_with_exceptions' because the requirements were not originally met.
    """
    evaluation = latest_evaluation(db, workflow.id)
    if evaluation is None:
        workflow.assurance_status = "not_evaluated"
        return workflow.assurance_status
    findings = list(db.scalars(select(Finding).where(Finding.evaluation_id == evaluation.id)))
    if not findings:
        workflow.assurance_status = "verified"
    elif any(finding.status in ACTIVE_FINDING_STATUSES for finding in findings):
        workflow.assurance_status = "action_required"
    else:
        workflow.assurance_status = "closed_with_exceptions"
    workflow.updated_at = _now()
    return workflow.assurance_status


def _resolve_attribution(attribution: dict[str, Any] | None, events_by_ref: dict[str, WorkflowEvent]) -> dict[str, Any] | None:
    if not attribution:
        return None
    event_ref = attribution.get("event_ref")
    event = events_by_ref.get(str(event_ref)) if event_ref else None
    if event is None:
        return None
    stage = attribution.get("stage") or event.stage
    return {
        "type": attribution.get("type", "earliest_evidenced_divergence"),
        "event_ref": event.event_id,
        "event_db_id": event.id,
        "event_type": event.event_type,
        "stage": stage,
        "stage_label": stage_label(stage),
        "event_stage": event.stage,
        "event_stage_label": stage_label(event.stage),
        "actor_id": event.actor_id,
        "actor_name": event.actor_name,
        "event_time": _iso(event.event_time),
        "reason": attribution.get("reason", ""),
        "label": f"{stage_label(event.stage)} / {event.event_type}",
    }


def _new_finding_ref() -> str:
    return "FND-" + uuid.uuid4().hex[:6].upper()


def _summary_headline(passed: int, failed: int, unable: int, not_applicable: int) -> str:
    if failed == 0 and unable == 0:
        suffix = f" ({not_applicable} not applicable)" if not_applicable else ""
        return f"All {passed} applicable checks passed{suffix}."
    parts: list[str] = []
    if failed:
        parts.append(f"{failed} failed")
    if unable:
        parts.append(f"{unable} unable to evaluate")
    if passed:
        parts.append(f"{passed} passed")
    return "Assurance exceptions found: " + ", ".join(parts) + "."


def evaluate_workflow(
    db: Session,
    *,
    tenant,
    workflow: Workflow,
    actor: dict[str, str],
    force: bool = False,
    semantic_runner=None,
) -> Evaluation:
    """Evaluate a workflow against the active policy and persist findings.

    Does not commit; callers control the surrounding transaction.
    """
    latest = latest_evaluation(db, workflow.id)
    if latest is not None and not force:
        return latest
    if latest is not None and force:
        active = db.scalar(
            select(func.count()).select_from(Finding).where(
                Finding.evaluation_id == latest.id, Finding.status.in_(ACTIVE_FINDING_STATUSES)
            )
        )
        if active:
            raise ApiError(
                409,
                "active_findings_exist",
                "Resolve or dismiss active findings before re-evaluating this workflow. The prior evaluation remains the authoritative record meanwhile.",
            )
    policy = get_active_policy(db, tenant.id)
    events = list(
        db.scalars(
            select(WorkflowEvent)
            .where(WorkflowEvent.tenant_id == tenant.id, WorkflowEvent.workflow_id == workflow.id)
            .order_by(WorkflowEvent.event_time.asc(), WorkflowEvent.id.asc())
        )
    )
    event_dicts = [event_to_dict(event) for event in events]
    events_by_ref = {event.event_id: event for event in events}
    evidence_map = build_evidence_map(event_dicts)
    specs = [check_spec_from_model(config) for config in policy.checks if config.enabled]
    started_at = _now()
    outcome = evaluate_events(event_dicts, workflow.template.stages, specs, semantic_runner=semantic_runner)
    completed_at = _now()

    counts = {
        "pass": sum(1 for item in outcome.outcomes if item.verdict == "pass"),
        "fail": sum(1 for item in outcome.outcomes if item.verdict == "fail"),
        "unable_to_evaluate": sum(1 for item in outcome.outcomes if item.verdict == "unable_to_evaluate"),
        "not_applicable": sum(1 for item in outcome.outcomes if item.verdict == "not_applicable"),
    }
    semantic_outcome = next((item for item in outcome.outcomes if item.semantic is not None), None)
    semantic_evaluator = (semantic_outcome.evaluator_label if semantic_outcome else None) or "not_run"
    evaluation = Evaluation(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        workflow_id=workflow.id,
        policy_id=policy.id,
        policy_version=policy.version,
        status="completed",
        semantic_evaluator=semantic_evaluator,
        triggered_by=actor["id"],
        started_at=started_at,
        completed_at=completed_at,
        checks_total=len(outcome.outcomes),
        checks_passed=counts["pass"],
        checks_failed=counts["fail"],
        checks_unable=counts["unable_to_evaluate"],
        findings_created=counts["fail"] + counts["unable_to_evaluate"],
        summary={
            "headline": _summary_headline(counts["pass"], counts["fail"], counts["unable_to_evaluate"], counts["not_applicable"]),
            "counts": counts,
            "semantic_evaluator": semantic_evaluator,
            "policy": f"{policy.policy_key}@{policy.version}",
            "findings": [],
        },
    )
    db.add(evaluation)
    db.flush()

    append_audit(
        db,
        tenant_id=tenant.id,
        actor_id=actor["id"],
        actor_name=actor["name"],
        actor_role=actor.get("role", ""),
        action="evaluation.completed",
        target_type="evaluation",
        target_id=str(evaluation.id),
        workflow_id=workflow.id,
        policy_version=policy.version,
        details={
            "workflow_ref": workflow.workflow_ref,
            "checks_total": len(outcome.outcomes),
            "counts": counts,
            "semantic_evaluator": semantic_evaluator,
            "policy": f"{policy.policy_key}@{policy.version}",
        },
    )

    created_finding_refs: list[str] = []
    for item in outcome.outcomes:
        result = CheckResult(
            tenant_id=tenant.id,
            evaluation_id=evaluation.id,
            workflow_id=workflow.id,
            policy_id=policy.id,
            check_key=item.check_key,
            title=item.title,
            check_type=item.check_type,
            evaluator_type=item.evaluator_type,
            severity=item.severity,
            verdict=item.verdict,
            summary=item.summary,
            expected=item.expected,
            observed=item.observed,
            evidence_refs=item.evidence_refs,
            evaluator_version=item.evaluator_version,
            meta=item.meta,
            evaluated_at=completed_at,
        )
        db.add(result)
        db.flush()

        if item.semantic is not None:
            sem = item.semantic
            db.add(
                SemanticEvaluation(
                    tenant_id=tenant.id,
                    workflow_id=workflow.id,
                    evaluation_id=evaluation.id,
                    check_key=item.check_key,
                    mode=sem.mode,
                    provider=sem.provider,
                    model=sem.model,
                    prompt_version=sem.prompt_version,
                    input_refs=sem.input_refs,
                    raw_output=sem.raw_output,
                    parsed_output=sem.parsed_output,
                    verdict=sem.verdict,
                    confidence=sem.confidence,
                    abstained=sem.abstain,
                    latency_ms=sem.latency_ms,
                    error=sem.error,
                )
            )

        if item.verdict not in {"fail", "unable_to_evaluate"}:
            continue

        attribution = _resolve_attribution(item.attribution, events_by_ref)
        finding = Finding(
            tenant_id=tenant.id,
            finding_ref=_new_finding_ref(),
            workflow_id=workflow.id,
            evaluation_id=evaluation.id,
            check_result_id=result.id,
            check_key=item.check_key,
            title=item.finding_title or item.title,
            description=item.summary,
            severity=item.severity,
            status="open",
            evidence_refs=item.evidence_refs,
            affected_stage=item.affected_stage,
            source_actor=attribution["actor_id"] if attribution else None,
            attribution=attribution,
            confidence=item.confidence,
            evaluator_type=item.evaluator_type,
            evaluator_label=item.evaluator_label or ("Deterministic rules / v1" if item.evaluator_type == "deterministic" else None),
            policy_id=policy.id,
            policy_version=policy.version,
            impact=item.impact,
            recommended_action=item.recommended_action,
            created_at=completed_at,
            updated_at=completed_at,
        )
        db.add(finding)
        db.flush()
        for ref in item.evidence_refs:
            snapshot = evidence_map.get(ref)
            if not snapshot:
                continue
            db.add(
                FindingEvidence(
                    tenant_id=tenant.id,
                    finding_id=finding.id,
                    evidence_id=ref,
                    workflow_event_id=snapshot.get("event_db_id"),
                    event_ref=snapshot.get("event_ref"),
                    label=snapshot.get("label", ref),
                    excerpt=snapshot.get("excerpt", ""),
                    kind=snapshot.get("kind", ""),
                )
            )
        created_finding_refs.append(finding.finding_ref)
        append_audit(
            db,
            tenant_id=tenant.id,
            actor_id=actor["id"],
            actor_name=actor["name"],
            actor_role=actor.get("role", ""),
            action="finding.created",
            target_type="finding",
            target_id=finding.finding_ref,
            workflow_id=workflow.id,
            finding_id=finding.id,
            policy_version=policy.version,
            details={
                "workflow_ref": workflow.workflow_ref,
                "check_key": finding.check_key,
                "severity": finding.severity,
                "status": finding.status,
                "affected_stage": finding.affected_stage,
                "attribution_event_ref": attribution["event_ref"] if attribution else None,
                "confidence": finding.confidence,
                "recommended_action": finding.recommended_action,
                "evaluator_type": finding.evaluator_type,
                "evaluator_label": finding.evaluator_label,
            },
        )

    evaluation.findings_created = len(created_finding_refs)
    evaluation.summary = {
        **evaluation.summary,
        "headline": _summary_headline(counts["pass"], counts["fail"], counts["unable_to_evaluate"], counts["not_applicable"]),
        "findings": created_finding_refs,
    }
    db.flush()
    recompute_workflow_assurance(db, workflow)
    db.flush()
    return evaluation


def run_simulation(
    db: Session,
    *,
    tenant,
    scenario_code: str,
    actor: dict[str, str] | None = None,
    semantic_runner=None,
) -> tuple[Workflow, Evaluation]:
    """Execute a scenario end-to-end in a single transaction and commit."""
    actor = actor or operator_actor()
    code = scenario_code.strip().upper()
    definition = SCENARIOS.get(code)
    if definition is None:
        raise ApiError(404, "scenario_not_found", f"Scenario '{scenario_code}' does not exist.")
    if code not in DEMO_SCENARIO_CODES:
        raise ApiError(
            422,
            "scenario_not_available",
            f"Scenario '{code}' is reserved for the offline evaluation dataset. Demo scenarios: {', '.join(DEMO_SCENARIO_CODES)}.",
        )
    try:
        bundle = build_scenario(code)
        workflow = create_workflow(
            db,
            tenant=tenant,
            workflow_ref=bundle.workflow_ref,
            title=bundle.title,
            claim=bundle.claim,
            synthetic=True,
            actor=actor,
            scenario_code=code,
            scenario_name=definition.name,
            commit=False,
        )
        template = workflow.template
        for raw in bundle.events:
            raw = {**raw, "tenant_id": tenant.slug}
            data = EventIngest.model_validate(raw)
            ingest_event_in_session(
                db, tenant=tenant, workflow=workflow, template=template, data=data, actor=actor, persist_audit=True
            )
        db.flush()
        recompute_process_state(db, workflow, template)
        db.flush()
        evaluation = evaluate_workflow(
            db, tenant=tenant, workflow=workflow, actor=actor, semantic_runner=semantic_runner
        )
        db.commit()
        db.refresh(workflow)
        db.refresh(evaluation)
        return workflow, evaluation
    except Exception:
        db.rollback()
        raise


def get_finding(db: Session, tenant_id, finding_id) -> Finding:
    finding = db.scalar(select(Finding).where(Finding.tenant_id == tenant_id, Finding.id == finding_id))
    if finding is None:
        raise ApiError(404, "finding_not_found", "Finding not found for this tenant.")
    return finding


def review_finding(
    db: Session,
    *,
    tenant,
    finding: Finding,
    reviewer: DemoReviewer,
    payload: ReviewActionCreate,
) -> tuple[Finding, ReviewAction]:
    """Apply one explicit human review action. Does not commit.

    These actions update the assurance record only. They never release a payout,
    change a claim decision, or modify the workflow evidence.
    """
    action_name = payload.action
    previous_status = finding.status
    allowed_from, target_status = REVIEW_TRANSITIONS[action_name]
    if previous_status not in allowed_from:
        raise ApiError(
            409,
            "invalid_review_transition",
            f"Cannot '{action_name}' a finding that is {previous_status}. Allowed actions: {', '.join(AVAILABLE_ACTIONS.get(previous_status, []))}.",
            {"current_status": previous_status, "available_actions": AVAILABLE_ACTIONS.get(previous_status, [])},
        )
    notes = (payload.notes or "").strip() or None
    now = _now()
    new_status = target_status or previous_status
    finding.status = new_status
    finding.updated_at = now
    if new_status in CLOSED_FINDING_STATUSES:
        finding.resolved_at = now
    elif new_status == "reopened":
        finding.resolved_at = None

    action = ReviewAction(
        tenant_id=tenant.id,
        finding_id=finding.id,
        reviewer_id=reviewer.id,
        reviewer_name=reviewer.name,
        reviewer_role=reviewer.role,
        action=action_name,
        notes=notes,
        previous_status=previous_status,
        new_status=new_status,
        created_at=now,
    )
    db.add(action)
    db.flush()

    actor = reviewer_actor(reviewer)
    audit_actions = {
        "acknowledge": "finding.acknowledged",
        "escalate": "finding.escalated",
        "resolve": "finding.resolved",
        "dismiss": "finding.dismissed",
        "reopen": "finding.reopened",
        "add_note": "finding.note_added",
    }
    append_audit(
        db,
        tenant_id=tenant.id,
        actor_id=actor["id"],
        actor_name=actor["name"],
        actor_role=actor["role"],
        action=audit_actions[action_name],
        target_type="finding",
        target_id=finding.finding_ref,
        workflow_id=finding.workflow_id,
        finding_id=finding.id,
        policy_version=finding.policy_version,
        details={
            "review_action_id": action.id,
            "review_action": action_name,
            "previous_status": previous_status,
            "new_status": new_status,
            "notes": notes,
            "check_key": finding.check_key,
            "workflow_ref": finding.workflow.workflow_ref,
        },
    )
    workflow = get_workflow(db, tenant.id, finding.workflow_id)
    recompute_workflow_assurance(db, workflow)
    db.flush()
    return finding, action


def recommended_action_label(code: str) -> str:
    return RECOMMENDED_ACTION_LABELS.get(code, code.replace("_", " ").capitalize())
