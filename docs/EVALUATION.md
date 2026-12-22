# Evaluation: Method, Results and Limits

**Script:** `backend/scripts/run_evaluation.py`  
**Dataset definition:** `backend/app/evaluation/dataset.py`  
**Raw output:** `docs/evaluation-results.json`  
**Reproduce:** from `backend/`, run `.venv\Scripts\python.exe scripts\run_evaluation.py` (no database or API key required).

---

## 1. What is measured

The evaluation runs the full assurance engine (`app.assurance.engine.evaluate_events`) over six synthetic claims scenarios and compares each of eight check verdicts with an authored label. It also compares the attribution stage and source event for every labelled failure.

| Case | Scenario | Purpose | Labelled failures |
|---|---|---|---:|
| EV-01 | A — clean collision claim | All controls pass, no findings | 0 |
| EV-02 | B — missing police report | Deterministic evidence failure while every agent reports success | 1 |
| EV-03 | C — conflicting incident accounts | Semantic failure while deterministic controls pass | 1 |
| EV-04 | D — broken controls | Skipped validation, over-limit settlement, missing approval, failed reconciliation | 5 |
| EV-05 | E — stages out of order | Policy validation completes before document extraction | 1 |
| EV-06 | F — no usable narratives | Semantic check must abstain, not pass | 0 (1 expected abstention) |

**Decision points:** 6 cases × 8 checks = **48**.  
**Labelled true failures:** **8**.  
**Expected abstentions:** **1** (EV-06, semantic check).

The semantic check uses the offline phrase-level heuristic in this script so results are reproducible without a key. That limitation is part of the result.

---

## 2. Definitions

| Metric | Definition used in the script |
|---|---|
| **Positive detection** | A check returning verdict `fail`. |
| **True positive (TP)** | Labelled `fail`, engine returned `fail`. |
| **False positive (FP)** | Labelled non-failure (`pass` or expected `unable_to_evaluate`), engine returned `fail`. |
| **False negative (FN)** | Labelled `fail`, engine did not return `fail`. |
| **True negative (TN)** | Labelled non-failure, engine did not return `fail`. |
| **Precision** | TP / (TP + FP). |
| **Recall** | TP / (TP + FN). |
| **False-positive rate** | FP / (FP + TN), where negatives are non-failure decision points. |
| **Attribution accuracy** | Among TP findings: share whose attribution stage **and** source event match the label. For Scenario C, the label is the later conflicting account (document extraction, event 04), because the contradiction is only evidenced once both accounts exist. |
| **Evidence completeness** | Among TP findings: share with at least one evidence reference and every reference resolving to evidence in the source workflow. |
| **Abstention rate** | Semantic checks returning `unable_to_evaluate` / semantic checks run. Overall check abstention rate is also recorded. |
| **Unsafe pass** | A case labelled `unable_to_evaluate` that the engine returned as `pass`. Target zero. |
| **Workflow classification accuracy** | Verified if no finding; otherwise action required. Compared with case label. |
| **Semantic verdict accuracy** | Exact match of pass/fail/unable across the six semantic checks. |

---

## 3. Results

Observed on 22 December 2026:

| Metric | Result | Counts |
|---|---:|---|
| Decision points | 48 | 6 cases × 8 checks |
| True failures | 8 | — |
| Predicted failures | 8 | — |
| True positives | 8 | — |
| False positives | 0 | — |
| False negatives | 0 | — |
| True negatives | 40 | Includes the expected abstention |
| Precision | **1.0000** | 8 / 8 |
| Recall | **1.0000** | 8 / 8 |
| F1 | 1.0000 | — |
| False-positive rate | **0.0000** | 0 / 40 |
| False-negative rate | 0.0000 | 0 / 8 |
| Attribution accuracy | **1.0000** | 8 / 8 |
| Evidence completeness | **1.0000** | 8 / 8 |
| Observed abstentions | 1 | Expected: 1 |
| Abstention rate, semantic checks | **0.1667** | 1 / 6 |
| Abstention rate, all checks | 0.0208 | 1 / 48 |
| Semantic verdict accuracy | 1.0000 | 6 / 6 |
| Workflow classification accuracy | 1.0000 | 6 / 6 |
| Unsafe passes | 0 | — |
| Unexpected abstentions | 0 | — |

### Failure-level attribution and evidence

| Case | Check | Expected attribution | Observed event | Evidence references resolve |
|---|---|---|---|---|
| EV-02 | `required_documents` | document_extraction, event 04 | document_extraction, `evt-EV02-04` | Yes |
| EV-03 | `semantic_incident_consistency` | document_extraction, event 04 | document_extraction, `evt-EV03-04` | Yes (2 excerpts) |
| EV-04 | `required_stages_completed` | policy_validation, event 06 | policy_validation, `evt-EV04-06` | Yes |
| EV-04 | `policy_validation_completed` | policy_validation, event 06 | policy_validation, `evt-EV04-06` | Yes |
| EV-04 | `settlement_within_authority` | settlement_recommendation, event 10 | settlement_recommendation, `evt-EV04-10` | Yes |
| EV-04 | `human_authorization_present` | human_authorization, event 11 | human_authorization, `evt-EV04-11` | Yes |
| EV-04 | `reconciliation_completed` | reconciliation, event 11 | reconciliation, `evt-EV04-11` | Yes |
| EV-05 | `stage_sequence_valid` | policy_validation, event 06 | policy_validation, `evt-EV05-06` | Yes |

In EV-04, the `human_authorization_present` finding is attributed to stage `human_authorization` but its source evidence event is the later reconciliation event (11). That event is the earliest evidence that the workflow passed the approval gate without an authorization. The reason is stored on the finding, so a reviewer sees why the source event's own stage is reconciliation.

---

## 4. Interpretation: what these numbers do and do not mean

### They show

- The deterministic rules implement the authored specifications consistently.
- Evidence references on failures resolve to real source evidence.
- Attribution points to the designed earliest divergence, including the semantic "later account" rule.
- The semantic path abstains on the under-evidenced case instead of passing it.
- Engine behaviour is reproducible without an API key or database.

### They do not show

- **Real-world accuracy.** All cases are synthetic and were written by the same person who wrote the rules. This is a self-consistency test, not an independent validation.
- **LLM quality.** The semantic checks use the offline phrase-level heuristic. No live LLM call was made in the build environment. The LLM contract is covered by unit tests with injected responses, not by measured model accuracy on real narratives.
- **Representative false-positive rate.** Decision-point negatives are not a realistic volume or distribution of clean claims. A real pilot must include many clean, varied claims and reviewer adjudication of every finding.
- **Operational value.** Time to investigate, time to resolve, reviewer action rate, reviewer agreement, alert fatigue and willingness to pay require human study. They are not measured here.
- **Fraud or claims-decision accuracy.** The system does not decide fraud or claims outcomes. A semantic inconsistency finding is not a fraud determination.

### Threats to validity

| Threat | Effect | Mitigation before citing externally |
|---|---|---|
| Author-labelled data | Inflates agreement | Independent domain reviewers label expected check outcomes and evidence references |
| Small dataset (6 cases, 48 points) | Wide uncertainty; no per-segment slicing | Expand to representative clean and failing cases, including duplicates, delayed events, retries, branching claims |
| Heuristic semantic check | Not a test of LLM reasoning | Run live LLM evaluation against labelled real narratives; compare models and prompts |
| Same rule author | Shared blind spots | Review policy rules with claims controls/compliance staff |
| Synthetic documents | Simpler than real packets | Use partner-approved redacted claims; test OCR noise, conflicting dates, amendments, scanned pages |
| Scenario structure | Simulated event order may not reflect carrier systems | Instrument a pilot adapter and compare timelines with source systems |

---

## 5. Regression use

Run the script whenever a rule, prompt, model, template, policy or simulator changes. Treat the following as regression failures:

- any expected failure missed (recall drops),
- any new false positive,
- any unsafe pass (expected abstention returned as pass),
- attribution stage or source-event drift without an intentional policy/template change,
- any evidence reference that fails to resolve.

For LLM changes, add a separately versioned real-document evaluation set and report precision, recall, abstention and unsafe-pass rate per model/prompt version. Do not tune the threshold on the same cases used for final reporting.

---

## 6. Product metrics to collect in a pilot

These require instrumentation with real users and are intentionally not filled with invented numbers.

| Metric | How to collect |
|---|---|
| Time to investigate | Timestamp finding creation and each reviewer action; compare with current manual workflow baseline |
| Resolution time | Time from first reviewer action to resolved/dismissed, excluding time waiting on external evidence |
| Reviewer action rate | Findings with a meaningful review action (acknowledge/escalate/resolve/dismiss/note) / findings presented |
| Reviewer disagreement / dismissal rate | Dismissed findings / reviewed findings, by check and severity — proxy for false-positive burden |
| Evidence usefulness | Short reviewer rating: was the cited evidence sufficient to decide? |
| Verified completion rate | Numerator/denominator defined on Overview; agree eligibility with design partner |
| Audit completeness | Share of findings/action records with required actor, timestamp, policy version, evidence and notes |
| Semantic abstention rate | Abstentions / semantic checks; high rates may indicate an evidence-capture or threshold problem, not a model win |

---

## 7. Reproducibility notes

- All scenario timestamps in the evaluation are fixed to 20 December 2026, 09:00 UTC; run tags are stable case IDs, so evidence IDs and event references are stable.
- The heuristic has no randomness.
- The output JSON includes every check outcome, expected and actual verdict, attribution values and evidence references for independent inspection.
- `docs/evaluation-results.json` is generated output from the script, not hand-edited.
