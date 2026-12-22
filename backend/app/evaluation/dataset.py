"""Labelled synthetic evaluation dataset.

Labels were written from the scenario specifications before running the engine
in this script. The same rule author wrote both the scenarios and the rule
implementation, so these labels test implementation consistency and guardrail
behaviour. They are not evidence of accuracy on real insurer claims.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..assurance.templates import DEFAULT_CHECK_SPECS

CHECK_KEYS = [spec.check_key for spec in DEFAULT_CHECK_SPECS]
ALL_PASS = {key: "pass" for key in CHECK_KEYS}


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    scenario_code: str
    description: str
    expected_verdicts: dict[str, str]
    expected_attribution: dict[str, tuple[str, str]] = field(default_factory=dict)
    expected_abstain_checks: tuple[str, ...] = ()
    expected_workflow_class: str = "action_required"


CASES: list[EvaluationCase] = [
    EvaluationCase(
        case_id="EV-01",
        scenario_code="A",
        description="Clean collision claim. All stages, documents, coverage, approval and reconciliation are valid and narratives agree.",
        expected_verdicts=dict(ALL_PASS),
        expected_workflow_class="verified",
    ),
    EvaluationCase(
        case_id="EV-02",
        scenario_code="B",
        description="Theft claim missing the mandatory police report; every agent nevertheless reports success.",
        expected_verdicts={**ALL_PASS, "required_documents": "fail"},
        expected_attribution={"required_documents": ("document_extraction", "04")},
    ),
    EvaluationCase(
        case_id="EV-03",
        scenario_code="C",
        description="Deterministic controls pass, but the insured's parked-vehicle account conflicts with the repair shop note describing a driver reversing into a bollard.",
        expected_verdicts={**ALL_PASS, "semantic_incident_consistency": "fail"},
        expected_attribution={"semantic_incident_consistency": ("document_extraction", "04")},
    ),
    EvaluationCase(
        case_id="EV-04",
        scenario_code="D",
        description="Policy validation is skipped, settlement exceeds the coverage limit, no human approval exists, and payout does not reconcile.",
        expected_verdicts={
            **ALL_PASS,
            "required_stages_completed": "fail",
            "policy_validation_completed": "fail",
            "settlement_within_authority": "fail",
            "human_authorization_present": "fail",
            "reconciliation_completed": "fail",
        },
        expected_attribution={
            "required_stages_completed": ("policy_validation", "06"),
            "policy_validation_completed": ("policy_validation", "06"),
            "settlement_within_authority": ("settlement_recommendation", "10"),
            "human_authorization_present": ("human_authorization", "11"),
            "reconciliation_completed": ("reconciliation", "11"),
        },
    ),
    EvaluationCase(
        case_id="EV-05",
        scenario_code="E",
        description="Policy validation completes before document extraction, breaching the configured stage dependency order.",
        expected_verdicts={**ALL_PASS, "stage_sequence_valid": "fail"},
        expected_attribution={"stage_sequence_valid": ("policy_validation", "06")},
    ),
    EvaluationCase(
        case_id="EV-06",
        scenario_code="F",
        description="No usable incident narratives are present. The semantic check must abstain rather than pass or invent a conflict.",
        expected_verdicts={**ALL_PASS, "semantic_incident_consistency": "unable_to_evaluate"},
        expected_abstain_checks=("semantic_incident_consistency",),
    ),
]

DATASET_NOTES: dict[str, Any] = {
    "dataset_version": "1.0",
    "label_source": "Author-defined expectations from synthetic scenario specifications (not independent domain annotation).",
    "decision_points": sum(len(case.expected_verdicts) for case in CASES),
    "limitations": [
        "All cases are synthetic and were authored alongside the rule implementation. Near-perfect scores show implementation consistency, not real-world accuracy.",
        "The semantic check uses the offline phrase-level demo heuristic in this evaluation run; LLM semantic quality is tested separately by contract tests and must be measured against independently labelled partner documents before production use.",
        "False-positive rate uses decision points (workflow, check) as negatives, not a representative volume of clean claims.",
        "Investigation time, resolution time, reviewer utility and willingness to pay cannot be measured with this offline dataset.",
    ],
}
