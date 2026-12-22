from datetime import datetime, timezone

from sqlalchemy import text

from helpers import make_event, make_workflow_body

REVIEWER_MAYA = {"X-Reviewer-Id": "maya.chen"}
REVIEWER_PRIYA = {"X-Reviewer-Id": "priya.nair"}


def simulate(client, headers, code):
    response = client.post("/api/v1/simulations", json={"scenario_code": code}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def detail(client, headers, workflow_id):
    response = client.get(f"/api/v1/workflows/{workflow_id}", headers=headers)
    assert response.status_code == 200
    return response.json()


def finding_detail(client, headers, finding_id):
    response = client.get(f"/api/v1/findings/{finding_id}", headers=headers)
    assert response.status_code == 200
    return response.json()


def test_four_demo_scenarios_end_to_end(client, auth_headers):
    a = simulate(client, auth_headers, "A")
    assert a["workflow"]["process_status"] == "completed"
    assert a["workflow"]["assurance_status"] == "verified"
    assert a["evaluation"]["checks_total"] == 8
    assert a["evaluation"]["checks_passed"] == 8
    assert a["evaluation"]["checks_failed"] == 0
    assert a["evaluation"]["findings_created"] == 0
    assert "Demo heuristic" in a["evaluation"]["semantic_evaluator"]
    a_detail = detail(client, auth_headers, a["workflow"]["id"])
    assert all(check["verdict"] == "pass" for check in a_detail["checks"])
    assert a_detail["findings"] == []
    assert a_detail["workflow"]["events_count"] == 13

    b = simulate(client, auth_headers, "B")
    assert b["workflow"]["assurance_status"] == "action_required"
    assert b["evaluation"]["checks_failed"] == 1
    assert b["evaluation"]["checks_passed"] == 7
    b_detail = detail(client, auth_headers, b["workflow"]["id"])
    assert len(b_detail["findings"]) == 1
    assert b_detail["findings"][0]["check_key"] == "required_documents"
    assert b_detail["findings"][0]["severity"] == "critical"
    b_finding = finding_detail(client, auth_headers, b_detail["findings"][0]["id"])
    assert "police_report" in b_finding["title"]
    assert b_finding["attribution"]["stage"] == "document_extraction"
    assert b_finding["recommended_action"] == "request_missing_evidence"
    assert [stage["stage"] for stage in b_finding["impact"]["downstream_stages"]][0] == "policy_validation"
    assert b_finding["evidence"] and all(item["excerpt"] for item in b_finding["evidence"])

    c = simulate(client, auth_headers, "C")
    assert c["workflow"]["assurance_status"] == "action_required"
    assert c["evaluation"]["checks_failed"] == 1
    assert c["evaluation"]["checks_passed"] == 7
    c_detail = detail(client, auth_headers, c["workflow"]["id"])
    deterministic = [check for check in c_detail["checks"] if check["evaluator_type"] == "deterministic"]
    assert len(deterministic) == 7 and all(check["verdict"] == "pass" for check in deterministic)
    semantic_check = next(check for check in c_detail["checks"] if check["evaluator_type"] == "semantic")
    assert semantic_check["verdict"] == "fail"
    assert c_detail["findings"][0]["check_key"] == "semantic_incident_consistency"
    c_finding = finding_detail(client, auth_headers, c_detail["findings"][0]["id"])
    assert c_finding["confidence"] == 0.8
    assert c_finding["evaluator_type"] == "semantic"
    assert "Demo heuristic" in c_finding["evaluator_label"]
    assert len(c_finding["evidence"]) == 2
    assert {item["evidence_id"] for item in c_finding["evidence"]} == {"doc-claim-narrative", "doc-repair-invoice-narrative"}
    assert c_finding["attribution"]["stage"] == "document_extraction"
    assert c_finding["attribution"]["event_ref"].endswith("-04")
    assert "earlier statement" in c_finding["attribution"]["reason"]
    assert len(c_finding["impact"]["downstream_stages"]) == 5
    assert c_finding["recommended_action"] == "route_to_human_review"
    assert c_finding["policy_version"] == "1.0.0"
    assert c_finding["check_result"]["observed"]["evaluator_mode"] == "heuristic"

    d = simulate(client, auth_headers, "D")
    assert d["workflow"]["process_status"] == "completed"
    assert d["workflow"]["assurance_status"] == "action_required"
    assert d["evaluation"]["checks_failed"] == 5
    assert d["evaluation"]["checks_passed"] == 3
    assert d["evaluation"]["findings_created"] == 5
    d_detail = detail(client, auth_headers, d["workflow"]["id"])
    assert [finding["check_key"] for finding in d_detail["findings"]] == [
        "required_stages_completed",
        "policy_validation_completed",
        "settlement_within_authority",
        "human_authorization_present",
        "reconciliation_completed",
    ]
    assert [check["verdict"] for check in d_detail["checks"]] == [
        "pass", "fail", "pass", "fail", "fail", "fail", "fail", "pass"
    ]
    for finding in d_detail["findings"]:
        fd = finding_detail(client, auth_headers, finding["id"])
        assert fd["evidence"], finding["check_key"]
        assert fd["attribution"] is not None
        assert fd["status"] == "open"


def test_simulation_rejects_unknown_and_evaluation_only_scenarios(client, auth_headers):
    missing = client.post("/api/v1/simulations", json={"scenario_code": "Z"}, headers=auth_headers)
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "scenario_not_found"
    reserved = client.post("/api/v1/simulations", json={"scenario_code": "F"}, headers=auth_headers)
    assert reserved.status_code == 422 and reserved.json()["detail"]["code"] == "scenario_not_available"


def test_evaluation_is_idempotent_and_force_is_blocked_while_findings_are_active(client, auth_headers):
    c = simulate(client, auth_headers, "C")
    workflow_id = c["workflow"]["id"]
    evaluation_id = c["evaluation"]["id"]
    again = client.post(f"/api/v1/workflows/{workflow_id}/evaluate", headers=auth_headers)
    assert again.status_code == 200
    assert again.json()["evaluation"]["id"] == evaluation_id
    forced = client.post(f"/api/v1/workflows/{workflow_id}/evaluate?force=true", headers=auth_headers)
    assert forced.status_code == 409
    assert forced.json()["detail"]["code"] == "active_findings_exist"


def test_partial_workflow_can_be_evaluated_but_not_counted_as_completed(client, auth_headers):
    assert client.post("/api/v1/workflows", json=make_workflow_body("CLM-PARTIAL"), headers=auth_headers).status_code == 201
    event = client.post("/api/v1/events", json=make_event("evt-partial-1", "CLM-PARTIAL"), headers=auth_headers)
    assert event.status_code == 201
    workflow_id = event.json()["workflow"]["id"]
    evaluated = client.post(f"/api/v1/workflows/{workflow_id}/evaluate", headers=auth_headers)
    assert evaluated.status_code == 200
    body = evaluated.json()
    assert body["workflow"]["process_status"] == "in_progress"
    assert body["workflow"]["assurance_status"] == "action_required"
    assert body["evaluation"]["checks_failed"] >= 3
    overview = client.get("/api/v1/overview", headers=auth_headers).json()
    assert overview["metrics"]["total_workflows"] == 1
    assert overview["metrics"]["evaluated_workflows"] == 1
    assert overview["metrics"]["eligible_workflows"] == 0
    assert overview["metrics"]["verified_completion_rate"] is None


def test_review_lifecycle_permissions_notes_and_workflow_status(client, auth_headers):
    c = simulate(client, auth_headers, "C")
    workflow_id = c["workflow"]["id"]
    finding_id = c["finding_ids"][0]
    initial = finding_detail(client, auth_headers, finding_id)
    assert initial["status"] == "open"
    assert initial["available_actions"] == ["acknowledge", "escalate", "resolve", "dismiss", "add_note"]

    # Authentication and reviewer identity are required for review actions.
    url = f"/api/v1/findings/{finding_id}/review"
    assert client.post(url, json={"action": "acknowledge"}).status_code == 401
    no_reviewer = client.post(url, json={"action": "acknowledge"}, headers=auth_headers)
    assert no_reviewer.status_code == 400 and no_reviewer.json()["detail"]["code"] == "reviewer_required"
    unknown_reviewer = client.post(url, json={"action": "acknowledge"}, headers={**auth_headers, "X-Reviewer-Id": "mallory"})
    assert unknown_reviewer.status_code == 400

    # Notes are mandatory for consequential status changes; empty notes rejected.
    assert client.post(url, json={"action": "resolve"}, headers={**auth_headers, **REVIEWER_MAYA}).status_code == 422
    assert client.post(url, json={"action": "resolve", "notes": "  "}, headers={**auth_headers, **REVIEWER_MAYA}).status_code == 422
    assert client.post(url, json={"action": "add_note", "notes": ""}, headers={**auth_headers, **REVIEWER_MAYA}).status_code == 422

    escalated = client.post(
        url, json={"action": "escalate", "notes": "Potential misrepresentation indicators; send to senior reviewer."},
        headers={**auth_headers, **REVIEWER_MAYA},
    )
    assert escalated.status_code == 200
    body = escalated.json()
    assert body["status"] == "escalated"
    assert body["workflow"]["assurance_status"] == "action_required"
    assert body["available_actions"] == ["resolve", "dismiss", "add_note"]
    assert body["review_actions"][-1]["reviewer_name"] == "Maya Chen"
    assert body["review_actions"][-1]["new_status"] == "escalated"
    assert "no claim decision or payout was changed" in body["message"]

    # Cannot acknowledge after escalation.
    bad = client.post(url, json={"action": "acknowledge"}, headers={**auth_headers, **REVIEWER_PRIYA})
    assert bad.status_code == 409 and bad.json()["detail"]["code"] == "invalid_review_transition"

    resolved = client.post(
        url,
        json={"action": "resolve", "notes": "Repair invoice and recorded insured statement reviewed. Discrepancy confirmed and referred to claims lead."},
        headers={**auth_headers, **REVIEWER_PRIYA},
    )
    assert resolved.status_code == 200
    body = resolved.json()
    assert body["status"] == "resolved"
    assert body["resolved_at"] is not None
    assert body["available_actions"] == ["reopen", "add_note"]
    # Resolving a finding closes it with exceptions; it does not verify the workflow.
    assert body["workflow"]["assurance_status"] == "closed_with_exceptions"
    assert finding_detail(client, auth_headers, finding_id)["workflow"]["assurance_status"] == "closed_with_exceptions"
    assert detail(client, auth_headers, workflow_id)["workflow"]["assurance_status"] == "closed_with_exceptions"

    note = client.post(url, json={"action": "add_note", "notes": "Copy of review sent to claims lead."}, headers={**auth_headers, **REVIEWER_PRIYA})
    assert note.status_code == 200 and note.json()["status"] == "resolved"

    again = client.post(url, json={"action": "resolve", "notes": "Trying to resolve twice."}, headers={**auth_headers, **REVIEWER_PRIYA})
    assert again.status_code == 409

    reopened = client.post(
        url, json={"action": "reopen", "notes": "New repair invoice received; evidence must be assessed again."},
        headers={**auth_headers, **REVIEWER_MAYA},
    )
    assert reopened.status_code == 200
    body = reopened.json()
    assert body["status"] == "reopened"
    assert body["resolved_at"] is None
    assert body["workflow"]["assurance_status"] == "action_required"
    actions = [action["action"] for action in body["review_actions"]]
    assert actions == ["escalate", "resolve", "add_note", "reopen"]
    assert body["review_actions"][1]["reviewer_name"] == "Priya Nair"

    dismissed = client.post(
        url, json={"action": "dismiss", "notes": "Duplicate of an existing review; dismissed for this demo."},
        headers={**auth_headers, **REVIEWER_MAYA},
    )
    assert dismissed.status_code == 200 and dismissed.json()["status"] == "dismissed"
    assert dismissed.json()["workflow"]["assurance_status"] == "closed_with_exceptions"

    audit = client.get("/api/v1/audit", params={"finding_id": finding_id, "limit": 50}, headers=auth_headers).json()
    audit_actions = [record["action"] for record in audit["records"]]
    for expected in ("finding.created", "finding.escalated", "finding.resolved", "finding.note_added", "finding.reopened", "finding.dismissed"):
        assert expected in audit_actions
    assert audit["integrity"]["valid"] is True
    reviewer_records = [record for record in audit["records"] if record["action"] == "finding.resolved"]
    assert reviewer_records[0]["actor_name"] == "Priya Nair"
    assert reviewer_records[0]["details"]["notes"].startswith("Repair invoice")
    assert reviewer_records[0]["policy_version"] == "1.0.0"


def test_overview_metrics_verified_rate_and_exception_closure(client, auth_headers):
    a = simulate(client, auth_headers, "A")
    b = simulate(client, auth_headers, "B")
    c = simulate(client, auth_headers, "C")
    overview = client.get("/api/v1/overview", headers=auth_headers).json()
    metrics = overview["metrics"]
    assert metrics["total_workflows"] == 3
    assert metrics["evaluated_workflows"] == 3
    assert metrics["eligible_workflows"] == 3
    assert metrics["verified_workflows"] == 1
    assert metrics["verified_completion_rate"] == 0.3333
    assert metrics["action_required_workflows"] == 2
    assert metrics["closed_with_exceptions_workflows"] == 0
    assert metrics["active_findings"] == 2
    assert metrics["active_deterministic_findings"] == 1
    assert metrics["active_semantic_findings"] == 1
    assert overview["active_findings_by_severity"]["critical"] == 1
    assert overview["active_findings_by_severity"]["high"] == 1
    assert overview["active_findings_by_severity"]["medium"] == 0
    assert "closed with exceptions remain in the denominator" in overview["verified_completion_definition"].lower()
    assert [item["workflow_ref"] for item in overview["recent_workflows"]] == [c["workflow"]["workflow_ref"], b["workflow"]["workflow_ref"], a["workflow"]["workflow_ref"]]
    assert len(overview["scenarios"]) == 4

    # Register and ingest a workflow that has not been evaluated: excluded from the denominator.
    assert client.post("/api/v1/workflows", json=make_workflow_body("CLM-NOT-EVAL"), headers=auth_headers).status_code == 201
    overview = client.get("/api/v1/overview", headers=auth_headers).json()
    assert overview["metrics"]["total_workflows"] == 4
    assert overview["metrics"]["not_evaluated_workflows"] == 1
    assert overview["metrics"]["evaluated_workflows"] == 3
    assert overview["metrics"]["eligible_workflows"] == 3
    assert overview["metrics"]["verified_completion_rate"] == 0.3333

    # Resolve both open findings: workflows close with exceptions and stay in the denominator.
    for item in (b, c):
        finding_id = item["finding_ids"][0]
        response = client.post(
            f"/api/v1/findings/{finding_id}/review",
            json={"action": "resolve", "notes": "Reviewed and documented in the demo review."},
            headers={**auth_headers, **REVIEWER_MAYA},
        )
        assert response.status_code == 200
    overview = client.get("/api/v1/overview", headers=auth_headers).json()
    metrics = overview["metrics"]
    assert metrics["verified_workflows"] == 1
    assert metrics["eligible_workflows"] == 3
    assert metrics["verified_completion_rate"] == 0.3333
    assert metrics["action_required_workflows"] == 0
    assert metrics["closed_with_exceptions_workflows"] == 2
    assert metrics["active_findings"] == 0
    assert metrics["total_findings"] == 2


def test_findings_list_filters_and_validation(client, auth_headers):
    b = simulate(client, auth_headers, "B")
    c = simulate(client, auth_headers, "C")
    all_items = client.get("/api/v1/findings", headers=auth_headers).json()["items"]
    assert len(all_items) == 2
    active = client.get("/api/v1/findings", params={"status": "active"}, headers=auth_headers).json()["items"]
    assert len(active) == 2
    critical = client.get("/api/v1/findings", params={"severity": "critical"}, headers=auth_headers).json()["items"]
    assert len(critical) == 1 and critical[0]["workflow_ref"] == b["workflow"]["workflow_ref"]
    semantic = client.get("/api/v1/findings", params={"workflow_id": c["workflow"]["id"]}, headers=auth_headers).json()["items"]
    assert len(semantic) == 1 and semantic[0]["check_key"] == "semantic_incident_consistency"
    assert "age_hours" in semantic[0]
    assert client.get("/api/v1/findings", params={"status": "bogus"}, headers=auth_headers).status_code == 422
    assert client.get("/api/v1/findings", params={"severity": "bogus"}, headers=auth_headers).status_code == 422


def test_export_report_contains_evidence_checks_reviews_and_audit(client, auth_headers):
    c = simulate(client, auth_headers, "C")
    finding_id = c["finding_ids"][0]
    client.post(
        f"/api/v1/findings/{finding_id}/review",
        json={"action": "acknowledge", "notes": "Review started."},
        headers={**auth_headers, **REVIEWER_MAYA},
    )
    response = client.get(f"/api/v1/workflows/{c['workflow']['id']}/report", headers=auth_headers)
    assert response.status_code == 200
    report = response.json()
    assert report["report_type"] == "workflow_investigation_report"
    assert report["workflow"]["workflow_ref"] == c["workflow"]["workflow_ref"]
    assert report["policy"]["version"] == "1.0.0"
    assert len(report["timeline"]) == 13
    assert len(report["checks"]) == 8
    assert len(report["findings"]) == 1
    finding = report["findings"][0]
    assert len(finding["evidence"]) == 2
    assert finding["review_actions"][0]["action"] == "acknowledge"
    assert report["audit_records"]
    assert any(record["action"] == "evaluation.completed" for record in report["audit_records"])
    assert any(record["action"] == "finding.created" for record in report["audit_records"])
    assert any(record["action"] == "event.accepted" for record in report["audit_records"])
    assert report["audit_integrity"]["valid"] is True
    assert "synthetic" in report["synthetic_data_notice"].lower()


def test_audit_hash_chain_links_and_tamper_detection(client, auth_headers, db):
    simulate(client, auth_headers, "A")
    audit = client.get("/api/v1/audit", params={"limit": 500}, headers=auth_headers).json()
    verify = client.get("/api/v1/audit/verify", headers=auth_headers).json()
    assert audit["integrity"]["valid"] is True
    assert verify["valid"] is True
    assert verify["records_checked"] == audit["total"] == len(audit["records"])
    records = sorted(audit["records"], key=lambda item: item["id"])
    assert records[0]["prev_hash"] == "0" * 64
    for previous, current in zip(records, records[1:]):
        assert current["prev_hash"] == previous["record_hash"]
        assert len(current["record_hash"]) == 64
    actions = [record["action"] for record in records]
    assert actions[0] == "workflow.created"
    assert "evaluation.completed" in actions
    assert "finding.created" not in actions

    # Tampering with a stored record breaks verification at that record.
    first_id = records[0]["id"]
    db.execute(
        text("UPDATE audit_records SET details = CAST(:details AS jsonb) WHERE id = :id"),
        {"details": '{"tampered": true}', "id": first_id},
    )
    db.commit()
    broken = client.get("/api/v1/audit/verify", headers=auth_headers).json()
    assert broken["valid"] is False
    assert broken["broken_at_record_id"] == first_id
    assert "untrusted" in broken["message"].lower()


def test_tenant_isolation_for_workflows_findings_and_overview(client, auth_headers, db):
    from app.models import Tenant

    c = simulate(client, auth_headers, "C")
    workflow_id = c["workflow"]["id"]
    finding_id = c["finding_ids"][0]
    db.add(Tenant(slug="other-insurer", name="Other Insurer"))
    db.commit()
    other_headers = {**auth_headers, "X-Tenant-Id": "other-insurer"}
    assert client.get(f"/api/v1/workflows/{workflow_id}", headers=other_headers).status_code == 404
    assert client.get(f"/api/v1/findings/{finding_id}", headers=other_headers).status_code == 404
    assert client.post(
        f"/api/v1/findings/{finding_id}/review",
        json={"action": "acknowledge"},
        headers={**other_headers, **REVIEWER_MAYA},
    ).status_code == 404
    overview = client.get("/api/v1/overview", headers=other_headers).json()
    assert overview["metrics"]["total_workflows"] == 0
    assert overview["metrics"]["active_findings"] == 0
    audit = client.get("/api/v1/audit", headers=other_headers).json()
    assert audit["total"] == 0
    assert audit["integrity"]["valid"] is True
    # Original tenant still sees its data.
    assert client.get(f"/api/v1/findings/{finding_id}", headers=auth_headers).status_code == 200


def test_health_endpoint_does_not_require_auth(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"
