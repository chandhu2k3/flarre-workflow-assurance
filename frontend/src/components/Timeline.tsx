import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { executionStatusLabel, formatShortTime } from "../lib/format";
import type { TimelineEvent } from "../types";

function dotClasses(status: string): string {
  if (status === "started") return "border-ink-300 bg-paper";
  if (status === "succeeded") return "border-ink bg-ink";
  if (status === "skipped" || status === "blocked") return "border-warning bg-warning";
  if (status === "failed" || status === "denied") return "border-danger bg-danger";
  return "border-ink-400 bg-ink-400";
}

function statusTextClasses(status: string): string {
  if (status === "failed" || status === "denied") return "text-danger";
  if (status === "skipped" || status === "blocked") return "text-warning";
  if (status === "started") return "text-ink-400";
  return "text-success";
}

function readableResult(payload: Record<string, unknown>): Record<string, unknown> {
  const clone: Record<string, unknown> = { ...payload };
  delete clone.stage;
  delete clone.summary;
  return clone;
}

export default function Timeline({ events }: { events: TimelineEvent[] }) {
  const [expanded, setExpanded] = useState<Set<string>>(() => {
    const initial = new Set<string>();
    events.forEach((event) => {
      if (event.error_details) initial.add(event.event_id);
    });
    return initial;
  });

  function toggle(eventId: string) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(eventId)) next.delete(eventId);
      else next.add(eventId);
      return next;
    });
  }

  if (events.length === 0) {
    return (
      <div className="px-5 py-10 text-center text-[13px] text-ink-500">
        No events have been ingested for this workflow yet.
      </div>
    );
  }

  return (
    <ol className="px-5 py-5 sm:px-6" aria-label="Workflow event timeline">
      {events.map((event, index) => {
        const isOpen = expanded.has(event.event_id);
        const hasDetails = event.evidence.length > 0 || event.error_details !== null || event.output_refs.length > 0;
        const isTerminal = event.execution_status !== "started";
        const result = readableResult(event.payload);
        return (
          <li
            key={event.event_id}
            className="relative grid grid-cols-[52px_18px_minmax(0,1fr)] gap-x-2 sm:grid-cols-[64px_22px_minmax(0,1fr)] sm:gap-x-3"
          >
            <div className="pt-[3px] text-right">
              <div className="tabular font-mono text-[11px] leading-4 text-ink-500">{formatShortTime(event.event_time)}</div>
            </div>
            <div className="relative flex justify-center" aria-hidden="true">
              {index < events.length - 1 ? (
                <span className="absolute bottom-0 top-3 w-px bg-line" />
              ) : null}
              <span
                className={`relative z-10 mt-[5px] h-2.5 w-2.5 rounded-full border-2 ${dotClasses(event.execution_status)}`}
              />
            </div>
            <div className={`min-w-0 ${index === events.length - 1 ? "pb-1" : "pb-6"}`}>
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <span className="label-caps">{event.stage_label}</span>
                <span className="text-[11px] text-ink-300" aria-hidden="true">
                  /
                </span>
                <span className={`text-[11px] font-medium capitalize ${statusTextClasses(event.execution_status)}`}>
                  {executionStatusLabel(event.execution_status)}
                </span>
                {event.evidence.length > 0 ? (
                  <span className="text-[11px] text-ink-400">
                    · {event.evidence.length} evidence {event.evidence.length === 1 ? "item" : "items"}
                  </span>
                ) : null}
              </div>
              <p className={`mt-1 text-[13px] leading-5 ${isTerminal ? "font-medium text-ink" : "text-ink-500"}`}>
                {event.summary || event.event_type}
              </p>
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] leading-5 text-ink-500">
                <span>{event.actor_name}</span>
                <span className="text-ink-300" aria-hidden="true">
                  ·
                </span>
                <span className="font-mono text-[10.5px] text-ink-500">{event.event_type}</span>
                <span className="text-ink-300" aria-hidden="true">
                  ·
                </span>
                <span className="font-mono text-[10.5px] text-ink-400">{event.event_id}</span>
              </div>

              {event.error_details ? (
                <div className="mt-2 rounded-md border border-warning-line bg-warning-soft px-3 py-2 text-xs leading-5 text-ink-700">
                  <span className="font-semibold text-warning">
                    {String(event.error_details.code ?? "Error")}
                  </span>
                  {event.error_details.message ? ` — ${String(event.error_details.message)}` : ""}
                </div>
              ) : null}

              {hasDetails ? (
                <div className="mt-2">
                  <button
                    type="button"
                    onClick={() => toggle(event.event_id)}
                    aria-expanded={isOpen}
                    className="inline-flex items-center gap-1 rounded text-xs font-medium text-accent hover:text-ink"
                  >
                    {isOpen ? (
                      <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    {isOpen ? "Hide evidence and output" : `View evidence and output${event.evidence.length ? ` (${event.evidence.length})` : ""}`}
                  </button>
                  {isOpen ? (
                    <div className="mt-3 space-y-3 rounded-md border border-line bg-mist/60 p-3.5">
                      {event.evidence.length > 0 ? (
                        <div className="space-y-2">
                          {event.evidence.map((item) => (
                            <div key={item.evidence_id} className="rounded-md border border-line bg-paper px-3 py-2.5">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="text-xs font-semibold text-ink">{item.label}</span>
                                <span className="font-mono text-[10px] text-ink-400">{item.evidence_id}</span>
                              </div>
                              <p className="mt-1.5 border-l-2 border-line pl-3 text-[12.5px] leading-5 text-ink-600">
                                {item.excerpt || "No excerpt recorded."}
                              </p>
                              <div className="mt-1.5 text-[10.5px] uppercase tracking-label text-ink-400">{item.kind.replace(/_/g, " ")}</div>
                            </div>
                          ))}
                        </div>
                      ) : null}
                      {event.input_refs.length > 0 || event.output_refs.length > 0 ? (
                        <div className="flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-ink-500">
                          {event.input_refs.length > 0 ? (
                            <span>
                              <span className="font-medium text-ink-600">Inputs:</span>{" "}
                              <span className="font-mono text-[10.5px]">{event.input_refs.join(", ")}</span>
                            </span>
                          ) : null}
                          {event.output_refs.length > 0 ? (
                            <span>
                              <span className="font-medium text-ink-600">Outputs:</span>{" "}
                              <span className="font-mono text-[10.5px]">{event.output_refs.join(", ")}</span>
                            </span>
                          ) : null}
                        </div>
                      ) : null}
                      {Object.keys(result).length > 0 ? (
                        <details>
                          <summary className="cursor-pointer text-xs font-medium text-ink-600 hover:text-ink">
                            Structured output
                          </summary>
                          <pre className="subtle-scroll mt-2 max-h-72 overflow-auto rounded-md border border-line bg-paper p-3 font-mono text-[10.5px] leading-5 text-ink-700">
                            {JSON.stringify(result, null, 2)}
                          </pre>
                        </details>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
