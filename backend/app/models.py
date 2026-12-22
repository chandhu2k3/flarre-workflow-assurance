from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class Tenant(Base, TimestampMixin):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)


class Agent(Base, TimestampMixin):
    __tablename__ = "agents"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_agents_tenant_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(200), nullable=False)
    is_human: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class WorkflowTemplate(Base, TimestampMixin):
    __tablename__ = "workflow_templates"
    __table_args__ = (UniqueConstraint("tenant_id", "code", "version", name="uq_templates_tenant_code_version"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    stages: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AssurancePolicy(Base, TimestampMixin):
    __tablename__ = "assurance_policies"
    __table_args__ = (
        UniqueConstraint("tenant_id", "policy_key", "version", name="uq_policies_tenant_key_version"),
        CheckConstraint("status IN ('draft', 'active', 'retired')", name="ck_policies_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    policy_key: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    owner: Mapped[str] = mapped_column(String(120), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(120))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    checks: Mapped[list[AssuranceCheckConfig]] = relationship(
        back_populates="policy", order_by="AssuranceCheckConfig.display_order", cascade="all, delete-orphan"
    )


class AssuranceCheckConfig(Base):
    __tablename__ = "assurance_check_configs"
    __table_args__ = (UniqueConstraint("policy_id", "check_key", name="uq_check_configs_policy_key"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    policy_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assurance_policies.id", ondelete="CASCADE"), index=True)
    check_key: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    check_type: Mapped[str] = mapped_column(String(40), nullable=False)
    evaluator_type: Mapped[str] = mapped_column(String(20), nullable=False)  # deterministic | semantic
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    policy: Mapped[AssurancePolicy] = relationship(back_populates="checks")


class Workflow(Base, TimestampMixin):
    __tablename__ = "workflows"
    __table_args__ = (
        UniqueConstraint("tenant_id", "workflow_ref", name="uq_workflows_tenant_ref"),
        CheckConstraint("process_status IN ('in_progress', 'completed')", name="ck_workflows_process_status"),
        CheckConstraint(
            "assurance_status IN ('not_evaluated', 'verified', 'action_required', 'closed_with_exceptions')",
            name="ck_workflows_assurance_status",
        ),
        Index("ix_workflows_tenant_created", "tenant_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    workflow_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    template_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflow_templates.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    scenario_code: Mapped[str | None] = mapped_column(String(16))
    scenario_name: Mapped[str | None] = mapped_column(String(160))
    claim: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    process_status: Mapped[str] = mapped_column(String(20), nullable=False, default="in_progress")
    assurance_status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_evaluated")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    template: Mapped[WorkflowTemplate] = relationship()
    events: Mapped[list[WorkflowEvent]] = relationship(back_populates="workflow", cascade="all, delete-orphan")
    evaluations: Mapped[list[Evaluation]] = relationship(back_populates="workflow", cascade="all, delete-orphan")
    findings: Mapped[list[Finding]] = relationship(back_populates="workflow", cascade="all, delete-orphan")


class WorkflowEvent(Base):
    __tablename__ = "workflow_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "event_id", name="uq_events_tenant_event_id"),
        Index("ix_events_workflow_time", "workflow_id", "event_time", "id"),
        CheckConstraint(
            "execution_status IN ('started', 'succeeded', 'failed', 'skipped', 'blocked', 'denied')",
            name="ck_events_execution_status",
        ),
        CheckConstraint("ingestion_status IN ('accepted', 'quarantined')", name="ck_events_ingestion_status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False)
    source_system: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(16), nullable=False, default="agent")
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("agents.id"))
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False, default="1.0")
    execution_status: Mapped[str] = mapped_column(String(16), nullable=False)
    input_refs: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    output_refs: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    error_details: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    normalized: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    ingestion_status: Mapped[str] = mapped_column(String(16), nullable=False, default="accepted")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False)

    workflow: Mapped[Workflow] = relationship(back_populates="events")


class Evaluation(Base):
    __tablename__ = "evaluations"
    __table_args__ = (Index("ix_evaluations_workflow_created", "workflow_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True)
    policy_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assurance_policies.id"), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    semantic_evaluator: Mapped[str] = mapped_column(String(80), nullable=False, default="not_run")
    triggered_by: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checks_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checks_passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checks_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checks_unable: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    findings_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False)

    workflow: Mapped[Workflow] = relationship(back_populates="evaluations")
    policy: Mapped[AssurancePolicy] = relationship()
    check_results: Mapped[list[CheckResult]] = relationship(back_populates="evaluation", cascade="all, delete-orphan")


class CheckResult(Base):
    __tablename__ = "check_results"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "check_key", name="uq_check_results_eval_key"),
        CheckConstraint("verdict IN ('pass', 'fail', 'unable_to_evaluate', 'not_applicable')", name="ck_check_results_verdict"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    evaluation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("evaluations.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True)
    policy_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assurance_policies.id"), nullable=False)
    check_key: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    check_type: Mapped[str] = mapped_column(String(40), nullable=False)
    evaluator_type: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expected: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    observed: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    evidence_refs: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    evaluator_version: Mapped[str] = mapped_column(String(80), nullable=False, default="v1")
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    evaluation: Mapped[Evaluation] = relationship(back_populates="check_results")


class Finding(Base):
    __tablename__ = "findings"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "check_key", name="uq_findings_eval_check"),
        UniqueConstraint("tenant_id", "finding_ref", name="uq_findings_tenant_ref"),
        CheckConstraint("severity IN ('critical', 'high', 'medium', 'low', 'info')", name="ck_findings_severity"),
        CheckConstraint(
            "status IN ('open', 'acknowledged', 'escalated', 'resolved', 'dismissed', 'reopened')",
            name="ck_findings_status",
        ),
        Index("ix_findings_tenant_status", "tenant_id", "status"),
        Index("ix_findings_workflow", "workflow_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    finding_ref: Mapped[str] = mapped_column(String(24), nullable=False)
    workflow_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True)
    evaluation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("evaluations.id", ondelete="CASCADE"), index=True)
    check_result_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("check_results.id", ondelete="CASCADE"), nullable=False)
    check_key: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    evidence_refs: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    affected_stage: Mapped[str | None] = mapped_column(String(64))
    source_actor: Mapped[str | None] = mapped_column(String(80))
    attribution: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    confidence: Mapped[float | None] = mapped_column(Float)
    evaluator_type: Mapped[str] = mapped_column(String(20), nullable=False, default="deterministic")
    evaluator_label: Mapped[str | None] = mapped_column(String(160))
    policy_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assurance_policies.id"), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    impact: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    recommended_action: Mapped[str] = mapped_column(String(80), nullable=False, default="human_review")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    workflow: Mapped[Workflow] = relationship(back_populates="findings")
    evaluation: Mapped[Evaluation] = relationship()
    evidence: Mapped[list[FindingEvidence]] = relationship(back_populates="finding", cascade="all, delete-orphan", order_by="FindingEvidence.id")
    review_actions: Mapped[list[ReviewAction]] = relationship(
        back_populates="finding", cascade="all, delete-orphan", order_by="ReviewAction.id"
    )


class FindingEvidence(Base):
    __tablename__ = "finding_evidence"
    __table_args__ = (Index("ix_finding_evidence_finding", "finding_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    finding_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("findings.id", ondelete="CASCADE"), index=True)
    evidence_id: Mapped[str] = mapped_column(String(120), nullable=False)
    workflow_event_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("workflow_events.id", ondelete="SET NULL"))
    event_ref: Mapped[str | None] = mapped_column(String(128))
    label: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    kind: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    finding: Mapped[Finding] = relationship(back_populates="evidence")


class ReviewAction(Base):
    __tablename__ = "review_actions"
    __table_args__ = (Index("ix_review_actions_finding", "finding_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    finding_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("findings.id", ondelete="CASCADE"), index=True)
    reviewer_id: Mapped[str] = mapped_column(String(80), nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(128), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    previous_status: Mapped[str] = mapped_column(String(20), nullable=False)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False)

    finding: Mapped[Finding] = relationship(back_populates="review_actions")


class AuditRecord(Base):
    """Append-only audit log. A database trigger blocks UPDATE and DELETE."""

    __tablename__ = "audit_records"
    __table_args__ = (Index("ix_audit_tenant_id", "tenant_id", "id"), Index("ix_audit_workflow", "workflow_id", "id"))

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    target_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[str] = mapped_column(String(128), nullable=False)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    finding_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    policy_version: Mapped[str | None] = mapped_column(String(32))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SemanticEvaluation(Base):
    __tablename__ = "semantic_evaluations"
    __table_args__ = (Index("ix_semantic_evaluations_workflow", "workflow_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), index=True)
    evaluation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("evaluations.id", ondelete="CASCADE"), index=True)
    check_key: Mapped[str] = mapped_column(String(80), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)  # llm | heuristic
    provider: Mapped[str] = mapped_column(String(60), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(80), nullable=False)
    input_refs: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    raw_output: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    parsed_output: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    verdict: Mapped[str | None] = mapped_column(String(24))
    confidence: Mapped[float | None] = mapped_column(Float)
    abstained: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
