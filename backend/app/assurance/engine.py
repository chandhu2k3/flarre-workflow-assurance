"""Pure assurance orchestration: run checks, build impact, map evidence.

This module has no database dependency so the same logic powers the API, unit
tests, and the labelled evaluation script.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from .checks import CheckOutcome, EvaluationOutcome, check_semantic_consistency, run_check
from .semantic import SemanticResult, Statement
from .templates import CheckSpec

logger = logging.getLogger(__name__)

SemanticRunner = Callable[[list[Statement], CheckSpec], SemanticResult]


def sort_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(events, key=lambda e: (e.get("event_time") or datetime.min, e.get("db_id") or 0, e.get("event_id", "")))


def build_evidence_map(events: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Map evidence IDs to their source event and snapshot fields for findings."""
    evidence_map: dict[str, dict[str, Any]] = {}
    for event in sort_events(events):
        for item in event.get("evidence") or []:
            evidence_id = str(item.get("evidence_id", "")).strip()
            if not evidence_id or evidence_id in evidence_map:
                continue
            evidence_map[evidence_id] = {
                "evidence_id": evidence_id,
                "event_db_id": event.get("db_id"),
                "event_ref": event.get("event_id"),
                "event_time": event.get("event_time"),
                "stage": event.get("stage"),
                "actor_id": event.get("actor_id"),
                "actor_name": event.get("actor_name"),
                "agent_name": event.get("actor_name") or event.get("actor_id"),
                "event_type": event.get("event_type"),
                "label": str(item.get("label") or evidence_id),
                "excerpt": str(item.get("excerpt") or ""),
                "kind": str(item.get("kind") or ""),
                "locator": item.get("locator"),
            }
    return evidence_map


def build_impact(stages: list[dict[str, Any]], affected_stage: str | None) -> dict[str, Any]:
    """Derive potential downstream impact from the configured stage dependency graph."""
    base = {
        "type": "potential",
        "basis": "configured_stage_dependencies",
        "affected_stage": affected_stage,
        "affected_stage_label": None,
        "downstream_stages": [],
        "note": "No downstream stages are configured after this stage.",
    }
    if not affected_stage:
        base["note"] = "No failure stage was attributed, so potential downstream impact is not asserted."
        return base
    by_key = {str(stage["key"]): stage for stage in stages}
    ordered = sorted(stages, key=lambda s: int(s.get("order", 0)))
    order = {str(stage["key"]): int(stage.get("order", index + 1)) for index, stage in enumerate(ordered)}
    base["affected_stage_label"] = str(by_key.get(affected_stage, {}).get("label", affected_stage))
    if affected_stage not in by_key:
        base["note"] = "The affected stage is not part of the configured workflow template, so downstream impact cannot be derived."
        return base

    dependents: dict[str, list[str]] = {key: [] for key in by_key}
    for stage in ordered:
        key = str(stage["key"])
        for dependency in stage.get("depends_on") or []:
            if dependency in dependents:
                dependents[dependency].append(key)

    parents: dict[str, str] = {}
    queue = [affected_stage]
    visited = {affected_stage}
    while queue:
        current = queue.pop(0)
        for nxt in dependents.get(current, []):
            if nxt not in visited:
                visited.add(nxt)
                parents[nxt] = current
                queue.append(nxt)

    downstream: list[dict[str, Any]] = []
    for key in sorted((k for k in visited if k != affected_stage), key=lambda k: order.get(k, 0)):
        path_keys: list[str] = [key]
        cursor = key
        while cursor in parents:
            cursor = parents[cursor]
            path_keys.append(cursor)
        path_keys.reverse()
        downstream.append(
            {
                "stage": key,
                "label": str(by_key[key].get("label", key)),
                "path": [str(by_key[item].get("label", item)) for item in path_keys],
            }
        )
    base["downstream_stages"] = downstream
    if downstream:
        base["note"] = (
            "Potential downstream impact derived from the workflow template's dependency graph. "
            "These stages are exposed to the finding; they are not confirmed to be defective records."
        )
    return base


@dataclass
class _Unsupported:
    pass


def _unsupported_outcome(spec: CheckSpec, reason: str) -> CheckOutcome:
    return CheckOutcome(
        check_key=spec.check_key,
        title=spec.title,
        description=spec.description,
        check_type=spec.check_type,
        evaluator_type=spec.evaluator_type,
        severity=spec.severity,
        verdict="unable_to_evaluate",
        summary=reason,
        finding_title=f"Check '{spec.check_key}' could not be evaluated",
        recommended_action="route_to_human_review",
        evaluator_version="rules-v1",
        evaluator_label="Unsupported check type",
    )


def evaluate_events(
    events: list[dict[str, Any]],
    stages: list[dict[str, Any]],
    checks: list[CheckSpec],
    semantic_runner: SemanticRunner | None = None,
) -> EvaluationOutcome:
    """Evaluate all enabled checks. Deterministic checks always run before semantic ones."""
    ordered_events = sort_events(events)
    evidence_map = build_evidence_map(ordered_events)
    enabled = [check for check in checks if check.enabled]
    deterministic = sorted(
        (check for check in enabled if check.evaluator_type == "deterministic"), key=lambda c: (c.display_order, c.check_key)
    )
    semantic = sorted(
        (check for check in enabled if check.evaluator_type != "deterministic"), key=lambda c: (c.display_order, c.check_key)
    )

    outcomes: list[CheckOutcome] = []
    semantic_result: SemanticResult | None = None
    for spec in deterministic + semantic:
        if spec.evaluator_type == "semantic":
            outcome = check_semantic_consistency(spec, ordered_events, stages, semantic_runner)
            semantic_result = outcome.semantic
        elif spec.evaluator_type == "deterministic":
            outcome = run_check(spec, ordered_events, stages)
        else:
            outcome = _unsupported_outcome(spec, f"Evaluator type '{spec.evaluator_type}' is not supported. The check was not treated as a pass.")
        valid_refs = [ref for ref in outcome.evidence_refs if ref in evidence_map]
        dropped = [ref for ref in outcome.evidence_refs if ref not in evidence_map]
        if dropped:
            logger.warning("Dropped unresolved evidence refs for %s: %s", spec.check_key, dropped)
            outcome.meta = {**outcome.meta, "dropped_invalid_evidence_refs": dropped}
        outcome.evidence_refs = list(dict.fromkeys(valid_refs))
        if outcome.verdict in {"fail", "unable_to_evaluate"}:
            outcome.impact = build_impact(stages, outcome.affected_stage)
        outcomes.append(outcome)
    return EvaluationOutcome(outcomes=outcomes, semantic=semantic_result)


__all__ = ["EvaluationOutcome", "build_evidence_map", "build_impact", "evaluate_events", "sort_events"]
