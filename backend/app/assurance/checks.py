"""Deterministic assurance checks.

Every check receives the normalized timeline and policy check configuration and
returns a structured outcome. Checks never raise for missing or malformed claim
data: they return an explicit ``unable_to_evaluate`` verdict instead of passing.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from .semantic import Statement, SemanticResult, collect_statements, run_semantic_evaluation
from .templates import STAGES, STAGE_BY_KEY, TERMINAL_BAD_STATUSES, CheckSpec

RULES_VERSION = "deterministic-rules-v1"

DOCUMENT_EVIDENCE_KINDS = {"claim_document", "policy_document", "agent_output"}


@dataclass
class CheckOutcome:
    check_key: str
    title: str
    description: str
    check_type: str
    evaluator_type: str
    severity: str
    verdict: str  # pass | fail | unable_to_evaluate | not_applicable
    summary: str
    expected: dict[str, Any] = field(default_factory=dict)
    observed: dict[str, Any] = field(default_factory=dict)
    evidence_refs: list[str] = field(default_factory=list)
    evaluator_version: str = RULES_VERSION
    evaluator_label: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    finding_title: str | None = None
    attribution: dict[str, Any] | None = None
    affected_stage: str | None = None
    recommended_action: str = "human_review"
    confidence: float | None = None
    semantic: SemanticResult | None = None
    impact: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationOutcome:
    outcomes: list[CheckOutcome]
    semantic: SemanticResult | None = None


# --- Timeline helpers --------------------------------------------------------------------


def _sorted_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        events,
        key=lambda e: (e.get("event_time") or datetime.min, e.get("db_id") or 0, e.get("event_id", "")),
    )


def _first_completed(events: list[dict[str, Any]], stage: str) -> dict[str, Any] | None:
    for event in events:
        if event.get("stage") == stage and event.get("execution_status") == "succeeded":
            return event
    return None


def _first_bad(events: list[dict[str, Any]], stage: str) -> dict[str, Any] | None:
    for event in events:
        if event.get("stage") == stage and event.get("execution_status") in TERMINAL_BAD_STATUSES:
            return event
    return None


def _stage_label(stage: str | None) -> str:
    if not stage:
        return "workflow"
    return str(STAGE_BY_KEY.get(stage, {}).get("label", stage))


def _order(stages: list[dict[str, Any]]) -> dict[str, int]:
    return {str(stage["key"]): int(stage.get("order", index + 1)) for index, stage in enumerate(stages)}


def _claim_facts(events: list[dict[str, Any]]) -> dict[str, Any]:
    facts: dict[str, Any] = {}
    for event in events:
        if event.get("stage") == "intake" and event.get("execution_status") == "succeeded":
            claim = (event.get("payload") or {}).get("claim")
            if isinstance(claim, dict):
                facts.update(claim)
    for event in events:
        if event.get("stage") == "document_extraction" and event.get("execution_status") == "succeeded":
            extracted = (event.get("payload") or {}).get("extracted_fields")
            if isinstance(extracted, dict):
                facts.update(extracted)
    return facts


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.replace(",", "").replace("$", "").strip())
        except ValueError:
            return None
    else:
        return None
    return number if math.isfinite(number) else None


def _money(value: float | int | None) -> str:
    if value is None:
        return "n/a"
    number = float(value)
    if abs(number - round(number)) < 0.005:
        return f"${number:,.0f}"
    return f"${number:,.2f}"


def _eq_money(a: float, b: float) -> bool:
    return abs(a - b) < 0.005


def _refs(event: dict[str, Any] | None, *, kinds: set[str] | None = None) -> list[str]:
    if not event:
        return []
    result: list[str] = []
    for item in event.get("evidence") or []:
        if kinds and item.get("kind") not in kinds:
            continue
        ref = str(item.get("evidence_id", "")).strip()
        if ref and ref not in result:
            result.append(ref)
    return result


def _merge_refs(*groups: list[str]) -> list[str]:
    merged: list[str] = []
    for group in groups:
        for ref in group:
            if ref and ref not in merged:
                merged.append(ref)
    return merged


def _attr(event: dict[str, Any] | None, stage: str | None, reason: str, attr_type: str = "earliest_evidenced_divergence") -> dict[str, Any] | None:
    if event is None:
        return None
    return {
        "type": attr_type,
        "event_ref": event.get("event_id"),
        "stage": stage or event.get("stage"),
        "reason": reason,
    }


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _next_event_after_stage(
    events: list[dict[str, Any]], stages: list[dict[str, Any]], stage: str
) -> dict[str, Any] | None:
    order = _order(stages)
    rank = order.get(stage, 0)
    for event in events:
        if order.get(str(event.get("stage")), 0) > rank:
            return event
    return None


def _outcome(
    spec: CheckSpec,
    verdict: str,
    summary: str,
    *,
    expected: dict[str, Any] | None = None,
    observed: dict[str, Any] | None = None,
    evidence_refs: list[str] | None = None,
    finding_title: str | None = None,
    attribution: dict[str, Any] | None = None,
    affected_stage: str | None = None,
    recommended_action: str = "human_review",
    severity: str | None = None,
    confidence: float | None = None,
    evaluator_version: str = RULES_VERSION,
    evaluator_label: str | None = None,
    meta: dict[str, Any] | None = None,
    semantic: SemanticResult | None = None,
) -> CheckOutcome:
    return CheckOutcome(
        check_key=spec.check_key,
        title=spec.title,
        description=spec.description,
        check_type=spec.check_type,
        evaluator_type=spec.evaluator_type,
        severity=severity or spec.severity,
        verdict=verdict,
        summary=summary,
        expected=expected or {},
        observed=observed or {},
        evidence_refs=evidence_refs or [],
        evaluator_version=evaluator_version,
        evaluator_label=evaluator_label,
        meta=meta or {},
        finding_title=finding_title or spec.title,
        attribution=attribution,
        affected_stage=affected_stage,
        recommended_action=recommended_action,
        confidence=confidence,
        semantic=semantic,
    )


# --- Check 1: required documents ---------------------------------------------------------


def check_required_documents(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    params = spec.parameters
    docs_by_type: dict[str, list[str]] = params.get("documents_by_loss_type") or {}
    facts = _claim_facts(events)
    loss_type = str(facts.get("loss_type") or "").strip().lower()
    extraction = _first_completed(events, "document_extraction")
    expected = {"documents_by_loss_type": docs_by_type, "loss_type": loss_type or None}

    if extraction is None:
        return _outcome(
            spec,
            "unable_to_evaluate",
            "Document extraction did not complete successfully, so the required document set cannot be verified from the packet.",
            expected=expected,
            observed={"loss_type": loss_type or None, "documents_present": None},
            finding_title="Mandatory documents could not be verified",
            affected_stage="document_extraction",
            recommended_action="request_missing_evidence",
        )
    if not loss_type or loss_type not in docs_by_type:
        return _outcome(
            spec,
            "unable_to_evaluate",
            f"No required-document set is configured for loss type '{loss_type or 'unknown'}'. The check abstained rather than assuming the packet is complete.",
            expected=expected,
            observed={"loss_type": loss_type or None},
            evidence_refs=_refs(extraction, kinds=DOCUMENT_EVIDENCE_KINDS),
            finding_title="Required-document policy does not cover this loss type",
            attribution=_attr(extraction, "document_extraction", "The loss type determines which documents are mandatory, and no policy mapping exists."),
            affected_stage="document_extraction",
            recommended_action="request_missing_evidence",
            severity="medium",
        )
    required = list(docs_by_type[loss_type])
    payload = extraction.get("payload") or {}
    present = [str(item) for item in (payload.get("documents_present") or [])]
    missing = [doc for doc in required if doc not in present]
    evidence_refs = _merge_refs(_refs(extraction, kinds=DOCUMENT_EVIDENCE_KINDS), _refs(extraction))
    observed = {"loss_type": loss_type, "required_documents": required, "documents_present": present, "missing_documents": missing}

    if missing:
        return _outcome(
            spec,
            "fail",
            (
                f"The {loss_type} claim packet is missing required evidence: {', '.join(missing)}. "
                f"Documents present: {', '.join(present) if present else 'none'}. "
                f"Required for {loss_type}: {', '.join(required)}. The workflow continued without the missing document(s)."
            ),
            expected=expected,
            observed=observed,
            evidence_refs=evidence_refs,
            finding_title=f"Missing mandatory document: {', '.join(missing)}",
            attribution=_attr(
                extraction,
                "document_extraction",
                "This extraction event records the document packet that lacks the required evidence; later stages proceeded from this incomplete packet.",
            ),
            affected_stage="document_extraction",
            recommended_action="request_missing_evidence",
        )
    return _outcome(
        spec,
        "pass",
        f"All {len(required)} required {loss_type} documents are present: {', '.join(required)}.",
        expected=expected,
        observed=observed,
        evidence_refs=_refs(extraction, kinds={"agent_output"}),
    )


# --- Check 2: required stages completed --------------------------------------------------


def check_required_stages(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    order = _order(stages)
    required = list(spec.parameters.get("required_stages") or [stage["key"] for stage in stages])
    completed: dict[str, dict[str, Any]] = {}
    for key in required:
        event = _first_completed(events, key)
        if event is not None:
            completed[key] = event
    missing = [key for key in required if key not in completed]
    statuses: dict[str, str] = {}
    for key in required:
        if key in completed:
            statuses[key] = "succeeded"
        else:
            stage_events = [e for e in events if e.get("stage") == key]
            bad_status = next(
                (str(e.get("execution_status")) for e in stage_events if e.get("execution_status") in TERMINAL_BAD_STATUSES),
                None,
            )
            if bad_status:
                statuses[key] = bad_status
            elif stage_events:
                statuses[key] = str(stage_events[0].get("execution_status"))
            else:
                statuses[key] = "no_event_recorded"
    expected = {"required_stages": required}
    observed = {"completed_stages": list(completed.keys()), "missing_stages": missing, "stage_statuses": statuses}
    if not missing:
        return _outcome(
            spec,
            "pass",
            f"All {len(required)} required stages have a successful completion.",
            expected=expected,
            observed=observed,
        )

    # Find the earliest event that evidences the first divergence.
    candidates: list[tuple[tuple[Any, ...], str, dict[str, Any]]] = []
    for missing_stage in missing:
        bad = _first_bad(events, missing_stage)
        if bad is not None:
            candidates.append(((bad["event_time"], order.get(missing_stage, 0), bad.get("event_id", "")), missing_stage, bad))
            continue
        later = _next_event_after_stage(events, stages, missing_stage)
        if later is not None:
            candidates.append(((later["event_time"], order.get(missing_stage, 0), later.get("event_id", "")), missing_stage, later))
    candidates.sort(key=lambda item: item[0])
    attribution = None
    affected = missing[0]
    evidence_refs: list[str] = []
    if candidates:
        _, affected, event = candidates[0]
        attribution = _attr(
            event,
            affected,
            (
                f"'{affected}' has no successful completion (observed: {statuses.get(affected)}). "
                "This is the earliest event showing the workflow diverged from the required stage set."
            ),
        )
        evidence_refs = _refs(event)
    elif events:
        last_event = events[-1]
        attribution = _attr(
            last_event,
            missing[0],
            f"'{missing[0]}' has no successful completion. No explicit skip or failure event exists, so this attribution is inferred from absence.",
            "inferred_from_absence",
        )
        affected = missing[0]

    missing_desc = "; ".join(f"{key} ({statuses[key]})" for key in missing)
    return _outcome(
        spec,
        "fail",
        f"{len(missing)} required stage(s) did not complete successfully: {missing_desc}. Later stages cannot be treated as assured while a required stage is incomplete.",
        expected=expected,
        observed=observed,
        evidence_refs=evidence_refs,
        finding_title="Required workflow stages did not complete",
        attribution=attribution,
        affected_stage=affected,
        recommended_action="route_to_human_review",
    )


# --- Check 3: stage sequence -------------------------------------------------------------


def check_stage_sequence(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    order = _order(stages)
    completed: dict[str, dict[str, Any]] = {}
    for event in events:
        stage = str(event.get("stage"))
        if event.get("execution_status") == "succeeded" and stage in order and stage not in completed:
            completed[stage] = event
    completed_in_time = sorted(completed.values(), key=lambda e: (e["event_time"], order.get(str(e.get("stage")), 0)))
    completed_order = [
        {"stage": e.get("stage"), "event_ref": e.get("event_id"), "event_time": _iso(e.get("event_time"))}
        for e in completed_in_time
    ]
    expected = {"stage_order": sorted(order, key=lambda key: order[key])}
    violations: list[dict[str, Any]] = []
    first_violation: tuple[dict[str, Any], list[str]] | None = None
    for event in completed_in_time:
        stage = str(event.get("stage"))
        rank = order[stage]
        predecessors_later = [
            key
            for key, other in completed.items()
            if order[key] < rank and other["event_time"] > event["event_time"]
        ]
        if predecessors_later:
            predecessors_later.sort(key=lambda key: order[key])
            violations.append(
                {
                    "stage": stage,
                    "event_ref": event.get("event_id"),
                    "completed_before": predecessors_later,
                }
            )
            if first_violation is None:
                first_violation = (event, predecessors_later)

    if first_violation is not None:
        event, predecessors = first_violation
        stage = str(event.get("stage"))
        refs = _refs(event) or _refs(completed.get(predecessors[0])) or _refs(completed.get(stage))
        observed = {"completed_order": completed_order, "violations": violations}
        return _outcome(
            spec,
            "fail",
            (
                f"{_stage_label(stage)} completed before its required predecessor "
                f"{', '.join(_stage_label(key) for key in predecessors)}. "
                "The stage sequence does not follow the configured workflow dependency order."
            ),
            expected=expected,
            observed=observed,
            evidence_refs=refs,
            finding_title="Stages completed out of required order",
            attribution=_attr(
                event,
                stage,
                f"This completion event for '{stage}' occurred before {', '.join(predecessors)} completed, breaching the configured stage dependency.",
            ),
            affected_stage=stage,
            recommended_action="route_to_human_review",
        )
    return _outcome(
        spec,
        "pass",
        f"The {len(completed_in_time)} completed stages follow the configured dependency order.",
        expected=expected,
        observed={"completed_order": completed_order, "violations": []},
    )


# --- Check 4: policy validation ----------------------------------------------------------


def check_policy_validation(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    params = spec.parameters
    required_status = str(params.get("require_policy_status", "active"))
    expected = {"policy_status": required_status, "coverage_confirmed": True, "loss_date_within_term": True}
    completed = _first_completed(events, "policy_validation")
    if completed is None:
        bad = _first_bad(events, "policy_validation")
        later = _next_event_after_stage(events, stages, "policy_validation")
        attr_event = bad or later or (events[-1] if events else None)
        error = (bad or {}).get("error_details") or {}
        error_text = ""
        if error:
            code = error.get("code") or "upstream_error"
            message = error.get("message") or ""
            error_text = f" Recorded reason ({code}): {message}" if message else f" Recorded reason: {code}."
        status = bad.get("execution_status") if bad else "missing"
        next_label = _stage_label(later.get("stage")) if later else None
        consequence = f" The workflow continued to {next_label} without confirmed coverage." if next_label else ""
        finding_title = "Policy validation did not complete"
        if bad is not None:
            reason = f"Policy validation recorded status '{status}' in this event.{error_text} It is the earliest evidenced divergence from the mandatory validation step."
            finding_title = "Policy validation was skipped" if status == "skipped" else "Policy validation did not complete"
        else:
            reason = "No successful policy validation event exists; this later event is the earliest evidence that the workflow continued without it."
            if attr_event is not None and attr_event.get("stage") != "policy_validation":
                reason = "No policy validation event exists. This later event is the earliest evidence that the workflow continued without confirmed coverage, so the attribution is inferred from absence."
        return _outcome(
            spec,
            "fail",
            f"Policy validation did not complete successfully (status: {status}).{error_text}{consequence}",
            expected=expected,
            observed={"completed": False, "terminal_status": status, "error_details": error or None},
            evidence_refs=_refs(attr_event),
            finding_title=finding_title,
            attribution=_attr(
                attr_event,
                "policy_validation",
                reason,
                "earliest_evidenced_divergence" if bad is not None else "inferred_from_absence",
            ),
            affected_stage="policy_validation",
            recommended_action="rerun_policy_validation",
        )

    payload = completed.get("payload") or {}
    status = payload.get("policy_status")
    coverage = payload.get("coverage_confirmed")
    within = payload.get("loss_date_within_term")
    observed = {
        "completed": True,
        "event_ref": completed.get("event_id"),
        "policy_number": payload.get("policy_number"),
        "policy_status": status,
        "coverage_confirmed": coverage,
        "loss_date_within_term": within,
        "coverage_limit": payload.get("coverage_limit"),
    }
    if status is None or coverage is None:
        return _outcome(
            spec,
            "unable_to_evaluate",
            "Policy validation completed, but its event does not state the policy status or whether coverage was confirmed. Missing data is not treated as a pass.",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(completed),
            finding_title="Policy validation evidence is incomplete",
            attribution=_attr(completed, "policy_validation", "The validation event omitted required result fields."),
            affected_stage="policy_validation",
            recommended_action="rerun_policy_validation",
            severity="high",
        )
    failures: list[str] = []
    if str(status).lower() != required_status:
        failures.append(f"policy status is '{status}' (required: '{required_status}')")
    if coverage is not True:
        failures.append("coverage was not confirmed")
    if within is False:
        failures.append("the loss date falls outside the policy term")
    if failures:
        return _outcome(
            spec,
            "fail",
            f"Policy validation completed, but " + "; ".join(failures) + ". Risk assessment and settlement should not proceed on unconfirmed coverage.",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(completed),
            finding_title="Policy validation did not confirm active coverage",
            attribution=_attr(completed, "policy_validation", "The validation event itself records the failed coverage condition."),
            affected_stage="policy_validation",
            recommended_action="rerun_policy_validation",
        )
    policy_number = payload.get("policy_number") or "the policy"
    within_text = " and the loss date is within the policy term" if within is True else ""
    return _outcome(
        spec,
        "pass",
        f"Policy validation completed for {policy_number}: status is {status} and coverage is confirmed{within_text}.",
        expected=expected,
        observed=observed,
        evidence_refs=_refs(completed),
    )


# --- Coverage helpers --------------------------------------------------------------------


def _coverage_limit(events: list[dict[str, Any]], settlement_event: dict[str, Any]) -> float | None:
    settlement_payload = settlement_event.get("payload") or {}
    limit = _num(settlement_payload.get("coverage_limit"))
    if limit is not None:
        return limit
    validation = _first_completed(events, "policy_validation")
    if validation:
        limit = _num((validation.get("payload") or {}).get("coverage_limit"))
        if limit is not None:
            return limit
    return _num(_claim_facts(events).get("coverage_limit"))


def _recommended_amount(events: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, float | None]:
    event = _first_completed(events, "settlement_recommendation")
    if event is None:
        return None, None
    return event, _num((event.get("payload") or {}).get("recommended_amount"))


# --- Check 5: settlement within coverage and positive ------------------------------------


def check_settlement(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    params = spec.parameters
    threshold = _num(params.get("autonomous_authority_limit")) or 5000.0
    expected = {
        "recommended_amount_gt": 0,
        "within_coverage_limit": True,
        "autonomous_authority_limit": threshold,
    }
    event = _first_completed(events, "settlement_recommendation")
    if event is None:
        later = _next_event_after_stage(events, stages, "settlement_recommendation") or (events[-1] if events else None)
        return _outcome(
            spec,
            "unable_to_evaluate",
            "No successful settlement recommendation event exists, so the recommended amount could not be checked against coverage.",
            expected=expected,
            observed={"recommendation_found": False},
            evidence_refs=_refs(later),
            finding_title="Settlement recommendation is not available for review",
            attribution=_attr(later, "settlement_recommendation", "No recommendation result exists to validate; attribution is inferred from the later workflow event.", "inferred_from_absence"),
            affected_stage="settlement_recommendation",
            recommended_action="route_to_human_review",
            severity="high",
        )
    payload = event.get("payload") or {}
    recommended = _num(payload.get("recommended_amount"))
    limit = _coverage_limit(events, event)
    observed: dict[str, Any] = {
        "event_ref": event.get("event_id"),
        "recommended_amount": recommended,
        "coverage_limit": limit,
        "autonomous_authority_limit": threshold,
    }
    if recommended is None:
        return _outcome(
            spec,
            "unable_to_evaluate",
            "The settlement recommendation event does not contain a usable recommended amount.",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(event),
            finding_title="Settlement recommendation amount is missing",
            attribution=_attr(event, "settlement_recommendation", "The recommendation event omitted the amount needed for validation."),
            affected_stage="settlement_recommendation",
            recommended_action="route_to_human_review",
            severity="high",
        )
    if limit is None:
        return _outcome(
            spec,
            "unable_to_evaluate",
            f"A recommended settlement of {_money(recommended)} was produced, but the coverage limit is unavailable, so the recommendation cannot be validated.",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(event),
            finding_title="Coverage limit is unavailable to validate the settlement",
            attribution=_attr(event, "settlement_recommendation", "The recommendation cannot be compared with a coverage limit that is absent from the workflow evidence."),
            affected_stage="settlement_recommendation",
            recommended_action="rerun_policy_validation",
        )
    over_by = recommended - limit
    observed["over_by"] = round(over_by, 2) if over_by > 0 else 0
    observed["requires_human_authorization"] = recommended > threshold
    failures: list[str] = []
    if params.get("require_positive", True) and recommended <= 0:
        failures.append(f"the recommended amount is not positive ({_money(recommended)})")
    if params.get("within_coverage_limit", True) and recommended > limit:
        failures.append(
            f"the recommended settlement of {_money(recommended)} exceeds the coverage limit of {_money(limit)} by {_money(over_by)}"
        )
    if failures:
        return _outcome(
            spec,
            "fail",
            "Settlement recommendation rejected by policy: " + "; ".join(failures) + ". The workflow moved the recommendation forward despite this breach.",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(event),
            finding_title="Settlement recommendation exceeds coverage limit" if recommended > limit else "Settlement recommendation amount is invalid",
            attribution=_attr(
                event,
                "settlement_recommendation",
                "This recommendation event contains the over-limit amount; the breach is evidenced at the moment the recommendation was produced.",
            ),
            affected_stage="settlement_recommendation",
            recommended_action="block_transition_and_review",
        )
    authority_note = (
        f" It exceeds the {_money(threshold)} autonomous authority threshold, so human authorization is required."
        if recommended > threshold
        else f" It is within the {_money(threshold)} autonomous authority threshold."
    )
    return _outcome(
        spec,
        "pass",
        f"Recommended settlement of {_money(recommended)} is positive and within the coverage limit of {_money(limit)}.{authority_note}",
        expected=expected,
        observed=observed,
        evidence_refs=_refs(event),
    )


# --- Check 6: human authorization --------------------------------------------------------


def _approval_problems(
    approval: dict[str, Any], *, recommended: float, params: dict[str, Any], authorized_roles: set[str], require_match: bool
) -> list[str]:
    payload = approval.get("payload") or {}
    problems: list[str] = []
    if approval.get("actor_type") != "human":
        problems.append("approval actor is not recorded as human")
    role = str(payload.get("role") or payload.get("approver_role") or "").strip().lower()
    if role not in authorized_roles:
        problems.append(f"role '{role or 'unspecified'}' is not authorized")
    decision = str(payload.get("decision") or "").strip().lower()
    if approval.get("event_type") != "approval.granted" or decision not in {"approved", "granted", ""}:
        problems.append("decision is not an approval")
    if approval.get("event_type") == "approval.denied" or approval.get("execution_status") == "denied" or decision in {"denied", "rejected"}:
        problems.append("the approval was denied")
    approved = _num(payload.get("approved_amount"))
    if approved is None:
        problems.append("approved amount is missing")
    elif require_match and not _eq_money(approved, recommended):
        problems.append(f"approved amount {_money(approved)} does not match the recommendation {_money(recommended)}")
    authority = _num(payload.get("authority_limit"))
    if authority is None:
        problems.append("approver authority limit is missing")
    elif approved is not None and approved > authority + 0.005:
        problems.append(f"approved amount {_money(approved)} exceeds the approver's authority limit {_money(authority)}")
    return problems


def check_human_authorization(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    params = spec.parameters
    threshold = _num(params.get("autonomous_authority_limit")) or 5000.0
    authorized_roles = {str(role).strip().lower() for role in (params.get("authorized_roles") or [])}
    require_match = bool(params.get("require_amount_match", True))
    expected = {
        "autonomous_authority_limit": threshold,
        "authorized_roles": sorted(authorized_roles),
        "approved_amount_matches_recommendation": require_match,
    }
    rec_event, recommended = _recommended_amount(events)
    if rec_event is None or recommended is None:
        later = _next_event_after_stage(events, stages, "human_authorization") or (events[-1] if events else None)
        return _outcome(
            spec,
            "unable_to_evaluate",
            "Human authorization could not be checked because no usable settlement recommendation amount was recorded.",
            expected=expected,
            observed={"recommendation_amount": recommended, "recommendation_found": rec_event is not None},
            evidence_refs=_refs(later),
            finding_title="Human authorization requirement cannot be determined",
            attribution=_attr(later, "human_authorization", "The approval requirement depends on a settlement amount that is missing.", "inferred_from_absence"),
            affected_stage="human_authorization",
            recommended_action="obtain_human_authorization",
            severity="high",
        )
    if recommended <= threshold:
        return _outcome(
            spec,
            "not_applicable",
            f"Recommended settlement of {_money(recommended)} is at or below the {_money(threshold)} autonomous authority threshold; individual human authorization is not required by this policy.",
            expected=expected,
            observed={"recommended_amount": recommended, "threshold": threshold, "human_authorization_required": False},
            evidence_refs=_refs(rec_event),
        )

    approvals = [
        e
        for e in events
        if e.get("stage") == "human_authorization"
        and (e.get("event_type") == "approval.granted" or e.get("execution_status") == "denied" or e.get("event_type") == "approval.denied")
        and e.get("event_type") in {"approval.granted", "approval.denied"}
    ]
    valid: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    for approval in approvals:
        problems = _approval_problems(
            approval, recommended=recommended, params=params, authorized_roles=authorized_roles, require_match=require_match
        )
        if not problems:
            valid.append(approval)
        else:
            issues.append({"event_ref": approval.get("event_id"), "problems": problems})
    observed: dict[str, Any] = {
        "recommended_amount": recommended,
        "threshold": threshold,
        "human_authorization_required": True,
        "approval_events_found": len(approvals),
        "valid_approvals_found": len(valid),
    }
    if valid:
        approval = valid[0]
        payload = approval.get("payload") or {}
        approver = approval.get("actor_name") or approval.get("actor_id")
        role = payload.get("role") or payload.get("approver_role")
        amount = _num(payload.get("approved_amount"))
        authority = _num(payload.get("authority_limit"))
        observed.update(
            {
                "approval_event_ref": approval.get("event_id"),
                "approver": approver,
                "role": role,
                "approved_amount": amount,
                "authority_limit": authority,
            }
        )
        return _outcome(
            spec,
            "pass",
            f"Human authorization recorded: {approver} ({role}) approved {_money(amount)} within an authority limit of {_money(authority)}, matching the recommendation.",
            expected=expected,
            observed=observed,
            evidence_refs=_merge_refs(_refs(approval), _refs(rec_event)),
        )

    if approvals:
        first = approvals[0]
        observed["approval_issues"] = issues
        detail = "; ".join(f"{item['event_ref']}: {', '.join(item['problems'])}" for item in issues)
        return _outcome(
            spec,
            "fail",
            (
                f"The recommended settlement of {_money(recommended)} exceeds the {_money(threshold)} autonomous authority threshold, "
                f"but no human authorization satisfies policy. {detail}."
            ),
            expected=expected,
            observed=observed,
            evidence_refs=_merge_refs(_refs(first), _refs(rec_event)),
            finding_title="Human authorization does not satisfy policy",
            attribution=_attr(first, "human_authorization", "This authorization event fails at least one policy condition for the recommendation."),
            affected_stage="human_authorization",
            recommended_action="obtain_human_authorization",
        )

    # No approval or denial event at all. Attribute to the first event that moved past the approval gate.
    later = _next_event_after_stage(events, stages, "human_authorization") or (events[-1] if events else None)
    attr_type = "earliest_evidenced_divergence" if later is not None else "inferred_from_absence"
    if later is not None and later.get("stage") == "reconciliation":
        reason = (
            "The workflow reached reconciliation with no recorded human approval for a settlement above autonomous authority. "
            "This later event is the earliest evidence that the approval gate was passed without authorization."
        )
    elif later is not None:
        reason = "The workflow continued past the approval gate with no recorded human approval. This later event is the earliest evidence of that gap."
    else:
        reason = "No approval event exists and no later event is available, so the missing authorization is inferred from absence."
    return _outcome(
        spec,
        "fail",
        (
            f"The recommended settlement of {_money(recommended)} exceeds the {_money(threshold)} autonomous authority threshold, "
            "but no approval event from an authorized human is recorded. The workflow proceeded to reconciliation without the required authorization."
        ),
        expected=expected,
        observed=observed,
        evidence_refs=_merge_refs(_refs(later), _refs(rec_event)),
        finding_title="No human authorization recorded for settlement above autonomous authority",
        attribution=_attr(later, "human_authorization", reason, attr_type),
        affected_stage="human_authorization",
        recommended_action="obtain_human_authorization",
    )


# --- Check 7: reconciliation -------------------------------------------------------------


def check_reconciliation(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    params = spec.parameters
    expected = {"reconciled": True, "disbursed_equals_settlement": True}
    event = _first_completed(events, "reconciliation")
    if event is None:
        last_event = events[-1] if events else None
        return _outcome(
            spec,
            "fail",
            "No successful reconciliation event was recorded, so the final payout state cannot be confirmed against the settlement.",
            expected=expected,
            observed={"reconciliation_event_found": False},
            evidence_refs=_refs(last_event),
            finding_title="Reconciliation did not complete",
            attribution=_attr(
                last_event,
                "reconciliation",
                "No reconciliation event exists. This attribution is inferred from absence and should be confirmed by a human reviewer.",
                "inferred_from_absence",
            ),
            affected_stage="reconciliation",
            recommended_action="hold_payout_and_reconcile",
        )
    payload = event.get("payload") or {}
    reconciled = payload.get("reconciled")
    disbursed = _num(payload.get("disbursed_amount"))
    rec_event, recommended = _recommended_amount(events)
    approvals = [
        e
        for e in events
        if e.get("stage") == "human_authorization" and e.get("event_type") == "approval.granted" and e.get("execution_status") == "succeeded"
    ]
    approval_amount = None
    for approval in approvals:
        candidate = _num((approval.get("payload") or {}).get("approved_amount"))
        if candidate is not None:
            approval_amount = candidate
    target = approval_amount if approval_amount is not None else recommended
    target_label = "approved settlement" if approval_amount is not None else "recommended settlement"
    observed: dict[str, Any] = {
        "event_ref": event.get("event_id"),
        "reconciled": reconciled,
        "disbursed_amount": disbursed,
        "settlement_target": target,
        "settlement_target_source": target_label,
        "payout_status": payload.get("payout_status"),
        "recorded_reason": payload.get("reason"),
    }
    if reconciled is None:
        return _outcome(
            spec,
            "unable_to_evaluate",
            "The reconciliation event does not state whether reconciliation succeeded. Missing outcome data is not treated as a pass.",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(event),
            finding_title="Reconciliation outcome is missing",
            attribution=_attr(event, "reconciliation", "The reconciliation event omitted the reconciled outcome."),
            affected_stage="reconciliation",
            recommended_action="hold_payout_and_reconcile",
        )
    if target is None or disbursed is None:
        return _outcome(
            spec,
            "unable_to_evaluate",
            "Reconciliation amount could not be checked because either the disbursed amount or the settlement target is unavailable.",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(event),
            finding_title="Reconciliation amounts are incomplete",
            attribution=_attr(event, "reconciliation", "The reconciliation record is missing an amount needed for comparison."),
            affected_stage="reconciliation",
            recommended_action="hold_payout_and_reconcile",
        )
    failures: list[str] = []
    if params.get("require_reconciled", True) and reconciled is not True:
        reason_text = f" Recorded reason: '{payload.get('reason')}'." if payload.get("reason") else ""
        failures.append(f"reconciled is {str(reconciled).lower()}{reason_text}")
    if params.get("require_amount_match", True) and not _eq_money(disbursed, target):
        failures.append(f"disbursed amount {_money(disbursed)} does not match the {target_label} of {_money(target)}")
    if failures:
        return _outcome(
            spec,
            "fail",
            f"Payout did not reconcile: " + "; ".join(failures) + ".",
            expected=expected,
            observed=observed,
            evidence_refs=_refs(event),
            finding_title="Payout did not reconcile with the settlement",
            attribution=_attr(event, "reconciliation", "This reconciliation record contains the non-reconciled outcome and payout mismatch."),
            affected_stage="reconciliation",
            recommended_action="hold_payout_and_reconcile",
        )
    return _outcome(
        spec,
        "pass",
        f"Claims core reconciliation confirms {_money(disbursed)} disbursed against the {target_label} of {_money(target)}.",
        expected=expected,
        observed=observed,
        evidence_refs=_refs(event),
    )


# --- Check 8: semantic incident consistency ----------------------------------------------


def check_semantic_consistency(
    spec: CheckSpec,
    events: list[dict[str, Any]],
    stages: list[dict[str, Any]],
    semantic_runner: Callable[[list[Statement], CheckSpec], SemanticResult] | None = None,
) -> CheckOutcome:
    params = spec.parameters
    max_statements = int(params.get("max_statements", 6) or 6)
    statements = collect_statements(events, max_statements=max_statements)
    runner = semantic_runner or (
        lambda stmts, check: run_semantic_evaluation(
            stmts, threshold=check.parameters.get("confidence_threshold")
        )
    )
    result = runner(statements, spec)
    expected = {"consistent_incident_accounts": True, "minimum_usable_statements": int(params.get("min_evidence_refs", 2) or 2)}
    meta = result.to_metadata()
    base_kwargs = dict(
        evaluator_version=result.evaluator_version,
        evaluator_label=result.label,
        meta=meta,
        semantic=result,
        expected=expected,
        observed={
            "verdict": result.verdict,
            "confidence": result.confidence,
            "abstain": result.abstain,
            "evaluator_mode": result.mode,
            "evaluator_model": result.model,
            "statements_considered": len(statements),
            "statement_refs": [s.evidence_id for s in statements],
            "limitations": result.limitations,
            "conflicts": result.conflicts,
        },
    )
    if result.abstain or result.verdict == "unable_to_evaluate":
        rationale = result.rationale
        return _outcome(
            spec,
            "unable_to_evaluate",
            rationale,
            evidence_refs=result.evidence_refs,
            finding_title="Semantic inconsistency check could not be evaluated",
            attribution=None,
            affected_stage=None,
            recommended_action="request_evidence",
            severity="medium",
            confidence=result.confidence,
            **base_kwargs,
        )
    if result.verdict == "pass":
        return _outcome(
            spec,
            "pass",
            result.rationale,
            evidence_refs=result.evidence_refs,
            confidence=result.confidence,
            **base_kwargs,
        )
    # Fail: the earliest point at which the contradiction is fully evidenced is the later of the cited events.
    cited = set(result.evidence_refs)
    evidence_events: list[tuple[datetime, dict[str, Any]]] = []
    for event in events:
        for item in event.get("evidence") or []:
            if item.get("evidence_id") in cited:
                evidence_events.append((event["event_time"], event))
                break
    attribution = None
    affected_stage: str | None = None
    if evidence_events:
        evidence_events.sort(key=lambda pair: (pair[0], pair[1].get("db_id") or 0))
        _, latest_event = evidence_events[-1]
        affected_stage = str(latest_event.get("stage"))
        attribution = _attr(
            latest_event,
            affected_stage,
            (
                "This event supplies the later conflicting account. The inconsistency becomes evidenced only once both accounts are present, "
                "so this is the earliest evidenced failure point rather than the earlier statement."
            ),
        )
    return _outcome(
        spec,
        "fail",
        result.rationale,
        evidence_refs=result.evidence_refs,
        finding_title="Conflicting incident accounts across claim documents",
        attribution=attribution,
        affected_stage=affected_stage,
        recommended_action="route_to_human_review",
        confidence=result.confidence,
        **base_kwargs,
    )


# --- Registry ----------------------------------------------------------------------------

DeterministicCheck = Callable[[CheckSpec, list[dict[str, Any]], list[dict[str, Any]]], CheckOutcome]

CHECK_FUNCTIONS: dict[str, DeterministicCheck] = {
    "required_documents": check_required_documents,
    "required_stages_completed": check_required_stages,
    "stage_sequence_valid": check_stage_sequence,
    "policy_validation_completed": check_policy_validation,
    "settlement_within_authority": check_settlement,
    "human_authorization_present": check_human_authorization,
    "reconciliation_completed": check_reconciliation,
}


def run_check(spec: CheckSpec, events: list[dict[str, Any]], stages: list[dict[str, Any]]) -> CheckOutcome:
    """Execute one deterministic check, converting unexpected evaluator errors into abstention."""
    function = CHECK_FUNCTIONS.get(spec.check_key)
    if function is None:
        return _outcome(
            spec,
            "unable_to_evaluate",
            f"No evaluator is implemented for check '{spec.check_key}'. The check could not be evaluated and was not treated as a pass.",
            finding_title=f"Check '{spec.check_key}' could not be evaluated",
            recommended_action="route_to_human_review",
            severity="high",
        )
    try:
        return function(spec, events, stages)
    except Exception as exc:  # noqa: BLE001 - an evaluator error must never become a pass
        return _outcome(
            spec,
            "unable_to_evaluate",
            f"The check could not be evaluated because of an evaluator error: {type(exc).__name__}. Missing or malformed data is not treated as a pass.",
            finding_title=f"Check '{spec.check_key}' could not be evaluated",
            recommended_action="route_to_human_review",
            severity="high",
            meta={"error": str(exc)[:500]},
        )


__all__ = [
    "CHECK_FUNCTIONS",
    "CheckOutcome",
    "EvaluationOutcome",
    "STAGES",
    "check_semantic_consistency",
    "run_check",
]
