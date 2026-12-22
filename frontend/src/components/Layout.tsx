import {
  ChevronDown,
  ClipboardList,
  LayoutDashboard,
  ListChecks,
  ScrollText,
  Workflow as WorkflowIcon,
} from "lucide-react";
import { useEffect } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useApp } from "../context/AppContext";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/workflows", label: "Workflows", icon: WorkflowIcon, end: false },
  { to: "/review", label: "Review queue", icon: ListChecks, end: true, badge: true },
  { to: "/audit", label: "Audit trail", icon: ScrollText, end: false },
];

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link to="/" className="inline-flex items-center gap-2.5" aria-label="Flarre Workflow Assurance home">
      <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-ink" aria-hidden="true">
        <svg viewBox="0 0 32 32" className="h-5 w-5" fill="none">
          <path d="M9 8h14v3.4H12.8v3.4h8.4v3.4h-8.4V24H9V8Z" fill="#FFFFFF" />
          <rect x="21.4" y="18.8" width="3.4" height="5.2" fill="#8DB1D2" />
        </svg>
      </span>
      <span className="flex flex-col leading-none">
        <span className="text-[19px] font-semibold tracking-[-0.035em] text-ink">Flarre</span>
        {!compact ? (
          <span className="mt-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-500">
            Workflow Assurance
          </span>
        ) : null}
      </span>
    </Link>
  );
}

function ReviewerSwitcher({ dark = false }: { dark?: boolean }) {
  const { meta, reviewerId, setReviewerId, reviewer } = useApp();
  if (!meta) return null;
  return (
    <div>
      <label htmlFor={dark ? "reviewer-mobile" : "reviewer-desktop"} className="label-caps">
        Acting as
      </label>
      <div className="relative mt-2">
        <select
          id={dark ? "reviewer-mobile" : "reviewer-desktop"}
          value={reviewerId}
          onChange={(event) => setReviewerId(event.target.value)}
          className="h-9 w-full appearance-none rounded-md border border-ink-200 bg-paper pl-3 pr-8 text-[13px] font-medium text-ink hover:bg-mist"
        >
          {meta.reviewers.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-400"
          aria-hidden="true"
        />
      </div>
      <p className="mt-1.5 text-[11px] leading-4 text-ink-500">{reviewer?.role ?? "Select a reviewer identity"}</p>
    </div>
  );
}

function Sidebar() {
  const { meta, queueCount } = useApp();
  const offlineHeuristic = meta ? !meta.semantic.llm_configured : false;
  return (
    <aside className="sticky top-0 hidden h-screen w-[248px] shrink-0 flex-col border-r border-line bg-[#FCFCFD] lg:flex">
      <div className="px-5 pb-5 pt-6">
        <Brand />
      </div>
      <nav className="subtle-scroll flex-1 overflow-y-auto px-3 pb-4" aria-label="Primary navigation">
        <p className="label-caps px-3 pb-2">Workspace</p>
        <ul className="space-y-0.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end, badge }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={end}
                className={({ isActive }) =>
                  `group flex items-center justify-between rounded-md px-3 py-2 text-[13px] transition-colors ${
                    isActive
                      ? "border border-line bg-paper font-semibold text-ink shadow-card"
                      : "border border-transparent text-ink-600 hover:bg-mist hover:text-ink"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <span className="flex items-center gap-2.5">
                      <Icon
                        className={`h-4 w-4 ${isActive ? "text-ink" : "text-ink-400 group-hover:text-ink-600"}`}
                        strokeWidth={1.8}
                        aria-hidden="true"
                      />
                      {label}
                    </span>
                    {badge && queueCount > 0 ? (
                      <span className="tabular inline-flex min-w-[20px] items-center justify-center rounded bg-ink px-1.5 py-0.5 text-[10px] font-semibold leading-4 text-white">
                        {queueCount}
                      </span>
                    ) : null}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>

        <div className="mx-3 my-5 border-t border-line" />

        <div className="space-y-3 px-3">
          <p className="label-caps">Demo environment</p>
          <div className="rounded-md border border-line bg-paper px-3 py-2.5">
            <div className="flex items-center gap-2 text-xs font-medium text-ink">
              <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
              Synthetic data only
            </div>
            <p className="mt-1 text-[11px] leading-4 text-ink-500">
              Claims, policies, documents and payouts are fictional.
            </p>
          </div>
          <div className="rounded-md border border-line bg-paper px-3 py-2.5">
            <p className="label-caps">Semantic evaluator</p>
            <p className="mt-1 text-xs font-medium text-ink">
              {offlineHeuristic ? "Offline demo heuristic" : `LLM / ${meta?.semantic.model ?? "configured"}`}
            </p>
            <p className="mt-1 text-[11px] leading-4 text-ink-500">
              {offlineHeuristic
                ? "No LLM key configured. Phrase-level fallback is labelled in every finding."
                : "LLM adapter configured with evidence grounding and abstention."}
            </p>
          </div>
          {meta?.policy ? (
            <div className="rounded-md border border-line bg-paper px-3 py-2.5">
              <p className="label-caps">Active policy</p>
              <p className="mt-1 text-xs font-semibold text-ink">Version {meta.policy.version}</p>
              <p className="mt-0.5 break-all font-mono text-[10px] leading-4 text-ink-500">
                {meta.policy.policy_key}
              </p>
              <p className="mt-1.5 text-[11px] leading-4 text-ink-500">
                {meta.policy.checks.filter((item) => item.evaluator_type === "deterministic").length} deterministic
                {" · "}
                {meta.policy.checks.filter((item) => item.evaluator_type === "semantic").length} semantic
              </p>
            </div>
          ) : null}
        </div>
      </nav>
      <div className="border-t border-line bg-paper p-4">
        <ReviewerSwitcher />
        <p className="mt-4 flex items-center gap-1.5 text-[10px] leading-4 text-ink-400">
          <ClipboardList className="h-3 w-3" aria-hidden="true" />
          Concept prototype v{meta?.product.version ?? "0.1.0"} · review actions never move money
        </p>
      </div>
    </aside>
  );
}

function MobileHeader() {
  const { queueCount } = useApp();
  return (
    <header className="border-b border-line bg-paper lg:hidden">
      <div className="flex items-center justify-between px-5 py-3">
        <Brand />
        <span className="rounded-md border border-line bg-mist px-2 py-1 text-[10px] font-semibold uppercase tracking-label text-ink-500">
          Synthetic demo
        </span>
      </div>
      <nav className="subtle-scroll flex gap-1 overflow-x-auto px-4 pb-3" aria-label="Mobile navigation">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
                isActive ? "bg-ink text-white" : "text-ink-600 hover:bg-mist"
              }`
            }
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            {label}
            {badge && queueCount > 0 ? (
              <span className="tabular rounded bg-white/20 px-1 text-[10px] leading-4">{queueCount}</span>
            ) : null}
          </NavLink>
        ))}
      </nav>
    </header>
  );
}

export default function Layout() {
  const location = useLocation();
  const { refreshQueueCount } = useApp();

  useEffect(() => {
    void refreshQueueCount();
  }, [location.pathname, refreshQueueCount]);

  return (
    <div className="min-h-screen bg-paper lg:flex">
      <Sidebar />
      <div className="min-w-0 flex-1">
        <MobileHeader />
        <main className="mx-auto w-full max-w-[1360px] px-5 py-6 sm:px-8 sm:py-8 xl:px-10">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
