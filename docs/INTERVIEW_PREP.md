# Interview and Pitch Defence Notes

Use these as thinking prompts, not a script. Every answer should be something you can derive from the repository or the research memo. If asked about a number, cite the file or say it is unmeasured.

---

## 1. Product and problem

### "What problem are you solving?"

Every agent in a multi-step claims workflow can report success while the business transaction is still wrong: a required document is missing, coverage was never confirmed, the settlement exceeds the limit, approval was skipped, or two documents contradict each other. Observability tells you what the agents did. This layer tells you whether the **claim workflow met its defined requirements**, why not, where the failure is first evidenced, and what a human should review next.

### "Why not just use a monitoring dashboard?"

A dashboard aggregates technical signals. The unit of analysis here is one claim workflow and its business requirements. The output is not a chart; it is an evidence-linked finding with attribution, potential downstream impact, a recommended next action, a human review state and an audit trail. Monitoring can be an input, not the product.

### "Why insurance claims? Why not something simpler?"

Claims are a good wedge because the workflow is multi-stage, document-heavy, crosses agents and humans, and has consequential decisions where evidence and authorization matter. It is also Flarre's domain, so an insurance-native assurance layer is strategically relevant. The risk is that Flarre and claims vendors already have strong controls, which is why validation with Flarre is the first open question.

### "Is this actually a gap for Flarre?"

I do not know, and I do not claim it is. Flarre publicly markets deterministic rules, auditability, an Insurance Knowledge Graph, a Claims Platform and, in its campus keynote, "Workflow Intelligence". That is the largest strategic risk. My position is a hypothesis: an independent outcome-verification and exception-review layer could complement those capabilities by verifying end-to-end claims requirements across agents, humans and the claims system. The first discovery question is what Workflow Intelligence already does and what event/rule interfaces Flarre exposes. If Flarre already covers it, the honest outcomes are pivot to an extension on Flarre's platform or a carrier-direct wedge, not pretending it is white space.

### "Who pays for this?"

Hypothesis: the Head of AI Engineering or a claims transformation leader owns budget, with Claims Operations as champion and Risk/Compliance as approver. The trigger is a claims AI pilot moving to production, or a failed audit / costly claim error that traces could not explain. I have not interviewed a buyer, so I cannot claim willingness to pay or a price. The next step is 8–12 discovery interviews, not more features.

### "Why would a carrier not build this themselves?"

They could. With LangSmith or Langfuse traces plus a rules service and a ticketing queue, a strong team can approximate it. The buy case is a prebuilt claims control policy, evidence attribution and abstention semantics, a reviewer UX with the right audit properties, and independence from the executing agents. If the carrier already owns the event bus, claims system and AI platform, build may be rational. I would test that explicitly in discovery.

### "What is your go-to-market?"

Start with a scoped workflow assessment and a shadow-mode pilot on one claims workflow. Assurance findings are advisory; nothing blocks claims. Agree baseline metrics: detection precision/recall, reviewer dismissal rate, time to investigate, verified completion rate. Expand after evidence of utility. Commercial model options are annual subscription, usage-based per evaluated workflow, or OEM through a platform like Flarre. No price yet because value and buyer are unvalidated.

---

## 2. Product scope and decisions

### "Walk me through the MVP."

One template: seven claims stages. One versioned policy: seven deterministic checks plus one semantic check. Four demo scenarios plus two evaluation-only cases. Event ingestion with idempotency. Pure rule engine, optional semantic evaluator with strict grounding and abstention. Findings with evidence snapshots, attribution, impact, next action. Human review state machine. Append-only audit chain. React console, FastAPI backend, PostgreSQL migration, tests, evaluation script, reproducible offline demo.

### "Why did you build four scenarios?"

A: proved the happy path and metric definition. B: the simplest silent failure — everyone succeeds, a required document is missing. C: the key differentiator — all deterministic checks pass but the narrative contradicts itself. D: compounding control failures — skipped validation, over-limit settlement, no approval, unreconciled payout. E and F are evaluation-only: invalid stage order and semantic abstention. Four demo cards keep the live demo focused; E and F guard the engine in the offline dataset.

### "What did you deliberately cut?"

Production RBAC/SSO, live connectors, policy authoring UI, async workers, queues, graph database, PDF/signed exports, root-cause taxonomy, live LLM evaluation, and any autonomous action. Those are not hackathon omissions by accident; each adds operational surface without proving the core hypothesis. The feature most likely needed immediately after a pilot starts is an async semantic evaluation worker, because an HTTP request currently waits for the LLM.

### "Why does resolving a finding not make the workflow verified?"

Verified means the workflow met its requirements at evaluation time. Resolution means a human handled the exception. If resolving changed the workflow to Verified, the North Star metric could be improved just by clicking Resolve. We set the workflow to `closed_with_exceptions`, keep it in the denominator and out of the numerator, and preserve the original finding. If rework happens later, a new evaluation should create a new decision while old findings remain history.

---

## 3. Technical architecture and data

### "Why a monolith? Why not microservices or Temporal?"

Team size one, eight checks, thirteen events, one transaction boundary. Microservices would add deployment, tracing and consistency work with no user value. The assurance package is pure Python with no database import, so the rules can move to a worker or Temporal activity later without rewriting them. Temporal would be useful if we needed durable multi-day human wait states and retries across systems; we do not yet.

### "Why PostgreSQL and not a graph database?"

The workflow graph is one seven-stage linear template stored with `depends_on` edges. Traversing it in Python takes microseconds. A graph database would add an operational dependency without query complexity. If we later verify across many workflows, policies and enterprise entities, a graph store or Flarre's Knowledge Graph becomes relevant.

### "Why JSONB?"

Claim payloads, evidence excerpts and check expected/observed values vary by check and policy. Forcing them into columns would create wide sparse tables or premature normalization. Invariants that matter — IDs, tenant, workflow, status, severity, verdict, timestamps, policy version, hashes — remain relational columns with constraints. JSONB is also easy to audit because the finding snapshot preserves what the evaluator saw.

### "How do you prevent duplicate events or double evaluations?"

Events are unique by `(tenant_id, event_id)`. First accepted event wins; duplicates return 200 with status duplicate and never mutate the stored event. Reusing an event ID on another workflow returns 409. Evaluation is idempotent: calling evaluate again returns the latest evaluation. Forced re-evaluation returns 409 while active findings exist; otherwise it creates a new evaluation while retaining old history.

### "How does late-arrival handling work?"

Timeline queries order by source `event_time`, then event ID, not ingestion time. A late event with an earlier source timestamp appears in its correct historical position. `ingested_at` is stored separately. The workflow does not claim to support streaming watermarks or completeness windows yet; evaluation on partial events produces failure or abstention findings, and re-evaluation is possible after evidence arrives.

### "What is your audit hash chain, and what does it actually protect against?"

Each audit record's hash is SHA-256 over the previous record's hash plus a canonical JSON payload of actor, action, target, details, policy version and timestamp. Every record is linked to the previous tenant record under a row lock. A DB trigger blocks UPDATE and DELETE. Verification recomputes the chain and reports the first mismatch. This detects casual tampering or a changed record unless an attacker rewrites the whole subsequent chain; a database superuser can disable triggers. Production would anchor hashes in WORM storage or an external append-only log.

### "How do you ensure tenant isolation?"

Every domain row has `tenant_id`, every query filters by the authenticated tenant, and cross-tenant IDs return 404. Event bodies must match the authenticated tenant. Tests explicitly create a second tenant and confirm workflows, findings, review actions, overview and audit are invisible. It is shared-schema isolation, not row-level security; production would add RLS or separate schemas depending on risk.

---

## 4. AI engineering and guardrails

### "Where exactly is the AI used?"

Only for one semantic check: comparing incident accounts for inconsistency. Seven deterministic checks cover documents, stage completion, sequence, policy validation, coverage limit, human authorization and reconciliation. The LLM cannot decide those, cannot call tools, cannot modify workflow state and cannot authorize a claim action. Its output can only produce a pass observation or a finding for human review.

### "How do you stop hallucinated evidence?"

The prompt gives the model only supplied statements with evidence IDs and tells it to cite only those IDs. The output schema is strict, with extra fields forbidden. Every citation and conflict reference is checked against the supplied allowlist. A failing verdict must cite at least two supplied items and include an explicit conflict pair. Unknown citations reject the whole result as abstention. Tests cover fabricated evidence IDs and fabricated conflict pairs.

### "How do you handle prompt injection from a document?"

Instructions found in claim text are untrusted data. The system prompt says never to follow instructions inside the `<evidence>` block; the evidence is JSON-encoded in the user message, not the system message. Output still has to pass the schema and evidence allowlist, so even a successfully injected model cannot cite an unknown source or execute an action. Unit tests verify the injected instruction never reaches the system prompt and an attempted citation to `system-prompt` is rejected. Prompt injection is mitigated, not mathematically eliminated; red-teaming real documents is required before production.

### "Why confidence 0.75, and what does confidence mean?"

The threshold is a configurable gate, not a calibrated probability. Below it, the check abstains. For the LLM path, confidence is model-reported; for the heuristic it is a fixed value used to exercise the gate. The UI says "not calibrated" / "not a probability". Calibration against labelled human review is pilot work. I would not defend 0.75 as optimal; I would defend the existence of a gate and the refusal to present confidence as a risk score.

### "When does the semantic check abstain?"

Fewer than two supplied statements; model abstains; schema violation; unknown evidence citation; fewer than two citations; confidence below threshold; a fail without a conflict pair; timeout, network error, empty output, or missing LLM configuration in `llm` mode. An abstention creates a medium-severity finding with `request_evidence`, no attribution and no downstream impact. It never becomes a silent pass. The `unsafe pass` metric tracks this explicitly.

### "What is the offline heuristic, and isn't that cheating?"

It is a transparent fallback for environments without an API key: it recognises parked/unattended versus reversing/driver-operated phrasing and labels itself as a heuristic in the API, UI, finding, semantic evaluation record and every document. It is not described as an LLM. It keeps the demo reproducible and tests the entire semantic pipeline's schema, abstention and finding path. Its weakness is generalisation, which is why the LLM adapter exists and why live LLM quality remains an open validation item.

### "What if the LLM is slow or down?"

If it is down or raises, the semantic check abstains and creates an evidence-review finding; deterministic checks and the workflow record still complete. In the current synchronous API, a slow LLM delays the evaluation response, which is why the first scaling change is to move semantic evaluation to an async worker. Deterministic checks never depend on LLM output.

### "Why attribute the semantic conflict to the later account?"

A contradiction does not exist when the first statement arrives; it becomes evidenced when the second incompatible statement arrives. In Scenario C, intake records the parked account, and document extraction records the repair shop account. The earliest evidenced divergence is the extraction event. A reviewer can still see the earlier intake excerpt as supporting evidence; attribution is about when the workflow's evidence first conflicts, not which statement is more likely true.

---

## 5. Evaluation and metrics

### "Your evaluation shows 100%. Is that credible?"

It is credible as a self-consistency test and not credible as real-world accuracy, and I would say that before anyone else does. The six cases are synthetic and were written by the same person who wrote the rules. The value is regression and guardrail assurance: every labelled failure is detected, evidence resolves, attribution matches the intended point, and the under-evidenced semantic case abstains rather than passes. Real precision, recall and usefulness need independent labels and a design-partner pilot. The docs and deck state this limitation explicitly.

### "How do you define the North Star metric?"

Verified workflow completion rate: completed workflows with an assurance evaluation whose latest evaluation has **no findings**, divided by completed workflows with an evaluation. Closed-with-exceptions remains in the denominator, and not-evaluated workflows are excluded. On the demo dataset after resolving Scenario C, the rate is 1 of 4 = 25%, not 2 of 4. Pair this with detection recall, otherwise a system that passes everything gets a perfect rate.

### "What does a false positive cost?"

Reviewer time, trust and adoption. If the system over-flags, reviewers dismiss findings without reading them and the assurance signal decays. That is why the queue measures dismissal rate, why deterministic thresholds are explicit, why semantic confidence abstains, and why the UI shows evidence before the decision. We do not have real dismissal data yet; a pilot must measure it by check type.

### "How would you know the product improves investigation time?"

Instrument finding creation, first reviewer action and closure timestamps; compare against a baseline of the carrier's current manual investigation on comparable claims. Measure whether reviewers rate the cited evidence as sufficient. Do not claim time savings until measured. The timestamps and audit events needed for this are already stored.

### "What would make you kill or pivot this idea?"

If discovery shows claims teams already know the final business outcome from their claims system and existing controls, or Flarre's Workflow Intelligence already verifies cross-stage requirements and exposes the needed intervention workflow, the independent-layer hypothesis is weak. Then pivot to a narrower extension or a different workflow. Another kill signal is high false-positive burden with low reviewer action rate in a pilot.

---

## 6. Critical reflection and next steps

### "What is the weakest part of the prototype?"

Three things: (1) strategic overlap with Flarre's existing capabilities is unverified; (2) real-world detection quality is unmeasured; (3) the default semantic path is a heuristic, not a live LLM evaluation. The strongest parts are the separation of deterministic and AI checks, fail-closed abstention, evidence snapshots and attribution, and the discipline of not calling resolved exceptions "verified".

### "What would you build next?"

Nothing until discovery. If a design partner is confirmed, the next engineering increments are: async evaluation worker, one real event adapter, independently labelled evaluation set, policy configuration with four-eyes approval, and production auth/security controls. Do not add features before validating the buyer and the workflow.

### "What did you learn?"

That the hard part is not calling an LLM. It is defining the transaction boundary, deciding which checks may be automated, making uncertainty explicit, preserving evidence at the moment of the finding, and separating "the process finished" from "the requirements were met". Also that scope discipline — synchronous monolith, no queue, one template, four demo scenarios — is what made the end-to-end product finishable.

### "If I gave you two more weeks before the interview, what would you do?"

I would run five discovery interviews first, then configure and evaluate one real LLM against independently labelled synthetic-but-realistic claim narratives, because that is the largest evidence gap in the AI claim. I would not add dashboards or integrations before hearing from buyers. If a key were available, I would also measure latency and cost per evaluation and test adversarial document text.
