import { Link } from "react-router-dom";
import type { CheckResultView } from "../types";
import { EvaluatorBadge, VerdictBadge } from "./ui";

function rowTone(check: CheckResultView): string {
  if (check.verdict === "fail") return "bg-danger-soft/40 hover:bg-danger-soft/70";
  if (check.verdict === "unable_to_evaluate") return "bg-warning-soft/50 hover:bg-warning-soft/80";
  return "hover:bg-mist/70";
}

export default function ChecksPanel({ checks }: { checks: CheckResultView[] }) {
  if (checks.length === 0) {
    return (
      <div className="px-5 py-10 text-center text-[13px] text-ink-500">
        This workflow has not been evaluated against the active policy.
      </div>
    );
  }

  return (
    <ul className="divide-y divide-line-soft">
      {checks.map((check, index) => {
        const content = (
          <>
            <div className="flex items-start justify-between gap-3">
              <div className="flex min-w-0 items-start gap-2.5">
                <span className="tabular mt-0.5 w-4 shrink-0 font-mono text-[10px] text-ink-300">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <h3 className="text-[13px] font-semibold leading-5 tracking-[-0.005em] text-ink">{check.title}</h3>
              </div>
              <VerdictBadge verdict={check.verdict} label={check.verdict_label} />
            </div>
            <p className="mt-1.5 pl-[26px] text-[12.5px] leading-5 text-ink-500 line-clamp-3">{check.summary}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2 pl-[26px]">
              <EvaluatorBadge type={check.evaluator_type} />
              {check.verdict !== "pass" && check.verdict !== "not_applicable" && check.finding_id ? (
                <span className="text-[11px] font-medium text-accent">Open finding</span>
              ) : null}
            </div>
          </>
        );
        const className = `block px-5 py-4 transition-colors ${rowTone(check)}`;
        return (
          <li key={check.id}>
            {check.finding_id ? (
              <Link to={`/findings/${check.finding_id}`} className={className} aria-label={`Open finding for ${check.title}`}>
                {content}
              </Link>
            ) : (
              <div className={className}>{content}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
