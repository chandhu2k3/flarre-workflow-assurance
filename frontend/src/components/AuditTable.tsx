import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { formatDateTime, humanizeAction } from "../lib/format";
import type { AuditRecord } from "../types";
import { EmptyState } from "./ui";

function actionTone(action: string): string {
  if (action.startsWith("finding.resolved") || action === "finding.dismissed") return "bg-success";
  if (action.startsWith("finding.")) return "bg-accent";
  if (action === "evaluation.completed") return "bg-ink";
  if (action === "workflow.created") return "bg-ink-500";
  return "bg-ink-300";
}

function actionText(action: string): string {
  return humanizeAction(action.replace(/\./g, "_"));
}

export default function AuditTable({ records }: { records: AuditRecord[] }) {
  const [openId, setOpenId] = useState<number | null>(null);

  if (records.length === 0) {
    return (
      <EmptyState
        title="No audit records"
        description="Workflow creation, event ingestion, evaluations and review actions will appear here as an append-only chain."
      />
    );
  }

  return (
    <div className="subtle-scroll overflow-x-auto">
      <table className="table-base min-w-[960px]">
        <thead>
          <tr>
            <th scope="col" className="w-10">
              <span className="sr-only">Expand</span>
            </th>
            <th scope="col">Sequence</th>
            <th scope="col">Time (UTC)</th>
            <th scope="col">Actor</th>
            <th scope="col">Action</th>
            <th scope="col">Target</th>
            <th scope="col">Policy</th>
            <th scope="col" className="text-right">Record hash</th>
          </tr>
        </thead>
        <tbody>
          {records.map((record) => {
            const isOpen = openId === record.id;
            return (
              <RecordRows
                key={record.id}
                record={record}
                isOpen={isOpen}
                onToggle={() => setOpenId(isOpen ? null : record.id)}
              />
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function RecordRows({ record, isOpen, onToggle }: { record: AuditRecord; isOpen: boolean; onToggle: () => void }) {
  return (
    <>
      <tr className="row-link" onClick={onToggle}>
        <td className="pr-0">
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              onToggle();
            }}
            aria-expanded={isOpen}
            aria-label={`${isOpen ? "Hide" : "Show"} audit details for record ${record.id}`}
            className="rounded p-1 text-ink-400 hover:bg-line-soft hover:text-ink"
          >
            {isOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          </button>
        </td>
        <td className="tabular font-mono text-[11px] text-ink-500">#{record.id}</td>
        <td className="whitespace-nowrap text-xs text-ink-600">{formatDateTime(record.created_at)}</td>
        <td>
          <div className="text-[13px] font-medium text-ink">{record.actor_name}</div>
          <div className="mt-0.5 text-[11px] text-ink-400">{record.actor_role || record.actor_id}</div>
        </td>
        <td>
          <span className="inline-flex items-center gap-2 whitespace-nowrap text-[13px] font-medium text-ink">
            <span className={`h-1.5 w-1.5 rounded-full ${actionTone(record.action)}`} aria-hidden="true" />
            {actionText(record.action)}
          </span>
        </td>
        <td>
          <div className="font-mono text-[11px] text-ink-600">
            {record.finding_ref ?? record.workflow_ref ?? record.target_id}
          </div>
          <div className="mt-0.5 text-[11px] text-ink-400">{record.target_type.replace(/_/g, " ")}</div>
        </td>
        <td className="whitespace-nowrap text-xs text-ink-500">{record.policy_version ? `v${record.policy_version}` : "—"}</td>
        <td className="text-right">
          <span className="font-mono text-[11px] text-ink-500" title={record.record_hash}>
            {record.record_hash.slice(0, 10)}…
          </span>
        </td>
      </tr>
      {isOpen ? (
        <tr className="bg-mist/60">
          <td colSpan={8} className="!py-4">
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
              <div>
                <p className="label-caps mb-2">Details</p>
                <pre className="subtle-scroll max-h-64 overflow-auto rounded-md border border-line bg-paper p-3 font-mono text-[11px] leading-5 text-ink-700">
                  {JSON.stringify(record.details, null, 2)}
                </pre>
              </div>
              <div>
                <p className="label-caps mb-2">Integrity metadata</p>
                <dl className="space-y-2.5 rounded-md border border-line bg-paper p-3 text-xs">
                  <div>
                    <dt className="text-ink-400">Record hash (SHA-256)</dt>
                    <dd className="mt-0.5 break-all font-mono text-[10.5px] leading-4 text-ink-600">{record.record_hash}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-400">Previous record hash</dt>
                    <dd className="mt-0.5 break-all font-mono text-[10.5px] leading-4 text-ink-600">{record.prev_hash}</dd>
                  </div>
                  <div className="flex flex-wrap gap-x-5 gap-y-1 border-t border-line-soft pt-2 text-ink-500">
                    <span>Actor ID: <span className="font-mono text-[10.5px] text-ink-600">{record.actor_id}</span></span>
                    <span>Target ID: <span className="font-mono text-[10.5px] text-ink-600">{record.target_id}</span></span>
                  </div>
                </dl>
              </div>
            </div>
          </td>
        </tr>
      ) : null}
    </>
  );
}
