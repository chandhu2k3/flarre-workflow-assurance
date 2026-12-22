def make_workflow_body(ref="CLM-API-001", **overrides):
    body = {
        "workflow_id": ref,
        "title": "API test claim (synthetic)",
        "claim": {"claimant_name": "Test Claimant", "loss_type": "collision", "synthetic": True},
        "synthetic": True,
    }
    body.update(overrides)
    return body


def make_event(
    event_id,
    workflow_id,
    *,
    stage="intake",
    event_type="agent.completed",
    execution_status="succeeded",
    event_time="2026-12-20T09:00:00Z",
    tenant_id="flarre-demo",
    actor_id="claims-intake-agent",
    actor_type="agent",
    payload=None,
    evidence=None,
    schema_version="1.0",
    source_system="test-adapter",
    input_refs=None,
    output_refs=None,
    error_details=None,
    top_level_stage=None,
):
    body = {
        "event_id": event_id,
        "tenant_id": tenant_id,
        "workflow_id": workflow_id,
        "event_type": event_type,
        "event_time": event_time,
        "source_system": source_system,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "schema_version": schema_version,
        "execution_status": execution_status,
        "input_refs": input_refs or [],
        "output_refs": output_refs or [],
        "evidence": evidence or [],
        "error_details": error_details,
        "payload": {"stage": stage, "summary": f"{event_type} for {stage}", **(payload or {})},
    }
    if top_level_stage is not None:
        body["stage"] = top_level_stage
    return body
