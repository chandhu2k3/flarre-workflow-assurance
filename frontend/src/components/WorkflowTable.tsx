import { useNavigate } from "react-router-dom";
import { formatDateTime } from "../lib/format";
import type { WorkflowSummary } from "../types";
import { AssuranceBadge, EmptyState, ProcessBadge } from "./ui";

function ChecksCell({ workflow }: { workflow: WorkflowSummary }) {
  if (!workflow.evaluation) return <span className="text-ink-400">Not evaluated</span>;
  const parts: string[] = [];
  if (workflow.checks_passed) parts.push(`${workflow.checks_passed} passed`);
  if (workflow.checks_failed) parts.push(`${workflow.checks_failed} failed`);
  if (workflow.checks_unable_to_evaluate) parts.push(`${workflow.checks_unable_to_evaluate} unable`);
  if (workflow.checks_not_applicable) parts.push(`${workflow.checks_not_applicable} n/a`);
  return <span className="tabular whitespace-nowrap">{parts.join(" · ") || "No checks"}</span>;
}

function FindingsCell({ workflow }: { workflow: WorkflowSummary }) {
  if (workflow.findings_total === 0) return <span className="text-ink-400">None</span>;
  return (
    <span className="whitespace-nowrap">
      {workflow.findings_active > 0 ? (
        <span className="font-medium text-danger">{workflow.findings_active} active</span>
      ) : (
        <span className="font-medium text-ink-700">{workflow.findings_closed} closed</span>
      )}
      {workflow.findings_active > 0 && workflow.findings_closed > 0 ? (
        <span className="text-ink-400"> · {workflow.findings_closed} closed</span>
      ) : null}
    </span>
  );
}

export default function WorkflowTable({
  workflows,
  emptyTitle = "No workflows yet",
  emptyDescription = "Run a synthetic claims scenario to create and evaluate your first workflow.",
  emptyAction,
}: {
  workflows: WorkflowSummary[];
  emptyTitle?: string;
  emptyDescription?: string;
  emptyAction?: React.ReactNode;
}) {
  const navigate = useNavigate();

  if (workflows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} action={emptyAction} />;
  }

  return (
    <div className="subtle-scroll overflow-x-auto">
      <table className="table-base min-w-[920px]">
        <thead>
          <tr>
            <th scope="col">Workflow</th>
            <th scope="col">Scenario</th>
            <th scope="col">Process</th>
            <th scope="col">Assurance</th>
            <th scope="col">Checks</th>
            <th scope="col">Findings</th>
            <th scope="col" className="text-right">
              Updated
            </th>
          </tr>
        </thead>
        <tbody>
          {workflows.map((workflow) => (
            <tr
              key={workflow.id}
              className="row-link"
              onClick={() => navigate(`/workflows/${workflow.id}`)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  navigate(`/workflows/${workflow.id}`);
                }
              }}
              tabIndex={0}
              aria-label={`Open workflow ${workflow.workflow_ref}`}
            >
              <td>
                <div className="font-mono text-[11px] font-medium tracking-tight text-ink-500">{workflow.workflow_ref}</div>
                <div className="mt-0.5 max-w-[260px] truncate text-[13px] font-medium text-ink">{workflow.title}</div>
              </td>
              <td>
                {workflow.scenario_code ? (
                  <div className="flex items-center gap-2">
                    <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded border border-line bg-mist font-mono text-[10px] font-semibold text-ink-600">
                      {workflow.scenario_code}
                    </span>
                    <span className="max-w-[180px] truncate text-[13px] text-ink-600">
                      {workflow.scenario_name ?? "Synthetic scenario"}
                    </span>
                  </div>
                ) : (
                  <span className="text-ink-400">External ingestion</span>
                )}
              </td>
              <td>
                <ProcessBadge status={workflow.process_status} label={workflow.process_status_label} />
              </td>
              <td>
                <AssuranceBadge status={workflow.assurance_status} label={workflow.assurance_status_label} />
              </td>
              <td className="text-ink-600">
                <ChecksCell workflow={workflow} />
              </td>
              <td>
                <FindingsCell workflow={workflow} />
              </td>
              <td className="whitespace-nowrap text-right text-xs text-ink-500">{formatDateTime(workflow.updated_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
