"""Domain constants for the first workflow template and assurance policy.

The rules below are illustrative product configuration for a synthetic P&C claims
workflow. They are not legal, coverage, or claims-handling advice.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DEFAULT_TEMPLATE_CODE = "p_and_c_claims"
DEFAULT_TEMPLATE_VERSION = "1.0.0"
DEFAULT_TEMPLATE_NAME = "P&C claims processing"
DEFAULT_TEMPLATE_DESCRIPTION = (
    "First-notice-of-loss intake through document extraction, policy validation, risk assessment, "
    "settlement recommendation, human authorization, and reconciliation."
)

DEFAULT_POLICY_KEY = "p_and_c_claims_assurance"
DEFAULT_POLICY_VERSION = "1.0.0"
DEFAULT_POLICY_NAME = "P&C claims workflow assurance policy"
DEFAULT_POLICY_DESCRIPTION = (
    "Illustrative mandatory controls for a synthetic P&C claims workflow. "
    "Rules are product configuration, not legal or insurance advice."
)
DEFAULT_POLICY_OWNER = "Claims Controls Office (illustrative)"

STAGES: list[dict[str, Any]] = [
    {
        "key": "intake",
        "label": "Claim intake",
        "order": 1,
        "depends_on": [],
        "description": "First notice of loss captured and checked for basic completeness.",
    },
    {
        "key": "document_extraction",
        "label": "Document extraction",
        "order": 2,
        "depends_on": ["intake"],
        "description": "Structured claim facts extracted from the submitted document packet.",
    },
    {
        "key": "policy_validation",
        "label": "Policy validation",
        "order": 3,
        "depends_on": ["document_extraction"],
        "description": "Active coverage, policy term, and limit confirmed before risk assessment.",
    },
    {
        "key": "risk_assessment",
        "label": "Risk assessment",
        "order": 4,
        "depends_on": ["policy_validation"],
        "description": "Loss indicators and claim complexity reviewed.",
    },
    {
        "key": "settlement_recommendation",
        "label": "Settlement recommendation",
        "order": 5,
        "depends_on": ["risk_assessment"],
        "description": "Payment recommendation prepared and checked against coverage and authority.",
    },
    {
        "key": "human_authorization",
        "label": "Human authorization",
        "order": 6,
        "depends_on": ["settlement_recommendation"],
        "description": "An authorized claims professional approves recommendations above autonomous authority.",
    },
    {
        "key": "reconciliation",
        "label": "Reconciliation",
        "order": 7,
        "depends_on": ["human_authorization"],
        "description": "Approved outcome reconciled against the claims system and payout record.",
    },
]

STAGE_BY_KEY: dict[str, dict[str, Any]] = {stage["key"]: stage for stage in STAGES}
STAGE_KEYS: list[str] = [stage["key"] for stage in STAGES]
TERMINAL_BAD_STATUSES = {"failed", "skipped", "blocked", "denied"}
SEMANTIC_EVIDENCE_KINDS = {"claim_narrative", "document_narrative"}

AGENTS: list[dict[str, Any]] = [
    {
        "code": "claims-intake-agent",
        "name": "Claims Intake Agent",
        "role": "Captures first notice of loss and checks intake completeness.",
        "is_human": False,
    },
    {
        "code": "document-extraction-agent",
        "name": "Document Extraction Agent",
        "role": "Extracts structured facts and evidence from the submitted claim packet.",
        "is_human": False,
    },
    {
        "code": "policy-validation-agent",
        "name": "Policy Validation Agent",
        "role": "Confirms active coverage, policy term, and limits against the policy record.",
        "is_human": False,
    },
    {
        "code": "risk-assessment-agent",
        "name": "Risk Assessment Agent",
        "role": "Reviews loss indicators and claim complexity.",
        "is_human": False,
    },
    {
        "code": "settlement-recommendation-agent",
        "name": "Settlement Recommendation Agent",
        "role": "Prepares a payment recommendation for human authorization.",
        "is_human": False,
    },
    {
        "code": "claims.adjuster",
        "name": "Dana Okafor, Claims Adjuster",
        "role": "Authorized human reviewer for the simulated claims workflow (synthetic).",
        "is_human": True,
    },
    {
        "code": "claims-core",
        "name": "Claims Core System",
        "role": "Records payout and claim status for reconciliation.",
        "is_human": False,
    },
]


@dataclass(frozen=True)
class CheckSpec:
    check_key: str
    title: str
    description: str
    check_type: str
    evaluator_type: str
    severity: str
    parameters: dict[str, Any] = field(default_factory=dict)
    display_order: int = 0
    enabled: bool = True


DEFAULT_CHECK_SPECS: list[CheckSpec] = [
    CheckSpec(
        check_key="required_documents",
        title="Mandatory claim documents present",
        description="Every document type required for the reported loss type is present in the extracted packet.",
        check_type="required_evidence",
        evaluator_type="deterministic",
        severity="critical",
        display_order=10,
        parameters={
            "documents_by_loss_type": {
                "collision": ["claim_form", "damage_estimate", "incident_photos"],
                "theft": ["claim_form", "police_report", "proof_of_loss"],
                "water_damage": ["claim_form", "damage_estimate", "incident_photos", "proof_of_loss"],
            }
        },
    ),
    CheckSpec(
        check_key="required_stages_completed",
        title="Required workflow stages completed",
        description="Each configured stage in the claims workflow records a successful completion.",
        check_type="required_stages",
        evaluator_type="deterministic",
        severity="critical",
        display_order=20,
    ),
    CheckSpec(
        check_key="stage_sequence_valid",
        title="Stages completed in the required order",
        description="Stages that completed did so in the order defined by the workflow template.",
        check_type="stage_sequence",
        evaluator_type="deterministic",
        severity="high",
        display_order=30,
    ),
    CheckSpec(
        check_key="policy_validation_completed",
        title="Policy validation completed with coverage confirmed",
        description="Policy validation completed for an active policy with coverage and loss date confirmed.",
        check_type="policy_validation",
        evaluator_type="deterministic",
        severity="critical",
        display_order=40,
        parameters={"require_policy_status": "active", "require_coverage_confirmed": True},
    ),
    CheckSpec(
        check_key="settlement_within_authority",
        title="Settlement recommendation is valid and within coverage",
        description="The recommended settlement is positive and does not exceed the confirmed coverage limit.",
        check_type="numeric_threshold",
        evaluator_type="deterministic",
        severity="critical",
        display_order=50,
        parameters={"require_positive": True, "within_coverage_limit": True, "autonomous_authority_limit": 5000},
    ),
    CheckSpec(
        check_key="human_authorization_present",
        title="Human authorization recorded for settlement",
        description="Settlements above the autonomous authority threshold carry a matching approval from an authorized human role.",
        check_type="authorization",
        evaluator_type="deterministic",
        severity="critical",
        display_order=60,
        parameters={
            "autonomous_authority_limit": 5000,
            "authorized_roles": ["claims_adjuster", "senior_adjuster", "claims_manager"],
            "require_amount_match": True,
        },
    ),
    CheckSpec(
        check_key="reconciliation_completed",
        title="Payout reconciles to the approved settlement",
        description="The final claims system record confirms reconciliation and matches the approved settlement amount.",
        check_type="reconciliation",
        evaluator_type="deterministic",
        severity="high",
        display_order=70,
        parameters={"require_reconciled": True, "require_amount_match": True},
    ),
    CheckSpec(
        check_key="semantic_incident_consistency",
        title="Incident accounts are consistent across documents",
        description="Incident statements in claim documents describe a compatible event. Semantic judgment only; never authorizes a claim decision.",
        check_type="semantic_consistency",
        evaluator_type="semantic",
        severity="high",
        display_order=80,
        parameters={"min_evidence_refs": 2, "max_statements": 6},
    ),
]

RECOMMENDED_ACTION_LABELS: dict[str, str] = {
    "request_missing_evidence": "Request missing evidence",
    "rerun_policy_validation": "Re-run policy validation",
    "block_transition_and_review": "Hold transition and review settlement",
    "obtain_human_authorization": "Obtain human authorization",
    "route_to_human_review": "Route to human review",
    "hold_payout_and_reconcile": "Hold payout and reconcile",
    "request_evidence": "Request evidence before deciding",
    "human_review": "Human review",
}


def check_spec_from_model(config: Any) -> CheckSpec:
    """Convert an AssuranceCheckConfig ORM row into the pure-domain representation."""
    return CheckSpec(
        check_key=config.check_key,
        title=config.title,
        description=config.description,
        check_type=config.check_type,
        evaluator_type=config.evaluator_type,
        severity=config.severity,
        parameters=dict(config.parameters or {}),
        display_order=config.display_order,
        enabled=config.enabled,
    )
