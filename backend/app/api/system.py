from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_tenant
from ..database import get_db
from ..models import AssurancePolicy, Tenant
from ..services.views import meta_view, overview_view, policy_view, scenario_meta

router = APIRouter(dependencies=[Depends(get_tenant)])

Db = Annotated[Session, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_tenant)]


@router.get("/meta", summary="Demo environment, reviewer identities, policy, and scenario metadata")
def get_meta(db: Db, tenant: CurrentTenant):
    return meta_view(db, tenant)


@router.get("/scenarios", summary="List available demo scenarios")
def get_scenarios():
    return {"items": scenario_meta()}


@router.get("/overview", summary="Dashboard metrics and recent workflows")
def get_overview(db: Db, tenant: CurrentTenant):
    return overview_view(db, tenant)


@router.get("/policies", summary="List assurance policies and their configured checks")
def list_policies(db: Db, tenant: CurrentTenant):
    policies = list(
        db.scalars(
            select(AssurancePolicy)
            .where(AssurancePolicy.tenant_id == tenant.id)
            .order_by(AssurancePolicy.effective_at.desc(), AssurancePolicy.created_at.desc())
        )
    )
    return {"items": [policy_view(policy) for policy in policies]}
