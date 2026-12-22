import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  EvaluatorBadge,
  FindingStatusBadge,
  PageHeader,
  PageLoading,
  SeverityBadge,
} from "../components/ui";
import { api } from "../lib/api";
import { formatAge, formatDateTime } from "../lib/format";
import type { FindingListItem } from "../types";

const STATUS_OPTIONS = [
  { value: "active", label: "Active (default)" },
  { value: "open", label: "Open" },
  { value: "acknowledged", label: "Acknowledged" },
  { value: "escalated", label: "Escalated" },
  { value: "reopened", label: "Reopened" },
  { value: "resolved", label: "Resolved" },
  { value: "dismissed", label: "Dismissed" },
  { value: "", label: "All statuses" },
];

const SEVERITY_OPTIONS = [
  { value: "", label: "All severities" },
  { value: "critical", label: "Critical" },
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
];

export default function ReviewQueuePage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<FindingListItem[]>([]);
  const [status, setStatus] = useState("active");
  const [severity, setSeverity] = useState("");
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.listFindings({
        status: status || undefined,
        severity: severity || undefined,
        limit: 250,
      });
      setItems(response.items);
      setLoaded(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load the review queue.");
    } finally {
      setLoading(false);
    }
  }, [status, severity]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !loaded) return <PageLoading label="Loading review queue" />;
  if (error && !loaded) return <ErrorState message={error} onRetry={() => void load()} />;

  return (
    <>
      <PageHeader
        eyebrow="Human review"
        title="Review queue"
        description="Assurance exceptions across workflows. Review the evidence and record a decision; resolving a finding closes it with exceptions and never reclassifies the workflow as verified."
        actions={
          <Button variant="secondary" size="sm" onClick={() => void load()} loading={loading}>
            {!loading ? <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> : null}
            Refresh
          </Button>
        }
      />

      {error ? (
        <Alert tone="danger" title="Could not refresh the queue" className="mb-5">
          {error}
        </Alert>
      ) : null}

      <Card>
        <div className="flex flex-col gap-3 border-b border-line px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
            <div>
              <label htmlFor="queue-status" className="sr-only">
                Filter by finding status
              </label>
              <select
                id="queue-status"
                value={status}
                onChange={(event) => setStatus(event.target.value)}
                className="h-9 w-full rounded-md border border-ink-200 bg-paper px-3 text-[13px] text-ink hover:border-ink-300 sm:w-[190px]"
              >
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="queue-severity" className="sr-only">
                Filter by severity
              </label>
              <select
                id="queue-severity"
                value={severity}
                onChange={(event) => setSeverity(event.target.value)}
                className="h-9 w-full rounded-md border border-ink-200 bg-paper px-3 text-[13px] text-ink hover:border-ink-300 sm:w-[170px]"
              >
                {SEVERITY_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs text-ink-500" aria-live="polite">
            {loading ? <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-ink-400" aria-hidden="true" /> : null}
            <span className="tabular">
              {items.length} {items.length === 1 ? "finding" : "findings"}
            </span>
          </div>
        </div>

        {items.length === 0 ? (
          <EmptyState
            title="No findings match these filters"
            description="Try a broader status or severity filter. New exceptions appear here as soon as an evaluation creates them."
          />
        ) : (
          <div className="subtle-scroll overflow-x-auto">
            <table className="table-base min-w-[900px]">
              <thead>
                <tr>
                  <th scope="col">Severity</th>
                  <th scope="col">Finding</th>
                  <th scope="col">Workflow</th>
                  <th scope="col">Affected stage</th>
                  <th scope="col">Evaluator</th>
                  <th scope="col">Status</th>
                  <th scope="col" className="text-right">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((finding) => (
                  <tr
                    key={finding.id}
                    className="row-link"
                    onClick={() => navigate(`/findings/${finding.id}`)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") navigate(`/findings/${finding.id}`);
                    }}
                    tabIndex={0}
                    aria-label={`Review finding ${finding.finding_ref}: ${finding.title}`}
                  >
                    <td>
                      <SeverityBadge severity={finding.severity} label={finding.severity_label} />
                    </td>
                    <td className="max-w-[285px]">
                      <div className="font-mono text-[10.5px] text-ink-400">{finding.finding_ref}</div>
                      <div className="mt-0.5 text-[13px] font-semibold leading-5 text-ink">{finding.title}</div>
                      <div className="mt-0.5 font-mono text-[10.5px] text-ink-400">{finding.check_key}</div>
                    </td>
                    <td>
                      {finding.workflow_id ? (
                        <Link
                          to={`/workflows/${finding.workflow_id}`}
                          onClick={(event) => event.stopPropagation()}
                          className="font-mono text-[11px] font-medium text-accent hover:text-ink hover:underline"
                        >
                          {finding.workflow_ref}
                        </Link>
                      ) : (
                        <span className="text-ink-400">—</span>
                      )}
                      <div className="mt-0.5 max-w-[165px] truncate text-[11.5px] text-ink-500">
                        {finding.workflow_title}
                      </div>
                    </td>
                    <td className="whitespace-nowrap text-[13px] text-ink-600">
                      {finding.affected_stage_label ?? <span className="text-ink-400">Not attributed</span>}
                    </td>
                    <td>
                      <div className="flex flex-col items-start gap-1">
                        <EvaluatorBadge type={finding.evaluator_type} />
                        <span className="whitespace-nowrap text-[11px] text-ink-500">
                          {finding.confidence !== null ? `Confidence ${finding.confidence.toFixed(2)}` : "Deterministic"}
                        </span>
                      </div>
                    </td>
                    <td>
                      <div className="flex flex-col items-start gap-1">
                        <FindingStatusBadge status={finding.status} label={finding.status_label} />
                        <span className="whitespace-nowrap text-[10.5px] text-ink-400">
                          {formatAge(finding.age_hours)} old · {formatDateTime(finding.updated_at)}
                        </span>
                      </div>
                    </td>
                    <td className="text-right">
                      <Link
                        to={`/findings/${finding.id}`}
                        onClick={(event) => event.stopPropagation()}
                        className="inline-flex h-8 items-center justify-center rounded-md border border-ink-200 bg-paper px-3 text-xs font-medium text-ink transition-colors hover:bg-mist"
                      >
                        Review
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-mist/50 px-4 py-3 text-[11.5px] leading-5 text-ink-500">
          <span>All values are synthetic. Review actions never release funds, change a claim decision or edit workflow evidence.</span>
          <Badge tone="neutral" className="font-mono text-[10px]">Controlled demo mode</Badge>
        </div>
      </Card>
    </>
  );
}
