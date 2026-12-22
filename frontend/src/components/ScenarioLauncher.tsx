import { Play } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../lib/api";
import type { ScenarioMeta } from "../types";
import { Alert, Button } from "./ui";

export default function ScenarioLauncher({ scenarios }: { scenarios: ScenarioMeta[] }) {
  const navigate = useNavigate();
  const [running, setRunning] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function runScenario(code: string) {
    setRunning(code);
    setError(null);
    try {
      const result = await api.simulate(code);
      navigate(`/workflows/${result.workflow.id}`);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "The scenario could not be executed. Check that the API is running.");
      setRunning(null);
    }
  }

  return (
    <div>
      {error ? (
        <div className="px-5 pt-5">
          <Alert tone="danger" title="Scenario did not run">
            {error}
          </Alert>
        </div>
      ) : null}
      <ul className="divide-y divide-line">
        {scenarios.map((scenario) => {
          const isRunning = running === scenario.code;
          return (
            <li key={scenario.code} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:gap-4">
              <span
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-line bg-mist font-mono text-xs font-semibold text-ink-700"
                aria-hidden="true"
              >
                {scenario.code}
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
                  <h3 className="text-[14px] font-semibold tracking-[-0.01em] text-ink">{scenario.name}</h3>
                  <span className="text-[11px] font-medium uppercase tracking-label text-ink-400">
                    {scenario.short_name}
                  </span>
                </div>
                <p className="mt-1 text-[13px] leading-5 text-ink-500">{scenario.description}</p>
                <p className="mt-1.5 text-xs leading-5 text-ink-500">
                  <span className="font-medium text-ink-600">Expected:</span> {scenario.expected_outcome}
                </p>
              </div>
              <div className="shrink-0 sm:pl-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void runScenario(scenario.code)}
                  disabled={running !== null}
                  loading={isRunning}
                  aria-label={`Run scenario ${scenario.code}: ${scenario.name}`}
                >
                  {!isRunning ? <Play className="h-3.5 w-3.5" aria-hidden="true" /> : null}
                  {isRunning ? "Running" : "Run scenario"}
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
