# Flarre Workflow Assurance

**Know whether a multi-agent claims workflow met its defined business requirements, understand why it did not, and determine the next safe action.**

This README covers setup and the product walkthrough. Start here for the high-level pitch, then open the [PRD](docs/PRD.md) for requirements, the [research memo](docs/RESEARCH_AND_POSITIONING.md) for competitor and Flarre analysis, and the [architecture notes](docs/ARCHITECTURE.md) for engineering trade-offs.

This is a concept prototype built with synthetic data. It is not a statement of existing Flarre functionality, an approved Flarre roadmap, or legal or claims-handling advice. All claims, policies, documents and payouts are fictional.

The prototype runs fully offline. No LLM API key is required to reproduce the end-to-end demo.

---

## Live deployment

| Service | URL |
|---|---|
| Web console | https://flarre-workflow-assurance.vercel.app |
| API | https://flarre-workflow-assurance-api.vercel.app |
| API health | https://flarre-workflow-assurance-api.vercel.app/health |
| API docs (OpenAPI) | https://flarre-workflow-assurance-api.vercel.app/docs |
| GitHub repository | https://github.com/chandhu2k3/flarre-workflow-assurance |

Hosted on Vercel as two projects:

- `flarre-workflow-assurance` — Vite/React static build from `frontend/`.
- `flarre-workflow-assurance-api` — FastAPI ASGI function on Python 3.12 (`app/main.py`, framework `fastapi`, `backend/vercel.json`).

Persistence is a Neon PostgreSQL database provisioned through the Vercel Marketplace and connected to the API project. The schema is applied with `python -m alembic upgrade head` against the hosted database; the API seeds the demo tenant, policy and checks on cold start if they are missing.

Production environment variables (set in Vercel, never committed):

| Project | Variables |
|---|---|
| API | `DATABASE_URL` (injected by the Neon integration), `DEMO_API_TOKEN`, `CORS_ORIGINS=*`, `APP_ENV=production`, `SEMANTIC_EVALUATOR_MODE=auto`, `DEFAULT_TENANT_SLUG=flarre-demo` |
| Frontend | `VITE_API_BASE=/api/v1`, `VITE_DEMO_TOKEN` (must match the API's `DEMO_API_TOKEN`) |

The frontend project rewrites `/api/*` to the API project (`frontend/vercel.json`), so the browser uses a single origin and all console requests go to `https://flarre-workflow-assurance.vercel.app/api/v1/*`. The API remains directly reachable at its own Vercel URL for health checks and OpenAPI docs. `VITE_*` variables are embedded at build time, so redeploy the frontend after changing them. No LLM key is configured in the hosted deployment; the semantic evaluator runs in its labelled offline heuristic mode. The hosted demo token is intentionally shipped to the browser and is not production authentication.

Both Vercel projects are connected to the `main` branch of the GitHub repository, so a push to `main` triggers a production deployment of each project from its configured root directory (`backend` or `frontend`).

Manual redeploy:

```powershell
cd backend
vercel deploy --prod --yes
cd ../frontend
vercel deploy --prod --yes
```

---

## What works

| Capability | Status | Where |
|---|---|---|
| Simulated four-agent claims workflow plus human authorization and reconciliation | Implemented | `backend/app/simulator/scenarios.py` |
| Structured event ingestion with validation and idempotency | Implemented | `backend/app/api/events.py`, `backend/app/services/ingestion.py` |
| PostgreSQL persistence with Alembic migration | Implemented | `backend/alembic/versions/` |
| End-to-end timeline reconstruction with late-arrival ordering | Implemented | `backend/app/services/views.py`, `frontend/src/components/Timeline.tsx` |
| Seven deterministic business-rule checks | Implemented | `backend/app/assurance/checks.py` |
| LLM semantic evaluator with schema, grounding, confidence and abstention | Implemented; LLM path contract-tested, offline heuristic used by default without a key | `backend/app/assurance/semantic.py` |
| Evidence-linked findings with severity, attribution, impact and next action | Implemented | `backend/app/services/assurance.py` |
| Human review: acknowledge, escalate, resolve, dismiss, reopen, notes | Implemented | `backend/app/api/findings.py`, `frontend/src/pages/FindingDetailPage.tsx` |
| Append-only, hash-chained audit trail and JSON investigation export | Implemented | `backend/app/audit.py`, `backend/app/services/views.py` |
| Labelled evaluation dataset and metrics script | Implemented | `backend/scripts/run_evaluation.py` |
| End-to-end browser walkthrough and presentation screenshots | Implemented | `frontend/scripts/e2e_demo.mjs` |

**Not implemented (deliberately):** live carrier integrations, production SSO/RBAC, configurable policy authoring UI, asynchronous workers/queues, multi-region deployment, autonomous claim or payment actions.

---

## Demo scenarios

| Code | Scenario | What it proves | Observed result after evaluation |
|---|---|---|---|
| A | Clean collision claim | Happy path; all stages, evidence, approval and reconciliation are valid | 8 of 8 checks pass. Workflow **Verified**. |
| B | Missing mandatory police report | Every agent reports success but the theft packet is incomplete | 1 deterministic finding at **Document extraction**. **Action required**. |
| C | Conflicting incident accounts | All seven deterministic checks pass; the insured says the car was parked, the repair shop says a driver reversed into a bollard | 1 semantic finding. **Action required**. |
| D | Broken approval and coverage controls | Validation skipped, $27,500 recommended against a $25,000 limit, no human approval, payout held | 5 deterministic findings. **Action required**. |

After resolving the Scenario C finding, the workflow becomes **Closed with exceptions**, not Verified. It stays in the verified-completion denominator and out of the numerator. That distinction is intentional.

---

## Architecture

```mermaid
flowchart LR
    subgraph Client["React + TypeScript console"]
        UI["Overview / Workflows\nFindings / Review / Audit"]
    end

    subgraph API["FastAPI monolith"]
        ING["Ingestion API\n/events, /events/batch"]
        SIM["Scenario simulator"]
        ENG["Assurance engine\n7 deterministic checks first"]
        SEM["Semantic evaluator\nLLM adapter or labelled heuristic"]
        REV["Review service"]
        AUD["Audit service\nSHA-256 hash chain"]
    end

    DB[("PostgreSQL 16")]
    LLM["OpenAI-compatible LLM\n(optional)"]

    UI -->|"REST /api/v1"| API
    SIM --> ING
    ING --> DB
    SIM --> ENG
    ENG --> DB
    ENG --> SEM
    SEM -.->|"only when configured"| LLM
    UI --> REV
    REV --> DB
    REV --> AUD
    ENG --> AUD
    ING --> AUD
    AUD --> DB
```

One deployable backend, one database, one static frontend build. There are no microservices or queues. Evaluation and simulation run synchronously in the request because the demo dataset is small (13 events, 8 checks). The code keeps the rule engine and semantic evaluator as pure modules so they can move behind a worker later without rewriting the logic. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for schema, trade-offs, and security notes.

### Repository layout

```text
flarre-workflow-assurance/
  backend/                  FastAPI app, SQLAlchemy models, Alembic, pytest, evaluation script
  frontend/                 React + TypeScript + Tailwind console and Playwright walkthrough
  docs/                     PRD, architecture, research, evaluation, demo script, interview prep
  presentation/             Generated PowerPoint, PDF, and real UI screenshots
  scripts/                  setup.ps1, dev.ps1, reset_demo.ps1
  docker-compose.yml        PostgreSQL 16 on port 5433
  .env.example              Configuration template
```

---

## Quick start (Windows PowerShell)

Prerequisites: **Docker Desktop**, **Python 3.11+**, **Node.js 20+** (built and tested with Python 3.11.0 and Node 22.19.0).

```powershell
./scripts/setup.ps1      # starts PostgreSQL, installs dependencies, migrates, seeds, builds, tests
./scripts/dev.ps1        # serves the app at http://127.0.0.1:8000
```

Open **http://127.0.0.1:8000** for the console and **http://127.0.0.1:8000/docs** for the API reference.

For frontend hot reload, use `./scripts/dev.ps1 -DevServer`: FastAPI runs on `:8000`, Vite runs on `http://127.0.0.1:5173` and proxies `/api`.

### Manual commands (any OS)

```bash
cp .env.example .env
docker compose up -d db

cd backend
python -m venv .venv
# Windows: .venv\Scripts\python.exe   |   macOS/Linux: .venv/bin/python
pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m app.seed

cd ../frontend
npm install
npm run build

cd ../backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Reset the demo

```powershell
./scripts/reset_demo.ps1
```

This drops and recreates the local `public` schema, reruns migrations, and reseeds the demo tenant. It destroys local demo data only.

---

## Environment variables

Copy `.env.example` to `.env`. Defaults work with `docker-compose.yml` without changes.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://flarre:flarre@127.0.0.1:5433/flarre_assurance` | Application database |
| `TEST_DATABASE_URL` | `.../flarre_assurance_test` | pytest database |
| `DEMO_API_TOKEN` | `flarre-demo-2026` | Shared token required in `X-Demo-Token` for `/api/v1/*` |
| `DEFAULT_TENANT_SLUG` | `flarre-demo` | Seeded tenant; clients may send `X-Tenant-Id` |
| `SEMANTIC_EVALUATOR_MODE` | `auto` | `auto`, `llm`, or `heuristic` |
| `LLM_API_KEY` | empty | Key for an OpenAI-compatible chat completions endpoint |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | Base URL for the LLM adapter |
| `LLM_MODEL` | `gpt-4o-mini` | Model identifier |
| `SEMANTIC_CONFIDENCE_THRESHOLD` | `0.75` | Below this the semantic check abstains |
| `VITE_DEMO_TOKEN` | `flarre-demo-2026` | Token baked into the frontend build; must match `DEMO_API_TOKEN` |
| `VITE_API_BASE` | `/api/v1` | Optional API base for a separately hosted frontend |

The `.env` file is gitignored. No key is hardcoded.

### About the semantic evaluator

The semantic check is the only check that interprets narrative meaning. It supports two paths:

1. **LLM adapter.** When `LLM_API_KEY` is set and mode is `auto` or `llm`, the backend calls an OpenAI-compatible chat completions endpoint with `response_format={"type":"json_object"}`. The output is parsed into a strict schema, every citation must match an evidence ID supplied in the prompt, confidence must clear the threshold, and a failing verdict needs an explicit conflict pair. Any schema error, unknown citation, timeout, low confidence or missing key results in `unable_to_evaluate` and a human-review finding, never a pass.
2. **Offline demo heuristic.** With no key and mode `auto`, a transparent phrase-level comparator checks for parked/unattended versus driver-operated accounts. It is labelled **“Offline demo heuristic / not calibrated”** in the API, UI, finding record, and evaluation. It exists so the hackathon demo reproduces without secrets. It is not an LLM and does not generalise.

No LLM key was available in the build environment, so the screenshots and evaluation use the offline heuristic. The LLM contract is covered by 18 semantic tests with injected responses (grounded fail/pass, hallucinated citation rejected, low confidence abstention, schema failure, timeout, prompt-injection handling, and forced abstention). A live provider call was **not** executed here; validate model quality on independently labelled partner documents before relying on it. To try it:

```powershell
# In .env: set LLM_API_KEY, optionally LLM_MODEL / LLM_BASE_URL
# Then restart the API. The UI sidebar and evaluation records show "LLM / <model>".
```

The LLM never authorizes a claim, denial, settlement, or payment. It can only produce an observation that creates or clears a semantic finding for human review.

---

## Run the demo in five minutes

Open http://127.0.0.1:8000 after `./scripts/dev.ps1`. The full script with timings and interview talking points is in [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

1. **Overview.** From a clean reset there are no workflows yet, so verified completion rate is shown as a dash. That is honest: no evaluated claims exist. Explain the verified completion rate and its denominator.
2. **Run Scenario C first** (or A, then B, then C). The simulator creates a fresh claim, emits 13 structured events through the ingestion service, and evaluates them. Scenario C shows **7 passed · 1 failed**: all deterministic controls pass, but the semantic check found conflicting incident accounts.
3. **Inspect the finding.** Open “Inspect finding, evidence and review”. Show the two verbatim evidence excerpts, the evaluator confidence and limitation, earliest evidenced failure point, potential downstream impact, and policy version.
4. **Resolve as Maya Chen.** Type a review note and click **Resolve finding**. The finding becomes Resolved; the workflow becomes **Closed with exceptions**, not Verified. The audit trail records reviewer, timestamp, previous/new status, and note.
5. **Run Scenario B and D.** Show a deterministic missing-document failure and five compounding control failures (including $27,500 against a $25,000 limit and no human authorization).
6. **Open Review queue and Audit trail.** Show the active queue and click **Verify integrity** to recompute the SHA-256 chain.

To replay the exact browser walkthrough used to generate screenshots (server must be running and database reset first):

```powershell
./scripts/reset_demo.ps1
# Restart the API if it was already running, then:
cd frontend
node scripts/e2e_demo.mjs
```

The script executes 14 UI checks, fails on console errors, verifies mobile overflow, and writes screenshots to `presentation/screenshots/` and `docs/screenshots/`.

---

## API summary

All `/api/v1/*` routes require `X-Demo-Token`. Review actions additionally require `X-Reviewer-Id` (`maya.chen` or `priya.nair`). Interactive OpenAPI docs: `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness and database check (no auth) |
| `GET` | `/api/v1/meta` | Tenant, reviewers, scenarios, policy, evaluator mode |
| `GET` | `/api/v1/overview` | Metrics, severity counts, recent workflows |
| `POST` | `/api/v1/simulations` | Run a demo scenario end-to-end (`{"scenario_code":"A"}`) |
| `POST` | `/api/v1/workflows` | Register an external workflow before ingesting events |
| `POST` | `/api/v1/events` | Ingest one event; idempotent by `(tenant_id, event_id)` |
| `POST` | `/api/v1/events/batch` | Ingest a batch atomically |
| `GET` | `/api/v1/workflows` | List workflows, filter by status/search |
| `GET` | `/api/v1/workflows/{id}` | Summary, checks, findings, configured policy |
| `GET` | `/api/v1/workflows/{id}/timeline` | Events ordered by source event time |
| `POST` | `/api/v1/workflows/{id}/evaluate` | Evaluate with active policy; `force=true` only after active findings are closed |
| `GET` | `/api/v1/workflows/{id}/report` | Evidence-linked investigation and audit report as JSON |
| `GET` | `/api/v1/findings` | Filter by `status` (`active` or specific), `severity`, `workflow_id` |
| `GET` | `/api/v1/findings/{id}` | Finding, evidence snapshots, attribution, impact, review history |
| `POST` | `/api/v1/findings/{id}/review` | `acknowledge`, `escalate`, `resolve`, `dismiss`, `reopen`, `add_note` |
| `GET` | `/api/v1/audit` | Audit records newest first; filter by `workflow_id` / `finding_id` |
| `GET` | `/api/v1/audit/verify` | Recompute the full tenant hash chain |
| `GET` | `/api/v1/policies` | Active policy and configured checks with parameters |

Example event ingestion flow:

```powershell
$headers = @{ "X-Demo-Token" = "flarre-demo-2026" }
$body = @{
  workflow_id = "CLM-2026-0001"
  title = "External test claim (synthetic)"
  claim = @{ claimant_name = "Test Claimant"; loss_type = "collision"; synthetic = $true }
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/workflows -Headers $headers -ContentType "application/json" -Body $body
```

Event fields: `event_id`, `tenant_id`, `workflow_id` (external reference), `event_type`, `event_time` (timezone required), `source_system`, `actor_id`, `actor_type`, `schema_version` (`1.0`), `execution_status`, `payload.stage` (or top-level `stage`), optional `input_refs`, `output_refs`, `evidence`, `error_details`. See `backend/app/schemas.py` for strict validation rules and `docs/PRD.md` for the full contract.

Duplicate policy: the first accepted event for `(tenant_id, event_id)` wins. Later submissions with the same ID are ignored and return `status: "duplicate"`; reusing an event ID on another workflow returns `409 event_id_conflict`.

---

## Tests and measured results

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\run_evaluation.py
```

**Backend tests: 52 passed.** Coverage includes ingestion, deduplication, duplicate-within-batch, atomic batch rejection, late-arrival ordering, schema and tenant validation, all eight checks across six scenarios, attribution, impact derivation, no-silent-pass on missing data, evaluator-error abstention, review transition rules, RBAC/demo-reviewer enforcement, tenant isolation, report export, verified-rate semantics, audit chain links, tamper detection, and all 18 semantic contract tests.

**UI walkthrough: 14 checks passed** in Edge via Playwright, with no console or page errors and no page-level horizontal overflow at 390px.

**Labelled synthetic evaluation** (`docs/evaluation-results.json`, 6 cases × 8 checks = 48 decision points):

| Metric | Result | Definition |
|---|---:|---|
| Precision | 1.0000 | 8 TP / (8 TP + 0 FP) |
| Recall | 1.0000 | 8 TP / (8 TP + 0 FN) |
| False-positive rate | 0.0000 | 0 FP / 40 non-failure decisions |
| Attribution accuracy | 1.0000 | 8/8 correct failure stage and source event |
| Evidence completeness | 1.0000 | 8/8 findings with resolvable evidence |
| Semantic abstention rate | 0.1667 | 1 abstention across 6 semantic checks (the intentionally under-evidenced case) |
| Workflow classification accuracy | 1.0000 | 6/6 verified vs exceptions |
| Unsafe passes | 0 | An expected abstention was never converted to pass |

**Read these numbers carefully.** The dataset is synthetic and was authored alongside the rules. Perfect scores demonstrate implementation consistency and guardrail behaviour, not real-world accuracy. The semantic result uses the offline phrase-level heuristic. Real precision, recall, investigation time, resolution time, reviewer utility and willingness to pay must be measured with a design partner. See [docs/EVALUATION.md](docs/EVALUATION.md).

---

## Key engineering decisions and trade-offs

- **Deterministic checks before semantic checks.** Settlement limits, mandatory documents, required stages, approvals and reconciliation are deterministic and reproducible. An LLM does not decide these. The semantic evaluator runs last and only for narrative consistency.
- **Abstention is a first-class outcome.** `pass`, `fail`, `unable_to_evaluate`, and `not_applicable` are distinct. Missing data, evaluator exceptions, ungrounded citations and low confidence never become passes; they create a medium-severity finding that requests evidence.
- **Findings are created for failed or uncertain checks.** Each finding snapshots evidence excerpts and event references, so the finding remains readable even if upstream event rendering changes.
- **Attribution is evidence-bound.** Deterministic rules point to the event that evidences the divergence. For semantic conflicts, the later of the two conflicting accounts is the earliest point at which the contradiction is evidenced, not the earlier statement. Missing-stage attribution without a skip/failure event is labelled `inferred_from_absence`.
- **Resolution does not equal verification.** A workflow is verified only when its latest evaluation has no findings. Human resolution moves it to `closed_with_exceptions`; it stays in the denominator of verified completion rate.
- **Append-only audit.** Every record hashes its canonical payload plus the previous record's hash. PostgreSQL triggers block `UPDATE` and `DELETE` on `audit_records`. Verification recomputes the chain and identifies the first broken record. This is tamper-evident, not tamper-proof against a database superuser.
- **Controlled demo authentication.** A shared token and two seeded reviewer identities are sufficient for a local hackathon demo and keep the code focused. They are not production authentication; production needs SSO/OIDC, per-tenant keys, least-privilege RBAC, rate limits and secret management.
- **Synchronous simulation/evaluation.** No queue, Celery, Redis, Temporal or microservices. At pilot scale, move evaluation to a worker triggered after ingestion commits; the pure engine already accepts plain event dictionaries.

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Deliverables

| Deliverable | Location |
|---|---|
| Live web console | https://flarre-workflow-assurance.vercel.app |
| Live API | https://flarre-workflow-assurance-api.vercel.app |
| GitHub repository | https://github.com/chandhu2k3/flarre-workflow-assurance |
| Working frontend, backend, migration, seed, simulator, engine | This repository |
| PRD aligned to the implemented MVP | [docs/PRD.md](docs/PRD.md) |
| Research, competitor teardown, positioning, GTM | [docs/RESEARCH_AND_POSITIONING.md](docs/RESEARCH_AND_POSITIONING.md) |
| Architecture, data model, API, AI guardrails | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Evaluation method and measured results | [docs/EVALUATION.md](docs/EVALUATION.md), [docs/evaluation-results.json](docs/evaluation-results.json) |
| Reproducible demo script | [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) |
| Interview defence notes | [docs/INTERVIEW_PREP.md](docs/INTERVIEW_PREP.md) |
| Presentation (16 slides) | [presentation/Flarre_Workflow_Assurance_Presentation.pptx](presentation/Flarre_Workflow_Assurance_Presentation.pptx) and PDF |
| Real product screenshots | [presentation/screenshots/](presentation/screenshots/) |

---

## Limitations and next validation steps

This is a credible prototype, not a production claims-control system.

- No design-partner interviews or carrier workflow data were available. Pain, buyer, budget and willingness to pay remain hypotheses.
- Flarre already markets **Workflow Intelligence**, deterministic rule execution, auditability and an Insurance Knowledge Graph. The proposal must be validated with Flarre as an incremental **independent outcome-verification layer**, not assumed to be a gap. See the research memo.
- Rules are illustrative and use one linear seven-stage template. Real claims handling branches by loss type, jurisdiction, severity and carrier policy.
- The offline semantic heuristic only recognises two phrase families. The LLM path needs evaluation on independently labelled real documents, prompt-injection testing, latency/cost measurement and confidence calibration (its confidence is not a probability).
- Auth is a shared demo token; there is no production RBAC, SSO, encryption-at-rest setup, PII redaction pipeline, retention policy or deployment hardening.
- Investigation-time and resolution-time improvements are not measured. A pilot should time reviewers with and without the evidence and attribution views.
- Evidence export is JSON only; no PDF or signed report package.

The next step is **not** more features. It is five to eight discovery interviews with claims operations, claims controls, and AI platform leaders at carriers or Flarre, followed by a scoped pilot with one representative claims workflow and independently labelled outcomes.
