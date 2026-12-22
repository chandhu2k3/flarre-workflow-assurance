# Architecture and Engineering Decisions

**System:** Flarre Workflow Assurance MVP  
**Scope:** one FastAPI backend, one React console, one PostgreSQL database, optional OpenAI-compatible LLM adapter.  
**Audience:** the candidate defending implementation choices in an AI engineering interview.

---

## 1. Design goals and constraints

1. A solo developer must be able to build, run and explain every component.
2. Business-critical checks must be deterministic, reproducible and independent of an LLM.
3. AI may assist with semantic interpretation only; it must abstain when evidence is insufficient and never authorize a consequential action.
4. Failures must be evidence-linked and attributable, not just a red status.
5. The demo must work offline, with one command, on a laptop.
6. The code should show a credible path to a pilot without pretending the MVP is production-ready.

The architecture follows from those constraints: a **modular monolith** with a pure-domain assurance package, a relational schema with strong invariants, and a thin synchronous API. It deliberately avoids microservices, Kubernetes, graph databases and queues.

---

## 2. Container view

```mermaid
flowchart TB
    subgraph Browser["User browser"]
        React["React 18 + TypeScript + Tailwind\nOverview, Workflows, Finding review, Queue, Audit"]
    end

    subgraph Backend["FastAPI application (one process)"]
        API["REST routers /api/v1\ncontrolled demo auth"]
        SIM["Simulator\nbuilds synthetic scenario events"]
        ING["Ingestion service\nvalidation, idempotency, process state"]
        VIEW["Read models / serializers"]
        REV["Review service\ntransition rules, workflow status"]
        AE["Assurance engine (pure Python)\nchecks.py + engine.py"]
        SEM["Semantic evaluator (isolated)\nLLM adapter / offline heuristic"]
        AUD["Audit service\nSHA-256 chain"]
        STATIC["Static frontend serving\n(frontend/dist if built)"]
    end

    PG[("PostgreSQL 16\nDocker, port 5433")]
    LLM["OpenAI-compatible chat completions\n(optional, only if LLM_API_KEY set)"]

    React -->|"JSON over REST, X-Demo-Token"| API
    STATIC -.->|"HTML/JS/CSS"| React
    API --> SIM
    SIM --> ING
    SIM --> AE
    API --> VIEW
    API --> REV
    ING --> PG
    VIEW --> PG
    REV --> PG
    AUD --> PG
    AE --> SEM
    SEM -.->|"JSON response, schema-validated"| LLM
    REV --> AUD
    ING --> AUD
    AE --> AUD
```

For local development, Vite serves the console on port 5173 and proxies `/api` to FastAPI on 8000. For demos, `npm run build` emits `frontend/dist`, and FastAPI serves it from the same origin as the API. That removes CORS and second-server problems during a live presentation.

---

## 3. Module responsibilities

### 3.1 Pure assurance domain (`backend/app/assurance`)

The domain layer does not import SQLAlchemy and receives plain dictionaries. This is the most important structural decision in the codebase.

| File | Responsibility |
|---|---|
| `templates.py` | Stages, agents, `CheckSpec` configurations, recommended-action labels, policy defaults |
| `checks.py` | Seven deterministic check functions, `CheckOutcome` dataclass, semantic check wrapper, safe `run_check` |
| `semantic.py` | `Statement`, prompt builder, strict Pydantic `LLMDecision`, `_validate_llm_decision`, OpenAI-compatible call, offline heuristic |
| `engine.py` | `evaluate_events`: check ordering, evidence map, impact graph, outcome attachment. No I/O. |

Why pure? The same `evaluate_events` powers:
- API evaluation persistence,
- unit tests that run in milliseconds without a database,
- the offline labelled evaluation script,
- future async workers or CLI checks.

There are no hidden global dependencies. Semantic evaluation is injected through `semantic_runner`, so tests supply deterministic fake LLM responses without network mocks.

### 3.2 Services and persistence (`backend/app/services`, `models.py`)

- `ingestion.py` validates event semantics, enforces idempotency, writes `workflow_events`, appends audit records, and recomputes process state.
- `assurance.py` orchestrates evaluation persistence, finding/evidence creation, workflow status, review transitions and the simulation transaction.
- `views.py` builds read models. It is intentionally separate from writes so list/detail/report shapes stay consistent across pages and export.
- `audit.py` contains the hash chain and verification algorithm.

FastAPI endpoints in `app/api/` are thin: authenticate, call a service, commit or roll back, serialize. Cross-cutting errors use `ApiError(status, code, message, details)`.

### 3.3 Frontend (`frontend/src`)

- `types.ts` mirrors the API response shapes; strict TypeScript prevents silent shape drift.
- `lib/api.ts` is the single fetch wrapper: adds `X-Demo-Token`, optional `X-Reviewer-Id`, normalizes error payloads.
- `context/AppContext.tsx` holds environment metadata, selected reviewer and active-queue count.
- Pages are route-level: `OverviewPage`, `WorkflowsPage`, `WorkflowDetailPage`, `FindingDetailPage`, `ReviewQueuePage`, `AuditTrailPage`.
- Components are presentation-focused: `ScenarioLauncher`, `WorkflowTable`, `Timeline`, `ChecksPanel`, `FindingCard`, `AuditTable`, shared `ui.tsx` primitives.
- No global state library. The app has one user and small bounded views; React Query/Redux would add ceremony without value here.

---

## 4. End-to-end request flows

### 4.1 Scenario simulation

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as POST /simulations
    participant S as run_simulation
    participant I as ingest_event_in_session
    participant E as evaluate_workflow
    participant D as PostgreSQL

    U->>A: {scenario_code: "C"}
    A->>S: run_simulation(tenant, "C")
    S->>D: INSERT workflow + workflow.created audit
    loop 13 structured events
        S->>I: validate EventIngest, stage, tenant
        I->>D: INSERT workflow_event + event.accepted audit
    end
    S->>D: recompute process_status = completed
    S->>E: evaluate_workflow
    E->>D: SELECT policy + events
    E->>E: deterministic checks then semantic check
    E->>D: INSERT evaluation, check_results, semantic_evaluation
    E->>D: INSERT findings + finding_evidence + audit records
    E->>D: recompute assurance_status = action_required
    S->>D: COMMIT (single transaction)
    A-->>U: 201 workflow + evaluation summary
```

The whole simulation is one database transaction. If any persistence step fails, no partial workflow exists. Each event is still generated in the same `EventIngest` schema an external adapter must use, so the demo does not bypass ingestion validation.

### 4.2 External ingestion

1. `POST /workflows` creates a workflow row and audit record. Duplicate refs return 409.
2. `POST /events` looks up the workflow by `(tenant_id, workflow_ref)`, checks stage against the workflow template, and checks `(tenant_id, event_id)` for an existing row.
3. If new, it inserts the event with both raw `payload` and `normalized` result, writes `event.accepted`, recomputes process state, commits.
4. If duplicate, it returns 200 with `status: "duplicate"` and the original event. It never mutates the accepted event.
5. A batch with any invalid event rolls back the whole batch. Validation errors are deterministic and machine-readable.

`process_status` becomes `completed` when every required stage has a successful event **or** a successful reconciliation event exists. This keeps "the workflow reached its end" separate from "the workflow satisfied requirements." Scenario D is completed yet fails five checks.

### 4.3 Evaluation and finding creation

`evaluate_workflow` loads the active policy and events, calls `evaluate_events`, then persists:

- one `Evaluation` row with counts and evaluator label;
- one `CheckResult` per check, including expected/observed JSON;
- one `SemanticEvaluation` for the semantic check;
- for each `fail` or `unable_to_evaluate`, one `Finding`, evidence snapshot rows, and `finding.created` audit record;
- workflow `assurance_status` derived from the latest evaluation's findings.

No finding is created for `pass` or `not_applicable`.

Idempotency: calling evaluate again returns the latest evaluation. `force=true` is rejected while active findings exist, preventing duplicate open findings from repeated clicks. After reviewers close findings, a new evaluation may be run; old findings remain audit history.

### 4.4 Review action

`POST /findings/{id}/review` resolves the tenant-scoped finding, requires a known `X-Reviewer-Id`, checks the allowed transition table, validates note requirements in the schema, mutates the finding status, inserts a `ReviewAction`, appends an audit record, recomputes workflow assurance status, and commits. Any exception rolls back.

The review action never touches `workflow_events`, claim state, or any payment adapter. Resolving the last active finding on a failed workflow changes `assurance_status` to `closed_with_exceptions`, not `verified`.

---

## 5. Data model and invariants

See [PRD §12](PRD.md#12-data-model) for the ER diagram and table list. The key constraints and why they exist:

- **Uniqueness**
  - `(tenant_id, event_id)` on events: idempotency boundary.
  - `(tenant_id, workflow_ref)` on workflows: external reference resolution.
  - `(evaluation_id, check_key)` on check results: no duplicate check outcomes.
  - `(evaluation_id, check_key)` on findings: one finding per check per evaluation.
  - `(tenant_id, finding_ref)` on findings: human-readable stable reference.
- **Check constraints** on status/severity/verdict/execution status: invalid states fail at the database even if application validation regresses.
- **Indexes** on `(workflow_id, event_time, id)` for timeline ordering, `(tenant_id, status)` for review queue, `(tenant_id, id)` for audit chain queries.
- **ON DELETE CASCADE** on workflow children supports dev resets; there is no delete API. Audit records reference workflow/finding IDs without cascading, preserving trail rows even if domain rows were removed.
- **JSONB** for `claim`, `payload`, `normalized`, `evidence`, `expected`, `observed`, `meta`, `attribution`, `impact`, `details`: these shapes are policy- or check-specific and would create premature tables. Stable identifiers and statuses remain relational.
- **Time:** `TIMESTAMPTZ` everywhere; API requires timezone-aware event times; all UI times shown in UTC.

### Audit hash chain

For each appended record:

```text
canonical = JSON(sort_keys=True, separators=(",", ":")) of {
  tenant_id, actor_id, actor_name, actor_role, action, target_type, target_id,
  workflow_id, finding_id, policy_version, details, created_at (UTC microseconds)
}
record_hash = SHA256(prev_hash + "|" + canonical)
prev_hash   = previous tenant record's hash, or 64 zeros for the first record
```

`append_audit` selects the latest tenant record with `FOR UPDATE`, so concurrent appends in the same tenant serialize. Verification reads records by ascending ID and recomputes every hash. A migration trigger raises on `UPDATE` or `DELETE` on `audit_records`.

**Trade-off:** one global per-tenant chain is simple, but a busy tenant serializes audit writes. At production volume, chain per workflow/day or use a Merkle tree/append-only store. Superusers can still disable triggers; production needs WORM storage or external anchoring.

---

## 6. AI / LLM architecture

### 6.1 Placement

The semantic evaluator is a sidecar to the rule engine, not the decision-maker. It runs last. It receives only supplied statements, and returns a verdict object that is immediately validated before it can influence a finding. It has no tools and no database write access.

### 6.2 Validation pipeline

```text
statements (from evidence kinds claim_narrative/document_narrative)
   │
   ├─ < 2 usable statements ───────────────────────────────► abstain
   │
   ▼
build_messages: system policy + JSON evidence inside <evidence> in user turn
   │
   ▼
OpenAI-compatible chat.completions (temperature 0, json_object, max_tokens 700)
   │
   ▼
json.loads → Pydantic LLMDecision (extra="forbid")
   │  schema error, timeout, empty output ─────────────────► abstain
   ▼
evidence refs subset of allowed IDs? ───── no ─────────────► abstain
citations >= min(2, statements)? ───────── no ─────────────► abstain
confidence >= threshold? ───────────────── no ─────────────► abstain
fail implies explicit conflict pair? ───── no ─────────────► abstain
   │
   ▼
pass | fail (creates semantic finding for human review)
```

`unable_to_evaluate` creates a medium-severity finding with `recommended_action="request_evidence"` and no attribution. This is deliberate: a semantic check that cannot be supported is an evidence gap that a reviewer should know about, not a silent pass.

### 6.3 Attribution for semantic conflicts

A conflict requires both accounts. The earliest point at which the contradiction is **evidenced** is the later of the cited accounts, not the earlier statement. In Scenario C, the insured's parked-vehicle account is recorded at intake, and the repair shop account is extracted later. The finding is attributed to the document-extraction completion event. This avoids blaming intake for saying something that only became contradictory when a later document arrived.

### 6.4 Why an offline heuristic, and how it is contained

A hackathon demo cannot depend on a secret key being present. `auto` mode falls back to a phrase-level comparator. It is deliberately narrow: parked/unattended vs reversing/driver-operated patterns. It returns the same `SemanticResult` shape with `mode="heuristic"`.

Containment:
- `mode`, `model`, `prompt_version` and `limitations` are stored in `semantic_evaluations` and `check_results`.
- Finding UI shows “Offline heuristic · not calibrated” and lists limitations.
- Tests assert that the heuristic labels itself and abstains on unknown phrasing.
- The README, PRD, evaluation and deck do not call the heuristic an LLM.
- `SEMANTIC_EVALUATOR_MODE=llm` forces a clear `llm_not_configured` abstention if no key exists.

### 6.5 Confidence

For LLM mode, confidence is model-reported support and is not calibrated as a probability. For heuristic mode it is a fixed 0.80 used only to exercise the gate. It is displayed as evaluator confidence with an explicit caveat. Calibration (for example, temperature scaling or binning against labelled human review) is a pilot task.

### 6.6 What would change for production LLM use

1. Independently labelled development/validation/test splits from partner claims.
2. Model/prompt regression suite with per-model precision, recall, abstention and injection resistance.
3. Calibrated thresholds by segment and check.
4. Asynchronous evaluation with timeout/retry and durable invocation record.
5. PII-minimized excerpts or on-prem/private model deployment consistent with carrier policy.
6. Human feedback on semantic findings to measure reviewer agreement and dismissal rate.

---

## 7. Key engineering trade-offs

| Decision | Alternative considered | Why this choice | Cost / when to revisit |
|---|---|---|---|
| Modular monolith | Microservices for ingestion, rules, AI, review | One developer; one transaction boundary; simple deployment; fast tests | Revisit only when independent scaling or team ownership demands it |
| Synchronous evaluation | Queue/worker (Celery, RQ, Temporal) | 8 checks and 13 events complete fast; deterministic demo; no broker to operate | Move semantic/LLM evaluation to a worker after ingestion commits when latency or provider limits matter |
| PostgreSQL only | Graph DB for workflow dependencies | Seven-stage linear graph traverses trivially in Python; fewer moving parts | Revisit for cross-workflow/cross-enterprise graphs |
| Pure-domain engine | Evaluate directly on ORM objects | Fast unit tests; same logic in API, eval script, future worker | Mapping layer (`event_to_dict`) must stay aligned with model; tested |
| LLM optional with heuristic fallback | Require API key / mock the LLM in demo | Reproducible offline demo; honest labels | Live LLM quality and latency remain unproven until tested with a key |
| Sync OpenAI-compatible client | Managed eval/observability platform | No vendor account, structured output, full control of prompt and validation | Must implement retries, rate limiting and cost tracking for production |
| Hash chain + trigger | Immutable external log / blockchain | Simple, tamper-evident, explainable in an interview | Superuser can disable trigger; use WORM/external anchoring in production |
| Shared demo token + seeded reviewers | Full OIDC/RBAC now | Keeps focus on assurance workflow for hackathon | Replace before any multi-user or real-data deployment |
| JSON export | PDF / signed report | Reliable, testable, useful to engineers | Add human-readable PDF rendering for compliance users later |
| JSONB for flexible payloads | Fully normalized event fields | Different checks need different evidence; schema still validated at API | Add typed tables if fields become reporting dimensions |
| No automatic re-verification on resolve | Reviewer resolution marks workflow verified | A resolved exception means "handled", not "original requirements were met" | If rework/re-evaluation flow is added, a new evaluation creates a new decision |

---

## 8. Security, privacy and operations

### Implemented for the demo

- `X-Demo-Token` required on every `/api/v1` route; missing or wrong token returns 401.
- Review actions require a known `X-Reviewer-Id`; invalid returns 400.
- Tenant scoping on all queries; cross-tenant IDs return 404.
- `tenant_id` in event bodies must match the authenticated tenant.
- Strict Pydantic validation, extra fields forbidden, naive timestamps rejected.
- Secrets come from environment variables; `.env` is gitignored; no key in source or frontend bundle.
- CORS restricted to local Vite origins.
- Security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
- Generic 500 response; details logged server-side only.
- Request logging with method, path, status and latency; startup logs evaluator mode.
- All UI data is synthetic and labelled.

### Missing before any real deployment

SSO/OIDC and per-tenant credentials; fine-grained RBAC (who can resolve vs dismiss vs configure policy); rate limiting and abuse controls; TLS termination; encryption-at-rest configuration and key management; PII classification/redaction; data retention and deletion policy; secrets manager; audit export to WORM storage; dependency and container scanning; backups; monitoring/alerting; incident response.

---

## 9. Testing strategy

| Layer | Tool | What it proves |
|---|---|---|
| Semantic contract tests (18) | pytest, injected `llm_call` | Grounded accept, unknown citation rejection, low confidence abstention, schema failure, timeout, prompt injection isolation, fail-without-conflict abstention, required two statements |
| Engine tests | pytest, pure scenarios A–F | Verdicts, attribution stages and events, impact paths, evidence resolution, deterministic reproducibility, missing-data abstention, evaluator-error containment, unknown check fails closed |
| API integration tests | pytest, FastAPI TestClient, PostgreSQL test DB | Auth, validation codes, idempotency, batch atomicity, timeline ordering, filters, simulations, idempotent evaluate, review state machine, workflow status after review, overview rate, tenant isolation, report contents, tamper detection |
| UI walkthrough | Playwright Core with local Edge | Real clicks through A, B, C, resolve, D, queue, audit verification, all four workflows, mobile overflow; fails on console errors |
| Labelled offline evaluation | Python script | 48 decision points, precision/recall/FPR/attribution/evidence/abstention metrics with explicit definitions and limitations |

Test database uses a separate `flarre_assurance_test` database; schema is created with `Base.metadata.create_all` for speed. The Alembic migration, including the append-only trigger, is applied to the development database and was verified directly (`UPDATE audit_records` raises `audit_records is append-only; UPDATE is not permitted`).

There is no load, chaos, penetration or formal accessibility test. Those are pilot-readiness work, not hackathon claims.

---

## 10. Scaling path

If a design partner pilot succeeds, the smallest credible next architecture:

1. **Keep** the modular monolith, PostgreSQL and pure engine.
2. Add an outbox/queue for evaluation triggered after ingestion commits; API returns `202` with evaluation pending. Deterministic checks can still run synchronously if fast; semantic evaluation runs asynchronously with its own timeout and retry policy.
3. Add adapter/connector services for specific event sources (Flarre platform, carrier claims system). Keep event contract versioned (`schema_version`).
4. Move policy/template configuration into versioned draft→review→active workflow with four-eyes approval.
5. Partition or archive `workflow_events` by tenant/time; keep hot workflow summary tables for dashboards.
6. Add case-level rework/re-evaluation semantics instead of force re-evaluation of closed workflows.
7. Replace shared demo auth with OIDC and RBAC; move secrets to a vault.
8. Add read replica and caching only when dashboard query volume requires it.

Do not start with these. The current bottleneck is evidence of customer pain, not throughput.
