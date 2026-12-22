import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import type { FindingSummary } from "../types";
import { EvaluatorBadge, FindingStatusBadge, SeverityBadge } from "./ui";

export default function FindingCard({ finding }: { finding: FindingSummary }) {
  return (
    <Link
      to={`/findings/${finding.id}`}
      className="group block rounded-lg border border-line bg-paper p-4 shadow-card transition-colors hover:border-ink-200 hover:bg-mist/40 sm:p-5"
      aria-label={`Open finding ${finding.finding_ref}: ${finding.title}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={finding.severity} label={finding.severity_label} />
          <FindingStatusBadge status={finding.status} label={finding.status_label} />
          <EvaluatorBadge type={finding.evaluator_type} />
        </div>
        <span className="font-mono text-[11px] tracking-tight text-ink-400">{finding.finding_ref}</span>
      </div>
      <h3 className="mt-3 text-[15px] font-semibold leading-6 tracking-[-0.01em] text-ink group-hover:text-accent">
        {finding.title}
      </h3>
      <p className="mt-1.5 text-[13px] leading-5 text-ink-500 line-clamp-2">{finding.description}</p>
      <dl className="mt-4 grid gap-x-6 gap-y-2 text-xs text-ink-500 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-label text-ink-400">Evidence</dt>
          <dd className="mt-0.5 font-medium text-ink-700">{finding.evidence_count} {finding.evidence_count === 1 ? "item" : "items"}</dd>
        </div>
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-label text-ink-400">Affected stage</dt>
          <dd className="mt-0.5 font-medium text-ink-700">{finding.affected_stage_label ?? "Not attributed"}</dd>
        </div>
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-label text-ink-400">Recommended action</dt>
          <dd className="mt-0.5 font-medium text-ink-700">{finding.recommended_action_label}</dd>
        </div>
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-label text-ink-400">
            {finding.confidence !== null ? "Evaluator confidence" : "Evaluator"}
          </dt>
          <dd className="mt-0.5 font-medium text-ink-700">
            {finding.confidence !== null ? finding.confidence.toFixed(2) : "Deterministic rule"}
          </dd>
        </div>
      </dl>
      <div className="mt-4 flex items-center justify-end border-t border-line-soft pt-3">
        <span className="inline-flex items-center gap-1.5 text-[13px] font-medium text-accent group-hover:text-ink">
          Inspect finding, evidence and review
          <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
        </span>
      </div>
    </Link>
  );
}
