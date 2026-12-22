import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import ScenarioLauncher from "../components/ScenarioLauncher";
import WorkflowTable from "../components/WorkflowTable";
import {
  Alert,
  ArrowLink,
  Badge,
  Button,
  Card,
  ErrorState,
  PageHeader,
  PageLoading,
  SectionHeading,
} from "../components/ui";
import { api } from "../lib/api";
import { formatPercent } from "../lib/format";
import type { OverviewResponse } from "../types";

const SEVERITY_ROWS = [
  { key: "critical", label: "Critical", bar: "bg-critical" },
  { key: "high", label: "High", bar: "bg-danger" },
  { key: "medium", label: "Medium", bar: "bg-warning" },
  { key: "low", label: "Low", bar: "bg-ink-300" },
];

function MetricCard({
  label,
  value,
  detail,
  title,
}: {
  label: string;
  value: string;
  detail: string;
  title?: string;
}) {
  return (
    <Card className="flex flex-col p-5" as="div">
      <p className="label-caps" title={title}>
        {label}
      </p>
      <p className="tabular mt-3 text-[30px] font-semibold leading-none tracking-[-0.03em] text-ink">{value}</p>
      <p className="mt-3 text-xs leading-5 text-ink-500">{detail}</p>
    </Card>
  );
}

export default function OverviewPage() {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.getOverview());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load the overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !data) return <PageLoading label="Loading assurance overview" />;
  if (error && !data) return <ErrorState message={error} onRetry={() => void load()} />;

  const overview = data!;
  const metrics = overview.metrics;
  const severity = overview.active_findings_by_severity;
  const severityMax = Math.max(1, ...SEVERITY_ROWS.map((row) => severity[row.key] ?? 0));
  const criticalCount = severity.critical ?? 0;
  const highCount = severity.high ?? 0;
  const semanticPolicy = overview.policy?.checks.find((check) => check.evaluator_type === "semantic");
  const deterministicCount = overview.policy?.checks.filter((check) => check.evaluator_type === "deterministic").length ?? 0;
  const semanticCount = overview.policy?.checks.filter((check) => check.evaluator_type === "semantic").length ?? 0;
  const offlineHeuristic = !overview.semantic.llm_configured;
  const rateDetail =
    metrics.eligible_workflows > 0
      ? `${metrics.verified_workflows} of ${metrics.eligible_workflows} evaluated, completed workflows`
      : "No completed workflows have been evaluated yet";

  return (
    <>
      <PageHeader
        eyebrow="Assurance desk"
        title="Workflow assurance"
        description="Know whether a claims workflow met its defined requirements, understand why it did not, and determine the next safe action."
        actions={
          <Button variant="secondary" size="sm" onClick={() => void load()} loading={loading}>
            {!loading ? <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> : null}
            Refresh
          </Button>
        }
      />

      {error ? (
        <Alert tone="danger" title="Could not refresh the latest data" className="mb-5">
          {error}
        </Alert>
      ) : null}

      <div className="mb-5 rounded-lg border border-line bg-mist/60 px-4 py-3 text-[13px] leading-5 text-ink-600">
        <span className="font-medium text-ink">Execution success is not the same as requirement satisfaction.</span>{" "}
        Monitoring shows that agents ran. This layer reconstructs the claim timeline, verifies business requirements, attributes failures to evidence, and leaves consequential actions to people.
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Verified completion rate"
          value={formatPercent(metrics.verified_completion_rate, 1)}
          detail={rateDetail}
          title={overview.verified_completion_definition}
        />
        <MetricCard
          label="Workflow instances"
          value={String(metrics.total_workflows)}
          detail={`${metrics.evaluated_workflows} evaluated · ${metrics.not_evaluated_workflows} awaiting evaluation`}
        />
        <MetricCard
          label="Open findings"
          value={String(metrics.active_findings)}
          detail={
            metrics.active_findings > 0
              ? `${criticalCount} critical · ${highCount} high severity`
              : "No exceptions currently require review"
          }
        />
        <MetricCard
          label="Open semantic findings"
          value={String(metrics.active_semantic_findings)}
          detail={`${metrics.active_deterministic_findings} deterministic findings open alongside them`}
        />
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(320px,0.9fr)]">
        <Card>
          <div className="border-b border-line px-5 py-4">
            <SectionHeading
              title="Run a synthetic claims workflow"
              description="Each run creates a fresh claim, emits structured agent events through the ingestion service, and evaluates the result immediately. No two runs share a workflow ID."
              actions={<Badge tone="neutral" className="font-mono text-[10px]">SIMULATOR</Badge>}
            />
          </div>
          <ScenarioLauncher scenarios={overview.scenarios} />
          <div className="border-t border-line bg-mist/50 px-5 py-3 text-[11.5px] leading-5 text-ink-500">
            All claimants, policies, documents and payouts are synthetic. Rules are illustrative product configuration, not legal or insurance advice.
          </div>
        </Card>

        <div className="space-y-5">
          <Card className="p-5">
            <SectionHeading
              title="Open findings by severity"
              description="Active findings across all open reviews; closed findings are excluded."
            />
            <ul className="mt-5 space-y-3.5">
              {SEVERITY_ROWS.map((row) => {
                const count = severity[row.key] ?? 0;
                const width = count === 0 ? 0 : Math.max(6, Math.round((count / severityMax) * 100));
                return (
                  <li key={row.key} className="grid grid-cols-[64px_minmax(0,1fr)_24px] items-center gap-3">
                    <span className="text-xs font-medium text-ink-600">{row.label}</span>
                    <span className="h-1.5 overflow-hidden rounded-full bg-line-soft" aria-hidden="true">
                      <span className={`block h-full rounded-full ${row.bar}`} style={{ width: `${width}%` }} />
                    </span>
                    <span className="tabular text-right text-xs font-semibold text-ink">{count}</span>
                  </li>
                );
              })}
            </ul>
            {metrics.active_findings === 0 ? (
              <p className="mt-4 text-xs leading-5 text-ink-500">No open findings. Evaluated workflows remain subject to the configured policy.</p>
            ) : (
              <div className="mt-4 border-t border-line-soft pt-3">
                <ArrowLink to="/review">Open review queue</ArrowLink>
              </div>
            )}
          </Card>

          <Card className="p-5">
            <SectionHeading title="Evaluation setup" description="The active policy and semantic evaluation path for this environment." />
            <dl className="mt-4 space-y-3 text-xs">
              <div className="flex items-start justify-between gap-4">
                <dt className="text-ink-500">Policy</dt>
                <dd className="text-right font-mono text-[11px] text-ink-700">
                  {overview.policy ? `${overview.policy.policy_key}@${overview.policy.version}` : "Not configured"}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-ink-500">Checks</dt>
                <dd className="text-right font-medium text-ink-700">
                  {deterministicCount} deterministic · {semanticCount} semantic
                </dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-ink-500">Semantic evaluator</dt>
                <dd className="text-right">
                  <Badge tone={offlineHeuristic ? "warning" : "info"} dot>
                    {offlineHeuristic ? "Offline demo heuristic" : `LLM / ${overview.semantic.model}`}
                  </Badge>
                </dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-ink-500">Confidence threshold</dt>
                <dd className="tabular text-right font-medium text-ink-700">
                  {semanticPolicy?.parameters?.confidence_threshold !== undefined
                    ? String(semanticPolicy.parameters.confidence_threshold)
                    : "0.75 default"}
                </dd>
              </div>
            </dl>
            <p className="mt-4 border-t border-line-soft pt-3 text-[11.5px] leading-5 text-ink-500">
              {offlineHeuristic
                ? "No LLM key is configured, so the semantic check uses a transparent phrase-level fallback. Every affected finding is labelled as heuristic evidence, not a model judgment."
                : "The semantic check uses the configured LLM adapter. Outputs are schema-validated, evidence-checked, confidence-gated and advisory only."}
            </p>
          </Card>
        </div>
      </div>

      <Card className="mt-5">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
          <SectionHeading
            title="Recent workflows"
            description="Process completion and assurance status are reported separately. A closed exception is never relabelled as verified."
          />
          <ArrowLink to="/workflows" className="mt-1">
            View all workflows
          </ArrowLink>
        </div>
        <WorkflowTable workflows={overview.recent_workflows} />
      </Card>

      <p className="mt-4 text-[11.5px] leading-5 text-ink-400">
        Verified completion rate definition: {overview.verified_completion_definition}
      </p>
    </>
  );
}
