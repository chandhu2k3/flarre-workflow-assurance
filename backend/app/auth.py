"""Controlled demo authentication.

This is deliberately simple: one shared demo token, a fixed tenant, and two seeded
reviewer identities. It is not production authentication and is documented as such.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import Tenant

settings = get_settings()


@dataclass(frozen=True)
class DemoReviewer:
    id: str
    name: str
    role: str
    initials: str


DEMO_REVIEWERS: dict[str, DemoReviewer] = {
    "maya.chen": DemoReviewer(
        id="maya.chen",
        name="Maya Chen",
        role="Claims Operations Reviewer",
        initials="MC",
    ),
    "priya.nair": DemoReviewer(
        id="priya.nair",
        name="Priya Nair",
        role="Risk & Compliance Reviewer",
        initials="PN",
    ),
}


def get_tenant(
    db: Annotated[Session, Depends(get_db)],
    x_demo_token: Annotated[str | None, Header(alias="X-Demo-Token")] = None,
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id")] = None,
) -> Tenant:
    """Resolve the tenant for an authenticated demo request."""
    if not x_demo_token or not secrets.compare_digest(x_demo_token, settings.demo_api_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_demo_token", "message": "A valid X-Demo-Token header is required."},
        )
    slug = (x_tenant_id or settings.default_tenant_slug).strip()
    tenant = db.scalar(select(Tenant).where(Tenant.slug == slug))
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "tenant_not_found", "message": f"Tenant '{slug}' is not available in this demo."},
        )
    return tenant


def get_reviewer(
    x_reviewer_id: Annotated[str | None, Header(alias="X-Reviewer-Id")] = None,
) -> DemoReviewer:
    """Require a known demo reviewer for review actions."""
    if not x_reviewer_id or x_reviewer_id not in DEMO_REVIEWERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "reviewer_required",
                "message": "A valid X-Reviewer-Id header is required for review actions.",
            },
        )
    return DEMO_REVIEWERS[x_reviewer_id]


def operator_actor() -> dict[str, str]:
    return {"id": "demo.operator", "name": "Demo Operator", "role": "Demo environment operator"}


def reviewer_actor(reviewer: DemoReviewer) -> dict[str, str]:
    return {"id": reviewer.id, "name": reviewer.name, "role": reviewer.role}
