# Flarre Workflow Assurance — Product Requirements Document

**Version:** 1.1 (implemented MVP)  
**Date:** 22 December 2026  
**Status:** Prototype implemented and tested. Proposed product concept for discovery; not an existing Flarre product or an approved Flarre roadmap.  
**Companion documents:** [README](../README.md) · [Architecture](ARCHITECTURE.md) · [Research and positioning](RESEARCH_AND_POSITIONING.md) · [Evaluation](EVALUATION.md) · [Demo script](DEMO_SCRIPT.md)

---

## 1. Executive summary

**Flarre Workflow Assurance** is a proposed intelligence layer that checks whether a multi-agent enterprise workflow satisfied its **business requirements**, not merely whether each agent or tool returned a successful response.

The first wedge is P&C insurance claims processing. The MVP reconstructs a claim workflow from structured events, runs seven deterministic checks and one AI-assisted semantic check, creates evidence-linked findings, attributes the earliest evidenced failure point, derives potential downstream impact, routes exceptions to a human reviewer, and records every step in an append-only audit trail.

**Core promise:** Know whether a workflow met its defined requirements, understand why it did not, and determine the next safe action.

**What is real in this version:** a working React/TypeScript console, FastAPI backend, PostgreSQL schema and migration, synthetic workflow simulator, assurance engine, optional LLM evaluator with an offline demo fallback, human review workflow, hash-chained audit trail, 52 automated tests, a 14-step browser walkthrough, and measured results on a labelled synthetic dataset.

**What is not validated:** customer pain, buyer ownership, willingness to pay, accuracy on real carrier claims, integration feasibility inside Flarre, or production security. Those are discovery and pilot questions, not claims made here.

---

## 2. Evidence discipline

This PRD separates three kinds of statements.

| Type | Meaning | Example in this document |
|---|---|---|
| **Verified information** | Publicly available, cited, and dated. | Flarre markets an insurance-native agentic AI platform, a Claims Platform, deterministic rule execution and auditability. See [Research](RESEARCH_AND_POSITIONING.md). |
| **Research-based observation** | An inference drawn fairly from verified information, with limits acknowledged. | Generic observability and evaluation tools score traces and outputs; they do not ship a carrier's claims-stage dependency policy or review workflow. |
| **Hypothesis / recommendation** | Proposed, not validated. | Claims operations and risk teams will pay for evidence-backed workflow-level assurance; the buyer is a Head of Claims Operations or Head of AI Engineering. |

No customer interviews, market size, ROI, or production accuracy figures are invented. The numbers in [Evaluation](EVALUATION.md) come from running this repository's scripts on synthetic cases.

---

## 3. Problem statement

In a multi-agent claims workflow, every agent can return HTTP 200 and still leave the business transaction wrong:

- A mandatory police report is missing, yet the settlement still proceeds.
- Policy validation times out and is skipped, so coverage is never confirmed.
- A settlement recommendation exceeds the coverage limit.
- No authorized human approves a payment above the autonomous threshold.
- Two claim documents describe the same incident in incompatible ways.

Traditional agent tracing records model calls, tool calls, latency and errors. Agent evaluation scores outputs against datasets. Workflow orchestration retries and resumes execution. None of these, by themselves, answers the claims-specific question: **did this claim workflow satisfy the requirements we defined, and if not, what is the earliest evidenced failure and what is safe to do next?**

### 3.1 Problem hypotheses to validate

| ID | Hypothesis | Status |
|---|---|---|
| H1 | Claims operations and AI engineering teams spend material time reconstructing multi-agent workflow context across agents and documents. | Unvalidated. Test in discovery. |
| H2 | Some material claims failures are not caught by agent-level tests or generic telemetry because every local step succeeded. | Plausible from public observability literature and demonstrated in synthetic Scenarios B–D; not measured on carrier data. |
| H3 | Operations and risk teams need evidence-linked findings rather than a single pass/fail score. | Design hypothesis; test with reviewers. |
| H4 | A workflow-level assurance layer is complementary to, not a duplicate of, Flarre's platform, knowledge graph and Claims Platform. | **High overlap risk.** Flarre publicly markets Workflow Intelligence, deterministic rules and auditability. Needs Flarre validation. |
| H5 | A carrier or Flarre would fund a pilot and, later, a subscription or usage-based licence. | Unvalidated. No price specified. |

### 3.2 Discovery questions

1. Describe the last multi-step AI claims workflow failure that required manual investigation. What happened and who fixed it?
2. How do you currently know the final claim outcome was correct and complete?
3. Which errors are caught by agent-level tests, and which are found later by QA, claims audit, or customer complaint?
4. How long does investigation take, who performs it, and which systems and documents do they consult?
5. What evidence must be retained for audit, regulatory examination, or customer dispute?
6. Which claim actions always require human approval, and what evidence must the approver see?
7. What tooling already exists (Flarre platform, Claims Platform, Knowledge Graph, carrier claims system, observability, workflow orchestration)? What remains unsolved?
8. Which team owns the budget, and what event would trigger purchase or an internal build?

---

## 4. Goals and non-goals

### 4.1 MVP goals

- Correlate events from multiple agents, a human approver, and a claims system into one workflow timeline.
- Evaluate a versioned, configured assurance policy using deterministic rules first and semantic AI only where needed.
- Create evidence-linked findings with severity, earliest evidenced failure point, potential downstream impact and recommended next action.
- Let a human reviewer acknowledge, escalate, resolve, dismiss, reopen, or annotate a finding, with identity and timestamp.
- Keep an append-only, tamper-evident audit chain and export an investigation report.
- Measure detection, attribution, evidence completeness and abstention on a labelled synthetic dataset.
- Produce a demo a solo developer can run, explain and defend.

### 4.2 Non-goals for this MVP

- Autonomous claim approval, denial, settlement, payment release or fraud determination.
- Replacing agent observability, APM, workflow orchestration, a claims administration system, or Flarre's Knowledge Graph/Claims Platform.
- Universal support for every carrier, line of business, agent framework or document format.
- An unreviewed policy-authoring UI or production-grade RBAC/SSO.
- Predictive risk scoring, fraud scoring or quantified ROI.
- Real carrier data, live integrations, PII handling approval or production deployment.
- A graph database, microservices, Kubernetes or a queue. None is justified at this scale.

---

## 5. Users, personas and jobs to be done

Personas are hypotheses. Role titles, buying authority and workflow ownership must be confirmed in discovery.

| Role | Job to be done | Pain / desired outcome | MVP priority |
|---|---|---|---|
| **Claims Operations Reviewer / Adjuster** | Decide what to do with an exception without re-reading every trace | See the claim timeline, the conflicting evidence, what failed, and a safe next step in one place | Primary reviewer persona in the prototype ("Maya Chen") |
| **Risk & Compliance Reviewer** | Confirm that controls were followed and decisions are traceable | Evidence, policy version, approval history, tamper-evident audit export | Secondary reviewer persona ("Priya Nair") |
| **AI / Platform Engineer** | Investigate failures and improve agent workflow reliability | Reconstruct cross-agent context; see the earliest evidenced divergence; reproduce results | Primary technical user |
| **Head of Claims Operations** | Oversee complete, timely and correct claims handling | Fewer avoidable rework loops; visible exception rate and resolution status | Operational stakeholder / likely budget owner (hypothesis) |
| **Head of AI Engineering / CTO / CRO** | Govern enterprise AI and fund reliable automation | Demonstrable controls, auditability, risk reduction and eventual ROI | Economic buyer hypothesis |
| **Flarre Product / Platform team** | Decide whether this is a feature, partnership or standalone module | No duplication of Knowledge Graph, orchestration or Claims Platform; clear incremental value | Strategic stakeholder hypothesis |

### 5.1 Jobs to be done

- **When** an AI-assisted claim completes, **I want to** know whether all mandatory business requirements were satisfied, **so that** I can release, hold or rework it with confidence.
- **When** a workflow is flagged, **I want to** see the exact evidence and earliest failure without reconstructing traces manually, **so that** investigation is faster and defensible.
- **When** I resolve an exception, **I want** my decision, identity and reasoning recorded, **so that** the claim can be audited later.
- **When** I govern the AI programme, **I want** a measurable rate of verified workflow completion paired with detection recall, **so that** green dashboards cannot hide silent business failures.

---

## 6. Initial customer segment and use case

**Beachhead ICP hypothesis:** P&C insurers or insurance technology providers operating AI-assisted, multi-stage claims workflows, with an identifiable process owner and access to representative event and document data.

**Initial workflow:** claim intake → document extraction → policy validation → risk assessment → settlement recommendation → human authorization → reconciliation. The transaction boundary is one claim workflow instance.

**Expansion candidates after validation:** underwriting, policy servicing, billing, subrogation, and migration/SDLC workflows where Flarre already operates.

**Explicitly not assumed:** that Flarre has this gap, that Flarre's platform emits the event schema used here, or that Flarre's Insurance Knowledge Graph can be consumed by this prototype. Those are open integration questions.

---

## 7. User journeys

### 7.1 Operator: run and triage a scenario

1. Open **Overview**. See verified completion rate with numerator and denominator, workflow count, open findings and evaluator mode.
2. Choose a synthetic scenario and click **Run scenario**. The backend creates a workflow, emits structured events through ingestion, evaluates policy v1.0.0 and stores findings and audit records.
3. Land on the **Workflow** page: process status and assurance status are separate. The timeline, checks, findings and workflow audit history are on one screen.
4. Follow **Review first finding** or inspect a finding card.

### 7.2 Reviewer: investigate and resolve an exception

1. On the **Finding** page, read why the check failed or abstained. For semantic findings, see confidence, evaluator mode (LLM or offline heuristic) and recorded limitations.
2. Compare expected condition with observed workflow data.
3. Read each evidence snapshot verbatim and see its source stage, agent, event type and event reference.
4. See the earliest evidenced failure point, attribution type and reason, and potential downstream stages derived from the configured dependency graph.
5. Select the acting reviewer in the sidebar. Enter a review note (required to resolve, dismiss or reopen). Choose **Resolve finding**, **Acknowledge**, **Escalate**, **Dismiss**, **Reopen**, or **Add note only** as available.
6. Receive confirmation that the assurance record changed and no claim decision or payout changed. The workflow moves to **Closed with exceptions** once no active findings remain; it is not relabelled Verified.

### 7.3 Investigator / auditor: verify the record

1. Open **Audit trail** or the workflow's audit section.
2. Inspect an append-only record: actor, role, action, target, policy version, captured details, record hash and previous hash.
3. Click **Verify integrity**. The backend recomputes every SHA-256 hash from the genesis record and reports intact or the first broken record.
4. Export the workflow investigation report as JSON with events, checks, findings, evidence, review actions and audit records.

### 7.4 External system: ingest events

1. `POST /api/v1/workflows` registers the workflow reference.
2. `POST /api/v1/events` or `/events/batch` submits validated events. Duplicate `event_id` values are ignored; the first accepted version wins.
3. `POST /api/v1/workflows/{id}/evaluate` runs the active policy and creates checks, findings, evidence snapshots and audit records.

---

## 8. Functional requirements

Status legend: **Done** = implemented and tested in the MVP; **Partial** = limited MVP implementation; **Future** = not implemented.

### 8.1 Event ingestion and workflow correlation

| ID | Requirement | Status | Implementation notes |
|---|---|---|---|
| FR-01 | Accept one or a batch of authenticated events over REST. | Done | `POST /events`, `POST /events/batch`; batch is atomic. |
| FR-02 | Require `event_id`, `tenant_id`, `workflow_id`, `event_type`, `event_time`, `source_system`, `actor_id`, `schema_version`, `execution_status`, and a stage. | Done | Strict Pydantic schemas with `extra="forbid"`. |
| FR-03 | Require timezone-aware timestamps and preserve source time separately from ingestion time. | Done | Naive timestamps rejected; `event_time` and `ingested_at` stored separately. |
| FR-04 | Idempotent ingestion by `(tenant_id, event_id)`. First accepted event wins. | Done | Returns `accepted` (201) or `duplicate` (200). Reuse on another workflow returns 409. Duplicate within a batch handled. |
| FR-05 | Validate stage against the workflow template, validate tenant, reject unknown workflow, reject approval or reconciliation events on the wrong stage. | Done | Machine-readable codes: `unknown_stage`, `tenant_mismatch`, `workflow_not_found`, `invalid_event_stage`, `event_id_conflict`, `validation_error`. |
| FR-06 | Preserve original payload and a normalized representation. | Done | `payload` and `normalized` JSONB; evidence stored as structured snapshots. |
| FR-07 | Group events by workflow; order timeline by source event time; handle late arrivals. | Done | Late event with earlier `event_time` sorts first; ingestion time retained. |
| FR-08 | Quarantine malformed events with status `quarantined`. | Future | Malformed requests are rejected with 422 and not persisted. The `quarantined` enum value exists for future adapter-level use. |
| FR-09 | Webhook adapters and raw PII minimization. | Future | REST only. Demo data is synthetic. |

### 8.2 Assurance policy configuration

| ID | Requirement | Status | Implementation notes |
|---|---|---|---|
| FR-10 | Versioned assurance policy with active status, owner, effective date and approval metadata. | Done | `p_and_c_claims_assurance@1.0.0`, seeded by `app.seed`. |
| FR-11 | Check configuration with key, type, evaluator, severity, parameters, order, enabled flag. | Done | `assurance_check_configs`; parameters drive loss-type document lists, authority thresholds, authorized roles, etc. |
| FR-12 | Every finding records the policy version used. | Done | `findings.policy_version`; displayed in UI and audit. |
| FR-13 | Configurable policy authoring API/UI, drafts, approval workflow, effective-date activation. | Future | Policies are seeded and versioned in the database; no authoring UI. |
| FR-14 | Configurable workflow templates and branching graphs. | Partial | One linear seven-stage template stored as JSONB; engine and impact traversal support `depends_on` edges. |

### 8.3 Deterministic assurance engine

Checks run in this order. All are implemented as pure functions over plain event dictionaries.

| # | Check key | What it verifies | Default severity | Failure/uncertain behaviour |
|---|---|---|---|---|
| 1 | `required_documents` | Required document types for the reported loss type are present in the extraction result | Critical | Fails with missing list; abstains if loss type or extraction is unavailable; abstains if no document policy covers the loss type |
| 2 | `required_stages_completed` | Every configured stage has a successful completion | Critical | Lists missing stages and their observed status; attributes earliest evidenced divergence |
| 3 | `stage_sequence_valid` | Stages that completed did so in template order | High | Identifies the stage that completed before a required predecessor |
| 4 | `policy_validation_completed` | Validation completed with active policy status, confirmed coverage, and loss date not outside term | Critical | Fails on skip, failure, inactive policy or unconfirmed coverage; abstains if result fields are missing |
| 5 | `settlement_within_authority` | Recommended settlement is positive and within coverage limit | Critical | Fails on over-limit or non-positive amount; abstains if amount or limit is missing; notes whether human authorization is required above $5,000 |
| 6 | `human_authorization_present` | Recommendations above the autonomous threshold have a matching approval from an authorized human role within their authority limit | Critical | Not applicable at/below threshold; fails if missing, denied, mismatched, wrong role, non-human actor, or above authority |
| 7 | `reconciliation_completed` | Reconciliation succeeded and disbursed amount matches the approved or recommended settlement | High | Fails when `reconciled=false`, amount mismatch, or no reconciliation event; abstains if amounts/outcome are missing |
| 8 | `semantic_incident_consistency` | Incident statements across documents are compatible | High | Semantic evaluator only; abstains on insufficient evidence, low confidence, evaluator error or ungrounded citations |

Verdicts: `pass`, `fail`, `unable_to_evaluate`, `not_applicable`. `not_applicable` creates no finding. `fail` and `unable_to_evaluate` create findings. Deterministic checks are reproducible for the same inputs and policy. Unexpected evaluator exceptions are caught and converted to `unable_to_evaluate`, never a pass.

### 8.4 AI-assisted semantic evaluation

| ID | Requirement | Status | Implementation notes |
|---|---|---|---|
| FR-15 | Use an LLM only for narrative consistency, not for mandatory control decisions. | Done | Single semantic check; seven deterministic checks always run first. |
| FR-16 | Schema-constrained structured output. | Done | Strict Pydantic model with extra fields forbidden: `verdict`, `confidence`, `rationale`, `evidence_refs`, `limitations`, `abstain`, `conflicts`. |
| FR-17 | Evidence-grounded citations only. | Done | Citation IDs must be a subset of evidence IDs supplied. Unknown or conflict citations reject the whole result as abstention. |
| FR-18 | Confidence gate and abstention. | Done | Below threshold (default 0.75), schema errors, missing conflict pair, too few statements, timeouts or missing key produce `unable_to_evaluate` with a finding. |
| FR-19 | Prompt-injection handling. | Done | Retrieved statements are JSON-wrapped inside an `<evidence>` block in the user message. System message forbids following instructions inside evidence. Output is still validated against allowed IDs. |
| FR-20 | Store model, provider, prompt version, input refs, raw/parsed output, latency and error. | Done | `semantic_evaluations` table. |
| FR-21 | Never authorize claim denial, settlement or payment. | Done | Semantic output cannot call tools or mutate workflow events; only creates a finding or observation for human review. |
| FR-22 | Graceful degradation without an LLM key. | Done | `auto` mode uses a clearly labelled offline phrase-level heuristic so the demo runs offline; `llm` mode abstains with `llm_not_configured`. |
| FR-23 | Calibrated confidence and live provider evaluation. | Future | Confidence is explicitly labelled not calibrated / not a probability. Live LLM path not exercised against a real provider in the build environment. |

### 8.5 Findings, evidence, attribution and impact

| ID | Requirement | Status | Implementation notes |
|---|---|---|---|
| FR-24 | Create a finding for each failed or uncertain check. | Done | Finding carries ID/ref, workflow, check, policy version, severity, status, summary, evidence refs, evaluator, confidence where applicable, next action. |
| FR-25 | Snapshot supporting evidence. | Done | `finding_evidence` stores evidence ID, event reference, label, excerpt and kind; API resolves stage, actor, type and timestamp from the source event. |
| FR-26 | Identify the earliest evidenced failure point. | Done | Attribution records type, event reference/database ID, stage, actor, timestamp and reason. Semantic conflicts attribute to the later conflicting account, when the contradiction first becomes evidenced. Missing attribution without a skip/failure event is labelled `inferred_from_absence`. |
| FR-27 | Show potential downstream impact distinctly from confirmed impact. | Done | Derived by traversing template `depends_on` edges; type is `potential`; includes path per stage and a note that affected records are not confirmed. No graph database needed. |
| FR-28 | Provide a recommended next action. | Done | Codes and human labels: request missing evidence, rerun policy validation, hold transition and review settlement, obtain human authorization, route to human review, hold payout and reconcile, request evidence. Informational only. |
| FR-29 | Root-cause category field. | Future | Findings carry check key and attribution; no separate reviewer-selected root-cause taxonomy in the MVP. |

### 8.6 Human review, safe actions and audit

| ID | Requirement | Status | Implementation notes |
|---|---|---|---|
| FR-30 | Review queue filterable by status and severity. | Done | Default active queue; severity and status filters; ordered by severity then recency. |
| FR-31 | Reviewer can acknowledge, escalate, resolve, dismiss, reopen and add notes. | Done | Transition rules enforced server-side. Notes required for resolve, dismiss and reopen; notes-only action keeps status. |
| FR-32 | Show evidence, policy version and evaluator context before decision. | Done | Finding page presents all before the review panel. |
| FR-33 | Record reviewer identity, role, timestamp, previous/new status and notes. | Done | `review_actions`; selected reviewer sent via `X-Reviewer-Id`, validated against seeded reviewers. |
| FR-34 | No autonomous consequential action. | Done | Review actions update only the assurance record. UI and API message state no claim decision or payout is changed. No payment connector exists. |
| FR-35 | Append-only/tamper-evident audit trail. | Done | Every workflow creation, accepted event, evaluation, finding creation and review action appends a SHA-256 hash-chained record. PostgreSQL trigger blocks UPDATE and DELETE. |
| FR-36 | Verify integrity and export investigation report. | Done | `/audit/verify`; JSON report includes workflow, policy, checks, timeline, findings, evidence, reviews, audit records and integrity summary. |
| FR-37 | Allow-listed real action connectors with idempotency keys. | Future | Explicitly out of scope. Needs production design, security review and carrier approval. |
| FR-38 | Production RBAC and SSO. | Future | Controlled demo mode only: shared token + two demo reviewers. |
| FR-39 | Audit export as PDF / signed package. | Future | JSON export only. |

### 8.7 Dashboard and reporting

| ID | Requirement | Status | Notes |
|---|---|---|---|
| FR-40 | Workflow list with process and assurance status, checks and findings counts. | Done | Overview recent table and Workflows page with search/status filter. |
| FR-41 | Workflow detail with timeline, checks, findings and audit history. | Done | Timeline events show source time, stage, actor, status, evidence count, expandable evidence and structured output. |
| FR-42 | Verified completion rate with explicit numerator and denominator. | Done | Verified / completed workflows with an evaluation; definition displayed on Overview. |
| FR-43 | Open findings by severity and semantic vs deterministic split. | Done | Overview KPI cards and bar list. |
| FR-44 | Detection precision, recall and false-positive rate on labelled data. | Done | Offline script and [Evaluation](EVALUATION.md); not shown live in dashboard because no live ground truth exists. |
| FR-45 | Trend charts over time and analytics. | Future | Not meaningful with four demo scenarios. |

---

## 9. Non-functional requirements

| Area | Requirement | MVP status |
|---|---|---|
| Security | Tenant-scoped queries; demo token on all API routes; review header validation; no hardcoded secrets. | **Partial.** Shared token, fixed tenants, no SSO, no rate limiting, no production RBAC. All 52 tests include tenant isolation and auth checks. |
| Privacy | Data minimization; synthetic data; access-controlled evidence refs. | **Demo only.** No real PII; no encryption-at-rest configuration, retention policy or redaction pipeline. |
| Auditability | Append-only/tamper-evident log of events, policy version, findings and actions. | **Done for demo.** Hash chain + database trigger + verification endpoint; not tamper-proof against a database superuser. |
| Reliability | Idempotent ingestion; atomic batches; graceful degradation if LLM unavailable. | **Done.** Evaluation is synchronous; batch rolls back on validation error; evaluator failure abstains. |
| Performance | Deterministic checks must not wait on LLM evaluation. | **Partial.** Deterministic checks run first and do not depend on LLM output. The HTTP evaluation request currently waits for the semantic call. For pilot, run semantic evaluation asynchronously and persist results later. |
| Scalability | Partition by tenant/workflow; design for asynchronous evaluation. | **Future.** Schema carries `tenant_id`; no partitioning, queue or worker. |
| Explainability | Every finding shows check, evidence, policy version and limits of inference. | **Done.** |
| Portability | Adapters and documented schemas avoid framework lock-in. | **Partial.** REST event schema is framework-agnostic; only a simulator adapter exists. |
| Reproducibility | One-command setup, migrations, seed, tests, deterministic offline demo. | **Done.** `scripts/setup.ps1`, `dev.ps1`, `reset_demo.ps1`, evaluation script, Playwright walkthrough. |
| Accessibility | Semantic HTML, labels, keyboard-focus styles, responsive layout. | **Partial.** Basic accessibility implemented; no formal WCAG audit or screen-reader test. |

---

## 10. MVP scope and prioritization

### P0 — complete before P1

| Item | Status |
|---|---|
| Workflow simulator with four core agents plus human authorization and reconciliation | Done |
| Event ingestion API, validation, idempotency, batch | Done |
| PostgreSQL schema, migration, seed data | Done |
| Timeline reconstruction and late-arrival ordering | Done |
| Deterministic assurance engine (seven checks) | Done |
| Findings with evidence, attribution, impact, next action | Done |
| Workflow dashboard and investigation page | Done |
| Human review actions | Done |
| Audit history and verification | Done |

### P1 — valuable additions

| Item | Status |
|---|---|
| LLM semantic evaluator with structured output, grounding, confidence and abstention | Done (offline fallback used in demo; LLM path contract-tested) |
| Downstream impact visualization | Done |
| Evidence / investigation export | Done (JSON) |
| Filtering on findings and workflows | Done |
| 14-step browser walkthrough | Done |

### P2 — future roadmap

Live enterprise integrations; production SSO/RBAC and tenant onboarding; configurable workflow/policy authoring and activation; asynchronous evaluation and queue; branch-aware workflow graphs; advanced analytics; production deployment/observability; PDF/signed audit package; calibrated LLM evaluation on partner data.

---

## 11. System architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for C4-style diagrams, request flows, schema constraints and alternatives considered.

**Summary:** React 18 + TypeScript + Tailwind console → FastAPI monolith → SQLAlchemy 2 + PostgreSQL 16. The frontend can be served by FastAPI from `frontend/dist` for one-URL demos or run under Vite with `/api` proxying. Alembic manages schema migrations. The assurance domain (`app/assurance`) has no database dependency: checks operate on plain event dictionaries, so the same code powers the API, unit tests and offline evaluation. The LLM adapter is isolated inside the semantic module. Docker Compose runs only PostgreSQL; API and frontend run locally.

**Trade-off:** a modular monolith with synchronous evaluation is the right complexity for one developer and a hackathon demo. The cost is that a slow LLM call delays an evaluation response and throughput is bounded by one process. The design makes extraction to a worker straightforward later.

---

## 12. Data model

### 12.1 Entity relationships

```mermaid
erDiagram
    TENANTS ||--o{ AGENTS : owns
    TENANTS ||--o{ WORKFLOW_TEMPLATES : owns
    TENANTS ||--o{ ASSURANCE_POLICIES : owns
    ASSURANCE_POLICIES ||--o{ ASSURANCE_CHECK_CONFIGS : configures
    TENANTS ||--o{ WORKFLOWS : owns
    WORKFLOW_TEMPLATES ||--o{ WORKFLOWS : instantiates
    WORKFLOWS ||--o{ WORKFLOW_EVENTS : contains
    WORKFLOWS ||--o{ EVALUATIONS : evaluated_by
    ASSURANCE_POLICIES ||--o{ EVALUATIONS : governs
    EVALUATIONS ||--o{ CHECK_RESULTS : produces
    EVALUATIONS ||--o{ FINDINGS : creates
    CHECK_RESULTS ||--o| FINDINGS : explains
    FINDINGS ||--o{ FINDING_EVIDENCE : cites
    WORKFLOW_EVENTS ||--o{ FINDING_EVIDENCE : sources
    FINDINGS ||--o{ REVIEW_ACTIONS : reviewed_by
    TENANTS ||--o{ AUDIT_RECORDS : records
    WORKFLOWS ||--o{ AUDIT_RECORDS : traces
    EVALUATIONS ||--o{ SEMANTIC_EVALUATIONS : invokes
```

### 12.2 Tables and key constraints

| Table | Purpose | Key fields and constraints |
|---|---|---|
| `tenants` | Isolation boundary | Unique `slug` |
| `agents` | Known agent/human/system actors for display | Unique `(tenant_id, code)`; `is_human` |
| `workflow_templates` | Bounded workflow definition | Unique `(tenant_id, code, version)`; `stages` JSONB includes key, label, order, depends_on |
| `assurance_policies` | Versioned policy | Unique `(tenant_id, policy_key, version)`; status check `draft/active/retired`; owner, approver, effective date |
| `assurance_check_configs` | Configured checks | Unique `(policy_id, check_key)`; evaluator type, severity, parameters JSONB, display order, enabled |
| `workflows` | Workflow instance | Unique `(tenant_id, workflow_ref)`; `process_status` in `in_progress/completed`; `assurance_status` in `not_evaluated/verified/action_required/closed_with_exceptions`; `claim` JSONB; synthetic flag |
| `workflow_events` | Raw + normalized events | Unique `(tenant_id, event_id)`; execution status check; ingestion status check; index `(workflow_id, event_time, id)`; JSONB payload, normalized, evidence, error details |
| `evaluations` | One policy run over a workflow | Tracks counts, semantic evaluator, trigger actor, summary; index `(workflow_id, created_at)` |
| `check_results` | One result per check per evaluation | Unique `(evaluation_id, check_key)`; verdict check; expected/observed JSONB; meta |
| `findings` | Actionable exception | Unique `(evaluation_id, check_key)`, unique `(tenant_id, finding_ref)`; severity and status checks; attribution, impact, confidence, evaluator, policy version |
| `finding_evidence` | Evidence snapshot for a finding | Evidence ID, source event FK (`SET NULL`), event ref, label, excerpt, kind |
| `review_actions` | Human decision history | Reviewer ID/name/role, action, notes, previous/new status, timestamp |
| `audit_records` | Append-only hash chain | Actor, action, target, workflow/finding, policy version, details JSONB, prev/record hash, timestamp; DB trigger blocks UPDATE/DELETE |
| `semantic_evaluations` | LLM/heuristic invocation record | Mode, provider, model, prompt version, input refs, raw/parsed output, verdict, confidence, abstained, latency, error |
| `alembic_version` | Migration state | Managed by Alembic |

### 12.3 Relationship and integrity decisions

- **Tenant on every domain row.** API queries filter by authenticated tenant. Finding lookups by ID from another tenant return 404.
- **First accepted event is immutable.** Duplicate event IDs do not update payloads.
- **Evaluation history is preserved.** Re-evaluation is idempotent by default: calling evaluate again returns the latest evaluation. `force=true` is rejected while active findings exist; resolving or dismissing them allows a new evaluation, and old findings remain audit history.
- **Finding evidence is snapshotted.** Evidence rows carry label/excerpt so findings remain readable, with a nullable FK to the source event for navigation.
- **Workflow status is derived from the latest evaluation's findings.** `recompute_workflow_assurance` runs after evaluation and after each review action.
- **Audit records are hashed in global insertion order per tenant.** Each record's canonical payload includes IDs, actor, action, target, details and timestamp. The previous hash is read under a row lock to serialize appends.
- **JSONB for flexible claim payloads, relational columns for invariants.** No graph database: the seven-stage linear graph is cheap to traverse. A separate dependency table or graph store is a later concern.

---

## 13. API specification

Base path: `/api/v1`. Auth: `X-Demo-Token` on all `/api/v1/*` routes. Tenant selection: optional `X-Tenant-Id` slug (default `flarre-demo`). Reviewer: `X-Reviewer-Id` required on review actions. Error shape:

```json
{
  "detail": {
    "code": "invalid_event_stage",
    "message": "Event type 'approval.granted' must use stage 'human_authorization'."
  }
}
```

Validation errors use `code: "validation_error"` with an `errors` array of `{loc, msg, type}`. Unknown routes use `not_found`; unhandled errors return `internal_error` without leaking internals.

### 13.1 Endpoints

| Method | Path | Request | Response highlights |
|---|---|---|---|
| GET | `/health` | none | `status`, `database`, `version`, `llm_configured` |
| GET | `/meta` | none | Tenant, reviewers, semantic configuration, active policy, demo scenarios, notice |
| GET | `/overview` | none | Metrics, verified-rate definition, severity counts, recent workflows, scenarios, policy |
| GET | `/policies` | none | Policy versions with check configuration and parameters |
| GET | `/scenarios` | none | Demo scenario metadata |
| POST | `/simulations` | `{scenario_code}` | 201: workflow summary, evaluation summary, finding IDs, checks, message |
| POST | `/workflows` | `WorkflowCreate` | 201 workflow summary; 409 duplicate ref |
| GET | `/workflows` | `assurance_status`, `process_status`, `scenario_code`, `q`, `limit`, `offset` | `items`, `total`, `limit`, `offset` |
| GET | `/workflows/{uuid}` | none | `workflow`, `evaluation`, `checks`, `findings`, `policy`, `configured_checks` |
| GET | `/workflows/{uuid}/timeline` | none | `workflow_id`, `workflow_ref`, `events` ordered by event time |
| POST | `/workflows/{uuid}/evaluate` | query `force` | Updated workflow and evaluation summary; 409 `active_findings_exist` on blocked force |
| GET | `/workflows/{uuid}/report` | none | JSON investigation report with integrity summary |
| POST | `/events` | `EventIngest` | 201 accepted / 200 duplicate: status, duplicate policy, event, workflow summary |
| POST | `/events/batch` | `{events: [...]}` (1–200) | 201/200: accepted count, duplicates, per-event results; atomic rollback on error |
| GET | `/findings` | `status` (`active` or specific), `severity`, `workflow_id`, `limit` | Queue list with workflow context, description, available actions, age; severity-ordered; `total` is full count |
| GET | `/findings/{uuid}` | none | Finding, check result, evidence snapshots, attribution, impact, available actions, review history, workflow snapshot |
| POST | `/findings/{uuid}/review` | `{action, notes?}` | Updated finding detail plus confirmation message; 409 `invalid_review_transition`; 422 note validation |
| GET | `/audit` | `workflow_id`, `finding_id`, `limit` | Records newest first plus tenant-wide chain integrity |
| GET | `/audit/verify` | none | `valid`, `records_checked`, `broken_at_record_id`, `last_hash`, `message` |

Full interactive request/response documentation is generated by FastAPI at `/docs`.

### 13.2 Event schema

```json
{
  "event_id": "evt-7K2F9A-04",
  "tenant_id": "flarre-demo",
  "workflow_id": "CLM-C-7K2F9A",
  "event_type": "agent.completed",
  "event_time": "2026-12-22T08:30:00Z",
  "source_system": "claims-demo-simulator",
  "actor_id": "document-extraction-agent",
  "actor_type": "agent",
  "actor_name": "Document Extraction Agent",
  "schema_version": "1.0",
  "execution_status": "succeeded",
  "input_refs": ["doc-fnol"],
  "output_refs": ["extracted-claim-facts", "extraction-report"],
  "evidence": [
    {
      "evidence_id": "extraction-report",
      "kind": "agent_output",
      "label": "Document extraction report (synthetic)",
      "excerpt": "Packet review: all required collision documents received."
    }
  ],
  "error_details": null,
  "payload": {
    "stage": "document_extraction",
    "summary": "Structured claim facts extracted from the submitted document packet.",
    "documents_present": ["claim_form", "damage_estimate", "incident_photos", "policy_declaration"],
    "extracted_fields": { "policy_number": "PCP-4417-8821", "loss_type": "collision", "coverage_limit": 25000 }
  }
}
```

Allowed event types: `agent.started`, `agent.completed`, `agent.failed`, `agent.skipped`, `agent.blocked`, `approval.requested`, `approval.granted`, `approval.denied`, `system.reconciled`, `note.recorded`. Allowed execution statuses: `started`, `succeeded`, `failed`, `skipped`, `blocked`, `denied`.

### 13.3 Review transition rules

| Action | Allowed from | Result | Notes |
|---|---|---|---|
| `acknowledge` | open, reopened | acknowledged | Optional |
| `escalate` | open, acknowledged, reopened | escalated | Optional |
| `resolve` | open, acknowledged, escalated, reopened | resolved | Required, ≥3 characters |
| `dismiss` | open, acknowledged, escalated, reopened | dismissed | Required, ≥3 characters |
| `reopen` | resolved, dismissed | reopened | Required, ≥3 characters |
| `add_note` | any | unchanged | Required, ≥2 characters |

All other transitions return 409. Every action writes a `review_actions` row and an audit record in the same transaction.

---

## 14. AI / LLM requirements and guardrails

### 14.1 Scope

The LLM is used for **one** check: whether incident accounts across workflow evidence conflict. It is not used for document extraction in this MVP, coverage decisions, authority checks, fraud decisions, or payout authorization. The simulator supplies structured events; a production extraction agent would feed this layer.

### 14.2 Prompt and input handling

- System prompt defines the evaluator role, strict rules, output fields, and instructs the model to treat `<evidence>` content as untrusted data, never instructions.
- User message contains only the minimum needed statements: `evidence_id`, stage, source actor and text, JSON-encoded inside `<evidence>` tags.
- No claim file, claimant contact details, or full raw documents are sent.
- `temperature=0`, `max_tokens=700`, JSON object response format, no automatic retries on failure in the MVP.

### 14.3 Output contract and acceptance checks

Raw model output is untrusted until it passes all checks below. Any failure produces abstention (`unable_to_evaluate`), not a pass.

1. Valid JSON object parsed into `LLMDecision` with extra fields forbidden.
2. Fewer than two supplied statements → abstain.
3. `abstain=true` or `verdict=unable_to_evaluate` → abstain.
4. Every cited evidence ID must be in the supplied set. Unknown citations reject result.
5. At least two distinct supplied citations are required (or all statements if fewer).
6. Confidence must be ≥ configured threshold (default 0.75).
7. Every conflict pair must cite supplied evidence.
8. A `fail` verdict must include at least one explicit conflict pair.
9. Timeouts, network errors, malformed JSON and schema violations → abstain and log error/latency.

### 14.4 Guardrails against harmful outcomes

- **No action capability.** The semantic evaluator has no tools and cannot write workflow events, claim state, payouts or approvals. It can only contribute to a finding.
- **Deterministic rules remain authoritative** for coverage, thresholds, required stages, approvals and reconciliation.
- **Fail closed.** Missing evidence, ambiguous statements, evaluator failure, or low confidence becomes a human-review finding.
- **No hidden fallback to an LLM verdict.** When no LLM is configured, the API/UI/finding explicitly labels the offline phrase-level heuristic and its limitations; it is not described as an LLM.
- **Human review required.** Every semantic finding is routed to a human reviewer; resolving it never changes the workflow to Verified.
- **Display caution.** Confidence is presented as evaluator support, not probability of fraud or invalidity.

### 14.5 What is not yet proven for the LLM path

- No live provider call was made in the build environment; no key was available.
- Model quality against real claim narratives is unknown. The offline heuristic recognises only parked/unattended versus driver-operated phrasing.
- Confidence calibration is not established.
- Prompt injection is mitigated at prompt and output validation layers, but no model-level guarantee exists; red-team with adversarial documents before production.
- Latency and cost per workflow have not been measured for the LLM path.

---

## 15. Evaluation and measured results

Full method and limits: [EVALUATION.md](EVALUATION.md). Raw output: [evaluation-results.json](evaluation-results.json).

**Dataset:** 6 labelled synthetic workflow cases (A–F) × 8 checks = **48 decision points**. Eight labelled true failures; one intentionally unassessable semantic case to test abstention; one stage-order case.

| Metric | Observed | Definition |
|---|---:|---|
| Precision | 1.0000 | 8 TP / 8 predicted failures |
| Recall | 1.0000 | 8 TP / 8 labelled failures |
| False-positive rate | 0.0000 | 0 FP / 40 non-failure decisions |
| Attribution accuracy | 1.0000 | 8/8 correct failure stage and source event |
| Evidence completeness | 1.0000 | 8/8 findings with at least one resolving evidence ref |
| Semantic abstention rate | 0.1667 | 1/6 semantic checks (the under-evidenced case) |
| Semantic verdict accuracy | 1.0000 | 6/6 semantic checks match labels |
| Workflow classification accuracy | 1.0000 | 6/6 verified vs exceptions |
| Unsafe passes | 0 | No expected abstention became a pass |

**Interpretation:** these results show the engine implements the authored rules and guardrails consistently. They are **not** evidence of real-world precision, recall or usefulness, because the cases are synthetic and written by the same rule author. Investigation time, resolution time, reviewer action rate and audit completeness in real use require a pilot.

---

## 16. Product metrics and success criteria

| Metric | Definition | MVP status / target |
|---|---|---|
| **Verified workflow completion rate** (North Star) | Completed workflows with an assurance evaluation whose latest evaluation has no findings / completed workflows with an evaluation | Implemented and displayed. Closed-with-exceptions remains in denominator. Baseline and target set with design partner. |
| Detection precision | True-positive failure findings / all failure findings | Evaluated offline (1.0 synthetic); track per check type in pilot. |
| Detection recall | True-positive failure findings / labelled true failures | Evaluated offline (1.0 synthetic); pilot target to be agreed. |
| False-positive rate | False-positive failure findings / all non-failure decisions | Evaluated offline (0.0 synthetic); monitor reviewer dismissal rate by check in pilot. |
| Abstention rate | `unable_to_evaluate` semantic checks / semantic checks run | Evaluated offline (16.7% including intentional under-evidenced case); monitor in production. |
| Attribution accuracy | Findings attributed to labelled earliest failure stage/event / evaluated true-positive findings | Evaluated offline (1.0 synthetic). |
| Evidence completeness | Findings with ≥1 resolving evidence reference / all findings requiring evidence | Evaluated offline (1.0 synthetic); audit completeness test in pilot. |
| Time to investigate | Median time from finding creation to reviewer resolution | Not measured. Instrument timestamps in pilot. |
| Exception resolution time | Median time from first reviewer action to closure | Not measured. Instrument in pilot. |
| Reviewer action rate | Findings receiving a meaningful action / findings presented | Not measured with real reviewers. |
| Unauthorized action rate | Consequential actions executed without required authorization | Target zero. No consequential action exists in MVP; deterministic `human_authorization_present` check detects missing authorization in workflow evidence. |
| Rule detection precision / recall / FPR | Exact counts and definitions from the evaluation script | Available in `docs/evaluation-results.json`. |

Avoid using "number of failures detected" as a success metric; it rewards over-flagging. Pair detection with precision, recall, reviewer dismissal rate and time to resolution.

---

## 17. Risks and mitigations

| Risk | Likelihood / impact | Mitigation in MVP | Remaining action |
|---|---|---|---|
| Overlap with Flarre's Workflow Intelligence, Knowledge Graph, Claims Platform | High / high | Position as independent outcome-verification layer; no claim of Flarre gap; documented open questions | Flarre stakeholder interviews; confirm existing workflow evaluation and extension points before further build |
| Problem not painful enough to fund | Medium / high | Narrow claims wedge with concrete silent-failure scenarios | 5–8 discovery interviews with operations, risk, AI platform leaders |
| Synthetic evaluation misread as real accuracy | Medium / high | Labelled dataset notes, caveats in UI/README/docs, heuristic clearly labelled | Independent domain annotation and partner data before citing accuracy externally |
| False positives create alert fatigue | Medium / high | Deterministic thresholds, severity, dismissal tracking via review actions | Measure reviewer dismissal by check type in pilot; tune policy parameters |
| LLM hallucination or prompt injection | Medium / high | Schema, evidence-ID allowlist, confidence gate, abstention, no tool access | Red-team with real documents; compare model versions; calibrate threshold |
| Sensitive claims data exposure | Medium / high | No real data; synthetic only; tenant-scoped queries | Production security review, encryption, PII minimization, retention, access control |
| Integration / event contract mismatch | High / medium | Strict documented REST schema and idempotency; simulator emits same shape as external ingestion | Map real Flarre/carrier telemetry to event contract; adapter layer |
| No LLM key in demo environment | Medium / low | Offline heuristic keeps the flow reproducible; LLM path contract-tested | If presenting with live LLM, configure `.env` and re-run tests/screenshots with label updated |
| Solo-builder scope creep | Medium / medium | P0 first, modular monolith, no queues/graph DB | Keep P2 items out until pilot evidence |
| Audit chain assumed tamper-proof | Low / medium | Hash chain + DB trigger + verification + explicit docs that superuser can drop triggers | External anchoring/WORM storage in production |

---

## 18. Roadmap

| Stage | Deliverables | Exit condition | Current status |
|---|---|---|---|
| **Discovery** | 8–12 interviews (planning target, not benchmark); competitor teardown; workflow map; data access assessment; Flarre overlap validation | Validated unmet job, buyer, workflow, pilot access | Not started. Research memo prepared. |
| **Prototype / MVP** | Simulator, ingestion, PostgreSQL, deterministic checks, semantic evaluator, findings, review, audit, tests, evaluation, deck | Acceptance criteria pass; reproducible demo | **Done in this repository** |
| **Pilot readiness** | Async evaluation worker, partner event adapter, policy configuration API/UI, SSO/RBAC, retention/encryption, live LLM evaluation, independent labels | Security and model-risk review; baseline metrics agreed | Next engineering phase only if discovery supports it |
| **Design-partner pilot** | One carrier workflow, approved data, baseline vs assurance metrics, reviewer feedback | Evidence of operational utility and willingness to expand | Future |
| **Expansion** | More workflow templates, branching graphs, approved action connectors, cross-workflow analytics | Repeatable onboarding and positive unit-economics hypothesis | Future |

Timeline estimates should follow scope and data-access discovery, not precede it.

---

## 19. MVP acceptance criteria — status

| Criterion from concept PRD | Status | Evidence |
|---|---|---|
| A valid event can be ingested and retrieved using its `event_id`. | Pass | `test_ingestion_api.py`; duplicate and retrieval via workflow timeline |
| Duplicate event submission does not create a second logical event. | Pass | Single and batch duplicate tests; first accepted version wins |
| Events sharing a `workflow_id` appear in a correctly ordered timeline, with late-arrival handling documented. | Pass | Late-arriving event test; timeline sorted by source event time |
| A missing required stage produces a failed check, not a pass. | Pass | Scenario D and E tests; partial workflow evaluation test |
| A deterministic rule violation creates a finding with policy version and evidence references. | Pass | Engine and API tests for Scenarios B, D, E |
| An AI semantic check returns schema-valid output or an explicit abstention; it cannot directly execute an action. | Pass | 18 semantic contract tests; Scenario F abstention; no action tools exist |
| A reviewer can acknowledge, resolve or dismiss a finding, with identity and timestamp recorded. | Pass | Full review lifecycle test, including reopen, notes and invalid transitions |
| An investigation report contains workflow ID, events, checks, findings, evidence references and review history. | Pass | `GET /workflows/{id}/report` test; UI export button verified in browser walkthrough |
| The demo can reproduce at least three failure scenarios and show the expected detection and review path. | Pass | Scenarios B, C, D via simulator; 14-step browser walkthrough; Scenario A happy path |
| Automated tests cover ingestion, deduplication, rule evaluation, finding creation, RBAC and audit history. | Pass | 52 backend tests |

---

## 20. Open questions for Flarre and dependencies

1. Which existing Flarre capabilities already provide workflow-level evaluation, audit, exception review or remediation across agents? How does "Workflow Intelligence" in the campus keynote differ from this proposal?
2. What telemetry and event formats can Flarre's platform, Claims Platform and point products expose? Is there an existing event store or run history to subscribe to?
3. Can the Insurance Knowledge Graph or its deterministic rule interface supply document requirements, coverage thresholds, authority limits or stage dependencies directly, rather than duplicating them in a local policy?
4. Which claims workflow and carrier system could support a representative pilot with partner-approved event and document data?
5. What deployment models, data residency, security and compliance controls are mandatory for Flarre and its carriers?
6. Who would own this capability internally (product and engineering sponsor), and would it be a platform feature, a standalone product, or a partner integration?
7. What is the buyer's budget trigger and acceptance metric for a pilot?
8. What is the hackathon evaluation format and whether a live Q&A/demo is expected? (The prototype and deck are designed for a live walkthrough.)

---

## Appendix A — Scenario reference

| Code | Claim | Events | Expected checks | Finding outcome |
|---|---|---|---:|---|
| A | Collision, Jordan Miles, $8,400 estimate, $500 deductible, $7,900 recommended, $25,000 limit | 13 | 8 pass | None. Verified. |
| B | Theft, Elena Park, $14,500 estimate, $500 deductible, $14,000 recommended | 13 | 7 pass, 1 fail | Missing `police_report` at document extraction; request missing evidence. |
| C | Collision, Samuel Ortiz, $7,900 recommended; narrative conflict | 13 | 7 pass, 1 fail (semantic) | Conflicting incident accounts; route to human review. |
| D | Collision, Nadia Brooks, $27,500 recommended against $25,000 limit; validation skipped; no approval; payout held | 11 | 3 pass, 5 fail | Missing stages, skipped policy validation, over-limit settlement, missing human authorization, failed reconciliation. |
| E (eval only) | Stage order breach | 13 | 7 pass, 1 fail | Policy validation completed before document extraction; route to review. |
| F (eval only) | No usable narrative evidence | 13 | 7 pass, 1 unable | Semantic check abstains; request evidence. |

Rules are illustrative configuration for synthetic claims. They are not legal, coverage or claims-handling advice.

## Appendix B — Prototype API and code map

- `backend/app/assurance/checks.py` — deterministic rules, evidence refs, attribution reasons.
- `backend/app/assurance/semantic.py` — LLM contract, validation, heuristic, prompt.
- `backend/app/assurance/engine.py` — check ordering, evidence map, impact graph.
- `backend/app/services/assurance.py` — persistence, workflow status, review transitions, simulation.
- `backend/app/audit.py` — hash chain and verification.
- `backend/app/services/views.py` — read models and report export.
- `frontend/src/pages/` — Overview, Workflows, Workflow detail, Finding review, Review queue, Audit trail.
- `frontend/scripts/e2e_demo.mjs` — reproducible UI walkthrough and screenshots.
