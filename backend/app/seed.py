"""Idempotent seed data for the demo tenant."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .assurance.templates import (
    AGENTS,
    DEFAULT_CHECK_SPECS,
    DEFAULT_POLICY_DESCRIPTION,
    DEFAULT_POLICY_KEY,
    DEFAULT_POLICY_NAME,
    DEFAULT_POLICY_OWNER,
    DEFAULT_POLICY_VERSION,
    DEFAULT_TEMPLATE_CODE,
    DEFAULT_TEMPLATE_DESCRIPTION,
    DEFAULT_TEMPLATE_NAME,
    DEFAULT_TEMPLATE_VERSION,
    STAGES,
)
from .config import Settings, get_settings
from .models import Agent, AssuranceCheckConfig, AssurancePolicy, Tenant, WorkflowTemplate

logger = logging.getLogger(__name__)


def seed_database(db: Session, settings: Settings | None = None) -> dict[str, str]:
    """Create the demo tenant, template, policy, checks, and agents if missing."""
    settings = settings or get_settings()
    tenant = db.scalar(select(Tenant).where(Tenant.slug == settings.default_tenant_slug))
    if tenant is None:
        tenant = Tenant(slug=settings.default_tenant_slug, name=settings.default_tenant_name)
        db.add(tenant)
        db.flush()

    for agent_data in AGENTS:
        existing = db.scalar(select(Agent).where(Agent.tenant_id == tenant.id, Agent.code == agent_data["code"]))
        if existing is None:
            db.add(Agent(tenant_id=tenant.id, **agent_data))
        else:
            existing.name = agent_data["name"]
            existing.role = agent_data["role"]
            existing.is_human = agent_data["is_human"]

    template = db.scalar(
        select(WorkflowTemplate).where(
            WorkflowTemplate.tenant_id == tenant.id,
            WorkflowTemplate.code == DEFAULT_TEMPLATE_CODE,
            WorkflowTemplate.version == DEFAULT_TEMPLATE_VERSION,
        )
    )
    if template is None:
        template = WorkflowTemplate(
            tenant_id=tenant.id,
            code=DEFAULT_TEMPLATE_CODE,
            name=DEFAULT_TEMPLATE_NAME,
            version=DEFAULT_TEMPLATE_VERSION,
            description=DEFAULT_TEMPLATE_DESCRIPTION,
            stages=STAGES,
            active=True,
        )
        db.add(template)
        db.flush()

    policy = db.scalar(
        select(AssurancePolicy).where(
            AssurancePolicy.tenant_id == tenant.id,
            AssurancePolicy.policy_key == DEFAULT_POLICY_KEY,
            AssurancePolicy.version == DEFAULT_POLICY_VERSION,
        )
    )
    if policy is None:
        policy = AssurancePolicy(
            tenant_id=tenant.id,
            policy_key=DEFAULT_POLICY_KEY,
            name=DEFAULT_POLICY_NAME,
            version=DEFAULT_POLICY_VERSION,
            description=DEFAULT_POLICY_DESCRIPTION,
            status="active",
            effective_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            owner=DEFAULT_POLICY_OWNER,
            approved_by="Head of Claims Operations (illustrative)",
            approved_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )
        db.add(policy)
        db.flush()
        for spec in DEFAULT_CHECK_SPECS:
            db.add(
                AssuranceCheckConfig(
                    policy_id=policy.id,
                    check_key=spec.check_key,
                    title=spec.title,
                    description=spec.description,
                    check_type=spec.check_type,
                    evaluator_type=spec.evaluator_type,
                    severity=spec.severity,
                    parameters=spec.parameters,
                    display_order=spec.display_order,
                    enabled=spec.enabled,
                )
            )
        db.flush()

    db.commit()
    summary = {
        "tenant": tenant.slug,
        "template": f"{template.code}@{template.version}",
        "policy": f"{policy.policy_key}@{policy.version}",
    }
    logger.info("Seed complete: %s", summary)
    return summary


if __name__ == "__main__":  # pragma: no cover
    from .database import SessionLocal

    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as session:
        print(seed_database(session))
