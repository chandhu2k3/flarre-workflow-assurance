import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..auth import DemoReviewer, get_reviewer, get_tenant
from ..database import get_db
from ..errors import ApiError
from ..models import Finding, Tenant
from ..schemas import ReviewActionCreate
from ..services.assurance import (
    ACTIVE_FINDING_STATUSES,
    FINDING_STATUS_LABELS,
    SEVERITY_LABELS,
    get_finding,
    review_finding,
)
from ..services.views import finding_detail, finding_list_view
from .system import CurrentTenant, Db

router = APIRouter(dependencies=[Depends(get_tenant)])

CurrentReviewer = Annotated[DemoReviewer, Depends(get_reviewer)]


@router.get("/findings", summary="List findings with status, severity, and workflow filters")
def list_findings(
    db: Db,
    tenant: CurrentTenant,
    status: str | None = Query(default=None, description="Finding status, or 'active' for open/acknowledged/escalated/reopened"),
    severity: str | None = Query(default=None),
    workflow_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    conditions = [Finding.tenant_id == tenant.id]
    if status:
        if status == "active":
            conditions.append(Finding.status.in_(ACTIVE_FINDING_STATUSES))
        elif status in FINDING_STATUS_LABELS:
            conditions.append(Finding.status == status)
        else:
            raise ApiError(422, "invalid_status_filter", f"Unknown finding status '{status}'. Use 'active' or a specific status.")
    if severity:
        if severity not in SEVERITY_LABELS:
            raise ApiError(422, "invalid_severity_filter", f"Unknown severity '{severity}'.")
        conditions.append(Finding.severity == severity)
    if workflow_id is not None:
        conditions.append(Finding.workflow_id == workflow_id)
    total = db.scalar(select(func.count()).select_from(Finding).where(*conditions)) or 0
    severity_rank = case(
        (Finding.severity == "critical", 1),
        (Finding.severity == "high", 2),
        (Finding.severity == "medium", 3),
        (Finding.severity == "low", 4),
        else_=5,
    )
    findings = list(
        db.scalars(
            select(Finding)
            .where(*conditions)
            .order_by(severity_rank.asc(), Finding.created_at.desc(), Finding.finding_ref.asc())
            .limit(limit)
        )
    )
    return {"items": finding_list_view(db, findings), "total": total, "limit": limit}


@router.get("/findings/{finding_id}", summary="Finding detail with evidence, attribution, impact, and review history")
def get_finding_detail(finding_id: uuid.UUID, db: Db, tenant: CurrentTenant):
    finding = get_finding(db, tenant.id, finding_id)
    return finding_detail(db, finding)


@router.post("/findings/{finding_id}/review", summary="Record a human review action (acknowledge, escalate, resolve, dismiss, reopen, add note)")
def review(
    finding_id: uuid.UUID,
    payload: ReviewActionCreate,
    db: Db,
    tenant: CurrentTenant,
    reviewer: CurrentReviewer,
):
    finding = get_finding(db, tenant.id, finding_id)
    try:
        updated, _ = review_finding(db, tenant=tenant, finding=finding, reviewer=reviewer, payload=payload)
        db.commit()
        db.refresh(updated)
    except Exception:
        db.rollback()
        raise
    detail = finding_detail(db, updated)
    detail["message"] = (
        "Review action recorded. The assurance record was updated; no claim decision or payout was changed."
    )
    return detail
