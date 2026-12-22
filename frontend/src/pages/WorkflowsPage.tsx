import { RefreshCw, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import WorkflowTable from "../components/WorkflowTable";
import { Alert, Button, Card, ErrorState, PageHeader, PageLoading } from "../components/ui";
import { api } from "../lib/api";
import type { WorkflowSummary } from "../types";

const STATUS_OPTIONS = [
  { value: "", label: "All assurance statuses" },
  { value: "verified", label: "Verified" },
  { value: "action_required", label: "Action required" },
  { value: "closed_with_exceptions", label: "Closed with exceptions" },
  { value: "not_evaluated", label: "Not evaluated" },
];

export default function WorkflowsPage() {
  const [items, setItems] = useState<WorkflowSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.listWorkflows({ assurance_status: status || undefined, q: search || undefined, limit: 100 });
      setItems(response.items);
      setTotal(response.total);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load workflows.");
    } finally {
      setLoading(false);
    }
  }, [status, search]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 200);
    return () => window.clearTimeout(timer);
  }, [load]);

  const initialLoading = loading && items.length === 0 && !error;

  return (
    <>
      <PageHeader
        eyebrow="Workflow instances"
        title="Workflows"
        description="Every claims workflow registered for this tenant, with process completion and assurance status reported separately."
        actions={
          <Button variant="secondary" size="sm" onClick={() => void load()} loading={loading}>
            {!loading ? <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> : null}
            Refresh
          </Button>
        }
      />

      {initialLoading ? (
        <PageLoading label="Loading workflows" />
      ) : error && items.length === 0 ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : (
        <>
          {error ? (
            <Alert tone="danger" title="Could not refresh workflows" className="mb-5">
              {error}
            </Alert>
          ) : null}
          <Card>
            <div className="flex flex-col gap-3 border-b border-line px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-1 flex-col gap-2.5 sm:flex-row sm:items-center">
                <div className="relative w-full sm:max-w-xs">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-400" aria-hidden="true" />
                  <input
                    type="search"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search reference, claimant or scenario"
                    aria-label="Search workflows"
                    className="h-9 w-full rounded-md border border-ink-200 bg-paper pl-9 pr-3 text-[13px] text-ink placeholder:text-ink-400 hover:border-ink-300"
                  />
                </div>
                <div>
                  <label htmlFor="workflow-status-filter" className="sr-only">
                    Filter by assurance status
                  </label>
                  <select
                    id="workflow-status-filter"
                    value={status}
                    onChange={(event) => setStatus(event.target.value)}
                    className="h-9 w-full rounded-md border border-ink-200 bg-paper px-3 text-[13px] text-ink hover:border-ink-300 sm:w-[220px]"
                  >
                    {STATUS_OPTIONS.map((option) => (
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
                  {total} {total === 1 ? "workflow" : "workflows"}
                </span>
              </div>
            </div>
            <WorkflowTable
              workflows={items}
              emptyTitle="No workflows match these filters"
              emptyDescription="Try a different status or search term, or run a scenario from the overview."
            />
          </Card>
        </>
      )}
    </>
  );
}
