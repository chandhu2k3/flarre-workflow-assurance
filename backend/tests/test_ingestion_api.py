from helpers import make_event, make_workflow_body


def test_meta_requires_demo_token_and_describes_environment(client, auth_headers):
    assert client.get("/api/v1/meta").status_code == 401
    assert client.get("/api/v1/meta", headers={"X-Demo-Token": "wrong"}).status_code == 401
    response = client.get("/api/v1/meta", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["tenant"]["slug"] == "flarre-demo"
    assert body["product"]["synthetic_data"] is True
    assert len(body["reviewers"]) == 2
    assert len(body["scenarios"]) == 4
    assert {item["code"] for item in body["scenarios"]} == {"A", "B", "C", "D"}
    assert body["semantic"]["llm_configured"] is False
    assert len(body["policy"]["checks"]) == 8
    assert sum(1 for check in body["policy"]["checks"] if check["evaluator_type"] == "semantic") == 1


def test_policies_endpoint_lists_checks(client, auth_headers):
    response = client.get("/api/v1/policies", headers=auth_headers)
    assert response.status_code == 200
    policies = response.json()["items"]
    assert len(policies) == 1
    assert policies[0]["policy_key"] == "p_and_c_claims_assurance"
    assert policies[0]["version"] == "1.0.0"
    assert len(policies[0]["checks"]) == 8


def test_register_workflow_and_reject_duplicate(client, auth_headers):
    response = client.post("/api/v1/workflows", json=make_workflow_body(), headers=auth_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["workflow_ref"] == "CLM-API-001"
    assert body["process_status"] == "in_progress"
    assert body["assurance_status"] == "not_evaluated"
    assert body["evaluation"] is None
    assert client.post("/api/v1/workflows", json=make_workflow_body(), headers=auth_headers).status_code == 409


def test_ingest_event_idempotency_first_version_wins_and_timeline_sorting(client, auth_headers, db):
    assert client.post("/api/v1/workflows", json=make_workflow_body(), headers=auth_headers).status_code == 201

    first = client.post(
        "/api/v1/events",
        json=make_event("evt-api-001", "CLM-API-001", event_time="2026-12-20T09:00:00Z", payload={"summary": "original intake summary"}),
        headers=auth_headers,
    )
    assert first.status_code == 201
    assert first.json()["status"] == "accepted"
    assert first.json()["event"]["payload"]["summary"] == "original intake summary"
    assert first.json()["workflow"]["process_status"] == "in_progress"

    # Duplicate ID with different content is ignored; the accepted event is immutable.
    duplicate = client.post(
        "/api/v1/events",
        json=make_event("evt-api-001", "CLM-API-001", event_time="2026-12-20T09:05:00Z", payload={"summary": "TAMPERED"}),
        headers=auth_headers,
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["status"] == "duplicate"
    assert duplicate.json()["event"]["payload"]["summary"] == "original intake summary"

    # Late-arriving event with an earlier event_time appears first in the timeline.
    late = client.post(
        "/api/v1/events",
        json=make_event(
            "evt-api-late",
            "CLM-API-001",
            stage="document_extraction",
            event_type="agent.started",
            execution_status="started",
            event_time="2026-12-20T08:50:00Z",
            actor_id="document-extraction-agent",
        ),
        headers=auth_headers,
    )
    assert late.status_code == 201

    timeline = client.get(f"/api/v1/workflows/{first.json()['workflow']['id']}/timeline", headers=auth_headers).json()
    assert [event["event_id"] for event in timeline["events"]] == ["evt-api-late", "evt-api-001"]
    assert [event["stage"] for event in timeline["events"]] == ["document_extraction", "intake"]
    # Source event_time and ingestion time are both preserved separately.
    assert timeline["events"][0]["event_time"] == "2026-12-20T08:50:00+00:00"
    assert timeline["events"][0]["ingested_at"] != timeline["events"][0]["event_time"]
    # Database hold: one logical event despite three submissions (two accepted IDs + one duplicate).
    from app.models import WorkflowEvent

    assert db.query(WorkflowEvent).filter(WorkflowEvent.workflow_id == first.json()["workflow"]["id"]).count() == 2

    # A successful reconciliation event marks the process completed even though other stages are missing.
    final = client.post(
        "/api/v1/events",
        json=make_event(
            "evt-api-recon",
            "CLM-API-001",
            stage="reconciliation",
            event_type="system.reconciled",
            event_time="2026-12-20T09:30:00Z",
            actor_id="claims-core",
            actor_type="system",
            payload={"reconciled": True, "disbursed_amount": 100},
        ),
        headers=auth_headers,
    )
    assert final.status_code == 201
    assert final.json()["workflow"]["process_status"] == "completed"
    assert final.json()["workflow"]["assurance_status"] == "not_evaluated"


def test_batch_ingest_is_idempotent_within_batch_and_accepts_late_events(client, auth_headers):
    assert client.post("/api/v1/workflows", json=make_workflow_body("CLM-API-002"), headers=auth_headers).status_code == 201
    batch = {
        "events": [
            make_event("evt-b-001", "CLM-API-002", event_time="2026-12-20T10:00:00Z"),
            make_event("evt-b-001", "CLM-API-002", event_time="2026-12-20T10:01:00Z"),
            make_event(
                "evt-b-002",
                "CLM-API-002",
                stage="reconciliation",
                event_type="system.reconciled",
                event_time="2026-12-20T10:10:00Z",
                actor_id="claims-core",
                actor_type="system",
            ),
        ]
    }
    response = client.post("/api/v1/events/batch", json=batch, headers=auth_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["accepted"] == 2
    assert body["duplicates"] == 1
    assert body["results"][0]["db_id"] == body["results"][1]["db_id"]
    assert body["results"][2]["status"] == "accepted"


def test_batch_validation_failure_is_atomic(client, auth_headers):
    assert client.post("/api/v1/workflows", json=make_workflow_body("CLM-API-003"), headers=auth_headers).status_code == 201
    batch = {
        "events": [
            make_event("evt-c-001", "CLM-API-003"),
            make_event("evt-c-002", "CLM-API-003", stage="not_a_stage", payload={"summary": "bad stage"}),
        ]
    }
    response = client.post("/api/v1/events/batch", json=batch, headers=auth_headers)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_stage"
    listing = client.get("/api/v1/workflows", headers=auth_headers).json()
    workflow = next(item for item in listing["items"] if item["workflow_ref"] == "CLM-API-003")
    timeline = client.get(f"/api/v1/workflows/{workflow['id']}/timeline", headers=auth_headers).json()
    assert timeline["events"] == []


def test_ingestion_validation_errors_are_machine_readable(client, auth_headers):
    assert client.post("/api/v1/workflows", json=make_workflow_body("CLM-API-004"), headers=auth_headers).status_code == 201

    # Unknown workflow.
    r = client.post("/api/v1/events", json=make_event("evt-x", "CLM-UNKNOWN"), headers=auth_headers)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "workflow_not_found"

    # Tenant mismatch.
    r = client.post("/api/v1/events", json=make_event("evt-x", "CLM-API-004", tenant_id="another-insurer"), headers=auth_headers)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "tenant_mismatch"

    # Unknown stage.
    r = client.post("/api/v1/events", json=make_event("evt-x", "CLM-API-004", stage="made_up"), headers=auth_headers)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "unknown_stage"

    # Event type and stage disagree.
    r = client.post(
        "/api/v1/events",
        json=make_event("evt-x", "CLM-API-004", stage="intake", event_type="approval.granted", actor_type="human"),
        headers=auth_headers,
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "invalid_event_stage"

    # Naive timestamp rejected.
    naive = make_event("evt-x", "CLM-API-004")
    naive["event_time"] = "2026-12-20T09:00:00"
    r = client.post("/api/v1/events", json=naive, headers=auth_headers)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "validation_error"

    # Unsupported schema version.
    r = client.post("/api/v1/events", json=make_event("evt-x", "CLM-API-004", schema_version="2.0"), headers=auth_headers)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "validation_error"

    # Unknown top-level fields are rejected (extra="forbid").
    bad = make_event("evt-x", "CLM-API-004", payload={"summary": "ok"})
    bad["unexpected_field"] = "nope"
    r = client.post("/api/v1/events", json=bad, headers=auth_headers)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "validation_error"

    # Unknown tenant header.
    r = client.get("/api/v1/meta", headers={**auth_headers, "X-Tenant-Id": "nope"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "tenant_not_found"


def test_event_id_cannot_be_reused_across_workflows(client, auth_headers):
    for ref in ("CLM-API-005", "CLM-API-006"):
        assert client.post("/api/v1/workflows", json=make_workflow_body(ref), headers=auth_headers).status_code == 201
    assert client.post("/api/v1/events", json=make_event("evt-shared", "CLM-API-005"), headers=auth_headers).status_code == 201
    r = client.post("/api/v1/events", json=make_event("evt-shared", "CLM-API-006"), headers=auth_headers)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "event_id_conflict"


def test_stage_mismatch_between_top_level_and_payload_is_rejected(client, auth_headers):
    assert client.post("/api/v1/workflows", json=make_workflow_body("CLM-API-007"), headers=auth_headers).status_code == 201
    r = client.post(
        "/api/v1/events",
        json=make_event("evt-mismatch", "CLM-API-007", stage="intake", top_level_stage="policy_validation"),
        headers=auth_headers,
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "validation_error"


def test_workflows_filtering_and_search(client, auth_headers):
    for ref in ("CLM-FLT-001", "CLM-FLT-002"):
        assert client.post("/api/v1/workflows", json=make_workflow_body(ref), headers=auth_headers).status_code == 201
    response = client.get("/api/v1/workflows", params={"q": "flt-002"}, headers=auth_headers)
    assert response.status_code == 200
    assert [item["workflow_ref"] for item in response.json()["items"]] == ["CLM-FLT-002"]
    response = client.get("/api/v1/workflows", params={"assurance_status": "verified"}, headers=auth_headers)
    assert response.json()["total"] == 0
