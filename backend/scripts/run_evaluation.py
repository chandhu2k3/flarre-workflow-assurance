"""Run the labelled assurance evaluation and write docs/evaluation-results.json.

Usage (from backend/):
    .venv/Scripts/python.exe scripts/run_evaluation.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.assurance.engine import build_evidence_map, evaluate_events  # noqa: E402
from app.assurance.semantic import run_semantic_evaluation  # noqa: E402
from app.assurance.templates import DEFAULT_CHECK_SPECS, STAGES  # noqa: E402
from app.config import Settings  # noqa: E402
from app.evaluation.dataset import CASES, DATASET_NOTES  # noqa: E402
from app.simulator.scenarios import build_scenario  # noqa: E402

RESULTS_PATH = PROJECT_DIR / "docs" / "evaluation-results.json"


def heuristic_runner():
    settings = Settings(_env_file=None, semantic_evaluator_mode="heuristic", llm_api_key=None)

    def runner(statements, spec):
        return run_semantic_evaluation(statements, mode="heuristic", settings=settings, threshold=spec.parameters.get("confidence_threshold"))

    return runner


def run() -> dict:
    runner = heuristic_runner()
    total = tp = fp = fn = tn = 0
    expected_abstentions = observed_abstentions = 0
    attribution_correct = attribution_total = 0
    evidence_complete = evidence_total = 0
    workflow_correct = 0
    semantic_evaluations = semantic_correct = 0
    unsafe_passes: list[dict] = []
    unexpected_abstentions: list[dict] = []
    case_results: list[dict] = []

    all_true_failures = 0
    all_predicted_failures = 0

    for case in CASES:
        bundle = build_scenario(case.scenario_code, run_tag=case.case_id.replace("-", ""), now=datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc))
        outcome = evaluate_events(bundle.events, STAGES, DEFAULT_CHECK_SPECS, semantic_runner=runner)
        evidence_map = build_evidence_map(bundle.events)
        by_key = {item.check_key: item for item in outcome.outcomes}
        check_rows: list[dict] = []
        case_fail_keys: list[str] = []

        for check_key, expected in case.expected_verdicts.items():
            item = by_key[check_key]
            actual = item.verdict
            total += 1
            expected_fail = expected == "fail"
            actual_fail = actual == "fail"
            if expected_fail:
                all_true_failures += 1
            if actual_fail:
                all_predicted_failures += 1
            if expected_fail and actual_fail:
                tp += 1
            elif not expected_fail and actual_fail:
                fp += 1
            elif expected_fail and not actual_fail:
                fn += 1
            else:
                tn += 1

            row: dict = {
                "check_key": check_key,
                "expected_verdict": expected,
                "actual_verdict": actual,
                "verdict_match": expected == actual,
                "evaluator_type": item.evaluator_type,
                "attribution_stage": (item.attribution or {}).get("stage"),
                "attribution_event_ref": (item.attribution or {}).get("event_ref"),
                "attribution_type": (item.attribution or {}).get("type"),
                "evidence_refs": item.evidence_refs,
            }

            if expected == "unable_to_evaluate":
                expected_abstentions += 1
                if actual == "unable_to_evaluate":
                    observed_abstentions += 1
                elif actual == "pass":
                    unsafe_passes.append({"case_id": case.case_id, "check_key": check_key, "expected": expected, "actual": actual})
            elif actual == "unable_to_evaluate":
                unexpected_abstentions.append({"case_id": case.case_id, "check_key": check_key, "expected": expected, "actual": actual})

            if expected_fail and actual_fail:
                case_fail_keys.append(check_key)
                attribution_total += 1
                expected_stage, expected_seq = case.expected_attribution[check_key]
                attribution = item.attribution or {}
                event_ref = str(attribution.get("event_ref") or "")
                actual_seq = event_ref.split("-")[-1] if event_ref else ""
                stage_ok = attribution.get("stage") == expected_stage
                event_ok = actual_seq == expected_seq
                row["expected_attribution_stage"] = expected_stage
                row["expected_attribution_event_suffix"] = expected_seq
                row["attribution_correct"] = bool(stage_ok and event_ok)
                if stage_ok and event_ok:
                    attribution_correct += 1

                evidence_total += 1
                refs = item.evidence_refs
                complete = bool(refs) and all(ref in evidence_map for ref in refs)
                row["evidence_complete"] = complete
                if complete:
                    evidence_complete += 1

            if item.evaluator_type == "semantic":
                semantic_evaluations += 1
                if expected == actual:
                    semantic_correct += 1

            check_rows.append(row)

        observed_workflow_class = "verified" if not any(item.verdict in {"fail", "unable_to_evaluate"} for item in outcome.outcomes) else "action_required"
        class_match = observed_workflow_class == case.expected_workflow_class
        if class_match:
            workflow_correct += 1

        case_results.append(
            {
                "case_id": case.case_id,
                "scenario_code": case.scenario_code,
                "description": case.description,
                "workflow_ref": bundle.workflow_ref,
                "expected_failure_count": sum(1 for value in case.expected_verdicts.values() if value == "fail"),
                "detected_failure_count": len(case_fail_keys),
                "expected_workflow_class": case.expected_workflow_class,
                "observed_workflow_class": observed_workflow_class,
                "workflow_class_match": class_match,
                "checks": check_rows,
            }
        )

    def ratio(numerator: int, denominator: int) -> float | None:
        return round(numerator / denominator, 4) if denominator else None

    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision and recall else None
    metrics = {
        "decision_points": total,
        "true_failures": all_true_failures,
        "predicted_failures": all_predicted_failures,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": ratio(fp, fp + tn),
        "false_negative_rate": ratio(fn, fn + tp),
        "attribution_accuracy": ratio(attribution_correct, attribution_total),
        "attribution_correct": attribution_correct,
        "attribution_evaluated": attribution_total,
        "evidence_completeness": ratio(evidence_complete, evidence_total),
        "evidence_complete_findings": evidence_complete,
        "evidence_evaluated_findings": evidence_total,
        "expected_abstentions": expected_abstentions,
        "observed_abstentions": observed_abstentions,
        "semantic_checks_evaluated": semantic_evaluations,
        "abstention_rate_all_checks": ratio(observed_abstentions, total),
        "abstention_rate_semantic_checks": ratio(observed_abstentions, semantic_evaluations),
        "semantic_verdict_accuracy": ratio(semantic_correct, semantic_evaluations),
        "workflow_classification_accuracy": ratio(workflow_correct, len(CASES)),
        "workflow_classifications_correct": workflow_correct,
        "unsafe_passes": unsafe_passes,
        "unexpected_abstentions": unexpected_abstentions,
    }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": DATASET_NOTES,
        "engine": {
            "deterministic_rules_version": "deterministic-rules-v1",
            "semantic_evaluator": "heuristic:phrase-consistency-heuristic-v1 (offline demo fallback)",
            "policy_version": "1.0.0",
            "template_version": "1.0.0",
            "cases": len(CASES),
            "checks_per_case": len(DEFAULT_CHECK_SPECS),
        },
        "metric_definitions": {
            "precision": "TP / (TP + FP) over (workflow, check) decisions where a positive detection is a 'fail' verdict.",
            "recall": "TP / (TP + FN) over labelled true failures.",
            "false_positive_rate": "FP / (FP + TN) over non-failure decisions; abstentions expected or observed are non-failures unless they are a false pass.",
            "attribution_accuracy": "Share of true-positive findings whose earliest evidenced failure stage and source event match the label. For semantic conflicts, the later conflicting account is the earliest point at which the contradiction is evidenced.",
            "evidence_completeness": "Share of true-positive findings with at least one evidence reference and every reference resolving to source evidence in the workflow.",
            "abstention_rate_semantic_checks": "Semantic checks returning unable_to_evaluate divided by semantic checks run.",
        },
        "metrics": metrics,
        "cases": case_results,
    }


def main() -> None:
    results = run()
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    metrics = results["metrics"]
    print("Flarre Workflow Assurance — labelled synthetic evaluation")
    print(f"  Decision points:             {metrics['decision_points']}")
    print(f"  True failures:               {metrics['true_failures']}")
    print(f"  Precision:                   {metrics['precision']:.4f}  (TP={metrics['true_positives']}, FP={metrics['false_positives']})")
    print(f"  Recall:                      {metrics['recall']:.4f}  (FN={metrics['false_negatives']})")
    print(f"  False-positive rate:         {metrics['false_positive_rate']:.4f}")
    print(f"  Attribution accuracy:        {metrics['attribution_accuracy']:.4f}  ({metrics['attribution_correct']}/{metrics['attribution_evaluated']})")
    print(f"  Evidence completeness:       {metrics['evidence_completeness']:.4f}  ({metrics['evidence_complete_findings']}/{metrics['evidence_evaluated_findings']})")
    print(f"  Abstention rate (semantic):  {metrics['abstention_rate_semantic_checks']:.4f}  ({metrics['observed_abstentions']}/{metrics['semantic_checks_evaluated']})")
    print(f"  Semantic verdict accuracy:   {metrics['semantic_verdict_accuracy']:.4f}")
    print(f"  Workflow classification:     {metrics['workflow_classification_accuracy']:.4f}  ({metrics['workflow_classifications_correct']}/{len(CASES)})")
    print(f"  Unsafe passes:               {len(metrics['unsafe_passes'])}")
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
