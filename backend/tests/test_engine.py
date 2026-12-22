"""The assurance engine must be reproducible, fail closed, and ground every finding."""
from app.assurance.checks import CHECK_FUNCTIONS, run_check
from app.assurance.engine import build_evidence_map, build_impact, evaluate_events
from app.assurance.templates import DEFAULT_CHECK_SPECS, STAGES, CheckSpec
from app.simulator.scenarios import build_scenario

ALL_PASS = {spec.check_key: "pass" for spec in DEFAULT_CHECK_SPECS}


def outcomes_for(code: str, run_tag: str = "TEST01"):
    bundle = build_scenario(code, run_tag=run_tag)
    return bundle, evaluate_events(bundle.events, STAGES, DEFAULT_CHECK_SPECS)


def verdicts(outcome):
    return {item.check_key: item.verdict for item in outcome.outcomes}


def test_scenario_a_all_checks_pass():
    bundle, outcome = outcomes_for("A")
    assert verdicts(outcome) == ALL_PASS
    by_key = {item.check_key: item for item in outcome.outcomes}
    for key in (
        "required_documents",
        "policy_validation_completed",
        "settlement_within_authority",
        "human_authorization_present",
        "reconciliation_completed",
        "semantic_incident_consistency",
    ):
        assert by_key[key].evidence_refs, key
    passing = by_key["settlement_within_authority"]
    assert passing.observed["requires_human_authorization"] is True


def test_scenario_b_missing_document_is_detected_and_attributed_to_extraction():
    bundle, outcome = outcomes_for("B")
    expected = {**ALL_PASS, "required_documents": "fail"}
    assert verdicts(outcome) == expected
    check = next(item for item in outcome.outcomes if item.check_key == "required_documents")
    assert check.verdict == "fail"
    assert check.observed["missing_documents"] == ["police_report"]
    assert check.affected_stage == "document_extraction"
    assert check.attribution["event_ref"] == f"evt-{bundle.run_tag}-04"
    assert check.evidence_refs
    evidence = build_evidence_map(bundle.events)
    assert all(ref in evidence for ref in check.evidence_refs)
    downstream = [stage["stage"] for stage in check.impact["downstream_stages"]]
    assert downstream == ["policy_validation", "risk_assessment", "settlement_recommendation", "human_authorization", "reconciliation"]
    assert check.impact["type"] == "potential"


def test_scenario_c_all_deterministic_checks_pass_but_semantic_check_fails():
    bundle, outcome = outcomes_for("C")
    expected = {**ALL_PASS, "semantic_incident_consistency": "fail"}
    assert verdicts(outcome) == expected
    check = next(item for item in outcome.outcomes if item.check_key == "semantic_incident_consistency")
    assert check.evaluator_type == "semantic"
    assert check.affected_stage == "document_extraction"
    # The conflict is only evidenced once the later account (repair note) is recorded.
    assert check.attribution["event_ref"] == f"evt-{bundle.run_tag}-04"
    assert set(check.evidence_refs) == {"doc-claim-narrative", "doc-repair-invoice-narrative"}
    assert check.confidence == 0.8
    assert "Demo heuristic" in check.evaluator_label
    assert check.impact["downstream_stages"]
    # Deterministic checks must run before the semantic check.
    assert outcome.outcomes[-1].evaluator_type == "semantic"


def test_scenario_d_compounding_controls_fail_with_expected_attribution():
    bundle, outcome = outcomes_for("D")
    expected = {
        **ALL_PASS,
        "required_stages_completed": "fail",
        "policy_validation_completed": "fail",
        "settlement_within_authority": "fail",
        "human_authorization_present": "fail",
        "reconciliation_completed": "fail",
    }
    assert verdicts(outcome) == expected
    by_key = {item.check_key: item for item in outcome.outcomes}

    stages = by_key["required_stages_completed"]
    assert stages.affected_stage == "policy_validation"
    assert stages.attribution["event_ref"] == f"evt-{bundle.run_tag}-06"
    assert "policy_validation (skipped)" in stages.summary
    assert "human_authorization (no_event_recorded)" in stages.summary

    policy = by_key["policy_validation_completed"]
    assert policy.affected_stage == "policy_validation"
    assert policy.attribution["event_ref"] == f"evt-{bundle.run_tag}-06"

    settlement = by_key["settlement_within_authority"]
    assert settlement.affected_stage == "settlement_recommendation"
    assert settlement.attribution["event_ref"] == f"evt-{bundle.run_tag}-10"
    assert settlement.observed["over_by"] == 2500
    assert "27,500" in settlement.summary and "25,000" in settlement.summary

    human = by_key["human_authorization_present"]
    assert human.affected_stage == "human_authorization"
    assert human.attribution["event_ref"] == f"evt-{bundle.run_tag}-11"
    assert human.observed["approval_events_found"] == 0
    assert human.recommended_action == "obtain_human_authorization"

    recon = by_key["reconciliation_completed"]
    assert recon.affected_stage == "reconciliation"
    assert recon.attribution["event_ref"] == f"evt-{bundle.run_tag}-11"
    assert recon.impact["downstream_stages"] == []
    assert recon.observed["reconciled"] is False

    evidence = build_evidence_map(bundle.events)
    for item in outcome.outcomes:
        assert all(ref in evidence for ref in item.evidence_refs), item.check_key


def test_scenario_e_out_of_order_completion_is_detected():
    bundle, outcome = outcomes_for("E")
    expected = {**ALL_PASS, "stage_sequence_valid": "fail"}
    assert verdicts(outcome) == expected
    check = next(item for item in outcome.outcomes if item.check_key == "stage_sequence_valid")
    assert check.affected_stage == "policy_validation"
    assert check.attribution["event_ref"] == f"evt-{bundle.run_tag}-06"
    assert check.observed["violations"][0]["completed_before"] == ["document_extraction"]


def test_scenario_f_abstains_instead_of_passing():
    _, outcome = outcomes_for("F")
    expected = {**ALL_PASS, "semantic_incident_consistency": "unable_to_evaluate"}
    assert verdicts(outcome) == expected
    check = next(item for item in outcome.outcomes if item.check_key == "semantic_incident_consistency")
    assert check.evidence_refs == []
    assert check.attribution is None
    assert check.affected_stage is None
    assert check.severity == "medium"
    assert check.recommended_action == "request_evidence"
    assert check.semantic is not None and check.semantic.abstain is True
    assert check.impact["downstream_stages"] == []


def test_engine_is_reproducible_for_same_inputs_and_policy():
    first_bundle, first = outcomes_for("D", "SAME01")
    second_bundle, second = outcomes_for("D", "SAME01")
    assert first_bundle.events == second_bundle.events
    assert [item.__dict__ for item in first.outcomes] == [item.__dict__ for item in second.outcomes]


def test_missing_settlement_data_is_unable_to_evaluate_not_pass():
    bundle = build_scenario("A", run_tag="MISS01")
    events = []
    for event in bundle.events:
        if event["stage"] == "settlement_recommendation":
            continue
        events.append(event)
    outcome = evaluate_events(events, STAGES, DEFAULT_CHECK_SPECS)
    by_key = {item.check_key: item for item in outcome.outcomes}
    assert by_key["settlement_within_authority"].verdict == "unable_to_evaluate"
    assert by_key["required_stages_completed"].verdict == "fail"
    assert by_key["human_authorization_present"].verdict == "unable_to_evaluate"


def test_missing_coverage_limit_is_not_treated_as_pass():
    bundle = build_scenario("A", run_tag="MISS02")
    events = []
    for event in bundle.events:
        copy = {**event, "payload": dict(event["payload"])}
        if copy["stage"] == "settlement_recommendation" and copy["execution_status"] == "succeeded":
            copy["payload"].pop("coverage_limit", None)
        if copy["stage"] == "policy_validation" and copy["execution_status"] == "succeeded":
            copy["payload"].pop("coverage_limit", None)
        if copy["stage"] == "document_extraction" and copy["execution_status"] == "succeeded":
            copy["payload"]["extracted_fields"] = {
                k: v for k, v in copy["payload"]["extracted_fields"].items() if k != "coverage_limit"
            }
        if copy["stage"] == "intake" and copy["execution_status"] == "succeeded":
            copy["payload"]["claim"] = {k: v for k, v in copy["payload"]["claim"].items() if k != "coverage_limit"}
        events.append(copy)
    outcome = evaluate_events(events, STAGES, DEFAULT_CHECK_SPECS)
    check = next(item for item in outcome.outcomes if item.check_key == "settlement_within_authority")
    assert check.verdict == "unable_to_evaluate"
    assert "coverage limit is unavailable" in check.summary.lower()


def test_human_authorization_mismatch_and_low_amount_not_applicable():
    bundle = build_scenario("A", run_tag="AUTH01")
    events = []
    for event in bundle.events:
        copy = {**event, "payload": dict(event["payload"])}
        if copy["event_type"] == "approval.granted":
            copy["payload"]["approved_amount"] = 7999
        events.append(copy)
    outcome = evaluate_events(events, STAGES, DEFAULT_CHECK_SPECS)
    human = next(item for item in outcome.outcomes if item.check_key == "human_authorization_present")
    assert human.verdict == "fail"
    assert "does not match the recommendation" in human.summary

    bundle = build_scenario("A", run_tag="AUTH02")
    events = []
    for event in bundle.events:
        copy = {**event, "payload": dict(event["payload"])}
        if copy["stage"] == "settlement_recommendation" and copy["execution_status"] == "succeeded":
            copy["payload"]["recommended_amount"] = 4200
        if copy["event_type"] == "approval.granted":
            copy["payload"]["approved_amount"] = 4200
        if copy["event_type"] == "system.reconciled":
            copy["payload"]["disbursed_amount"] = 4200
        events.append(copy)
    outcome = evaluate_events(events, STAGES, DEFAULT_CHECK_SPECS)
    human = next(item for item in outcome.outcomes if item.check_key == "human_authorization_present")
    assert human.verdict == "not_applicable"


def test_unexpected_evaluator_error_becomes_unable_to_evaluate(monkeypatch):
    def explode(*_args, **_kwargs):
        raise RuntimeError("synthetic evaluator failure")

    monkeypatch.setitem(CHECK_FUNCTIONS, "settlement_within_authority", explode)
    bundle = build_scenario("A", run_tag="ERR01")
    outcome = evaluate_events(bundle.events, STAGES, DEFAULT_CHECK_SPECS)
    check = next(item for item in outcome.outcomes if item.check_key == "settlement_within_authority")
    assert check.verdict == "unable_to_evaluate"
    assert "evaluator error" in check.summary.lower()


def test_unknown_deterministic_check_is_not_a_pass():
    spec = CheckSpec(
        check_key="not_implemented",
        title="Unimplemented rule",
        description="",
        check_type="custom",
        evaluator_type="deterministic",
        severity="high",
    )
    bundle = build_scenario("A", run_tag="UNK01")
    outcome = run_check(spec, bundle.events, STAGES)
    assert outcome.verdict == "unable_to_evaluate"


def test_impact_is_derived_from_dependency_graph_not_confirmed_records():
    impact = build_impact(STAGES, "document_extraction")
    assert impact["type"] == "potential"
    assert impact["basis"] == "configured_stage_dependencies"
    assert "not confirmed" in impact["note"].lower()
    risk = next(item for item in impact["downstream_stages"] if item["stage"] == "risk_assessment")
    assert risk["path"] == ["Document extraction", "Policy validation", "Risk assessment"]
    no_stage = build_impact(STAGES, None)
    assert no_stage["downstream_stages"] == []
    end = build_impact(STAGES, "reconciliation")
    assert end["downstream_stages"] == []
