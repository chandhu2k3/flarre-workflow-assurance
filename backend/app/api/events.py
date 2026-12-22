from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from ..auth import get_tenant, operator_actor
from ..database import get_db
from ..errors import ApiError
from ..models import Tenant, Workflow
from ..schemas import EventBatchIngest, EventIngest, WorkflowCreate
from ..services.ingestion import ingest_event_batch, ingest_single_event, register_workflow
from ..services.views import event_view, workflow_summary

router = APIRouter(dependencies=[Depends(get_tenant)])

Db = Annotated[Session, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_tenant)]


@router.post("/workflows", status_code=status.HTTP_201_CREATED, summary="Register a workflow before ingesting events")
def create_workflow_endpoint(payload: WorkflowCreate, db: Db, tenant: CurrentTenant):
    workflow = register_workflow(
        db,
        tenant=tenant,
        workflow_ref=payload.workflow_id,
        title=payload.title,
        claim=payload.claim,
        synthetic=payload.synthetic,
        actor=operator_actor(),
        template_code=payload.template_code,
    )
    return workflow_summary(db, workflow)


@router.post("/events", summary="Ingest one workflow event (idempotent by tenant and event_id)")
def ingest_event(payload: EventIngest, response: Response, db: Db, tenant: CurrentTenant):
    event, ingest_status, workflow = ingest_single_event(db, tenant=tenant, data=payload, actor=operator_actor())
    response.status_code = status.HTTP_201_CREATED if ingest_status == "accepted" else status.HTTP_200_OK
    return {
        "status": ingest_status,
        "duplicate_policy": "First accepted event for (tenant_id, event_id) wins. Duplicate submissions are ignored and never create a second logical event.",
        "event": event_view(event),
        "workflow": workflow_summary(db, workflow),
    }


@router.post("/events/batch", summary="Ingest a batch of events atomically")
def ingest_events_batch(payload: EventBatchIngest, response: Response, db: Db, tenant: CurrentTenant):
    results = ingest_event_batch(db, tenant=tenant, batch=payload, actor=operator_actor())
    accepted = sum(1 for item in results if item["status"] == "accepted")
    duplicates = len(results) - accepted
    response.status_code = status.HTTP_201_CREATED if accepted else status.HTTP_200_OK
    return {"accepted": accepted, "duplicates": duplicates, "results": results}
