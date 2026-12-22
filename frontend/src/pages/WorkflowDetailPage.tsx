import { ArrowLeft, Download } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AuditTable from "../components/AuditTable";
import ChecksPanel from "../components/ChecksPanel";
import FindingCard from "../components/FindingCard";
import Timeline from "../components/Timeline";
import {
  Alert,
  ArrowLink,
  AssuranceBadge,
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LinkButton,
  PageLoading,
  ProcessBadge,
  SectionHeading,
} from "../components/ui";
import { useApp } from "../context/AppContext";
import { api, ApiError } from "../lib/api";
import { downloadJson, formatDate, formatDateTime, formatMoney } from "../lib/format";
import type { AuditResponse, TimelineEvent, WorkflowDetailResponse } from "../types";

const TONE_BY_STATUS = {
  verified: "success",
  action_required: "danger",
  closed_with_exceptions: "warning",
  not_evaluated: "info",
} as const;

export default function WorkflowDetailPage() {
  const { workflowId } = useParams<{ workflowId: string }>();
  const { refreshQueueCount } = useApp();
  const [detail, setDetail] = useState<WorkflowDetailResponse | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [evaluating, setEvaluating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [exported, setExported] = useState(false);

  const load = useCallback(async () => {
    if (!workflowId) return;
    setLoading(true);
    setError(null);
    try {
      const [workflowResponse, timelineResponse] = await Promise.all([
        api.getWorkflow(workflowId),
        api.getTimeline(workflowId),
      ]);
      setDetail(workflowResponse);
      setTimeline(timelineResponse.events);
      try {
        setAudit(await api.getAudit({ workflow_id: workflowId, limit: 8 }));
      } catch {
        setAudit(null);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load this workflow.");
    } finally {
      setLoading(false);
    }
  }, [workflowId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function runEvaluation() {
    if (!workflowId) return;
    setEvaluating(true);
    setActionError(null);
    try {
      await api.evaluateWorkflow(workflowId);
      await load();
      await refreshQueueCount();
    } catch (cause) {
      setActionError(cause instanceof ApiError ? cause.message : "The evaluation could not be completed.");
    } finally {
      setEvaluating(false);
    }
  }

  async function exportReport() {
    if (!workflowId || !detail) return;
    setExporting(true);
    setActionError(null);
    try {
      const report = await api.getWorkflowReport(workflowId);
      downloadJson(`${detail.workflow.workflow_ref}-investigation-report.json`, report);
      setExported(true);
      window.setTimeout(() => setExported(false), 3000);
    } catch (cause) {
      setActionError(cause instanceof ApiError ? cause.message : "The report could not be exported.");
    } finally {
      setExporting(false);
    }
  }

  if (loading && !detail) return <PageLoading label="Loading workflow investigation" />;
  if (error && !detail) {
    return (
      <div className="space-y-4">
        <Link to="/workflows" className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-500 hover:text-ink">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to workflows
        </Link>
        <ErrorState message={error} onRetry={() => void load()} />
      </div>
    );
  }
  if (!detail) return null;

  const { workflow, evaluation, policy, findings, checks } = detail;
  const claim = workflow.claim ?? {};
  const firstFinding = findings[0];
  const tone = TONE_BY_STATUS[workflow.assurance_status] ?? "neutral";
  const overCoverage =
    typeof claim.recommended_settlement === "number" &&
    typeof claim.coverage_limit === "number" &&
    claim.recommended_settlement > claim.coverage_limit;
  const checkSummary = evaluation
    ? `${evaluation.checks_total} checks · ${evaluation.checks_passed} passed · ${evaluation.checks_failed} failed${
        evaluation.checks_unable_to_evaluate ? ` · ${evaluation.checks_unable_to_evaluate} unable` : ""
      }${evaluation.checks_not_applicable ? ` · ${evaluation.checks_not_applicable} n/a` : ""}`
    : "No evaluation recorded";

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-ink-500">
        <Link to="/workflows" className="inline-flex items-center gap-1.5 font-medium text-ink-500 hover:text-ink">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Workflows
        </Link>
        <span className="text-ink-300" aria-hidden="true">/</span>
        <span className="font-mono text-[11px] text-ink-600">{workflow.workflow_ref}</span>
      </div>

      <header className="flex flex-col gap-4 border-b border-line pb-6 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-[26px] font-semibold leading-tight tracking-[-0.025em] text-ink sm:text-[30px]">
              {workflow.title}
            </h1>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <Badge tone="neutral" className="font-mono text-[10.5px] tracking-tight">{workflow.workflow_ref}</Badge>
            <Badge tone="neutral">Synthetic claim</Badge>
            {workflow.scenario_code ? (
              <Badge tone="neutral">Scenario {workflow.scenario_code} · {workflow.scenario_name}</Badge>
            ) : (
              <Badge tone="neutral">External ingestion</Badge>
            )}
          </div>
          <p className="mt-3 max-w-3xl text-[13px] leading-5 text-ink-500">
            {claim.loss_type_label ?? "Claim"} claim for {claim.claimant_name ?? "synthetic claimant"} · Policy{" "}
            <span className="font-mono text-[12px] text-ink-600">{claim.policy_number ?? "—"}</span> · Date of loss{" "}
            {formatDate(claim.incident_date)}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {workflow.assurance_status === "not_evaluated" ? (
            <Button variant="primary" size="md" onClick={() => void runEvaluation()} loading={evaluating}>
              {evaluating ? "Evaluating" : "Run assurance evaluation"}
            </Button>
          ) : null}
          <Button variant="secondary" size="md" onClick={() => void exportReport()} loading={exporting}>
            {!exporting ? <Download className="h-3.5 w-3.5" aria-hidden="true" /> : null}
            {exported ? "Report exported" : exporting ? "Preparing report" : "Export report"}
          </Button>
        </div>
      </header>

      {actionError ? (
        <Alert tone="danger" title="Action failed" className="mt-5">
          {actionError}
        </Alert>
      ) : null}

      <Card className="mt-5" as="div">
        <dl className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5">
          <div className="border-b border-line p-4 sm:border-r xl:border-b-0">
            <dt className="label-caps">Assurance status</dt>
            <dd className="mt-2">
              <AssuranceBadge status={workflow.assurance_status} label={workflow.assurance_status_label} />
            </dd>
            <p className="mt-2 text-[11.5px] leading-4 text-ink-500">
              {workflow.assurance_status === "verified"
                ? "Counted as verified completion"
                : workflow.assurance_status === "action_required"
                  ? "Open exceptions block verification"
                  : workflow.assurance_status === "closed_with_exceptions"
                    ? "Addressed through review; not verified"
                    : "Awaiting an assurance evaluation"}
            </p>
          </div>
          <div className="border-b border-line p-4 xl:border-b-0 xl:border-r">
            <dt className="label-caps">Process status</dt>
            <dd className="mt-2">
              <ProcessBadge status={workflow.process_status} label={workflow.process_status_label} />
            </dd>
            <p className="mt-2 text-[11.5px] leading-4 text-ink-500">
              {workflow.process_status === "completed"
                ? `Reached reconciliation ${formatDateTime(workflow.completed_at)}`
                : "Workflow has not reached a terminal event"}
            </p>
          </div>
          <div className="border-b border-line p-4 sm:border-r xl:border-b-0">
            <dt className="label-caps">Policy &amp; loss</dt>
            <dd className="mt-2 font-mono text-[13px] font-medium text-ink">{claim.policy_number ?? "—"}</dd>
            <p className="mt-1 text-[11.5px] leading-4 text-ink-500">
              {claim.loss_type_label ?? "Claim"} · {formatDate(claim.incident_date)}
            </p>
          </div>
          <div className="border-b border-line p-4 xl:border-b-0 xl:border-r">
            <dt className="label-caps">Recommended settlement</dt>
            <dd className={`tabular mt-2 text-[15px] font-semibold ${overCoverage ? "text-danger" : "text-ink"}`}>
              {formatMoney(claim.recommended_settlement as number | undefined, (claim.currency as string) ?? "USD")}
            </dd>
            <p className="mt-1 text-[11.5px] leading-4 text-ink-500">
              {overCoverage ? "Above " : "Within "}coverage limit{" "}
              {formatMoney(claim.coverage_limit as number | undefined, (claim.currency as string) ?? "USD")}
            </p>
          </div>
          <div className="p-4">
            <dt className="label-caps">Evaluation</dt>
            <dd className="mt-2 text-[13px] font-semibold text-ink">
              {evaluation ? `Policy v${evaluation.policy_version}` : "Not evaluated"}
            </dd>
            <p className="mt-1 text-[11.5px] leading-4 text-ink-500">
              {evaluation ? `${checkSummary} · ${formatDateTime(evaluation.completed_at)}` : "No checks have run for this workflow"}
            </p>
          </div>
        </dl>
      </Card>

      <Alert
        tone={tone}
        className="mt-5"
        title={
          workflow.assurance_status === "verified"
            ? "Requirements satisfied"
            : workflow.assurance_status === "action_required"
              ? `${workflow.findings_active} open assurance ${workflow.findings_active === 1 ? "exception needs" : "exceptions need"} a human decision`
              : workflow.assurance_status === "closed_with_exceptions"
                ? "Exceptions were addressed, but the workflow is not verified"
                : "Assurance evaluation has not run"
        }
        action={
          workflow.assurance_status === "action_required" && firstFinding ? (
            <LinkButton to={`/findings/${firstFinding.id}`} variant="primary" size="sm">
              Review first finding
            </LinkButton>
          ) : workflow.assurance_status === "not_evaluated" ? (
            <Button variant="primary" size="sm" onClick={() => void runEvaluation()} loading={evaluating}>
              Run evaluation
            </Button>
          ) : undefined
        }
      >
        {workflow.assurance_status === "verified" ? (
          <>
            All {evaluation?.checks_total ?? 0} applicable checks passed under policy v{policy.version}. The workflow met its configured document, sequence, coverage, authorization, reconciliation and semantic consistency requirements.
          </>
        ) : workflow.assurance_status === "action_required" ? (
          <>
            The claims process completed, but the workflow does not satisfy the configured requirements. Review the evidence, attribution and recommended action. A human reviewer must decide the next step; this layer never releases payment or decides a claim.
            {firstFinding ? (
              <span className="mt-1 block text-ink-700">
                Next safe action: <span className="font-semibold">{firstFinding.recommended_action_label}</span>.
              </span>
            ) : null}
          </>
        ) : workflow.assurance_status === "closed_with_exceptions" ? (
          <>
            Every finding from the latest evaluation has been resolved or dismissed. The workflow remains outside the verified count because its requirements were not met at evaluation time.
          </>
        ) : (
          <>
            The event timeline is available, but no business requirements have been verified. Run the evaluation to produce checks, findings and an audit record.
          </>
        )}
      </Alert>

      <div className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.38fr)_minmax(350px,0.92fr)]">
        <Card>
          <div className="border-b border-line px-5 py-4">
            <SectionHeading
              title="Workflow timeline"
              description="Ordered by source event time in UTC. Original event time and ingestion time are both retained."
              actions={<Badge tone="neutral">{timeline.length} events</Badge>}
            />
          </div>
          <Timeline events={timeline} />
          <div className="border-t border-line px-5 py-3 text-[11.5px] leading-5 text-ink-500">
            Late-arriving events are placed by their source event time. The timeline is reconstructed from stored events, not from the live simulator.
          </div>
        </Card>

        <Card>
          <div className="border-b border-line px-5 py-4">
            <SectionHeading
              title="Assurance checks"
              description={checkSummary}
              actions={
                evaluation ? (
                  <Badge tone="neutral" className="font-mono text-[10px]">
                    {policy.policy_key}@{policy.version}
                  </Badge>
                ) : undefined
              }
            />
          </div>
          <ChecksPanel checks={checks} />
          <div className="border-t border-line px-5 py-3 text-[11.5px] leading-5 text-ink-500">
            {evaluation ? (
              <>
                Deterministic checks run before the semantic check. Evaluator:{" "}
                <span className="font-medium text-ink-600">{evaluation.semantic_evaluator}</span>. Policy owner:{" "}
                {policy.owner}. Rules are illustrative.
              </>
            ) : (
              "No checks are available until an evaluation runs."
            )}
          </div>
        </Card>
      </div>

      <section className="mt-8" aria-labelledby="findings-heading">
        <SectionHeading
          title={`Findings (${findings.length})`}
          description="Each finding links a failed or uncertain check to evidence, the earliest evidenced failure point, potential downstream impact and a recommended next action."
        />
        <h2 id="findings-heading" className="sr-only">
          Findings
        </h2>
        {findings.length > 0 ? (
          <div className={`mt-4 ${findings.length === 1 ? "" : "grid gap-4 lg:grid-cols-2"}`}>
            {findings.map((finding) => (
              <FindingCard key={finding.id} finding={finding} />
            ))}
          </div>
        ) : evaluation ? (
          <Card className="mt-4">
            <EmptyState
              title="No exceptions found"
              description="The latest evaluation passed every applicable check and created no findings. This workflow remains verified unless its evidence or policy changes."
            />
          </Card>
        ) : (
          <Card className="mt-4">
            <EmptyState title="Findings will appear after evaluation" description="Run the assurance evaluation to validate this workflow." />
          </Card>
        )}
      </section>

      <Card className="mt-8">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
          <SectionHeading
            title="Workflow audit history"
            description="Latest audit records for this workflow. Every event, evaluation, finding and human action is appended to a hash chain."
          />
          <ArrowLink to={`/audit?workflow_id=${workflow.id}`} className="mt-1">
            Open full audit trail
          </ArrowLink>
        </div>
        {audit ? (
          <>
            <AuditTable records={audit.records} />
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-mist/50 px-5 py-3 text-[11.5px] leading-5 text-ink-500">
              <span>
                Showing {audit.records.length} of {audit.total} records for this workflow.
              </span>
              <span className={audit.integrity.valid ? "font-medium text-success" : "font-medium text-danger"}>
                {audit.integrity.valid ? "Hash chain intact" : `Chain broken at record #${audit.integrity.broken_at_record_id}`}
              </span>
            </div>
          </>
        ) : (
          <p className="px-5 py-5 text-[13px] text-ink-500">Audit records could not be loaded for this workflow.</p>
        )}
      </Card>
    </>
  );
}
