"""Read models and serializers for API responses."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import verify_audit_chain
from ..auth import DEMO_REVIEWERS
from ..config import get_settings
from ..models import (
    AssuranceCheckConfig,
    AssurancePolicy,
    AuditRecord,
    CheckResult,
    Evaluation,
    Finding,
    FindingEvidence,
    ReviewAction,
    Workflow,
    WorkflowEvent,
)
from ..simulator.scenarios import DEMO_SCENARIO_CODES, SCENARIOS
from .assurance import (
    ACTIVE_FINDING_STATUSES,
    ASSURANCE_STATUS_LABELS,
    AVAILABLE_ACTIONS,
    CLOSED_FINDING_STATUSES,
    FINDING_STATUS_LABELS,
    PROCESS_STATUS_LABELS,
    SEVERITY_LABELS,
    SEVERITY_ORDER,
    VERDICT_LABELS,
    latest_evaluation,
    recommended_action_label,
    stage_label,
)
from .ingestion import get_active_policy

settings = get_settings()


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _severity_label(value: str | None) -> str | None:
    return SEVERITY_LABELS.get(value or "", value)


def scenario_meta(include_eval_only: bool = False) -> list[dict[str, Any]]:
    codes = list(SCENARIOS) if include_eval_only else DEMO_SCENARIO_CODES
    return [
        {
            "code": SCENARIOS[code].code,
            "name": SCENARIOS[code].name,
            "short_name": SCENARIOS[code].short_name,
            "description": SCENARIOS[code].description,
            "expected_outcome": SCENARIOS[code].expected_outcome,
            "expected_status": SCENARIOS[code].expected_status,
            "primary_check": SCENARIOS[code].primary_check,
            "demo_available": SCENARIOS[code].demo_available,
        }
        for code in codes
    ]


def policy_view(policy: AssurancePolicy) -> dict[str, Any]:
    return {
        "id": str(policy.id),
        "policy_key": policy.policy_key,
        "name": policy.name,
        "version": policy.version,
        "description": policy.description,
        "status": policy.status,
        "owner": policy.owner,
        "effective_at": _iso(policy.effective_at),
        "approved_by": policy.approved_by,
        "approved_at": _iso(policy.approved_at),
        "checks": [
            {
                "check_key": config.check_key,
                "title": config.title,
                "description": config.description,
                "check_type": config.check_type,
                "evaluator_type": config.evaluator_type,
                "severity": config.severity,
                "display_order": config.display_order,
                "parameters": config.parameters,
                "enabled": config.enabled,
            }
            for config in policy.checks
        ],
    }


def meta_view(db: Session, tenant) -> dict[str, Any]:
    try:
        policy = get_active_policy(db, tenant.id)
    except Exception:  # pragma: no cover - metadata should still render if setup is incomplete
        policy = None
    return {
        "tenant": {"slug": tenant.slug, "name": tenant.name},
        "product": {"name": settings.app_name, "version": settings.app_version, "synthetic_data": True},
        "reviewers": [
            {"id": reviewer.id, "name": reviewer.name, "role": reviewer.role, "initials": reviewer.initials}
            for reviewer in DEMO_REVIEWERS.values()
        ],
        "semantic": {
            "configured_mode": settings.semantic_evaluator_mode,
            "llm_configured": settings.llm_configured,
            "model": settings.llm_model,
            "confidence_threshold": settings.semantic_confidence_threshold,
        },
        "policy": policy_view(policy) if policy else None,
        "scenarios": scenario_meta(),
        "demo_notice": (
            "Controlled demo mode. All claims, policies, documents, and payouts are synthetic. "
            "Review actions update the assurance record only and never release funds or decide a claim."
        ),
        "authentication": "Shared X-Demo-Token header (controlled demo mode, not production authentication).",
    }


def latest_findings_for_workflow(db: Session, workflow: Workflow, evaluation: Evaluation | None = None) -> list[Finding]:
    evaluation = evaluation or latest_evaluation(db, workflow.id)
    if evaluation is None:
        return []
    findings = list(
        db.scalars(
            select(Finding).where(Finding.evaluation_id == evaluation.id).order_by(Finding.created_at.asc(), Finding.id.asc())
        )
    )
    policy = db.get(AssurancePolicy, evaluation.policy_id)
    if policy is not None:
        order_map = {config.check_key: config.display_order for config in policy.checks}
        findings.sort(key=lambda f: (order_map.get(f.check_key, 999), f.finding_ref))
    return findings


def workflow_summary(db: Session, workflow: Workflow) -> dict[str, Any]:
    evaluation = latest_evaluation(db, workflow.id)
    findings = latest_findings_for_workflow(db, workflow, evaluation)
    active = [finding for finding in findings if finding.status in ACTIVE_FINDING_STATUSES]
    pool = active or findings
    highest = max(pool, key=lambda f: SEVERITY_ORDER.get(f.severity, 0)).severity if pool else None
    check_counts = {"pass": 0, "fail": 0, "unable_to_evaluate": 0, "not_applicable": 0}
    eval_summary = None
    if evaluation is not None:
        rows = list(db.scalars(select(CheckResult).where(CheckResult.evaluation_id == evaluation.id)))
        for row in rows:
            if row.verdict in check_counts:
                check_counts[row.verdict] += 1
        eval_summary = {
            "id": str(evaluation.id),
            "policy_id": str(evaluation.policy_id),
            "policy_version": evaluation.policy_version,
            "status": evaluation.status,
            "semantic_evaluator": evaluation.semantic_evaluator,
            "triggered_by": evaluation.triggered_by,
            "started_at": _iso(evaluation.started_at),
            "completed_at": _iso(evaluation.completed_at),
            "checks_total": len(rows),
            "checks_passed": check_counts["pass"],
            "checks_failed": check_counts["fail"],
            "checks_unable_to_evaluate": check_counts["unable_to_evaluate"],
            "checks_not_applicable": check_counts["not_applicable"],
            "findings_created": len(findings),
            "headline": (evaluation.summary or {}).get("headline"),
        }
    claim = workflow.claim or {}
    return {
        "id": str(workflow.id),
        "workflow_ref": workflow.workflow_ref,
        "title": workflow.title,
        "scenario_code": workflow.scenario_code,
        "scenario_name": workflow.scenario_name,
        "synthetic": workflow.synthetic,
        "process_status": workflow.process_status,
        "process_status_label": PROCESS_STATUS_LABELS.get(workflow.process_status, workflow.process_status),
        "assurance_status": workflow.assurance_status,
        "assurance_status_label": ASSURANCE_STATUS_LABELS.get(workflow.assurance_status, workflow.assurance_status),
        "claim": claim,
        "claimant_name": claim.get("claimant_name"),
        "policy_number": claim.get("policy_number"),
        "loss_type": claim.get("loss_type"),
        "loss_type_label": claim.get("loss_type_label"),
        "estimated_loss": claim.get("estimated_loss"),
        "recommended_settlement": claim.get("recommended_settlement"),
        "coverage_limit": claim.get("coverage_limit"),
        "currency": claim.get("currency", "USD"),
        "evaluation": eval_summary,
        "checks_total": eval_summary["checks_total"] if eval_summary else 0,
        "checks_passed": check_counts["pass"],
        "checks_failed": check_counts["fail"],
        "checks_unable_to_evaluate": check_counts["unable_to_evaluate"],
        "checks_not_applicable": check_counts["not_applicable"],
        "findings_total": len(findings),
        "findings_active": len(active),
        "findings_closed": sum(1 for f in findings if f.status in CLOSED_FINDING_STATUSES),
        "highest_active_severity": highest,
        "highest_active_severity_label": _severity_label(highest),
        "created_at": _iso(workflow.created_at),
        "updated_at": _iso(workflow.updated_at),
        "started_at": _iso(workflow.started_at),
        "completed_at": _iso(workflow.completed_at),
    }


def event_view(event: WorkflowEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "event_id": event.event_id,
        "event_type": event.event_type,
        "stage": event.stage,
        "stage_label": stage_label(event.stage),
        "event_time": _iso(event.event_time),
        "ingested_at": _iso(event.ingested_at),
        "source_system": event.source_system,
        "actor_id": event.actor_id,
        "actor_type": event.actor_type,
        "actor_name": event.actor_name,
        "execution_status": event.execution_status,
        "summary": (event.payload or {}).get("summary") or (event.normalized or {}).get("summary") or "",
        "input_refs": event.input_refs,
        "output_refs": event.output_refs,
        "evidence": event.evidence,
        "error_details": event.error_details,
        "payload": event.payload,
        "normalized": event.normalized,
    }


def check_result_view(result: CheckResult, finding_id: uuid.UUID | None = None) -> dict[str, Any]:
    return {
        "id": str(result.id),
        "check_key": result.check_key,
        "title": result.title,
        "check_type": result.check_type,
        "evaluator_type": result.evaluator_type,
        "evaluator_label": "Semantic evaluation" if result.evaluator_type == "semantic" else "Deterministic rule",
        "severity": result.severity,
        "severity_label": _severity_label(result.severity),
        "verdict": result.verdict,
        "verdict_label": VERDICT_LABELS.get(result.verdict, result.verdict),
        "summary": result.summary,
        "expected": result.expected,
        "observed": result.observed,
        "evidence_refs": result.evidence_refs,
        "evaluator_version": result.evaluator_version,
        "evaluated_at": _iso(result.evaluated_at),
        "finding_id": str(finding_id) if finding_id else None,
    }


def finding_summary(finding: Finding) -> dict[str, Any]:
    return {
        "id": str(finding.id),
        "finding_ref": finding.finding_ref,
        "workflow_id": str(finding.workflow_id),
        "check_key": finding.check_key,
        "title": finding.title,
        "description": finding.description,
        "severity": finding.severity,
        "severity_label": _severity_label(finding.severity),
        "status": finding.status,
        "status_label": FINDING_STATUS_LABELS.get(finding.status, finding.status),
        "affected_stage": finding.affected_stage,
        "affected_stage_label": stage_label(finding.affected_stage),
        "recommended_action": finding.recommended_action,
        "recommended_action_label": recommended_action_label(finding.recommended_action),
        "evidence_count": len(finding.evidence_refs or []),
        "confidence": finding.confidence,
        "evaluator_type": finding.evaluator_type,
        "created_at": _iso(finding.created_at),
        "updated_at": _iso(finding.updated_at),
    }


def review_action_view(action: ReviewAction) -> dict[str, Any]:
    return {
        "id": action.id,
        "reviewer_id": action.reviewer_id,
        "reviewer_name": action.reviewer_name,
        "reviewer_role": action.reviewer_role,
        "action": action.action,
        "notes": action.notes,
        "previous_status": action.previous_status,
        "previous_status_label": FINDING_STATUS_LABELS.get(action.previous_status, action.previous_status),
        "new_status": action.new_status,
        "new_status_label": FINDING_STATUS_LABELS.get(action.new_status, action.new_status),
        "created_at": _iso(action.created_at),
    }


def finding_detail(db: Session, finding: Finding) -> dict[str, Any]:
    workflow = db.get(Workflow, finding.workflow_id)
    evaluation = db.get(Evaluation, finding.evaluation_id)
    check_result = db.get(CheckResult, finding.check_result_id)
    evidence_rows = list(
        db.scalars(select(FindingEvidence).where(FindingEvidence.finding_id == finding.id).order_by(FindingEvidence.id.asc()))
    )
    refs = {row.event_ref for row in evidence_rows if row.event_ref}
    events_by_ref = {
        event.event_id: event
        for event in db.scalars(select(WorkflowEvent).where(WorkflowEvent.workflow_id == finding.workflow_id, WorkflowEvent.event_id.in_(refs)))
    } if refs else {}
    evidence = []
    for row in evidence_rows:
        event = events_by_ref.get(row.event_ref or "")
        evidence.append(
            {
                "evidence_id": row.evidence_id,
                "event_ref": row.event_ref,
                "event_db_id": row.workflow_event_id,
                "label": row.label,
                "excerpt": row.excerpt,
                "kind": row.kind,
                "stage": event.stage if event else None,
                "stage_label": stage_label(event.stage) if event else None,
                "actor_name": event.actor_name if event else None,
                "event_type": event.event_type if event else None,
                "event_time": _iso(event.event_time) if event else None,
            }
        )
    review_actions = list(
        db.scalars(select(ReviewAction).where(ReviewAction.finding_id == finding.id).order_by(ReviewAction.id.asc()))
    )
    workflow_snapshot = workflow_summary(db, workflow) if workflow else None
    return {
        "id": str(finding.id),
        "finding_ref": finding.finding_ref,
        "workflow_id": str(finding.workflow_id),
        "workflow_ref": workflow.workflow_ref if workflow else None,
        "workflow_title": workflow.title if workflow else None,
        "check_key": finding.check_key,
        "title": finding.title,
        "description": finding.description,
        "severity": finding.severity,
        "severity_label": _severity_label(finding.severity),
        "status": finding.status,
        "status_label": FINDING_STATUS_LABELS.get(finding.status, finding.status),
        "evidence_refs": finding.evidence_refs,
        "evidence": evidence,
        "affected_stage": finding.affected_stage,
        "affected_stage_label": stage_label(finding.affected_stage),
        "source_actor": finding.source_actor,
        "attribution": finding.attribution,
        "confidence": finding.confidence,
        "evaluator_type": finding.evaluator_type,
        "evaluator_label": finding.evaluator_label
        or ("Deterministic rules / v1" if finding.evaluator_type == "deterministic" else "Semantic evaluator"),
        "policy": {
            "id": str(finding.policy_id),
            "version": finding.policy_version,
        },
        "policy_version": finding.policy_version,
        "impact": finding.impact,
        "recommended_action": finding.recommended_action,
        "recommended_action_label": recommended_action_label(finding.recommended_action),
        "check_result": {
            "title": check_result.title,
            "check_type": check_result.check_type,
            "evaluator_type": check_result.evaluator_type,
            "evaluator_version": check_result.evaluator_version,
            "verdict": check_result.verdict,
            "verdict_label": VERDICT_LABELS.get(check_result.verdict, check_result.verdict),
            "summary": check_result.summary,
            "expected": check_result.expected,
            "observed": check_result.observed,
        }
        if check_result
        else None,
        "evaluation_id": str(finding.evaluation_id),
        "evaluation_policy_version": evaluation.policy_version if evaluation else finding.policy_version,
        "available_actions": AVAILABLE_ACTIONS.get(finding.status, []),
        "review_actions": [review_action_view(action) for action in review_actions],
        "workflow": {
            "id": workflow_snapshot["id"],
            "workflow_ref": workflow_snapshot["workflow_ref"],
            "title": workflow_snapshot["title"],
            "assurance_status": workflow_snapshot["assurance_status"],
            "assurance_status_label": workflow_snapshot["assurance_status_label"],
            "process_status": workflow_snapshot["process_status"],
            "process_status_label": workflow_snapshot["process_status_label"],
            "scenario_code": workflow_snapshot["scenario_code"],
            "claim": workflow_snapshot["claim"],
            "synthetic": workflow_snapshot["synthetic"],
        }
        if workflow_snapshot
        else None,
        "created_at": _iso(finding.created_at),
        "updated_at": _iso(finding.updated_at),
        "resolved_at": _iso(finding.resolved_at),
    }


def timeline_view(db: Session, workflow: Workflow) -> list[dict[str, Any]]:
    events = list(
        db.scalars(
            select(WorkflowEvent)
            .where(WorkflowEvent.tenant_id == workflow.tenant_id, WorkflowEvent.workflow_id == workflow.id)
            .order_by(WorkflowEvent.event_time.asc(), WorkflowEvent.id.asc())
        )
    )
    return [event_view(event) for event in events]


def workflow_detail(db: Session, workflow: Workflow) -> dict[str, Any]:
    summary = workflow_summary(db, workflow)
    evaluation = latest_evaluation(db, workflow.id)
    checks: list[dict[str, Any]] = []
    findings: list[Finding] = []
    config_by_key: dict[str, AssuranceCheckConfig] = {}
    if evaluation is not None:
        findings = latest_findings_for_workflow(db, workflow, evaluation)
        findings_by_check = {finding.check_key: finding for finding in findings}
        policy = db.get(AssurancePolicy, evaluation.policy_id)
        if policy is not None:
            config_by_key = {config.check_key: config for config in policy.checks}
        results = list(db.scalars(select(CheckResult).where(CheckResult.evaluation_id == evaluation.id)))
        results.sort(key=lambda r: (config_by_key.get(r.check_key).display_order if r.check_key in config_by_key else 999, r.check_key))
        checks = [check_result_view(result, findings_by_check.get(result.check_key).id if result.check_key in findings_by_check else None) for result in results]
    policy_obj = db.get(AssurancePolicy, evaluation.policy_id) if evaluation else get_active_policy(db, workflow.tenant_id)
    return {
        "workflow": {**summary, "events_count": db.scalar(select(func.count()).select_from(WorkflowEvent).where(WorkflowEvent.workflow_id == workflow.id))},
        "evaluation": summary["evaluation"],
        "checks": checks,
        "findings": [finding_summary(finding) for finding in findings],
        "policy": {
            "id": str(policy_obj.id),
            "policy_key": policy_obj.policy_key,
            "name": policy_obj.name,
            "version": policy_obj.version,
            "owner": policy_obj.owner,
            "effective_at": _iso(policy_obj.effective_at),
            "approved_by": policy_obj.approved_by,
        },
        "configured_checks": [
            {
                "check_key": config.check_key,
                "title": config.title,
                "description": config.description,
                "evaluator_type": config.evaluator_type,
                "severity": config.severity,
                "display_order": config.display_order,
            }
            for config in sorted(policy_obj.checks, key=lambda c: c.display_order)
            if config.enabled
        ],
    }


def overview_view(db: Session, tenant) -> dict[str, Any]:
    workflows = list(
        db.scalars(select(Workflow).where(Workflow.tenant_id == tenant.id).order_by(Workflow.created_at.desc()).limit(200))
    )
    summaries = [workflow_summary(db, workflow) for workflow in workflows]
    evaluated = [item for item in summaries if item["evaluation"] is not None]
    eligible = [item for item in evaluated if item["process_status"] == "completed"]
    verified = [item for item in eligible if item["assurance_status"] == "verified"]
    action_required = [item for item in summaries if item["assurance_status"] == "action_required"]
    closed = [item for item in summaries if item["assurance_status"] == "closed_with_exceptions"]
    not_evaluated = [item for item in summaries if item["assurance_status"] == "not_evaluated"]

    active_findings = list(
        db.scalars(select(Finding).where(Finding.tenant_id == tenant.id, Finding.status.in_(ACTIVE_FINDING_STATUSES)))
    )
    by_severity = {key: 0 for key in ["critical", "high", "medium", "low", "info"]}
    for finding in active_findings:
        by_severity[finding.severity] = by_severity.get(finding.severity, 0) + 1
    total_findings = db.scalar(select(func.count()).select_from(Finding).where(Finding.tenant_id == tenant.id)) or 0
    total_audit = db.scalar(select(func.count()).select_from(AuditRecord).where(AuditRecord.tenant_id == tenant.id)) or 0
    try:
        policy = get_active_policy(db, tenant.id)
    except Exception:  # pragma: no cover
        policy = None
    rate = round(len(verified) / len(eligible), 4) if eligible else None
    return {
        "metrics": {
            "total_workflows": len(summaries),
            "evaluated_workflows": len(evaluated),
            "eligible_workflows": len(eligible),
            "verified_workflows": len(verified),
            "verified_completion_rate": rate,
            "action_required_workflows": len(action_required),
            "closed_with_exceptions_workflows": len(closed),
            "not_evaluated_workflows": len(not_evaluated),
            "active_findings": len(active_findings),
            "total_findings": total_findings,
            "active_semantic_findings": sum(1 for f in active_findings if f.evaluator_type == "semantic"),
            "active_deterministic_findings": sum(1 for f in active_findings if f.evaluator_type != "semantic"),
            "audit_records": total_audit,
        },
        "verified_completion_definition": (
            "Completed workflows with an assurance evaluation whose latest evaluation has no findings, divided by completed "
            "workflows with an assurance evaluation. Workflows closed with exceptions remain in the denominator."
        ),
        "active_findings_by_severity": by_severity,
        "recent_workflows": summaries[:5],
        "scenarios": scenario_meta(),
        "semantic": {
            "configured_mode": settings.semantic_evaluator_mode,
            "llm_configured": settings.llm_configured,
            "model": settings.llm_model,
        },
        "policy": policy_view(policy) if policy else None,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def finding_list_view(db: Session, findings: list[Finding]) -> list[dict[str, Any]]:
    """List view with workflow context for the review queue."""
    if not findings:
        return []
    workflow_ids = {finding.workflow_id for finding in findings}
    workflows = {w.id: w for w in db.scalars(select(Workflow).where(Workflow.id.in_(workflow_ids)))}
    result: list[dict[str, Any]] = []
    for finding in findings:
        workflow = workflows.get(finding.workflow_id)
        summary = finding_summary(finding)
        summary.update(
            {
                "workflow_ref": workflow.workflow_ref if workflow else None,
                "workflow_title": workflow.title if workflow else None,
                "workflow_assurance_status": workflow.assurance_status if workflow else None,
                "workflow_scenario_code": workflow.scenario_code if workflow else None,
                "description": finding.description,
                "evaluator_label": finding.evaluator_label,
                "recommended_action_label": recommended_action_label(finding.recommended_action),
                "available_actions": AVAILABLE_ACTIONS.get(finding.status, []),
                "age_hours": round((datetime.now(timezone.utc) - finding.created_at).total_seconds() / 3600, 2),
            }
        )
        result.append(summary)
    return result


def audit_list_view(
    db: Session,
    tenant,
    *,
    limit: int = 200,
    workflow_id: uuid.UUID | None = None,
    finding_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    query = select(AuditRecord).where(AuditRecord.tenant_id == tenant.id)
    count_query = select(func.count()).select_from(AuditRecord).where(AuditRecord.tenant_id == tenant.id)
    if workflow_id is not None:
        query = query.where(AuditRecord.workflow_id == workflow_id)
        count_query = count_query.where(AuditRecord.workflow_id == workflow_id)
    if finding_id is not None:
        query = query.where(AuditRecord.finding_id == finding_id)
        count_query = count_query.where(AuditRecord.finding_id == finding_id)
    total = db.scalar(count_query) or 0
    records = list(db.scalars(query.order_by(AuditRecord.id.desc()).limit(limit)))
    workflow_ids = {record.workflow_id for record in records if record.workflow_id}
    finding_ids = {record.finding_id for record in records if record.finding_id}
    workflow_refs = {
        w.id: w.workflow_ref for w in db.scalars(select(Workflow).where(Workflow.id.in_(workflow_ids)))
    } if workflow_ids else {}
    finding_refs = {
        f.id: f.finding_ref for f in db.scalars(select(Finding).where(Finding.id.in_(finding_ids)))
    } if finding_ids else {}
    integrity = verify_audit_chain(db, tenant.id)
    return {
        "records": [
            {
                "id": record.id,
                "seq": record.id,
                "actor_id": record.actor_id,
                "actor_name": record.actor_name,
                "actor_role": record.actor_role,
                "action": record.action,
                "target_type": record.target_type,
                "target_id": record.target_id,
                "workflow_id": str(record.workflow_id) if record.workflow_id else None,
                "workflow_ref": workflow_refs.get(record.workflow_id),
                "finding_id": str(record.finding_id) if record.finding_id else None,
                "finding_ref": finding_refs.get(record.finding_id),
                "policy_version": record.policy_version,
                "details": record.details,
                "prev_hash": record.prev_hash,
                "record_hash": record.record_hash,
                "created_at": _iso(record.created_at),
            }
            for record in records
        ],
        "total": total,
        "limit": limit,
        "integrity": integrity,
    }


def workflow_report(db: Session, tenant, workflow: Workflow) -> dict[str, Any]:
    detail = workflow_detail(db, workflow)
    timeline = timeline_view(db, workflow)
    findings = []
    if detail["evaluation"]:
        evaluation = db.get(Evaluation, uuid.UUID(detail["evaluation"]["id"]))
        for finding in latest_findings_for_workflow(db, workflow, evaluation):
            findings.append(finding_detail(db, finding))
    audit = audit_list_view(db, tenant, limit=500, workflow_id=workflow.id)
    return {
        "report_type": "workflow_investigation_report",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "product": {"name": settings.app_name, "version": settings.app_version},
        "tenant": {"slug": tenant.slug, "name": tenant.name},
        "synthetic_data_notice": (
            "This report covers synthetic demo data. Assurance rules are illustrative and are not legal, coverage, "
            "or claims-handling advice."
        ),
        "workflow": detail["workflow"],
        "policy": detail["policy"],
        "evaluation": detail["evaluation"],
        "checks": detail["checks"],
        "timeline": timeline,
        "findings": findings,
        "audit_records": audit["records"],
        "audit_integrity": audit["integrity"],
    }


# Compatibility aliases used by routers.
list_findings_view = finding_list_view
get_policy_view = policy_view
