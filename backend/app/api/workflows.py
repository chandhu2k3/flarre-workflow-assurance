import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_tenant, operator_actor
from ..database import get_db
from ..errors import ApiError
from ..models import Finding, Tenant, Workflow
from ..schemas import SimulationCreate
from ..services.assurance import evaluate_workflow, run_simulation
from ..services.ingestion import get_workflow
from ..services.views import (
    timeline_view,
    workflow_detail,
    workflow_report,
    workflow_summary,
)
from .system import CurrentTenant, Db

router = APIRouter(dependencies=[Depends(get_tenant)])


@router.get("/workflows", summary="List workflow instances with assurance summaries")
def list_workflows(
    db: Db,
    tenant: CurrentTenant,
    assurance_status: str | None = Query(default=None),
    process_status: str | None = Query(default=None),
    scenario_code: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    query = select(Workflow).where(Workflow.tenant_id == tenant.id).order_by(Workflow.created_at.desc())
    if assurance_status:
        query = query.where(Workflow.assurance_status == assurance_status)
    if process_status:
        query = query.where(Workflow.process_status == process_status)
    if scenario_code:
        query = query.where(Workflow.scenario_code == scenario_code.upper())
    workflows = list(db.scalars(query))
    summaries = [workflow_summary(db, workflow) for workflow in workflows]
    if q and q.strip():
        needle = q.strip().lower()
        summaries = [
            item
            for item in summaries
            if any(
                needle in str(value or "").lower()
                for value in (
                    item["workflow_ref"],
                    item["title"],
                    item["scenario_name"],
                    item["claimant_name"],
                    item["policy_number"],
                )
            )
        ]
    total = len(summaries)
    return {"items": summaries[offset : offset + limit], "total": total, "limit": limit, "offset": offset}


@router.post("/simulations", status_code=status.HTTP_201_CREATED, summary="Run a synthetic claims scenario end-to-end")
def simulate(payload: SimulationCreate, db: Db, tenant: CurrentTenant):
    workflow, evaluation = run_simulation(db, tenant=tenant, scenario_code=payload.scenario_code, actor=operator_actor())
    summary = workflow_summary(db, workflow)
    checks = list(evaluation.check_results) if evaluation is not None else []
    return {
        "workflow": summary,
        "evaluation": summary["evaluation"],
        "finding_ids": [
            str(finding.id)
            for finding in db.scalars(
                select(Finding).where(Finding.evaluation_id == evaluation.id, Finding.tenant_id == tenant.id)
            )
        ]
        if evaluation is not None
        else [],
        "checks": [
            {"check_key": check.check_key, "title": check.title, "verdict": check.verdict, "severity": check.severity}
            for check in checks
        ],
        "message": f"Scenario {payload.scenario_code.upper()} executed: {summary['evaluation']['headline'] if summary['evaluation'] else ''}",
    }


@router.get("/workflows/{workflow_id}", summary="Workflow summary, checks, and findings")
def get_workflow_detail(workflow_id: uuid.UUID, db: Db, tenant: CurrentTenant):
    workflow = get_workflow(db, tenant.id, workflow_id)
    return workflow_detail(db, workflow)


@router.get("/workflows/{workflow_id}/timeline", summary="Ordered timeline of normalized workflow events")
def get_workflow_timeline(workflow_id: uuid.UUID, db: Db, tenant: CurrentTenant):
    workflow = get_workflow(db, tenant.id, workflow_id)
    events = timeline_view(db, workflow)
    return {"workflow_id": str(workflow.id), "workflow_ref": workflow.workflow_ref, "events": events}


@router.post("/workflows/{workflow_id}/evaluate", summary="Run assurance evaluation using the active policy")
def evaluate(workflow_id: uuid.UUID, db: Db, tenant: CurrentTenant, force: bool = Query(default=False)):
    workflow = get_workflow(db, tenant.id, workflow_id)
    try:
        evaluation = evaluate_workflow(
            db, tenant=tenant, workflow=workflow, actor=operator_actor(), force=force
        )
        db.commit()
        db.refresh(workflow)
        db.refresh(evaluation)
    except Exception:
        db.rollback()
        raise
    summary = workflow_summary(db, workflow)
    return {
        "workflow": summary,
        "evaluation": summary["evaluation"],
        "message": f"Evaluation complete: {summary['evaluation']['headline'] if summary['evaluation'] else ''}",
    }


@router.get("/workflows/{workflow_id}/report", summary="Export an evidence-linked investigation and audit report as JSON")
def export_workflow_report(workflow_id: uuid.UUID, db: Db, tenant: CurrentTenant):
    workflow = get_workflow(db, tenant.id, workflow_id)
    return workflow_report(db, tenant, workflow)
