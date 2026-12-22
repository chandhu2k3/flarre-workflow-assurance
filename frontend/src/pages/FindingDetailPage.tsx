import { ArrowLeft, ArrowUpRight } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  EvaluatorBadge,
  Facts,
  FindingStatusBadge,
  PageLoading,
  SectionHeading,
  SeverityBadge,
  type Tone,
} from "../components/ui";
import { useApp } from "../context/AppContext";
import { api, ApiError } from "../lib/api";
import { actionLabel, formatDateTime, humanizeKey } from "../lib/format";
import type { FindingDetail, ReviewActionName } from "../types";

const NOTE_REQUIRED: ReviewActionName[] = ["resolve", "dismiss", "reopen"];

const ATTRIBUTION_TONES: Record<string, Tone> = {
  earliest_evidenced_divergence: "info",
  inferred_from_absence: "warning",
};

function attributionTypeLabel(type: string): string {
  if (type === "earliest_evidenced_divergence") return "Earliest evidenced divergence";
  if (type === "inferred_from_absence") return "Inferred from absence";
  return humanizeKey(type);
}

function prepareExpected(checkKey: string, expected: Record<string, unknown>, observed: Record<string, unknown>): Record<string, unknown> {
  if (checkKey === "required_documents" && expected.documents_by_loss_type && typeof expected.documents_by_loss_type === "object") {
    const lossType = typeof observed.loss_type === "string" ? observed.loss_type : null;
    const mapping = expected.documents_by_loss_type as Record<string, unknown>;
    if (lossType && mapping[lossType]) {
      return { loss_type: lossType, required_documents: mapping[lossType] };
    }
  }
  return expected;
}

function reviewSummaryLabel(action: ReviewActionName): string {
  if (action === "add_note") return "Note added";
  if (action === "acknowledge") return "Acknowledged";
  if (action === "escalate") return "Escalated";
  if (action === "resolve") return "Resolved";
  if (action === "dismiss") return "Dismissed";
  return "Reopened";
}

export default function FindingDetailPage() {
  const { findingId } = useParams<{ findingId: string }>();
  const { meta, reviewer, refreshQueueCount } = useApp();
  const [finding, setFinding] = useState<FindingDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState<ReviewActionName | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [reviewSuccess, setReviewSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!findingId) return;
    setLoading(true);
    setError(null);
    try {
      setFinding(await api.getFinding(findingId));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load this finding.");
    } finally {
      setLoading(false);
    }
  }, [findingId]);

  useEffect(() => {
    setNotes("");
    setReviewError(null);
    setReviewSuccess(null);
    void load();
  }, [load]);

  const observed = finding?.check_result?.observed ?? {};
  const expected = finding?.check_result?.expected ?? {};
  const limitations = useMemo(() => {
    const value = observed.limitations;
    return Array.isArray(value) ? value.map((item) => String(item)) : [];
  }, [observed]);

  if (loading && !finding) return <PageLoading label="Loading finding investigation" />;
  if (error && !finding) {
    return (
      <div className="space-y-4">
        <Link to="/review" className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-500 hover:text-ink">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to review queue
        </Link>
        <ErrorState message={error} onRetry={() => void load()} />
      </div>
    );
  }
  if (!finding) return null;

  const semantic = finding.evaluator_type === "semantic";
  const observedKeysToHide = semantic
    ? ["verdict", "confidence", "abstain", "limitations", "conflicts", "evaluator_mode", "evaluator_model"]
    : [];
  const expectedDisplay = prepareExpected(finding.check_key, expected, observed);
  const semanticObserved = semantic
    ? {
        statements_considered: observed.statements_considered,
        abstained: observed.abstain,
        ...(observed.evaluator_mode === "heuristic"
          ? { evaluator_mode: "offline_demo_heuristic", heuristic_version: observed.evaluator_model }
          : { evaluator_mode: observed.evaluator_mode, evaluator_model: observed.evaluator_model }),
      }
    : observed;
  const threshold = meta?.semantic.confidence_threshold ?? 0.75;
  const isHeuristic = observed.evaluator_mode === "heuristic";
  const actions = finding.available_actions;
  const has = (action: ReviewActionName) => actions.includes(action);
  const requiresNote = (action: ReviewActionName) => NOTE_REQUIRED.includes(action);
  const workflowLink = finding.workflow ? `/workflows/${finding.workflow.id}` : "/workflows";

  const primaryAction: ReviewActionName | null = has("resolve")
    ? "resolve"
    : has("reopen")
      ? "reopen"
      : has("acknowledge")
        ? "acknowledge"
        : null;
  const secondaryActions: ReviewActionName[] = (["acknowledge", "escalate", "dismiss"] as ReviewActionName[]).filter(
    (action) => has(action) && action !== primaryAction,
  );

  async function submitAction(action: ReviewActionName) {
    if (!finding || !reviewer) {
      setReviewError("Select a reviewer identity in the sidebar before recording an action.");
      return;
    }
    const trimmed = notes.trim();
    if (requiresNote(action) && trimmed.length < 3) {
      setReviewError(`Add a short review note before you ${action} this finding.`);
      return;
    }
    if (action === "add_note" && trimmed.length < 2) {
      setReviewError("Type a note before adding it to the record.");
      return;
    }
    setSubmitting(action);
    setReviewError(null);
    setReviewSuccess(null);
    try {
      const updated = await api.reviewFinding(finding.id, reviewer.id, action, trimmed);
      setFinding(updated);
      setNotes("");
      setReviewSuccess(updated.message ?? "Review action recorded.");
      await refreshQueueCount();
    } catch (cause) {
      setReviewError(cause instanceof ApiError ? cause.message : "The review action could not be recorded.");
    } finally {
      setSubmitting(null);
    }
  }

  const actionButtonLabel = (action: ReviewActionName) => (submitting === action ? "Recording…" : actionLabel(action));

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-ink-500">
        <Link to={workflowLink} className="inline-flex items-center gap-1.5 font-medium text-ink-500 hover:text-ink">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          {finding.workflow ? "Back to workflow" : "Back to workflows"}
        </Link>
        <span className="text-ink-300" aria-hidden="true">/</span>
        <span className="font-mono text-[11px] text-ink-600">{finding.finding_ref}</span>
      </div>

      <header className="flex flex-col gap-4 border-b border-line pb-6 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <p className="label-caps mb-2">Finding {finding.finding_ref}</p>
          <h1 className="max-w-4xl text-[25px] font-semibold leading-tight tracking-[-0.025em] text-ink sm:text-[29px]">
            {finding.title}
          </h1>
          <div className="mt-3.5 flex flex-wrap items-center gap-2">
            <SeverityBadge severity={finding.severity} label={`${finding.severity_label} severity`} />
            <FindingStatusBadge status={finding.status} label={finding.status_label} />
            <EvaluatorBadge type={finding.evaluator_type} />
            <Badge tone="neutral" className="font-mono text-[10px]">Policy v{finding.policy_version}</Badge>
            {finding.workflow?.synthetic ? <Badge tone="neutral">Synthetic claim</Badge> : null}
          </div>
          {finding.workflow ? (
            <p className="mt-3 text-[13px] leading-5 text-ink-500">
              Workflow <span className="font-mono text-[12px] text-ink-600">{finding.workflow.workflow_ref}</span> ·{" "}
              {finding.workflow.title} · Process: {finding.workflow.process_status_label} · Workflow assurance:{" "}
              <span className="font-medium text-ink-700">{finding.workflow.assurance_status_label}</span>
            </p>
          ) : null}
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <Link
            to={workflowLink}
            className="inline-flex h-9 items-center justify-center gap-2 whitespace-nowrap rounded-md border border-ink-200 bg-paper px-3.5 text-[13px] font-medium text-ink transition-colors hover:bg-mist"
          >
            Open workflow
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </header>

      <div className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(330px,0.86fr)]">
        <div className="min-w-0 space-y-5">
          <Card className="p-5 sm:p-6">
            <SectionHeading
              title="Why this finding was raised"
              description="The description below is the evaluator's recorded explanation. It is advisory and does not decide the claim."
            />
            <p className="mt-4 text-[14.5px] leading-6 text-ink-800">{finding.description}</p>

            {semantic ? (
              <div className="mt-5 rounded-lg border border-line bg-mist/60 p-4">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div>
                    <p className="label-caps">Evaluator confidence</p>
                    <p className="tabular mt-1 text-[26px] font-semibold leading-none tracking-[-0.02em] text-ink">
                      {finding.confidence !== null ? finding.confidence.toFixed(2) : "—"}
                    </p>
                  </div>
                  <Badge tone={isHeuristic ? "warning" : "info"} dot>
                    {isHeuristic ? "Offline heuristic · not calibrated" : "LLM-reported · not a probability"}
                  </Badge>
                </div>
                <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-line" aria-hidden="true">
                  <div
                    className={`h-full rounded-full ${isHeuristic ? "bg-warning" : "bg-accent"}`}
                    style={{ width: `${Math.max(0, Math.min(100, (finding.confidence ?? 0) * 100))}%` }}
                  />
                </div>
                <p className="mt-3 text-xs leading-5 text-ink-500">
                  The check abstains below the configured confidence gate of {threshold.toFixed(2)}. The value expresses
                  the evaluator's support for its reading of the supplied statements; it is not a probability that the
                  claim is fraudulent or invalid.
                </p>
                {limitations.length > 0 ? (
                  <div className="mt-3 border-t border-line pt-3">
                    <p className="label-caps">Limitations recorded by the evaluator</p>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs leading-5 text-ink-600">
                      {limitations.map((item, index) => (
                        <li key={index}>{item}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </div>
            ) : null}

            <div className="mt-5 border-t border-line pt-5">
              <p className="label-caps mb-3">What the check compared</p>
              <div className="grid gap-5 lg:grid-cols-2">
                <div>
                  <p className="mb-2 text-xs font-semibold text-ink-700">Expected condition</p>
                  <div className="rounded-md border border-line bg-mist/40 p-3.5">
                    <Facts data={expectedDisplay} />
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-xs font-semibold text-ink-700">Observed in the workflow</p>
                  <div className="rounded-md border border-line bg-mist/40 p-3.5">
                    <Facts data={semanticObserved} exclude={semantic ? [] : observedKeysToHide} />
                  </div>
                </div>
              </div>
              {finding.check_result ? (
                <details className="mt-4">
                  <summary className="cursor-pointer text-xs font-medium text-ink-600 hover:text-ink">
                    View raw check output
                  </summary>
                  <pre className="subtle-scroll mt-2 max-h-72 overflow-auto rounded-md border border-line bg-mist/60 p-3 font-mono text-[10.5px] leading-5 text-ink-700">
                    {JSON.stringify(finding.check_result, null, 2)}
                  </pre>
                </details>
              ) : null}
            </div>
          </Card>

          <Card>
            <div className="border-b border-line px-5 py-4">
              <SectionHeading
                title={`Supporting evidence (${finding.evidence.length})`}
                description="Evidence snapshots resolve to source events in the workflow timeline. Excerpts are shown as recorded; they are synthetic."
                actions={<Badge tone="neutral">Policy v{finding.policy_version}</Badge>}
              />
            </div>
            {finding.evidence.length > 0 ? (
              <div className="space-y-3.5 px-5 py-5">
                {finding.evidence.map((item) => (
                  <article key={item.evidence_id} className="overflow-hidden rounded-lg border border-line bg-paper">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line-soft px-4 py-2.5">
                      <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
                        <h3 className="text-[13px] font-semibold text-ink">{item.label}</h3>
                        <span className="font-mono text-[10.5px] text-ink-400">{item.evidence_id}</span>
                      </div>
                      <Badge tone="neutral" className="font-mono text-[10px] tracking-tight">
                        {item.kind.replace(/_/g, " ")}
                      </Badge>
                    </div>
                    <blockquote className="px-4 py-4 text-[13.5px] leading-6 text-ink-700">
                      <span className="block border-l-2 border-ink-200 pl-3.5">{item.excerpt || "No excerpt recorded."}</span>
                    </blockquote>
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-line-soft bg-mist/40 px-4 py-2.5 text-[11px] leading-5 text-ink-500">
                      {item.stage_label ? <span className="font-medium text-ink-600">{item.stage_label}</span> : null}
                      {item.stage_label ? <span className="text-ink-300" aria-hidden="true">·</span> : null}
                      <span>{item.actor_name ?? "Unknown actor"}</span>
                      <span className="text-ink-300" aria-hidden="true">·</span>
                      <span className="font-mono text-[10.5px]">{item.event_type}</span>
                      <span className="text-ink-300" aria-hidden="true">·</span>
                      <span className="font-mono text-[10.5px]">{item.event_ref}</span>
                      <span className="text-ink-300" aria-hidden="true">·</span>
                      <span>{formatDateTime(item.event_time)}</span>
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <EmptyState
                title="No evidence references were recorded"
                description="The check could not ground a conclusion in evidence. This is treated as an abstention or an evidence gap, never as a pass."
              />
            )}
          </Card>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card className="p-5">
              <SectionHeading
                title="Earliest evidenced failure point"
                description="Where the evidence first shows the workflow diverging from the requirement."
              />
              {finding.attribution ? (
                <div className="mt-4">
                  <Badge tone={ATTRIBUTION_TONES[finding.attribution.type] ?? "neutral"} dot>
                    {attributionTypeLabel(finding.attribution.type)}
                  </Badge>
                  <div className="mt-3.5 rounded-md border border-line bg-mist/50 p-3.5">
                    <p className="text-[13px] font-semibold text-ink">
                      {finding.attribution.stage_label}
                      <span className="ml-2 font-mono text-[11px] font-normal text-ink-500">
                        {finding.attribution.event_type}
                      </span>
                    </p>
                    <p className="mt-1 text-xs leading-5 text-ink-500">
                      {finding.attribution.actor_name} · {formatDateTime(finding.attribution.event_time)} ·{" "}
                      <span className="font-mono text-[10.5px]">{finding.attribution.event_ref}</span>
                    </p>
                  </div>
                  <p className="mt-3 text-[13px] leading-6 text-ink-600">{finding.attribution.reason}</p>
                </div>
              ) : (
                <p className="mt-4 text-[13px] leading-6 text-ink-500">
                  No failure point was attributed. The evaluator did not have enough evidence to assert a failure, so it
                  did not blame a stage, agent or event.
                </p>
              )}
            </Card>

            <Card className="p-5">
              <SectionHeading
                title="Potential downstream impact"
                description="Derived from the configured stage dependencies; not a claim that downstream records are defective."
              />
              {finding.impact.affected_stage ? (
                <>
                  <div className="mt-4 flex flex-wrap items-center gap-1.5">
                    <Badge tone="neutral" className="font-medium">
                      {finding.impact.affected_stage_label}
                    </Badge>
                    {finding.impact.downstream_stages.map((stage) => (
                      <span key={stage.stage} className="inline-flex items-center gap-1.5">
                        <span className="text-ink-300" aria-hidden="true">→</span>
                        <span
                          className="rounded-md border border-line bg-mist px-2 py-0.5 text-[11px] font-medium leading-5 text-ink-600"
                          title={stage.path.join(" → ")}
                        >
                          {stage.label}
                        </span>
                      </span>
                    ))}
                  </div>
                  <p className="mt-3.5 text-[13px] leading-6 text-ink-600">{finding.impact.note}</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Badge tone="info" dot>Potential impact</Badge>
                    <Badge tone="neutral" className="font-mono text-[10px] tracking-tight">
                      {finding.impact.basis}
                    </Badge>
                  </div>
                </>
              ) : (
                <p className="mt-4 text-[13px] leading-6 text-ink-600">{finding.impact.note}</p>
              )}
            </Card>
          </div>

          <Card>
            <div className="border-b border-line px-5 py-4">
              <SectionHeading
                title={`Review history (${finding.review_actions.length})`}
                description="Every reviewer action is recorded with identity, timestamp, status change and notes."
              />
            </div>
            {finding.review_actions.length > 0 ? (
              <ol className="px-5 py-5">
                {finding.review_actions.map((action, index) => (
                  <li key={action.id} className="relative grid grid-cols-[18px_minmax(0,1fr)] gap-x-3">
                    <div className="relative flex justify-center" aria-hidden="true">
                      {index < finding.review_actions.length - 1 ? (
                        <span className="absolute bottom-0 top-3 w-px bg-line" />
                      ) : null}
                      <span className="relative z-10 mt-[5px] h-2.5 w-2.5 rounded-full border-2 border-ink bg-paper" />
                    </div>
                    <div className={index === finding.review_actions.length - 1 ? "pb-1" : "pb-5"}>
                      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                        <p className="text-[13px] font-semibold text-ink">
                          {action.reviewer_name}
                          <span className="ml-2 text-xs font-normal text-ink-500">{action.reviewer_role}</span>
                        </p>
                        <time className="text-[11px] text-ink-400">{formatDateTime(action.created_at)}</time>
                      </div>
                      <p className="mt-1 text-xs font-medium text-ink-600">
                        {reviewSummaryLabel(action.action)}
                        <span className="font-normal text-ink-400">
                          {" "}
                          · {action.previous_status_label} → {action.new_status_label}
                        </span>
                      </p>
                      {action.notes ? (
                        <p className="mt-2 rounded-md border border-line bg-mist/60 px-3 py-2.5 text-[13px] leading-5 text-ink-700">
                          {action.notes}
                        </p>
                      ) : (
                        <p className="mt-1 text-xs italic text-ink-400">No note recorded for this action.</p>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            ) : (
              <EmptyState
                title="No reviewer actions yet"
                description="Acknowledge, escalate, resolve or add a note using the review panel to start the human review record."
              />
            )}
          </Card>
        </div>

        <div className="min-w-0 space-y-5">
          <Card className="p-5">
            <SectionHeading
              title="Human review"
              description="Decide what happens next for this finding. The assurance layer records your decision; it does not act on the claim."
            />
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-mist/50 px-3 py-2.5">
              <span className="label-caps">Current status</span>
              <FindingStatusBadge status={finding.status} label={finding.status_label} />
            </div>

            <div className="mt-4">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="review-note" className="text-xs font-semibold text-ink-700">
                  Review note
                </label>
                <span className="text-[11px] text-ink-400">Required to resolve, dismiss or reopen</span>
              </div>
              <textarea
                id="review-note"
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                rows={5}
                placeholder="Record what you checked, what evidence you requested, or why this finding is resolved."
                className="mt-2 w-full resize-y rounded-md border border-ink-200 bg-paper px-3 py-2.5 text-[13px] leading-5 text-ink placeholder:text-ink-400 hover:border-ink-300"
              />
              <p className="mt-1.5 text-[11px] leading-4 text-ink-500">
                Notes are retained verbatim in the review history and audit trail. Do not include real claimant data in this synthetic demo.
              </p>
            </div>

            {reviewError ? (
              <Alert tone="danger" className="mt-4">
                {reviewError}
              </Alert>
            ) : null}
            {reviewSuccess ? (
              <Alert tone="success" className="mt-4">
                {reviewSuccess}
              </Alert>
            ) : null}

            {!reviewer ? (
              <Alert tone="warning" className="mt-4" title="Reviewer identity required">
                Select a reviewer in the sidebar before recording an action.
              </Alert>
            ) : (
              <p className="mt-3 text-[11.5px] leading-4 text-ink-500">
                Recording as <span className="font-medium text-ink-600">{reviewer.name}</span> · {reviewer.role}
              </p>
            )}

            <div className="mt-4 space-y-2.5">
              {primaryAction ? (
                <Button
                  variant="primary"
                  size="lg"
                  className="w-full"
                  onClick={() => void submitAction(primaryAction)}
                  loading={submitting === primaryAction}
                  disabled={submitting !== null || !reviewer}
                >
                  {actionButtonLabel(primaryAction)}
                </Button>
              ) : null}
              {secondaryActions.length > 0 ? (
                <div className={`grid gap-2.5 ${secondaryActions.length > 1 ? "grid-cols-2" : "grid-cols-1"}`}>
                  {secondaryActions.map((action) => (
                    <Button
                      key={action}
                      variant={action === "dismiss" ? "danger" : "secondary"}
                      size="md"
                      onClick={() => void submitAction(action)}
                      loading={submitting === action}
                      disabled={submitting !== null || !reviewer}
                    >
                      {actionButtonLabel(action)}
                    </Button>
                  ))}
                </div>
              ) : null}
              {has("add_note") ? (
                <Button
                  variant="ghost"
                  size="sm"
                  className="w-full"
                  onClick={() => void submitAction("add_note")}
                  loading={submitting === "add_note"}
                  disabled={submitting !== null || !reviewer || notes.trim().length < 2}
                  title={notes.trim().length < 2 ? "Type a note first" : "Add this note without changing the finding status"}
                >
                  {actionButtonLabel("add_note")}
                </Button>
              ) : null}
            </div>

            <div className="mt-4 rounded-md border border-line bg-mist/60 px-3.5 py-3 text-[11.5px] leading-5 text-ink-500">
              <span className="font-semibold text-ink-700">Review actions update the assurance record only.</span> They
              do not release payment, change the claim decision, edit workflow evidence or alter the policy. Every action
              is attributed to the selected reviewer and appended to the audit trail.
            </div>
          </Card>

          <Card className="p-5">
            <SectionHeading title="Finding details" />
            <dl className="mt-4 divide-y divide-line-soft text-xs">
              <div className="flex items-start justify-between gap-3 py-2.5 first:pt-0">
                <dt className="text-ink-500">Finding ID</dt>
                <dd className="font-mono text-[11px] text-ink-700">{finding.finding_ref}</dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Check</dt>
                <dd className="text-right font-mono text-[11px] text-ink-700">{finding.check_key}</dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Policy</dt>
                <dd className="text-right font-mono text-[11px] text-ink-700">v{finding.policy_version}</dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Evaluator</dt>
                <dd className="text-right text-[12px] text-ink-700">{finding.evaluator_label}</dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Confidence</dt>
                <dd className="text-right text-[12px] text-ink-700">
                  {finding.confidence !== null ? finding.confidence.toFixed(2) : "Not applicable (rule)"}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Affected stage</dt>
                <dd className="text-right text-[12px] font-medium text-ink-700">{finding.affected_stage_label ?? "Not attributed"}</dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Recommended action</dt>
                <dd className="text-right text-[12px] font-medium text-ink-700">{finding.recommended_action_label}</dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Created</dt>
                <dd className="text-right text-[12px] text-ink-700">{formatDateTime(finding.created_at)}</dd>
              </div>
              <div className="flex items-start justify-between gap-3 py-2.5">
                <dt className="text-ink-500">Last updated</dt>
                <dd className="text-right text-[12px] text-ink-700">{formatDateTime(finding.updated_at)}</dd>
              </div>
              {finding.resolved_at ? (
                <div className="flex items-start justify-between gap-3 py-2.5 last:pb-0">
                  <dt className="text-ink-500">Resolved</dt>
                  <dd className="text-right text-[12px] text-ink-700">{formatDateTime(finding.resolved_at)}</dd>
                </div>
              ) : null}
            </dl>
          </Card>
        </div>
      </div>
    </>
  );
}
