"""Pydantic request schemas and validation rules for the public API."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SUPPORTED_SCHEMA_VERSIONS = {"1.0"}
EVENT_TYPES = {
    "agent.started",
    "agent.completed",
    "agent.failed",
    "agent.skipped",
    "agent.blocked",
    "approval.granted",
    "approval.denied",
    "approval.requested",
    "system.reconciled",
    "note.recorded",
}
EXECUTION_STATUSES = {"started", "succeeded", "failed", "skipped", "blocked", "denied"}
ACTOR_TYPES = {"agent", "human", "system"}


class EvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1, max_length=120)
    kind: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=200)
    excerpt: str = Field(default="", max_length=8000)
    locator: str | None = Field(default=None, max_length=300)


class EventIngest(BaseModel):
    """A structured workflow event. Timestamps must include a UTC offset."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=3, max_length=128)
    tenant_id: str = Field(min_length=1, max_length=64)
    workflow_id: str = Field(min_length=3, max_length=80, description="External workflow reference, e.g. CLM-2026-0001")
    event_type: str
    event_time: datetime
    source_system: str = Field(min_length=1, max_length=80)
    actor_id: str = Field(min_length=1, max_length=80)
    actor_type: Literal["agent", "human", "system"] = "agent"
    actor_name: str | None = Field(default=None, max_length=128)
    schema_version: str = "1.0"
    execution_status: str
    stage: str | None = Field(default=None, max_length=64, description="Normally carried in payload.stage; top-level accepted too")
    input_refs: list[str] = Field(default_factory=list)
    output_refs: list[str] = Field(default_factory=list)
    evidence: list[EvidenceInput] = Field(default_factory=list)
    error_details: dict[str, Any] | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_type")
    @classmethod
    def validate_event_type(cls, value: str) -> str:
        if value not in EVENT_TYPES:
            raise ValueError(f"Unsupported event_type '{value}'. Allowed: {', '.join(sorted(EVENT_TYPES))}")
        return value

    @field_validator("execution_status")
    @classmethod
    def validate_execution_status(cls, value: str) -> str:
        if value not in EXECUTION_STATUSES:
            raise ValueError(f"Unsupported execution_status '{value}'. Allowed: {', '.join(sorted(EXECUTION_STATUSES))}")
        return value

    @field_validator("schema_version")
    @classmethod
    def validate_schema_version(cls, value: str) -> str:
        if value not in SUPPORTED_SCHEMA_VERSIONS:
            raise ValueError(f"Unsupported schema_version '{value}'. Supported: 1.0")
        return value

    @field_validator("event_time")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("event_time must include a UTC offset, for example 2026-12-22T08:30:00Z")
        return value

    @model_validator(mode="after")
    def validate_stage_and_evidence(self) -> EventIngest:
        payload_stage = self.payload.get("stage") if isinstance(self.payload, dict) else None
        if self.stage and payload_stage and self.stage != payload_stage:
            raise ValueError("Top-level stage and payload.stage disagree")
        if not self.stage and not payload_stage:
            raise ValueError("A stage is required, either at the top level or in payload.stage")
        ids = [item.evidence_id for item in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("evidence_id values must be unique within an event")
        return self

    @property
    def resolved_stage(self) -> str:
        return self.stage or str(self.payload.get("stage"))


class EventBatchIngest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[EventIngest] = Field(min_length=1, max_length=200)


class WorkflowCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: str = Field(min_length=3, max_length=80)
    title: str = Field(min_length=3, max_length=200)
    template_code: str = Field(default="p_and_c_claims", max_length=80)
    claim: dict[str, Any] = Field(default_factory=dict)
    synthetic: bool = True


class SimulationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_code: str = Field(min_length=1, max_length=2)


class ReviewActionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["acknowledge", "escalate", "resolve", "dismiss", "reopen", "add_note"]
    notes: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def validate_notes(self) -> ReviewActionCreate:
        notes = (self.notes or "").strip()
        if self.action in {"resolve", "dismiss", "reopen"} and len(notes) < 3:
            raise ValueError(f"Review notes are required when you {self.action} a finding")
        if self.action == "add_note" and len(notes) < 2:
            raise ValueError("A note cannot be empty")
        return self
