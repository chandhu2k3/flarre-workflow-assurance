# Demo Script

**Target:** 5–6 minutes live, with a 2-minute version below.  
**Starting state:** Reset database, fresh server, Overview open at http://127.0.0.1:8000.

```powershell
./scripts/reset_demo.ps1
./scripts/dev.ps1
```

Screenshots from this flow are in `presentation/screenshots/`.

---

## Before you start

- Check http://127.0.0.1:8000/health returns `status: ok` and `database: ok`.
- Confirm the sidebar shows **Synthetic data only** and says whether the semantic evaluator is **Offline demo heuristic** or **LLM / model**.
- Know which story you are telling: *every agent can succeed while the workflow still fails its business requirements.*
- Do not claim the prototype uses a live LLM unless `LLM_API_KEY` is configured and the sidebar shows the LLM label.
- If you have only two minutes, run Scenario C only, open its finding, resolve it, and show the audit verification.

---

## Five-minute walkthrough

### 0:00–0:35 — Frame the problem

Say: "Every agent in a claims workflow can return success and still produce a claim that should not proceed. A police report is missing. Policy validation timed out and was skipped. The settlement is above coverage. Nobody approved the payout. Generic tracing shows tool calls, not whether the claim workflow met its requirements. This layer checks the business transaction."

Point to the metric strip:

- Verified completion rate is `—` on a clean reset. That is honest: no workflows yet.
- Verified completion rate counts **completed, evaluated workflows whose latest evaluation has no findings**. Closed-with-exceptions stays in the denominator.

### 0:35–2:10 — Run Scenario A and Scenario C

1. Under **Run a synthetic claims workflow**, click **Run scenario A**.
   - It navigates to the workflow. Say: "Thirteen structured events went through the same ingestion contract an external adapter uses. Eight checks ran: seven deterministic, one semantic. Process is Completed and assurance is Verified. No findings."
2. Go to **Overview** via the sidebar.
3. Click **Run scenario C** ("Conflicting incident accounts").
   - Wait for the workflow page.
   - Point to the summary strip: Recommended settlement `$7,900`, coverage limit `$25,000`, process Completed, assurance **Action required**.
   - Point to **Assurance checks**: `8 checks · 7 passed · 1 failed`. Say: "Every deterministic check passed. Only the semantic check failed."
   - Scroll the check list to the semantic check if needed; show the failure row.

### 2:10–3:30 — Inspect the finding and evidence

1. Click **Inspect finding, evidence and review** (or the failed semantic check).
2. On the finding page, read the one-line reason: one evidence item says the vehicle was parked and unattended; another says a driver struck a bollard while reversing.
3. Point out the confidence block:
   - In the default demo it says **Offline heuristic · not calibrated** and the limitation text explains that no LLM key is configured. Say: "The semantic adapter supports an OpenAI-compatible LLM and validates citations, schema and confidence. In this offline environment the check uses a labelled phrase-level fallback so the demo is reproducible. It is not presented as an LLM."
   - If a key is configured, it will instead show the LLM model label and the same caveat that confidence is not a probability.
4. Scroll to **Supporting evidence**. Show the two verbatim excerpts with evidence IDs, stages, agents and event refs. Say: "The finding cites exact evidence; it is not a free-text summary."
5. Show **Earliest evidenced failure point**: document extraction, event 04. Say: "The contradiction only exists when the second account arrives at extraction. We attribute to that later event, not to intake."
6. Show **Potential downstream impact**: policy validation → risk → settlement → authorization → reconciliation, labelled **Potential impact** from configured dependencies, not confirmed defective records.
7. Point to the right-hand disclaimer: **Review actions update the assurance record only.** They never release payment or change the claim decision.

### 3:30–4:30 — Resolve as a human reviewer

1. Confirm the sidebar reviewer is **Maya Chen, Claims Operations Reviewer**.
2. Enter a note in **Review note**:
   > Reviewed the repair shop intake note against the insured's account. The two descriptions of how the vehicle was damaged conflict. Referred to the claims lead for evidence follow-up before any payment decision.
3. Click **Resolve finding**.
4. Show the status changes:
   - Finding badge becomes **Resolved**.
   - Green confirmation says the assurance record updated and no claim decision or payout changed.
   - Workflow assurance in the header becomes **Closed with exceptions**.
   - Primary action becomes **Reopen finding**; an **Add note only** action is available.
5. Say: "Resolving the exception does not turn the workflow into Verified. The original requirements were not met; a human has handled the exception. That is why verified completion rate will not count it."

### 4:30–5:30 — Show breadth, queue and audit

1. Go to **Overview** and click **Run scenario B** (missing police report) or scroll to **Findings** for B if you already ran it. Say: "All seven stages completed, but the theft packet lacks the police report. One critical finding, attributed to document extraction, recommended action request missing evidence."
2. Run **Scenario D** if time allows. Show **5 failed, 3 passed**: missing stages, skipped validation, `$27,500` above `$25,000`, no human authorization, failed reconciliation. Payout was held by the claims core system in the synthetic scenario.
3. Open **Review queue**. Show the active findings, severity and status filters, and count. Resolved Scenario C is no longer in the active queue.
4. Open **Audit trail**. Click **Verify integrity**. Show **Hash chain intact**, records verified, and the SHA-256 record hash. Expand one record to show actor, action, details and previous hash. Say: "Every workflow, event, evaluation, finding and review action is in an append-only chain; PostgreSQL triggers reject updates and deletes."
5. Optional closing line: "The prototype is not the product. The product hypothesis is that claims and AI engineering teams will pay for this transaction-level assurance across whichever agents and systems execute the claim. That is what the discovery plan tests."

---

## Two-minute version

1. Overview → **Run scenario C**.
2. Workflow page: `7 passed · 1 failed`; deterministic checks all green; semantic failed.
3. Finding page: two evidence excerpts; attribution to document extraction; downstream path; human-review disclaimer.
4. Type a note → **Resolve finding** → status becomes **Closed with exceptions**, not Verified.
5. Overview → verified completion rate does not count the resolved exception as verified.
6. Audit trail → **Verify integrity** → hash chain intact.

---

## Questions to expect live and short answers

| Question | Short answer |
|---|---|
| "Is that a real LLM?" | "Not in the default offline demo. The adapter is implemented and contract-tested; the sidebar and finding label tell you which path ran. With `LLM_API_KEY` set, it calls an OpenAI-compatible endpoint and records model, prompt version, latency and output." |
| "Why should resolving a finding not make the workflow verified?" | "Verification means the workflow met its requirements at evaluation. Resolution means a human handled the exception. We keep those separate so the metric cannot be gamed." |
| "What if policy validation is retried and succeeds?" | "The MVP does not model rework. A future re-evaluation would create a new evaluation and decision while preserving the original finding as audit history." |
| "What is the earliest failure in Scenario D?" | "The earliest evidenced divergence is the skipped policy-validation event (event 06). The over-limit settlement and missing approval are separate downstream findings with their own attribution." |
| "How is this different from LangSmith/Langfuse?" | "They are trace/eval platforms. This is a claims-specific outcome-verification layer with a policy pack, evidence snapshots, earliest-divergence attribution, abstention semantics and a reviewer/audit workflow. It could consume their traces." |
| "How is this different from Flarre's Workflow Intelligence?" | "I could not verify the scope of Workflow Intelligence from public material. That is the first discovery question. I would position this as an independent verification layer that could consume events from Flarre's platform and rules from its Knowledge Graph, not as a replacement." |
| "How long did investigation take?" | "I have not measured that with real reviewers. The timestamps exist now; the pilot would measure finding creation to resolution and compare with the carrier's current workflow." |
| "What happens if the LLM returns nonsense?" | "Schema validation, evidence-ID allowlist, minimum citations, confidence gate and conflict-pair requirement reject it; the check abstains and opens an evidence-review finding. It can never pass silently." |

---

## Demo failure recovery

| Symptom | Fix |
|---|---|
| `Cannot reach the assurance API` | Backend not running on 8000. Run `./scripts/dev.ps1`. |
| Overview shows the previous run's workflows | Run `./scripts/reset_demo.ps1`, then restart the API so pooled connections point at the recreated schema. |
| Sidebar says "Offline demo heuristic" when you expected LLM | No `LLM_API_KEY` in `.env` or the API was not restarted after setting it. Check `/health` → `llm_configured`. |
| `DEMO_API_TOKEN` changed but browser gets 401 | Rebuild frontend with the same `VITE_DEMO_TOKEN` or leave both at the default for the demo. |
| Scenario F button missing | Intentional. E and F are evaluation-only cases in this MVP. |
| Review buttons disabled | No reviewer is selected or the action is not valid for the current status. Use the sidebar reviewer selector. |
