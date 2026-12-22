import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..audit import verify_audit_chain
from ..auth import get_tenant
from ..database import get_db
from ..models import Tenant
from ..services.views import audit_list_view

router = APIRouter(dependencies=[Depends(get_tenant)])

Db = Annotated[Session, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_tenant)]


@router.get("/audit", summary="List append-only audit records and verify the tenant hash chain")
def list_audit(
    db: Db,
    tenant: CurrentTenant,
    workflow_id: uuid.UUID | None = Query(default=None),
    finding_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
):
    return audit_list_view(db, tenant, limit=limit, workflow_id=workflow_id, finding_id=finding_id)


@router.get("/audit/verify", summary="Recompute the full audit hash chain")
def verify_audit(db: Db, tenant: CurrentTenant):
    return verify_audit_chain(db, tenant.id)
