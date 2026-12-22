from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from ..assurance.templates import AGENTS

AGENT_BY_CODE = {agent["code"]: agent for agent in AGENTS}

AUTONOMOUS_AUTHORITY_LIMIT = 5000
ADJUSTER_AUTHORITY_LIMIT = 15000
COVERAGE_LIMIT = 25000
POLICY_NUMBER = "PCP-4417-8821"
POLICY_EFFECTIVE = "2026-06-01"
POLICY_EXPIRES = "2027-06-01"


@dataclass(frozen=True)
class ScenarioDefinition:
    code: str
    name: str
    short_name: str
    description: str
    expected_outcome: str
    expected_status: str
    primary_check: str
    demo_available: bool = True


@dataclass
class ScenarioBundle:
    definition: ScenarioDefinition
    workflow_ref: str
    title: str
    claim: dict[str, Any]
    events: list[dict[str, Any]]
    started_at: datetime
    completed_at: datetime
    run_tag: str


SCENARIOS: dict[str, ScenarioDefinition] = {
    "A": ScenarioDefinition(
        code="A",
        name="Clean collision claim",
        short_name="Verified workflow",
        description=(
            "All seven stages complete, required documents are present, the settlement is within coverage, "
            "human approval matches the recommendation, and the payout reconciles."
        ),
        expected_outcome="Every check passes. The workflow is verified.",
        expected_status="verified",
        primary_check="none",
    ),
    "B": ScenarioDefinition(
        code="B",
        name="Missing mandatory police report",
        short_name="Deterministic failure",
        description=(
            "A theft claim proceeds without the mandatory police report. Every agent reports success, "
            "but the document packet is incomplete."
        ),
        expected_outcome="Deterministic finding at document extraction; exception routed for evidence review.",
        expected_status="action_required",
        primary_check="required_documents",
    ),
    "C": ScenarioDefinition(
        code="C",
        name="Conflicting incident accounts",
        short_name="Semantic inconsistency",
        description=(
            "All deterministic checks pass, but the insured says the vehicle was parked overnight while the "
            "repair shop notes say a driver struck a bollard while reversing."
        ),
        expected_outcome="Semantic inconsistency finding routed for human review.",
        expected_status="action_required",
        primary_check="semantic_incident_consistency",
    ),
    "D": ScenarioDefinition(
        code="D",
        name="Broken approval and coverage controls",
        short_name="Compounding control failures",
        description=(
            "Policy validation is skipped, the settlement exceeds the coverage limit, and reconciliation runs "
            "without human authorization. The payout is held."
        ),
        expected_outcome="Multiple deterministic findings; no payout released; exception routed for review.",
        expected_status="action_required",
        primary_check="policy_validation_completed",
    ),
    "E": ScenarioDefinition(
        code="E",
        name="Stages completed out of order",
        short_name="Invalid transition",
        description="Policy validation completes before document extraction, breaching the configured stage dependency order.",
        expected_outcome="Sequence violation attributed to policy validation.",
        expected_status="action_required",
        primary_check="stage_sequence_valid",
        demo_available=False,
    ),
    "F": ScenarioDefinition(
        code="F",
        name="Insufficient narrative evidence",
        short_name="Semantic abstention",
        description="The claim packet lacks usable incident narratives, so the semantic check must abstain rather than guess.",
        expected_outcome="Semantic check abstains; evidence review requested.",
        expected_status="action_required",
        primary_check="semantic_incident_consistency",
        demo_available=False,
    ),
}

DEMO_SCENARIO_CODES = ["A", "B", "C", "D"]


def _money(value: float | int) -> str:
    number = float(value)
    if abs(number - round(number)) < 0.005:
        return f"${number:,.0f}"
    return f"${number:,.2f}"


@dataclass(frozen=True)
class _ClaimPlan:
    claimant: str
    loss_type: str
    incident_date: str
    estimated_loss: float
    deductible: float
    recommended: float
    coverage_limit: float
    required_documents: tuple[str, ...]
    present_documents: tuple[str, ...]
    intake_narrative: str
    document_narrative: str | None
    missing_document: str | None = None
    skip_policy_validation: bool = False
    approval_present: bool = True
    reconciled: bool = True
    out_of_order: bool = False
    omit_narratives: bool = False


def _plan_for(code: str) -> _ClaimPlan:
    common_collision_docs = ("claim_form", "damage_estimate", "incident_photos", "policy_declaration")
    parked_intake = (
        "Insured reports the vehicle was parked outside the insured's residence overnight "
        "and was found damaged the next morning."
    )
    parked_doc = (
        "Repair intake note: the vehicle was parked and unattended at the residence when the collision damage occurred."
    )
    if code == "A":
        return _ClaimPlan(
            claimant="Jordan Miles",
            loss_type="collision",
            incident_date="2026-12-14",
            estimated_loss=8400,
            deductible=500,
            recommended=7900,
            coverage_limit=COVERAGE_LIMIT,
            required_documents=("claim_form", "damage_estimate", "incident_photos"),
            present_documents=common_collision_docs,
            intake_narrative=parked_intake,
            document_narrative=parked_doc,
        )
    if code == "B":
        return _ClaimPlan(
            claimant="Elena Park",
            loss_type="theft",
            incident_date="2026-12-13",
            estimated_loss=14500,
            deductible=500,
            recommended=14000,
            coverage_limit=COVERAGE_LIMIT,
            required_documents=("claim_form", "police_report", "proof_of_loss"),
            present_documents=("claim_form", "proof_of_loss", "policy_declaration"),
            intake_narrative=(
                "Insured reports the vehicle was parked and unattended outside the residence overnight "
                "and was discovered missing the next morning."
            ),
            document_narrative=(
                "Proof of loss narrative: the vehicle was parked and unattended at the residence when it was discovered missing."
            ),
            missing_document="police_report",
        )
    if code == "C":
        return _ClaimPlan(
            claimant="Samuel Ortiz",
            loss_type="collision",
            incident_date="2026-12-14",
            estimated_loss=8400,
            deductible=500,
            recommended=7900,
            coverage_limit=COVERAGE_LIMIT,
            required_documents=("claim_form", "damage_estimate", "incident_photos"),
            present_documents=common_collision_docs,
            intake_narrative=parked_intake,
            document_narrative=(
                "Repair shop intake note: driver stated the vehicle struck a concrete bollard while reversing "
                "out of a parking garage on 14 December 2026."
            ),
        )
    if code == "D":
        return _ClaimPlan(
            claimant="Nadia Brooks",
            loss_type="collision",
            incident_date="2026-12-14",
            estimated_loss=29000,
            deductible=1500,
            recommended=27500,
            coverage_limit=COVERAGE_LIMIT,
            required_documents=("claim_form", "damage_estimate", "incident_photos"),
            present_documents=common_collision_docs,
            intake_narrative=parked_intake,
            document_narrative=(
                "Repair intake note: the vehicle was parked and unattended in the driveway when the collision damage occurred."
            ),
            skip_policy_validation=True,
            approval_present=False,
            reconciled=False,
        )
    if code == "E":
        return _ClaimPlan(
            claimant="Theo Lambert",
            loss_type="collision",
            incident_date="2026-12-14",
            estimated_loss=8400,
            deductible=500,
            recommended=7900,
            coverage_limit=COVERAGE_LIMIT,
            required_documents=("claim_form", "damage_estimate", "incident_photos"),
            present_documents=common_collision_docs,
            intake_narrative=parked_intake,
            document_narrative=parked_doc,
            out_of_order=True,
        )
    if code == "F":
        return _ClaimPlan(
            claimant="Morgan Reed",
            loss_type="collision",
            incident_date="2026-12-14",
            estimated_loss=8400,
            deductible=500,
            recommended=7900,
            coverage_limit=COVERAGE_LIMIT,
            required_documents=("claim_form", "damage_estimate", "incident_photos"),
            present_documents=common_collision_docs,
            intake_narrative=parked_intake,
            document_narrative=None,
            omit_narratives=True,
        )
    raise ValueError(f"Unknown scenario code '{code}'. Available: {', '.join(SCENARIOS)}")


def build_scenario(
    code: str,
    *,
    run_tag: str | None = None,
    now: datetime | None = None,
    workflow_ref: str | None = None,
) -> ScenarioBundle:
    """Build a deterministic-in-shape synthetic workflow for a scenario code."""
    code = code.upper()
    if code not in SCENARIOS:
        raise ValueError(f"Unknown scenario code '{code}'. Available: {', '.join(SCENARIOS)}")
    definition = SCENARIOS[code]
    plan = _plan_for(code)
    run_tag = (run_tag or uuid.uuid4().hex[:6]).upper()
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    start = now.replace(second=0, microsecond=0) - timedelta(minutes=18)
    ref = workflow_ref or f"CLM-{code}-{run_tag}"
    policy = POLICY_NUMBER
    loss_label = "Theft" if plan.loss_type == "theft" else "Collision"

    claim = {
        "claimant_name": plan.claimant,
        "policy_number": policy,
        "loss_type": plan.loss_type,
        "loss_type_label": loss_label,
        "incident_date": plan.incident_date,
        "estimated_loss": plan.estimated_loss,
        "deductible": plan.deductible,
        "coverage_limit": plan.coverage_limit,
        "recommended_settlement": plan.recommended,
        "currency": "USD",
        "policy_effective": POLICY_EFFECTIVE,
        "policy_expires": POLICY_EXPIRES,
        "synthetic": True,
    }
    title = f"{loss_label} claim for {plan.claimant} (synthetic)"

    events: list[dict[str, Any]] = []

    def add_event(
        seq: int,
        minutes: float,
        *,
        stage: str,
        actor_code: str,
        actor_type: str,
        event_type: str,
        execution_status: str,
        summary: str,
        payload: dict[str, Any] | None = None,
        evidence: list[dict[str, Any]] | None = None,
        input_refs: list[str] | None = None,
        output_refs: list[str] | None = None,
        error_details: dict[str, Any] | None = None,
    ) -> None:
        actor = AGENT_BY_CODE[actor_code]
        full_payload: dict[str, Any] = {"stage": stage, "summary": summary}
        full_payload.update(payload or {})
        event_time = start + timedelta(minutes=minutes)
        events.append(
            {
                "event_id": f"evt-{run_tag}-{seq:02d}",
                "tenant_id": "flarre-demo",
                "workflow_id": ref,
                "event_type": event_type,
                "event_time": event_time,
                "source_system": "claims-demo-simulator",
                "actor_id": actor_code,
                "actor_type": actor_type,
                "actor_name": str(actor["name"]),
                "schema_version": "1.0",
                "execution_status": execution_status,
                "stage": stage,
                "input_refs": input_refs or [],
                "output_refs": output_refs or [],
                "evidence": evidence or [],
                "error_details": error_details,
                "payload": full_payload,
            }
        )

    # 1. Intake ---------------------------------------------------------------------------
    add_event(
        1, 0.0, stage="intake", actor_code="claims-intake-agent", actor_type="agent",
        event_type="agent.started", execution_status="started",
        summary="Claims intake started; checking first notice of loss fields.",
    )
    intake_evidence = [
        {
            "evidence_id": "doc-fnol",
            "kind": "claim_document",
            "label": "First notice of loss (synthetic)",
            "excerpt": (
                f"Claim {ref}. Policy {policy}. Claimant {plan.claimant} (synthetic). Loss type: {loss_label}. "
                f"Date of loss: {plan.incident_date}. Estimated loss: {_money(plan.estimated_loss)}."
            ),
        }
    ]
    if not plan.omit_narratives:
        intake_evidence.append(
            {
                "evidence_id": "doc-claim-narrative",
                "kind": "claim_narrative",
                "label": "Insured's incident account (synthetic)",
                "excerpt": plan.intake_narrative,
            }
        )
    add_event(
        2, 0.5, stage="intake", actor_code="claims-intake-agent", actor_type="agent",
        event_type="agent.completed", execution_status="succeeded",
        summary="First notice of loss captured; mandatory intake fields are populated.",
        payload={
            "claim": claim,
            "intake_status": "complete",
            "documents_submitted": list(plan.present_documents),
        },
        evidence=intake_evidence,
        output_refs=["claim-snapshot"],
    )

    # 2. Document extraction --------------------------------------------------------------
    add_event(
        3, 1.5, stage="document_extraction", actor_code="document-extraction-agent", actor_type="agent",
        event_type="agent.started", execution_status="started",
        summary="Document extraction started on the submitted claim packet.",
        input_refs=["doc-fnol"],
    )
    ded = _money(plan.deductible)
    doc_evidence: list[dict[str, Any]] = [
        {
            "evidence_id": "doc-claim-form",
            "kind": "claim_document",
            "label": "Signed claim form (synthetic)",
            "excerpt": (
                f"Claimant {plan.claimant} reports a {loss_label.lower()} loss on {plan.incident_date} "
                f"under policy {policy}. Signed and dated."
            ),
        }
    ]
    if "damage_estimate" in plan.present_documents:
        doc_evidence.append(
            {
                "evidence_id": "doc-damage-estimate",
                "kind": "claim_document",
                "label": "Repair estimate (synthetic)",
                "excerpt": (
                    f"Repair estimate for claim {ref}: total {_money(plan.estimated_loss)}, including parts and labour. "
                    "Estimate prepared by a network repair shop."
                ),
            }
        )
    if "incident_photos" in plan.present_documents:
        doc_evidence.append(
            {
                "evidence_id": "doc-incident-photos",
                "kind": "claim_document",
                "label": "Incident photos (synthetic)",
                "excerpt": "Four timestamped photos show rear bumper and tail-light damage on the insured vehicle.",
            }
        )
    if "police_report" in plan.present_documents:
        doc_evidence.append(
            {
                "evidence_id": "doc-police-report",
                "kind": "claim_document",
                "label": "Police report (synthetic)",
                "excerpt": "Police incident report records a reported theft and lists the vehicle as stolen from the residence.",
            }
        )
    if "proof_of_loss" in plan.present_documents:
        doc_evidence.append(
            {
                "evidence_id": "doc-proof-of-loss",
                "kind": "claim_document",
                "label": "Sworn proof of loss (synthetic)",
                "excerpt": "Proof of loss signed by the claimant, declaring the vehicle stolen and not recovered.",
            }
        )
    doc_evidence.append(
        {
            "evidence_id": "doc-policy-declaration",
            "kind": "policy_document",
            "label": "Policy declaration (synthetic)",
            "excerpt": (
                f"Policy {policy}: active {POLICY_EFFECTIVE} to {POLICY_EXPIRES}. {loss_label} coverage limit "
                f"{_money(plan.coverage_limit)}; deductible {ded}."
            ),
        }
    )
    missing = [doc for doc in plan.required_documents if doc not in plan.present_documents]
    if missing:
        extraction_report = (
            f"Packet review for claim {ref}: {len(plan.present_documents)} documents received "
            f"({', '.join(plan.present_documents)}). No {', '.join(missing)} was included for this "
            f"{plan.loss_type} claim."
        )
    else:
        extraction_report = (
            f"Packet review for claim {ref}: all required {plan.loss_type} documents received "
            f"({', '.join(plan.present_documents)})."
        )
    doc_evidence.insert(
        0,
        {
            "evidence_id": "extraction-report",
            "kind": "agent_output",
            "label": "Document extraction report (synthetic)",
            "excerpt": extraction_report,
        },
    )
    if plan.document_narrative and not plan.omit_narratives:
        evidence_id = "doc-proof-of-loss-narrative" if plan.loss_type == "theft" else "doc-repair-invoice-narrative"
        label = "Proof of loss narrative (synthetic)" if plan.loss_type == "theft" else "Repair shop intake note (synthetic)"
        doc_evidence.append(
            {
                "evidence_id": evidence_id,
                "kind": "document_narrative",
                "label": label,
                "excerpt": plan.document_narrative,
            }
        )

    extracted_fields = {
        "policy_number": policy,
        "loss_type": plan.loss_type,
        "incident_date": plan.incident_date,
        "estimated_loss": plan.estimated_loss,
        "coverage_limit": plan.coverage_limit,
        "deductible": plan.deductible,
        "claimant_name": plan.claimant,
    }
    add_event(
        4, 4.0 if plan.out_of_order else 3.0, stage="document_extraction",
        actor_code="document-extraction-agent", actor_type="agent",
        event_type="agent.completed", execution_status="succeeded",
        summary=(
            "Structured claim facts extracted; packet is missing a required document."
            if missing
            else "Structured claim facts extracted from the submitted document packet."
        ),
        payload={
            "documents_present": list(plan.present_documents),
            "extracted_fields": extracted_fields,
            "extraction_confidence": 0.96,
        },
        evidence=doc_evidence,
        input_refs=["doc-fnol"],
        output_refs=["extracted-claim-facts", "extraction-report"],
    )

    # 3. Policy validation -----------------------------------------------------------------
    policy_start_minute = 2.0 if plan.out_of_order else 4.0
    add_event(
        5, policy_start_minute, stage="policy_validation", actor_code="policy-validation-agent", actor_type="agent",
        event_type="agent.started", execution_status="started",
        summary="Policy validation started against the policy administration record.",
        input_refs=["extracted-claim-facts"],
    )
    if plan.skip_policy_validation:
        add_event(
            6, 4.5, stage="policy_validation", actor_code="policy-validation-agent", actor_type="agent",
            event_type="agent.skipped", execution_status="skipped",
            summary="Policy validation skipped after the policy administration API timed out.",
            payload={"validation_status": "skipped"},
            evidence=[
                {
                    "evidence_id": "policy-validation-skip-notice",
                    "kind": "system_event",
                    "label": "Policy administration API timeout (synthetic)",
                    "excerpt": (
                        "Policy validation did not run: the policy administration API timed out after 30 seconds. "
                        "No coverage status was returned. The orchestrator continued the workflow."
                    ),
                }
            ],
            error_details={
                "code": "POLICY_ADMIN_TIMEOUT",
                "message": "Policy administration API did not respond within 30 seconds; workflow continued without validation.",
            },
        )
    else:
        add_event(
            6, 2.5 if plan.out_of_order else 5.0, stage="policy_validation",
            actor_code="policy-validation-agent", actor_type="agent",
            event_type="agent.completed", execution_status="succeeded",
            summary="Policy validation completed: active policy, coverage confirmed, loss date within term.",
            payload={
                "policy_number": policy,
                "policy_status": "active",
                "coverage_confirmed": True,
                "loss_date_within_term": True,
                "effective_date": POLICY_EFFECTIVE,
                "expiration_date": POLICY_EXPIRES,
                "coverage_limit": plan.coverage_limit,
                "deductible": plan.deductible,
            },
            evidence=[
                {
                    "evidence_id": "doc-policy-validation",
                    "kind": "policy_document",
                    "label": "Policy validation record (synthetic)",
                    "excerpt": (
                        f"Policy {policy} is active from {POLICY_EFFECTIVE} to {POLICY_EXPIRES}. "
                        f"{loss_label} coverage is confirmed. Limit {_money(plan.coverage_limit)}; deductible {ded}. "
                        f"Date of loss {plan.incident_date} is within the policy term."
                    ),
                }
            ],
            input_refs=["extracted-claim-facts"],
            output_refs=["policy-validation-result"],
        )

    # 4. Risk assessment -------------------------------------------------------------------
    risk_start = 5.0 if plan.out_of_order else 6.0
    risk_complete = 6.0 if plan.out_of_order else 7.0
    add_event(
        7, risk_start, stage="risk_assessment", actor_code="risk-assessment-agent", actor_type="agent",
        event_type="agent.started", execution_status="started",
        summary="Risk assessment started on extracted claim facts.",
        input_refs=["extracted-claim-facts", "policy-validation-result"],
    )
    if plan.skip_policy_validation:
        risk_excerpt = (
            "Risk level: high value. Estimate exceeds the typical collision severity band. "
            "Policy validation result was unavailable; assessment proceeded on extracted facts only."
        )
        risk_level, risk_score, indicators = "elevated", 0.58, ["high value estimate", "policy validation unavailable"]
    elif plan.loss_type == "theft":
        risk_excerpt = (
            "Risk level: medium. Reported theft from the residence. Structured fields show no prior claims in the last "
            "24 months. Missing-document status is not evaluated by this agent."
        )
        risk_level, risk_score, indicators = "medium", 0.41, ["theft loss", "no prior claims"]
    elif code == "C":
        risk_excerpt = (
            "Risk level: low. Structured fields show a single-vehicle collision with no injuries and no prior claims. "
            "Narrative accounts were not compared by this agent."
        )
        risk_level, risk_score, indicators = "low", 0.18, ["single vehicle", "no injuries"]
    else:
        risk_excerpt = (
            "Risk level: low. Single-vehicle collision with no injuries. Structured fields show no prior claims in the "
            "last 24 months and no fraud indicators."
        )
        risk_level, risk_score, indicators = "low", 0.18, ["single vehicle", "no injuries", "no prior claims"]
    add_event(
        8, risk_complete, stage="risk_assessment", actor_code="risk-assessment-agent", actor_type="agent",
        event_type="agent.completed", execution_status="succeeded",
        summary=f"Risk assessment completed with level '{risk_level}'.",
        payload={
            "risk_level": risk_level,
            "risk_score": risk_score,
            "indicators": indicators,
            "recommendation": "proceed_to_settlement",
        },
        evidence=[
            {
                "evidence_id": "doc-risk-assessment",
                "kind": "agent_output",
                "label": "Risk assessment memo (synthetic)",
                "excerpt": risk_excerpt,
            }
        ],
        input_refs=["extracted-claim-facts", "policy-validation-result"],
        output_refs=["risk-assessment-result"],
    )

    # 5. Settlement recommendation ---------------------------------------------------------
    add_event(
        9, 8.0, stage="settlement_recommendation", actor_code="settlement-recommendation-agent",
        actor_type="agent", event_type="agent.started", execution_status="started",
        summary="Settlement recommendation started from estimate, deductible, and coverage facts.",
        input_refs=["extracted-claim-facts", "risk-assessment-result"],
    )
    over_limit = plan.recommended > plan.coverage_limit
    worksheet = (
        f"Settlement worksheet (synthetic): recommended settlement {_money(plan.recommended)} "
        f"({_money(plan.estimated_loss)} estimate less {ded} deductible). Coverage limit recorded: "
        f"{_money(plan.coverage_limit)}. The amount exceeds the {_money(AUTONOMOUS_AUTHORITY_LIMIT)} autonomous "
        "authority threshold and requires human authorization before release."
    )
    add_event(
        10, 9.0, stage="settlement_recommendation", actor_code="settlement-recommendation-agent",
        actor_type="agent", event_type="agent.completed", execution_status="succeeded",
        summary=(
            "Settlement recommendation prepared and routed for human authorization."
            if not plan.skip_policy_validation
            else "Settlement recommendation prepared; local checks passed and the item was routed for authorization."
        ),
        payload={
            "recommended_amount": plan.recommended,
            "currency": "USD",
            "estimate_amount": plan.estimated_loss,
            "deductible": plan.deductible,
            "coverage_limit": plan.coverage_limit,
            "rationale": (
                f"Repair estimate of {_money(plan.estimated_loss)} less the {ded} policy deductible. "
                "Risk assessment result was incorporated."
            ),
            "requires_human_authorization": plan.recommended > AUTONOMOUS_AUTHORITY_LIMIT,
            "autonomous_authority_limit": AUTONOMOUS_AUTHORITY_LIMIT,
        },
        evidence=[
            {
                "evidence_id": "doc-settlement-worksheet",
                "kind": "agent_output",
                "label": "Settlement recommendation worksheet (synthetic)",
                "excerpt": worksheet,
            }
        ],
        input_refs=["extracted-claim-facts", "risk-assessment-result"],
        output_refs=["settlement-recommendation"],
    )

    # 6. Human authorization ---------------------------------------------------------------
    approval_event_ref: str | None = None
    if plan.approval_present:
        add_event(
            11, 10.0, stage="human_authorization", actor_code="claims.adjuster", actor_type="human",
            event_type="approval.requested", execution_status="started",
            summary="Settlement recommendation queued for adjuster review and authorization.",
            input_refs=["settlement-recommendation"],
        )
        approval_event_ref = f"evt-{run_tag}-12"
        add_event(
            12, 10.5, stage="human_authorization", actor_code="claims.adjuster", actor_type="human",
            event_type="approval.granted", execution_status="succeeded",
            summary=f"Adjuster approved settlement of {_money(plan.recommended)} within delegated authority.",
            payload={
                "approved_amount": plan.recommended,
                "decision": "approved",
                "role": "claims_adjuster",
                "authority_limit": ADJUSTER_AUTHORITY_LIMIT,
                "rationale": "Reviewed extracted facts, coverage confirmation, and settlement worksheet. Approved within adjuster authority.",
            },
            evidence=[
                {
                    "evidence_id": "doc-approval-record",
                    "kind": "approval_record",
                    "label": "Human authorization record (synthetic)",
                    "excerpt": (
                        f"Dana Okafor, Claims Adjuster (authority {_money(ADJUSTER_AUTHORITY_LIMIT)}) approved "
                        f"{_money(plan.recommended)} for claim {ref}. This is a synthetic demo approval and does not "
                        "release funds."
                    ),
                }
            ],
            input_refs=["settlement-recommendation"],
            output_refs=["human-authorization"],
        )

    # 7. Reconciliation --------------------------------------------------------------------
    recon_seq = 13 if plan.approval_present else 11
    recon_minute = 12.0 if plan.approval_present else 11.5
    if plan.reconciled:
        recon_summary = (
            f"Claims core reconciled {_money(plan.recommended)} disbursed against the approved settlement of "
            f"{_money(plan.recommended)}."
        )
        recon_payload = {
            "reconciled": True,
            "disbursed_amount": plan.recommended,
            "payout_status": "released",
            "claim_status": "closed",
            "approval_ref": approval_event_ref,
        }
        recon_excerpt = (
            f"Reconciliation record (synthetic): {_money(plan.recommended)} disbursed against approved settlement "
            f"{_money(plan.recommended)}. Claim {ref} closed."
        )
    else:
        recon_summary = "Claims core reconciliation finished with payout held; no authorized approval was recorded."
        recon_payload = {
            "reconciled": False,
            "disbursed_amount": 0,
            "payout_status": "held",
            "claim_status": "open_exception",
            "approval_ref": None,
            "reason": (
                f"No authorized approval was found for the recommended {_money(plan.recommended)} settlement; "
                "payout was not released."
            ),
        }
        recon_excerpt = (
            f"Reconciliation record (synthetic): payout held. No authorized approval was found for the recommended "
            f"{_money(plan.recommended)} settlement. $0 disbursed."
        )
    add_event(
        recon_seq, recon_minute, stage="reconciliation", actor_code="claims-core", actor_type="system",
        event_type="system.reconciled", execution_status="succeeded",
        summary=recon_summary,
        payload=recon_payload,
        evidence=[
            {
                "evidence_id": "doc-reconciliation-record",
                "kind": "system_record",
                "label": "Claims core reconciliation record (synthetic)",
                "excerpt": recon_excerpt,
            }
        ],
        input_refs=["settlement-recommendation"] + (["human-authorization"] if plan.approval_present else []),
        output_refs=["reconciliation-record"],
    )

    ordered_by_time = sorted(events, key=lambda e: (e["event_time"], e["event_id"]))
    events.sort(key=lambda e: e["event_id"])
    completed_at = max(event["event_time"] for event in events)
    _ = over_limit, ordered_by_time
    return ScenarioBundle(
        definition=definition,
        workflow_ref=ref,
        title=title,
        claim=claim,
        events=events,
        started_at=start,
        completed_at=completed_at,
        run_tag=run_tag,
    )
